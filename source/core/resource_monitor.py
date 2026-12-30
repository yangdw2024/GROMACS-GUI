#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
系统资源监控器
实时监控：CPU、内存、GPU、磁盘使用率
提供：告警、阈值检查、资源可用性判断
"""

import os
import sys
import time
import threading
import subprocess
import platform
from pathlib import Path
from typing import Dict, List, Callable, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

_PROC_MEMINFO = "/proc/meminfo"
_PROC_CPUINFO = "/proc/cpuinfo"
# /proc/cpuinfo 中代表 CPU 型号的字段（顺序即优先级）
_CPU_NAME_KEYS = ("model name", "cpu model", "hardware", "model")
# platform.processor() 可能只返回架构名，这类值不能当作 CPU 型号
_ARCH_LIKE_NAMES = {
    "", "x86_64", "amd64", "i386", "i486", "i586", "i686",
    "x86", "aarch64", "arm64", "armv7l", "armv6l", "ppc64le", "s390x",
    "unknown", "none",
}


class AlertLevel(Enum):
    NORMAL = "normal"
    WARNING = "warning"
    CRITICAL = "critical"


@dataclass
class ResourceStatus:
    cpu_percent: float = 0.0
    cpu_cores: int = 0
    memory_total_gb: float = 0.0
    memory_used_gb: float = 0.0
    memory_percent: float = 0.0
    disk_total_gb: float = 0.0
    disk_free_gb: float = 0.0
    disk_percent: float = 0.0
    gpu_available: bool = False
    gpu_name: str = ""
    gpu_memory_total_mb: int = 0
    gpu_memory_used_mb: int = 0
    gpu_memory_percent: float = 0.0
    gpu_utilization: float = 0.0
    timestamp: float = 0.0


# =============================================================================
# 跨平台内存 / CPU 型号探测（纯函数，便于单元测试）
# =============================================================================
def _parse_proc_meminfo(text: str) -> Tuple[float, float]:
    """解析 /proc/meminfo 文本，返回 (总内存GB, 可用内存GB)。

    可用内存优先取 MemAvailable（含可回收缓存），缺失时回退 MemFree。
    """
    total_kb = 0
    avail_kb: Optional[int] = None
    free_kb: Optional[int] = None
    for line in (text or "").splitlines():
        key, sep, value = line.partition(":")
        if not sep:
            continue
        fields = value.split()
        if not fields:
            continue
        try:
            kb = int(fields[0])
        except ValueError:
            continue
        key = key.strip().lower()
        if key == "memtotal":
            total_kb = kb
        elif key == "memavailable" and avail_kb is None:
            avail_kb = kb
        elif key == "memfree" and free_kb is None:
            free_kb = kb
    if avail_kb is None:
        avail_kb = free_kb if free_kb is not None else 0
    return total_kb / (1024 ** 2), avail_kb / (1024 ** 2)


def _parse_cpu_name_from_proc(text: str) -> str:
    """从 /proc/cpuinfo 文本解析 CPU 型号（兼容 x86 / ARM / RISC-V）。"""
    for line in (text or "").splitlines():
        key, sep, value = line.partition(":")
        if not sep:
            continue
        if key.strip().lower() in _CPU_NAME_KEYS:
            name = " ".join(value.split())
            if name:
                return name
    return ""


def _read_text_file(path: str) -> str:
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as fh:
            return fh.read()
    except Exception:
        return ""


def _run_probe_cmd(cmd: List[str], timeout: float = 10.0) -> str:
    """执行探测命令并返回合并输出；失败时返回空串（不抛异常）。"""
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=timeout,
        )
    except Exception:
        return ""
    if result.returncode != 0:
        return ""
    return ((result.stdout or "") + "\n" + (result.stderr or "")).strip()


def _read_proc_cpu_name(path: str = _PROC_CPUINFO) -> str:
    """Linux / WSL：从 /proc/cpuinfo 读取 CPU 型号。"""
    return _parse_cpu_name_from_proc(_read_text_file(path))


def _read_sysctl_cpu_name() -> str:
    """macOS：通过 sysctl 读取 CPU 型号。"""
    return _run_probe_cmd(["sysctl", "-n", "machdep.cpu.brand_string"])


def _read_windows_cpu_name() -> str:
    """Windows：优先 wmic（快），缺失时回退 CIM（Win11 24H2 起移除 wmic）。"""
    out = _run_probe_cmd(["wmic", "cpu", "get", "Name", "/format:list"], timeout=15.0)
    for line in out.splitlines():
        key, sep, value = line.partition("=")
        if sep and key.strip().lower() == "name":
            name = value.strip()
            if name:
                return name

    name = _run_probe_cmd(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command",
         "(Get-CimInstance Win32_Processor | Select-Object -First 1).Name"],
        timeout=15.0,
    )
    return name.splitlines()[0].strip() if name else ""


def detect_cpu_name() -> str:
    """跨平台读取 CPU 型号名；无法确定时返回空字符串（由调用方兜底）。"""
    if os.path.isfile(_PROC_CPUINFO):
        name = _read_proc_cpu_name()
        if name:
            return name
    if sys.platform == "darwin":
        name = _read_sysctl_cpu_name()
        if name:
            return name
    if sys.platform == "win32":
        name = _read_windows_cpu_name()
        if name:
            return name
    name = (platform.processor() or "").strip()
    if name.lower() in _ARCH_LIKE_NAMES:
        return ""
    return name


class ResourceMonitor:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls, interval=5.0):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self, interval=5.0):
        if self._initialized:
            return

        self.interval = interval
        self._status = ResourceStatus()
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._listeners: List[Callable] = []
        self._alert_thresholds = {
            "memory_warning": 80.0,
            "memory_critical": 95.0,
            "disk_warning": 85.0,
            "disk_critical": 95.0,
            "cpu_warning": 90.0,
            "cpu_critical": 98.0,
        }
        self._lock = threading.Lock()

        self._initialized = True

    def start(self):
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=2.0)
            self._thread = None

    def _monitor_loop(self):
        while self._running:
            try:
                self._update_status()
                self._check_alerts()
                for listener in self._listeners:
                    try:
                        listener(self._status)
                    except Exception:
                        pass
            except Exception:
                pass
            time.sleep(self.interval)

    def _update_status(self):
        status = ResourceStatus()
        status.timestamp = time.time()

        # CPU
        try:
            status.cpu_cores = os.cpu_count() or 0
            if sys.platform == "win32":
                result = subprocess.run(
                    ["wmic", "cpu", "get", "NumberOfCores", "/format:list"],
                    capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=5
                )
                for line in result.stdout.split("\n"):
                    line = line.strip()
                    if "=" in line:
                        key, value = line.split("=", 1)
                        if key.strip() == "NumberOfCores":
                            try:
                                status.cpu_cores = int(value.strip())
                            except ValueError:
                                pass
                            break
        except Exception:
            pass

        # CPU 占用率（跨平台，psutil 非阻塞采样；首次调用返回 0.0 属预期）
        try:
            import psutil
            status.cpu_percent = float(psutil.cpu_percent(interval=None))
        except Exception:
            pass

        # Memory（跨平台：psutil 优先，Windows ctypes 与 /proc/meminfo 兜底）
        try:
            self._collect_memory(status)
        except Exception:
            pass

        # Disk
        try:
            if sys.platform == "win32":
                import ctypes
                free_bytes = ctypes.c_ulonglong(0)
                total_bytes = ctypes.c_ulonglong(0)
                ctypes.windll.kernel32.GetDiskFreeSpaceExW(
                    str(Path.cwd()),
                    ctypes.byref(free_bytes),
                    ctypes.byref(total_bytes),
                    None
                )
                status.disk_total_gb = total_bytes.value / (1024 ** 3)
                status.disk_free_gb = free_bytes.value / (1024 ** 3)
                if status.disk_total_gb > 0:
                    status.disk_percent = (1 - status.disk_free_gb / status.disk_total_gb) * 100
        except Exception:
            pass

        # GPU
        try:
            status.gpu_available = self._detect_gpu()
            if status.gpu_available:
                self._update_gpu_info(status)
        except Exception:
            pass

        with self._lock:
            self._status = status

    def _collect_memory(self, status: ResourceStatus) -> None:
        """采集物理内存总量/已用量/占用率。

        优先级：psutil（Windows/Linux/macOS 通用）→ Windows GlobalMemoryStatusEx
        → /proc/meminfo。任一环节失败都继续向下回退，避免非 Windows 平台
        长期显示 0.0 GB。
        """
        try:
            import psutil
            vm = psutil.virtual_memory()
            total = float(vm.total)
            if total > 0:
                available = float(getattr(vm, "available", 0.0) or 0.0)
                status.memory_total_gb = total / (1024 ** 3)
                status.memory_used_gb = max(total - available, 0.0) / (1024 ** 3)
                status.memory_percent = status.memory_used_gb / status.memory_total_gb * 100.0
                return
        except Exception:
            pass

        if sys.platform == "win32":
            self._collect_memory_win32(status)
            return

        total_gb, avail_gb = _parse_proc_meminfo(_read_text_file(_PROC_MEMINFO))
        if total_gb > 0:
            status.memory_total_gb = total_gb
            status.memory_used_gb = max(total_gb - avail_gb, 0.0)
            status.memory_percent = status.memory_used_gb / total_gb * 100.0

    def _collect_memory_win32(self, status: ResourceStatus) -> None:
        """Windows 无 psutil 时的内存回退：GlobalMemoryStatusEx → wmic。"""
        try:
            import ctypes

            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_uint32),
                    ("dwMemoryLoad", ctypes.c_uint32),
                    ("ullTotalPhys", ctypes.c_uint64),
                    ("ullAvailPhys", ctypes.c_uint64),
                    ("ullTotalPageFile", ctypes.c_uint64),
                    ("ullAvailPageFile", ctypes.c_uint64),
                    ("ullTotalVirtual", ctypes.c_uint64),
                    ("ullAvailVirtual", ctypes.c_uint64),
                    ("ullAvailExtendedVirtual", ctypes.c_uint64),
                ]

            mem = MEMORYSTATUSEX()
            mem.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)) and mem.ullTotalPhys:
                status.memory_total_gb = mem.ullTotalPhys / (1024 ** 3)
                status.memory_used_gb = (mem.ullTotalPhys - mem.ullAvailPhys) / (1024 ** 3)
                status.memory_percent = mem.dwMemoryLoad
                return
        except Exception:
            pass

        try:
            out = _run_probe_cmd(
                ["wmic", "computersystem", "get", "totalphysicalmemory", "/format:list"],
                timeout=10.0,
            )
            for line in out.splitlines():
                key, sep, value = line.partition("=")
                if sep and key.strip().lower() == "totalphysicalmemory" and value.strip().isdigit():
                    status.memory_total_gb = int(value.strip()) / (1024 ** 3)
                    break
            out = _run_probe_cmd(["wmic", "os", "get", "freephysicalmemory", "/format:list"], timeout=10.0)
            for line in out.splitlines():
                key, sep, value = line.partition("=")
                if sep and key.strip().lower() == "freephysicalmemory" and value.strip().isdigit():
                    available_gb = int(value.strip()) / (1024 ** 2)
                    status.memory_used_gb = max(status.memory_total_gb - available_gb, 0.0)
                    if status.memory_total_gb > 0:
                        status.memory_percent = status.memory_used_gb / status.memory_total_gb * 100.0
                    break
        except Exception:
            pass

    def _detect_gpu(self) -> bool:
        try:
            result = subprocess.run(
                ["nvidia-smi", "-L"],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=2
            )
            return result.returncode == 0 and bool(result.stdout.strip())
        except Exception:
            return False

    def _update_gpu_info(self, status: ResourceStatus):
        try:
            result = subprocess.run(
                ["nvidia-smi", "--query-gpu=name,memory.total,memory.used,utilization.gpu",
                 "--format=csv,noheader,nounits"],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=2
            )
            if result.returncode == 0:
                parts = result.stdout.strip().split(",")
                if len(parts) >= 4:
                    status.gpu_name = parts[0].strip()
                    status.gpu_memory_total_mb = int(float(parts[1].strip()))
                    status.gpu_memory_used_mb = int(float(parts[2].strip()))
                    status.gpu_utilization = float(parts[3].strip())
                    if status.gpu_memory_total_mb > 0:
                        status.gpu_memory_percent = (
                            status.gpu_memory_used_mb / status.gpu_memory_total_mb * 100
                        )
        except Exception:
            pass

    def _check_alerts(self):
        with self._lock:
            status = self._status

        alerts = []

        if status.memory_percent >= self._alert_thresholds["memory_critical"]:
            alerts.append(("memory", AlertLevel.Critical, f"内存使用率 {status.memory_percent:.1f}%"))
        elif status.memory_percent >= self._alert_thresholds["memory_warning"]:
            alerts.append(("memory", AlertLevel.WARNING, f"内存使用率 {status.memory_percent:.1f}%"))

        if status.disk_percent >= self._alert_thresholds["disk_critical"]:
            alerts.append(("disk", AlertLevel.Critical, f"磁盘使用率 {status.disk_percent:.1f}%"))
        elif status.disk_percent >= self._alert_thresholds["disk_warning"]:
            alerts.append(("disk", AlertLevel.WARNING, f"磁盘使用率 {status.disk_percent:.1f}%"))

        if status.cpu_percent >= self._alert_thresholds["cpu_critical"]:
            alerts.append(("cpu", AlertLevel.Critical, f"CPU使用率 {status.cpu_percent:.1f}%"))
        elif status.cpu_percent >= self._alert_thresholds["cpu_warning"]:
            alerts.append(("cpu", AlertLevel.WARNING, f"CPU使用率 {status.cpu_percent:.1f}%"))

        for resource, level, message in alerts:
            for listener in self._listeners:
                try:
                    listener(status, resource, level, message)
                except Exception:
                    pass

    def get_status(self) -> ResourceStatus:
        self._update_status()
        with self._lock:
            return ResourceStatus(
                cpu_percent=self._status.cpu_percent,
                cpu_cores=self._status.cpu_cores,
                memory_total_gb=self._status.memory_total_gb,
                memory_used_gb=self._status.memory_used_gb,
                memory_percent=self._status.memory_percent,
                disk_total_gb=self._status.disk_total_gb,
                disk_free_gb=self._status.disk_free_gb,
                disk_percent=self._status.disk_percent,
                gpu_available=self._status.gpu_available,
                gpu_name=self._status.gpu_name,
                gpu_memory_total_mb=self._status.gpu_memory_total_mb,
                gpu_memory_used_mb=self._status.gpu_memory_used_mb,
                gpu_memory_percent=self._status.gpu_memory_percent,
                gpu_utilization=self._status.gpu_utilization,
                timestamp=self._status.timestamp,
            )

    def add_listener(self, callback: Callable):
        self._listeners.append(callback)

    def remove_listener(self, callback: Callable):
        if callback in self._listeners:
            self._listeners.remove(callback)

    def set_threshold(self, resource: str, warning: float, critical: float):
        self._alert_thresholds[f"{resource}_warning"] = warning
        self._alert_thresholds[f"{resource}_critical"] = critical

    def can_start_simulation(self, required_memory_gb: float = 0,
                            required_disk_gb: float = 1.0) -> Tuple[bool, str]:
        status = self.get_status()

        if status.memory_percent >= self._alert_thresholds["memory_critical"]:
            return False, f"内存严重不足 ({status.memory_percent:.1f}%)，请关闭其他程序"

        if status.disk_free_gb < required_disk_gb:
            return False, f"磁盘空间不足 (剩余 {status.disk_free_gb:.1f} GB)"

        if status.memory_total_gb - status.memory_used_gb < required_memory_gb:
            return False, f"可用内存不足 (剩余 {status.memory_total_gb - status.memory_used_gb:.1f} GB)"

        return True, "资源充足"

    def get_recommendations(self) -> List[str]:
        status = self.get_status()
        recommendations = []

        if status.memory_percent > 80:
            recommendations.append("内存使用率较高，建议降低线程数或关闭其他程序")

        if status.disk_free_gb < 10:
            recommendations.append(f"磁盘空间紧张 (剩余 {status.disk_free_gb:.1f} GB)，建议清理")

        if status.gpu_available and status.gpu_memory_percent > 90:
            recommendations.append("GPU显存使用率过高，建议检查是否有其他程序占用GPU")

        return recommendations

    def get_cpu_info(self) -> Dict:
        """检测CPU详细信息（型号、核心数、线程数、指令集支持）

        型号与核心数均跨平台采集：psutil 提供物理核心/逻辑线程，
        detect_cpu_name() 依次尝试 /proc/cpuinfo、sysctl、Windows CIM 与 platform.processor()，
        避免 Linux/macOS 上一直显示 "未知CPU"。
        """
        cpu_info = {
            "name": "未知CPU",
            "cores": os.cpu_count() or 4,
            "threads": os.cpu_count() or 4,
            "simd_support": [],
            "avx512": False,
            "avx2": False,
            "avx": False,
            "sse4_2": False
        }

        # 物理核心 / 逻辑线程（跨平台）
        try:
            import psutil
            physical = psutil.cpu_count(logical=False)
            logical = psutil.cpu_count(logical=True)
            if physical:
                cpu_info["cores"] = int(physical)
            if logical:
                cpu_info["threads"] = int(logical)
        except Exception:
            pass

        # CPU 型号（跨平台）
        name = detect_cpu_name()
        if name:
            cpu_info["name"] = name

        try:
            out = _run_probe_cmd(
                ["wmic", "cpu", "get", "Name,NumberOfCores,NumberOfLogicalProcessors", "/format:list"],
                timeout=10.0,
            )
            for line in out.splitlines():
                key, sep, value = line.partition("=")
                if not sep:
                    continue
                key = key.strip()
                value = value.strip()
                if key == "Name" and value:
                    cpu_info["name"] = value
                elif key == "NumberOfCores":
                    try:
                        cpu_info["cores"] = int(value)
                    except ValueError:
                        pass
                elif key == "NumberOfLogicalProcessors":
                    try:
                        cpu_info["threads"] = int(value)
                    except ValueError:
                        pass
        except Exception:
            pass

        try:
            # 优先在 Windows 上使用无子进程的原生 IsProcessorFeaturePresent 检测 SIMD，
            # 避免打包版 (PyInstaller frozen) 下 py-cpuinfo 调用 sys.executable 引发死循环或挂起
            if sys.platform == "win32" and getattr(sys, "frozen", False):
                import ctypes
                k32 = ctypes.windll.kernel32
                feature_map = [
                    ("sse2", 10), ("sse3", 13), ("sse4_1", 37), ("sse4_2", 38),
                    ("avx", 39), ("avx2", 40), ("avx512f", 41),
                ]
                simd_flags = [name for name, fid in feature_map if k32.IsProcessorFeaturePresent(fid)]
                cpu_info["simd_support"] = simd_flags
                cpu_info["avx512"] = "avx512f" in simd_flags
                cpu_info["avx2"] = "avx2" in simd_flags
                cpu_info["avx"] = "avx" in simd_flags
                cpu_info["sse4_2"] = "sse4_2" in simd_flags
                return cpu_info

            try:
                from cpuinfo import get_cpu_info
                info = get_cpu_info()
                # 不再用 py-cpuinfo 的 brand_raw 覆盖 wmic 获取的准确名称
                # py-cpuinfo 在部分 AMD 平台上会错误识别 CPU 型号
                if info.get("count"):
                    cpu_info["threads"] = info["count"]
                flags = info.get("flags", [])
                simd_flags = [f for f in [
                    'avx', 'avx2', 'avx512f', 'avx512cd', 'avx512vl',
                    'avx512dq', 'avx512bw', 'sse4_1', 'sse4_2', 'sse2', 'sse3', 'ssse3'
                ] if f in flags]
                cpu_info["simd_support"] = simd_flags
                cpu_info["avx512"] = 'avx512f' in flags
                cpu_info["avx2"] = 'avx2' in flags
                cpu_info["avx"] = 'avx' in flags
                cpu_info["sse4_2"] = 'sse4_2' in flags
            except ImportError:
                cpu_name_lower = cpu_info["name"].lower()
                if "ryzen" in cpu_name_lower and ("9000" in cpu_name_lower or "9700x" in cpu_name_lower or "zen 5" in cpu_name_lower):
                    cpu_info["avx512"] = True
                    cpu_info["avx2"] = True
                    cpu_info["avx"] = True
                    cpu_info["simd_support"] = ['avx', 'avx2', 'avx512f', 'avx512cd', 'avx512vl', 'avx512dq', 'avx512bw']
                elif "ryzen" in cpu_name_lower or "epyc" in cpu_name_lower:
                    cpu_info["avx2"] = True
                    cpu_info["avx"] = True
                    cpu_info["simd_support"] = ['avx', 'avx2']
                elif any(i in cpu_name_lower for i in ["i3", "i5", "i7", "i9", "xeon"]):
                    cpu_info["avx2"] = True
                    cpu_info["avx"] = True
                    cpu_info["simd_support"] = ['avx', 'avx2']
        except Exception:
            pass

        return cpu_info

    def get_total_memory_gb(self) -> float:
        """获取系统总内存（GB）"""
        status = self.get_status()
        return round(status.memory_total_gb, 1)

    def get_gpu_info(self) -> Dict:
        """获取GPU信息"""
        status = self.get_status()
        driver_version = ""
        try:
            result = subprocess.run(
                ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=2
            )
            if result.returncode == 0:
                driver_version = result.stdout.strip()
        except Exception:
            pass

        return {
            "available": status.gpu_available,
            "name": status.gpu_name,
            "memory_total_mb": status.gpu_memory_total_mb,
            "memory_used_mb": status.gpu_memory_used_mb,
            "memory_percent": status.gpu_memory_percent,
            "utilization": status.gpu_utilization,
            "all_gpus": [{"name": status.gpu_name, "memory": f"{status.gpu_memory_total_mb} MB"}] if status.gpu_available else [],
            "names": [status.gpu_name] if status.gpu_available else [],
            "memories": [f"{status.gpu_memory_total_mb} MB"] if status.gpu_available else [],
            "ids": [0] if status.gpu_available else [],
            "cuda_version": "13.x" if status.gpu_available else "",
            "driver": driver_version
        }

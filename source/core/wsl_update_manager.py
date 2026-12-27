#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WSL GROMACS 更新与状态管理器
负责：
  1. WSL GROMACS 版本检测
  2. 启动脚本/环境脚本更新记录
  3. 环境健康检查
  4. 生成状态报告
所有路径均支持环境变量或 configure() 参数化配置，并在拼装 WSL 命令时使用 shlex.quote 安全转义。
"""

import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import threading
import time
from dataclasses import asdict, dataclass
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .audit_mechanism import AuditMechanism
from .error_handler import ErrorHandler
from .logger import AppLogger


class WslHealthStatus(Enum):
    HEALTHY = "healthy"
    WARNING = "warning"
    ERROR = "error"
    UNKNOWN = "unknown"


@dataclass
class WslVersionStatus:
    current_version: str = ""
    install_path: str = ""
    cuda_version: str = ""
    supported_arch: List[str] = None
    plumed: bool = False
    simd: str = ""
    gpu: str = ""
    last_check: str = ""

    def __post_init__(self):
        if self.supported_arch is None:
            self.supported_arch = []

    def to_dict(self) -> Dict:
        return asdict(self)


@dataclass
class WslHealthReport:
    status: str = "unknown"
    wsl_available: bool = False
    distro_available: bool = False
    gromacs_installed: bool = False
    cuda_available: bool = False
    gpu_available: bool = False
    path_fixed: bool = False
    errors: List[str] = None
    warnings: List[str] = None
    timestamp: str = ""

    def __post_init__(self):
        if self.errors is None:
            self.errors = []
        if self.warnings is None:
            self.warnings = []

    def to_dict(self) -> Dict:
        return asdict(self)


class WslUpdateManager:
    _instance = None
    _lock = threading.Lock()

    WSL_DISTRO = "Ubuntu"
    GROMACS_ROOT = "/usr/local/gromacs"
    ENV_SCRIPT = ""
    LAUNCH_SCRIPT = ""
    BAT_FILE = ""

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(
        self,
        distro: Optional[str] = None,
        gromacs_root: Optional[str] = None,
        env_script: Optional[str] = None,
        launch_script: Optional[str] = None,
        bat_file: Optional[str] = None,
    ):
        if not self._initialized:
            self._logger = AppLogger()
            self._error_handler = ErrorHandler()
            self._audit = AuditMechanism()
            self._version_status: Optional[WslVersionStatus] = None
            self._health_report: Optional[WslHealthReport] = None

            self.wsl_distro = os.environ.get("GMX_WSL_DISTRO", self.WSL_DISTRO)
            self.gromacs_root = os.environ.get("GMX_WSL_ROOT", self.GROMACS_ROOT)
            self.env_script = os.environ.get("GMX_WSL_ENV_SCRIPT", self.ENV_SCRIPT)
            self.launch_script = os.environ.get("GMX_WSL_LAUNCH_SCRIPT", self.LAUNCH_SCRIPT)
            self.bat_file = os.environ.get("GMX_WSL_BAT_FILE", self.BAT_FILE)
            self._initialized = True

        if any(x is not None for x in (distro, gromacs_root, env_script, launch_script, bat_file)):
            self.configure(
                distro=distro,
                gromacs_root=gromacs_root,
                env_script=env_script,
                launch_script=launch_script,
                bat_file=bat_file,
            )

    def configure(
        self,
        distro: Optional[str] = None,
        gromacs_root: Optional[str] = None,
        env_script: Optional[str] = None,
        launch_script: Optional[str] = None,
        bat_file: Optional[str] = None,
    ) -> None:
        """配置 WSL 发行版及 GROMACS 路径参数"""
        if distro is not None:
            self.wsl_distro = str(distro).strip() or self.WSL_DISTRO
        if gromacs_root is not None:
            self.gromacs_root = str(gromacs_root).strip() or self.GROMACS_ROOT
        if env_script is not None:
            self.env_script = str(env_script).strip()
        if launch_script is not None:
            self.launch_script = str(launch_script).strip()
        if bat_file is not None:
            self.bat_file = str(bat_file).strip()

    def _build_env_prefix(self) -> str:
        if self.env_script:
            return f"source {shlex.quote(self.env_script)} && "
        if self.gromacs_root:
            bin_dir = f"{self.gromacs_root.rstrip('/')}/bin"
            return f'export PATH={shlex.quote(bin_dir)}:"$PATH" && '
        return ""

    def _run_wsl(self, cmd: str, timeout: int = 30) -> Tuple[int, str, str]:
        full_cmd = ["wsl", "-d", self.wsl_distro, "--", "bash", "-c", cmd]
        try:
            startupinfo = None
            if sys.platform.startswith("win"):
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW

            result = subprocess.run(
                full_cmd,
                capture_output=True,
                text=True, encoding="utf-8", errors="replace",
                timeout=timeout,
                startupinfo=startupinfo,
            )
            return result.returncode, result.stdout, result.stderr
        except Exception as e:
            return -1, "", str(e)

    def check_wsl_available(self) -> bool:
        """检测WSL及目标发行版是否可用（通过实际执行命令验证）"""
        try:
            result = subprocess.run(
                ["wsl", "-d", self.wsl_distro, "--", "bash", "-c", "echo WSL_OK"],
                capture_output=True,
                text=True, encoding="utf-8", errors="replace",
                timeout=10,
            )
            return result.returncode == 0 and "wsl_ok" in result.stdout.lower()
        except Exception:
            return False

    def check_gromacs_installed(self) -> bool:
        gmx_bin = f"{self.gromacs_root.rstrip('/')}/bin/gmx"
        cmd = f"test -x {shlex.quote(gmx_bin)} || command -v gmx >/dev/null 2>&1"
        rc, _, _ = self._run_wsl(cmd, timeout=10)
        return rc == 0

    def check_cuda_available(self) -> bool:
        rc, _, _ = self._run_wsl("nvcc --version", timeout=10)
        return rc == 0

    def check_gpu_available(self) -> bool:
        cmd = f"{self._build_env_prefix()}gmx --version"
        rc, out, _ = self._run_wsl(cmd, timeout=15)
        if rc == 0:
            for line in out.splitlines():
                low = line.lower()
                if "gpu support" in low and ("cuda" in low or "opencl" in low or "yes" in low):
                    return True
        return False

    def check_path_fixed(self) -> bool:
        rc, out, _ = self._run_wsl("which grep && which tail", timeout=10)
        return rc == 0 and "grep" in out and "tail" in out

    def get_version_status(self, force_refresh: bool = False) -> WslVersionStatus:
        if self._version_status is not None and not force_refresh:
            return self._version_status

        status = WslVersionStatus()
        status.last_check = time.strftime("%Y-%m-%d %H:%M:%S")

        if not self.check_gromacs_installed():
            self._version_status = status
            return status

        rc, out, _ = self._run_wsl(f"{self._build_env_prefix()}gmx --version", timeout=15)
        if rc != 0:
            self._version_status = status
            return status

        for line in out.split("\n"):
            line_lower = line.lower()
            if "gromacs version:" in line_lower:
                status.current_version = line.split(":", 1)[1].strip()
            elif "simd instructions:" in line_lower:
                status.simd = line.split(":", 1)[1].strip()
            elif "gpu support:" in line_lower:
                status.gpu = line.split(":", 1)[1].strip()
            elif "plumed support:" in line_lower:
                status.plumed = "enabled" in line_lower or "yes" in line_lower
            elif "cuda runtime:" in line_lower:
                status.cuda_version = line.split(":", 1)[1].strip()
            elif "cuda targets:" in line_lower:
                arch_str = line.split(":", 1)[1].strip()
                status.supported_arch = [a.strip() for a in arch_str.split(";") if a.strip()]

        status.install_path = self.gromacs_root
        self._version_status = status
        return status

    def check_health(self, force_refresh: bool = False) -> WslHealthReport:
        if self._health_report is not None and not force_refresh:
            return self._health_report

        report = WslHealthReport()
        report.timestamp = time.strftime("%Y-%m-%d %H:%M:%S")

        report.wsl_available = self.check_wsl_available()
        if not report.wsl_available:
            report.status = WslHealthStatus.ERROR.value
            report.errors.append(f"WSL环境不可用或未安装 {self.wsl_distro} 发行版")
            self._health_report = report
            self._audit.log_wsl_env_check("error", report.to_dict())
            return report

        report.distro_available = True
        report.cuda_available = self.check_cuda_available()
        report.gromacs_installed = self.check_gromacs_installed()
        report.gpu_available = self.check_gpu_available()
        report.path_fixed = self.check_path_fixed()

        if not report.gromacs_installed:
            report.errors.append("GROMACS未安装或安装路径不正确")
        if not report.cuda_available:
            report.warnings.append("CUDA Toolkit不可用，GPU加速可能失败")
        if not report.gpu_available:
            report.warnings.append("GPU支持未启用或无法检测")
        if not report.path_fixed:
            report.warnings.append("PATH环境变量可能需要修复")

        if report.errors:
            report.status = WslHealthStatus.ERROR.value
        elif report.warnings:
            report.status = WslHealthStatus.WARNING.value
        else:
            report.status = WslHealthStatus.HEALTHY.value

        self._health_report = report
        self._audit.log_wsl_env_check(report.status, report.to_dict())
        return report

    def _calc_file_hash(self, filepath: str) -> str:
        try:
            h = hashlib.sha256()
            with open(filepath, "rb") as f:
                while True:
                    chunk = f.read(8192)
                    if not chunk:
                        break
                    h.update(chunk)
            return h.hexdigest()
        except Exception:
            return ""

    def _wsl_mnt_to_win(self, path: str) -> str:
        if sys.platform.startswith("win"):
            m = re.match(r"^/mnt/([a-zA-Z])(?:/(.*))?$", path)
            if m:
                drive = m.group(1).upper()
                rest = (m.group(2) or "").replace("/", "\\")
                return f"{drive}:\\{rest}" if rest else f"{drive}:\\"
        return path

    def get_script_hashes(self) -> Dict[str, str]:
        """获取已配置的启动/环境脚本当前哈希值，用于更新检测"""
        scripts = {
            "launch_script": self.launch_script,
            "env_script": self.env_script,
            "bat_file": self.bat_file,
        }
        result = {}
        for name, path in scripts.items():
            if not path:
                continue
            win_path = self._wsl_mnt_to_win(path)
            result[name] = self._calc_file_hash(win_path)
        return result

    def record_script_update(self, script_name: str, old_hash: str, new_hash: str):
        self._audit.log_wsl_gromacs_update(
            old_version=old_hash[:16] if old_hash else "unknown",
            new_version=new_hash[:16] if new_hash else "unknown",
            details={"script": script_name, "action": "updated"},
        )

    def run_command_with_audit(
        self,
        cmd: str,
        timeout: int = 30,
        description: str = "",
    ) -> Tuple[int, str, str]:
        """执行WSL命令并记录审计日志"""
        rc, stdout, stderr = self._run_wsl(cmd, timeout=timeout)
        self._audit.log_wsl_command(
            command=description or cmd,
            return_code=rc,
            details={"stdout": stdout[:500], "stderr": stderr[:500]},
        )
        return rc, stdout, stderr

    def run_full_workflow_test(
        self,
        test_script: Optional[str] = None,
        timeout: int = 120,
    ) -> Dict[str, Any]:
        """运行完整工作流测试并返回结果"""
        script_path = (
            test_script
            or os.environ.get("GMX_WSL_TEST_SCRIPT", "")
            or f"{self.gromacs_root.rstrip('/')}/share/gromacs/test_full_workflow.sh"
        )
        rc, stdout, stderr = self.run_command_with_audit(
            f"bash {shlex.quote(script_path)}",
            timeout=timeout,
            description="运行WSL GROMACS完整工作流测试",
        )
        result = {
            "success": rc == 0,
            "return_code": rc,
            "stdout": stdout[-2000:],
            "stderr": stderr[-1000:],
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        if rc != 0:
            self._logger.error(f"WSL完整工作流测试失败: {stderr[:500]}")
            self._audit.log_error("wsl_workflow_test_failed", "完整工作流测试失败", result)
        else:
            self._logger.info("WSL完整工作流测试通过")
        return result

    def check_for_script_updates(self) -> Dict[str, Any]:
        """检查启动脚本/环境脚本是否有更新记录"""
        current_hashes = self.get_script_hashes()
        report = {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "scripts": current_hashes,
            "message": "脚本哈希已记录，可用于后续变更比对",
        }
        self._audit.log_wsl_env_check("script_hash_recorded", report)
        return report

    def generate_status_report(self, run_test: bool = False) -> Dict[str, Any]:
        health = self.check_health(force_refresh=True)
        version = self.get_version_status(force_refresh=True)
        script_hashes = self.get_script_hashes()

        report = {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "health": health.to_dict(),
            "version": version.to_dict(),
            "script_hashes": script_hashes,
            "paths": {
                "wsl_distro": self.wsl_distro,
                "wsl_install": self.gromacs_root,
                "env_script": self.env_script,
                "launch_script": self.launch_script,
                "bat_file": self.bat_file,
            },
        }

        if run_test and health.status == WslHealthStatus.HEALTHY.value:
            report["workflow_test"] = self.run_full_workflow_test()

        try:
            report_dir = Path(__file__).resolve().parent.parent / "logs" / "wsl_reports"
            report_dir.mkdir(parents=True, exist_ok=True)
            report_file = report_dir / f"wsl_status_report_{time.strftime('%Y%m%d_%H%M%S')}.json"
            with open(report_file, "w", encoding="utf-8") as f:
                json.dump(report, f, indent=2, ensure_ascii=False)
            report["saved_to"] = [str(report_file)]
        except Exception as e:
            self._logger.warning(f"保存状态报告失败: {e}")

        return report

    def check_for_gromacs_update(self) -> Dict[str, Any]:
        """检查是否有新的WSL GROMACS版本可用（本地版本记录）"""
        version = self.get_version_status(force_refresh=True)
        result = {
            "current_version": version.current_version,
            "expected_version": "2026.3",
            "update_available": version.current_version != "2026.3" or not version.current_version,
            "message": "",
        }
        if result["update_available"]:
            result["message"] = "建议重新编译或更新GROMACS到2026.3版本"
        else:
            result["message"] = "WSL GROMACS版本已是最新"
        return result

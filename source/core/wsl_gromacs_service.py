#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WSL GROMACS服务层 - 封装WSL中Linux版GROMACS的调用
支持通过环境变量或 configure() 参数化配置 WSL 发行版、安装路径与环境脚本，
并使用 shlex.quote 进行参数化安全转义。
"""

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
from typing import Any, Dict, List, Optional, Tuple, Union

from .audit_mechanism import AuditMechanism
from .error_handler import ErrorCategory, ErrorHandler, ErrorSeverity, GromacsError
from .io_safety import kill_process_tree
from .logger import AppLogger


class CommandType(Enum):
    GROMPP = "grompp"
    MDRUN = "mdrun"
    EDITCONF = "editconf"
    GENION = "genion"
    SOLVATE = "solvate"
    ENERGY = "energy"
    TRJCONV = "trjconv"
    RMSF = "rmsf"
    RMS = "rms"
    GYRATE = "gyrate"
    HBOND = "hbond"
    SASA = "sasa"
    OTHER = "other"


@dataclass
class WslVersionInfo:
    name: str = ""
    path: str = ""
    gmx_exe: str = ""
    version: str = ""
    precision: str = ""
    simd: str = ""
    gpu: str = ""
    plumed: str = ""
    valid: bool = False
    size_mb: float = 0.0
    last_modified: str = ""
    score: int = 0
    is_wsl: bool = True

    def to_dict(self) -> Dict:
        return asdict(self)


_DANGEROUS_SHELL_TOKENS = (";", "&&", "||", "`", "$(", "|", "\n", "\r", "\x00")


class WslGromacsService:
    _instance = None
    _lock = threading.Lock()

    WSL_DISTRO = "Ubuntu"
    WSL_GROMACS_ROOT = "/usr/local/gromacs"
    WSL_ENV_SCRIPT = ""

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
    ):
        if not self._initialized:
            self._versions: Dict[str, WslVersionInfo] = {}
            self._selected_version: Optional[str] = None
            self._cache: Dict[str, Any] = {}
            self._cache_ttl: Dict[str, float] = {}
            self._cache_lock = threading.Lock()
            self._default_ttl = 300.0

            self._logger = AppLogger()
            self._error_handler = ErrorHandler()
            self._audit = AuditMechanism()

            self.wsl_distro = os.environ.get("GMX_WSL_DISTRO", self.WSL_DISTRO)
            self.wsl_gromacs_root = os.environ.get("GMX_WSL_ROOT", self.WSL_GROMACS_ROOT)
            self.wsl_env_script = os.environ.get("GMX_WSL_ENV_SCRIPT", self.WSL_ENV_SCRIPT)
            self._initialized = True

        if distro is not None or gromacs_root is not None or env_script is not None:
            self.configure(distro=distro, gromacs_root=gromacs_root, env_script=env_script)

    def configure(
        self,
        distro: Optional[str] = None,
        gromacs_root: Optional[str] = None,
        env_script: Optional[str] = None,
    ) -> None:
        """动态更新 WSL 发行版、GROMACS 安装根目录与环境脚本配置"""
        if distro is not None:
            self.wsl_distro = str(distro).strip() or self.WSL_DISTRO
        if gromacs_root is not None:
            self.wsl_gromacs_root = str(gromacs_root).strip() or self.WSL_GROMACS_ROOT
        if env_script is not None:
            self.wsl_env_script = str(env_script).strip()

    def _convert_windows_path(self, win_path: str) -> str:
        """将任意 Windows 盘符路径 (C:\\... ~ Z:\\...) 安全转换为 WSL /mnt/<drive>/... 路径"""
        if not isinstance(win_path, str):
            raise ValueError(f"路径必须为字符串: {win_path!r}")
        if "\x00" in win_path or "\n" in win_path or "\r" in win_path:
            raise ValueError("路径包含非法的空字节或换行符")

        normalized = win_path.strip().replace("\\", "/")
        drive_match = re.match(r"^([A-Za-z]):(?:/(.*))?$", normalized)
        if drive_match:
            drive = drive_match.group(1).lower()
            rest = (drive_match.group(2) or "").lstrip("/")
            return f"/mnt/{drive}/{rest}" if rest else f"/mnt/{drive}"
        return normalized

    def _quote_wsl_command_tokens(self, cmd: Union[str, List[str]]) -> str:
        """将命令列表或经校验的命令字符串转义为安全的 bash 命令字符串"""
        if isinstance(cmd, (list, tuple)):
            tokens = [str(part) for part in cmd]
            if not tokens:
                raise ValueError("WSL命令参数列表不能为空")
            for tok in tokens:
                if "\x00" in tok:
                    raise ValueError("WSL命令参数包含空字节")
            return " ".join(shlex.quote(tok) for tok in tokens)

        if not isinstance(cmd, str):
            raise TypeError(f"不支持的命令类型: {type(cmd).__name__}")
        if any(bad in cmd for bad in _DANGEROUS_SHELL_TOKENS):
            raise ValueError(f"WSL命令字符串包含受限shell元字符，请改用参数列表传参: {cmd!r}")
        tokens = shlex.split(cmd)
        if not tokens:
            raise ValueError("WSL命令不能为空")
        return " ".join(shlex.quote(tok) for tok in tokens)

    def _build_wsl_command(self, cmd: Union[str, List[str]], work_dir: Optional[str] = None) -> List[str]:
        cmd_quoted = self._quote_wsl_command_tokens(cmd)
        setup_parts: List[str] = []

        if self.wsl_env_script:
            setup_parts.append(f"source {shlex.quote(self.wsl_env_script)}")
        elif self.wsl_gromacs_root:
            bin_dir = f"{self.wsl_gromacs_root.rstrip('/')}/bin"
            setup_parts.append(f'export PATH={shlex.quote(bin_dir)}:"$PATH"')

        if work_dir:
            wsl_work_dir = self._convert_windows_path(work_dir)
            setup_parts.append(f"cd {shlex.quote(wsl_work_dir)}")

        setup_parts.append(cmd_quoted)
        full_cmd = " && ".join(setup_parts)
        return ["wsl", "-d", self.wsl_distro, "--", "bash", "-c", full_cmd]

    def _run_wsl_script(self, script: str, timeout: int = 30) -> Tuple[int, str, str]:
        """通过 `bash -s` stdin 执行多行 WSL 脚本，避免引号展开与 Windows 括号语法错误。"""
        full_cmd = ["wsl", "-d", self.wsl_distro, "--", "bash", "-s"]
        startupinfo = None
        if sys.platform.startswith("win"):
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW

        process = subprocess.Popen(
            full_cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            startupinfo=startupinfo,
            shell=False,
        )
        try:
            stdout, stderr = process.communicate(input=script, timeout=timeout)
            return process.returncode, stdout, stderr
        except subprocess.TimeoutExpired:
            kill_process_tree(process)
            try:
                process.communicate(timeout=2)
            except Exception:
                pass
            raise GromacsError(
                f"WSL脚本执行超时 ({timeout}s)",
                ErrorCategory.SUBPROCESS,
                ErrorSeverity.HIGH,
                recoverable=True,
                suggestion="增加超时时间或简化任务",
            )

    def _run_wsl_command(
        self,
        cmd: Union[str, List[str]],
        work_dir: Optional[str] = None,
        timeout: int = 30,
        input_text: Optional[str] = None,
    ) -> Tuple[int, str, str]:
        full_cmd = self._build_wsl_command(cmd, work_dir)
        cmd_preview = " ".join(shlex.quote(str(x)) for x in full_cmd)
        self._logger.info(f"WSL命令: {cmd_preview}")

        try:
            startupinfo = None
            if sys.platform.startswith("win"):
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW

            process = subprocess.Popen(
                full_cmd,
                stdin=subprocess.PIPE if input_text else None,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True, encoding="utf-8", errors="replace",
                startupinfo=startupinfo,
                shell=False,
            )

            stdout, stderr = process.communicate(
                input=input_text,
                timeout=timeout,
            )

            return process.returncode, stdout, stderr

        except subprocess.TimeoutExpired:
            kill_process_tree(process)
            try:
                process.communicate(timeout=2)
            except Exception:
                pass
            self._audit.log_wsl_command(str(cmd), -1, {"error": "timeout", "timeout": timeout})
            raise GromacsError(
                f"WSL命令执行超时 ({timeout}s)",
                ErrorCategory.SUBPROCESS,
                ErrorSeverity.HIGH,
                recoverable=True,
                suggestion="增加超时时间或简化任务",
            )
        except Exception as e:
            self._audit.log_wsl_command(str(cmd), -1, {"error": str(e)})
            raise self._error_handler.handle(e, {"cmd": cmd, "work_dir": work_dir})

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
        try:
            rc, _stdout, _stderr = self._run_wsl_command(["gmx", "--version"], timeout=10)
            return rc == 0
        except Exception:
            return False

    def _get_version_info(self) -> WslVersionInfo:
        info = WslVersionInfo()
        root_name = Path(self.wsl_gromacs_root).name or "gromacs"
        info.name = f"WSL_{root_name}"
        info.path = self.wsl_gromacs_root
        info.gmx_exe = f"{self.wsl_gromacs_root.rstrip('/')}/bin/gmx"
        info.is_wsl = True

        try:
            rc, out, _stderr = self._run_wsl_command(["gmx", "--version"], timeout=15)
            info.valid = rc == 0

            if info.valid:
                for line in out.split("\n"):
                    line_lower = line.lower()
                    if "gromacs version:" in line_lower:
                        info.version = line.split(":", 1)[1].strip()
                    elif "precision:" in line_lower:
                        info.precision = line.split(":", 1)[1].strip()
                    elif "simd instructions:" in line_lower:
                        info.simd = line.split(":", 1)[1].strip()
                    elif "gpu support:" in line_lower:
                        info.gpu = line.split(":", 1)[1].strip()
                    elif "plumed support:" in line_lower:
                        info.plumed = line.split(":", 1)[1].strip()

                info.last_modified = time.strftime(
                    "%Y-%m-%d %H:%M:%S",
                    time.localtime(),
                )
                info.score = self._calculate_score(info)

        except Exception as e:
            info.valid = False
            self._logger.warning(f"WSL GROMACS获取版本信息失败: {e}")

        return info

    def _calculate_score(self, info: WslVersionInfo) -> int:
        score = 0
        if info.gpu.lower() in ("cuda", "opencl", "yes", "enabled"):
            score += 1000
        simd = info.simd.lower()
        if "avx_512" in simd or "avx512" in simd:
            score += 500
        elif "avx2" in simd:
            score += 300
        if info.plumed.lower() in ("yes", "enabled", "是"):
            score += 100
        try:
            parts = info.version.split(".")
            major = int(parts[0]) if len(parts) > 0 else 0
            minor = int(parts[1]) if len(parts) > 1 else 0
            score += major * 10 + minor
        except Exception:
            pass
        return score

    def scan_versions(self) -> Dict[str, WslVersionInfo]:
        versions = {}
        if self.check_wsl_available() and self.check_gromacs_installed():
            info = self._get_version_info()
            if info.valid:
                versions[info.name] = info
                self._logger.info(f"WSL GROMACS版本扫描完成: {info.name}")
        self._versions = versions
        return versions

    def get_best_version(self) -> Optional[Tuple[str, WslVersionInfo]]:
        valid_versions = {k: v for k, v in self._versions.items() if v.valid}
        if not valid_versions:
            return None
        best = max(valid_versions.items(), key=lambda x: x[1].score)
        return best

    def select_version(self, version_name: str) -> bool:
        if version_name not in self._versions:
            self._logger.error(f"WSL版本不存在: {version_name}")
            return False
        if not self._versions[version_name].valid:
            self._logger.error(f"WSL版本无效: {version_name}")
            return False
        self._selected_version = version_name
        self._logger.info(f"已选择WSL GROMACS版本: {version_name}")
        return True

    def get_selected_version(self) -> Optional[WslVersionInfo]:
        if self._selected_version and self._selected_version in self._versions:
            return self._versions[self._selected_version]
        best = self.get_best_version()
        if best:
            self._selected_version = best[0]
            return best[1]
        return None

    def run_command(
        self,
        cmd_type: CommandType,
        args: List[str],
        work_dir: Optional[str] = None,
        env: Optional[Dict[str, str]] = None,
        timeout: int = 300,
        input_text: Optional[str] = None,
    ) -> Tuple[int, str, str]:
        gmx_cmd = ["gmx", cmd_type.value] + [str(a) for a in args]
        cmd_log = " ".join(shlex.quote(part) for part in gmx_cmd)
        self._logger.info(f"执行WSL GROMACS命令: {cmd_log}")

        rc, stdout, stderr = self._run_wsl_command(gmx_cmd, work_dir, timeout, input_text)

        self._audit.log_wsl_command(cmd_log, rc, {
            "cmd_type": cmd_type.value,
            "work_dir": work_dir,
            "stderr": stderr[:500] if rc != 0 else "",
        })

        if rc != 0:
            self._logger.error(f"WSL命令失败 (rc={rc}): {stderr[:500]}")

        return rc, stdout, stderr

    def run_energy(
        self,
        edr_path: str,
        energy_items: List[str],
        work_dir: Optional[str] = None,
        output_xvg: Optional[str] = None,
    ) -> str:
        wsl_edr_path = self._convert_windows_path(edr_path)
        args = ["-f", wsl_edr_path]
        if output_xvg:
            wsl_output = self._convert_windows_path(output_xvg)
            args += ["-o", wsl_output]

        input_str = "\n".join(energy_items) + "\n\n"

        rc, stdout, stderr = self.run_command(
            CommandType.ENERGY,
            args,
            work_dir=work_dir,
            input_text=input_str,
            timeout=60,
        )

        if rc != 0:
            raise GromacsError(
                f"WSL能量分析失败: {stderr[:500]}",
                ErrorCategory.GROMACS,
                ErrorSeverity.HIGH,
            )

        return stdout

    def validate_installation(self) -> Tuple[bool, str]:
        if not self.check_wsl_available():
            return False, "WSL环境不可用，请检查WSL是否已安装"
        if not self.check_gromacs_installed():
            return False, "WSL中GROMACS未安装或配置错误"
        version = self.get_selected_version()
        if version:
            return True, f"WSL版本 {version.name} 验证通过"
        return False, "未选择任何WSL版本"

    def get_health_report(self) -> Dict[str, Any]:
        """获取WSL环境健康报告（通过WslUpdateManager）"""
        from .wsl_update_manager import WslUpdateManager
        manager = WslUpdateManager()
        return manager.check_health(force_refresh=True).to_dict()

    def get_version_list(self) -> List[Dict[str, Any]]:
        return [v.to_dict() for v in self._versions.values()]

    def _get_cache(self, key: str) -> Any:
        with self._cache_lock:
            if key in self._cache and key in self._cache_ttl:
                if time.time() < self._cache_ttl[key]:
                    return self._cache[key]
                else:
                    del self._cache[key]
                    del self._cache_ttl[key]
            return None

    def _set_cache(self, key: str, value: Any, ttl: Optional[float] = None):
        if ttl is None:
            ttl = self._default_ttl
        with self._cache_lock:
            self._cache[key] = value
            self._cache_ttl[key] = time.time() + ttl

    def clear_cache(self):
        with self._cache_lock:
            self._cache.clear()
            self._cache_ttl.clear()

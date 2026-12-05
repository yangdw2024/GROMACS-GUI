#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
跨平台 GROMACS 环境自动探测与诊断模块 (Windows / 原生 Linux / WSL2)

提供：
- `parse_gmx_version_output(text)`：解析 `gmx --version` 输出中的版本、精度、SIMD、GPU 与 PLUMED 支持；
- `list_wsl_distros()`：跨平台安全列出可用 WSL2 发行版（兼容 UTF-16LE 输出）；
- `probe_gromacs_environments(app_root, include_wsl)`：按环境变量 → PATH → 相对目录 → Linux 标准路径 → WSL2 顺序探测并打分推荐；
- `format_environment_diagnostic_report(report)`：生成清晰的中英双语/技术诊断报告与可执行排查建议。
"""

from dataclasses import asdict, dataclass, field
import os
from pathlib import Path
import platform
import shlex
import shutil
import subprocess
import sys
from typing import Any, Dict, List, Optional


@dataclass
class GromacsEnvironment:
    kind: str  # "native-windows" | "native-linux" | "wsl"
    executable: str
    version: str = ""
    precision: str = ""
    simd: str = ""
    gpu: str = ""
    plumed: str = ""
    distro: str = ""
    available: bool = False
    source: str = ""
    score: int = 0
    diagnostics: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def parse_gmx_version_output(text: str) -> Dict[str, str]:
    """解析 `gmx --version` 标准输出中的核心能力字段。"""
    parsed = {
        "version": "",
        "precision": "",
        "simd": "",
        "gpu": "",
        "plumed": "",
    }
    if not text:
        return parsed

    for raw_line in text.splitlines():
        line = raw_line.strip()
        lower = line.lower()
        if "gromacs version:" in lower:
            parsed["version"] = line.split(":", 1)[1].strip()
        elif "precision:" in lower:
            parsed["precision"] = line.split(":", 1)[1].strip()
        elif "simd instructions:" in lower:
            parsed["simd"] = line.split(":", 1)[1].strip()
        elif "gpu support:" in lower:
            parsed["gpu"] = line.split(":", 1)[1].strip()
        elif "plumed support:" in lower:
            parsed["plumed"] = line.split(":", 1)[1].strip()
    return parsed


def _score_environment(info: Dict[str, str], kind: str) -> int:
    score = 0
    gpu = (info.get("gpu") or "").lower()
    if any(tok in gpu for tok in ("cuda", "opencl", "sycl", "yes", "enabled")):
        score += 1000
    simd = (info.get("simd") or "").lower()
    if "avx_512" in simd or "avx512" in simd:
        score += 500
    elif "avx2" in simd:
        score += 300
    elif simd and simd not in ("none", "disabled"):
        score += 100
    plumed = (info.get("plumed") or "").lower()
    if plumed in ("yes", "enabled", "是"):
        score += 100
    ver = info.get("version") or ""
    parts = [p for p in ver.replace("-", ".").split(".") if p.isdigit()]
    if len(parts) >= 2:
        score += int(parts[0]) * 10 + int(parts[1])
    elif len(parts) == 1:
        score += int(parts[0]) * 10
    if kind.startswith("native-"):
        score += 20
    return score


def list_wsl_distros() -> List[str]:
    """安全列出 Windows 上的可用 WSL 发行版（自动处理 UTF-16LE 空字节输出）。"""
    if not sys.platform.startswith("win"):
        return []
    wsl_bin = shutil.which("wsl")
    if not wsl_bin:
        return []
    try:
        res = subprocess.run(
            [wsl_bin, "-l", "-q"],
            capture_output=True,
            timeout=8,
        )
    except Exception:
        return []
    if res.returncode != 0:
        return []
    raw = res.stdout or b""
    if b"\x00" in raw:
        text = raw.decode("utf-16-le", errors="ignore")
    else:
        text = raw.decode("utf-8", errors="ignore")
    distros: List[str] = []
    for line in text.splitlines():
        cleaned = line.replace("\x00", "").replace("\ufeff", "").strip()
        if cleaned and not cleaned.lower().startswith("windows subsystem"):
            distros.append(cleaned)
    return distros


def _probe_native_executable(exe_path: str, source: str) -> GromacsEnvironment:
    kind = "native-windows" if sys.platform.startswith("win") or exe_path.lower().endswith(".exe") else "native-linux"
    env_obj = GromacsEnvironment(kind=kind, executable=exe_path, source=source)

    try:
        kwargs: Dict[str, Any] = {
            "capture_output": True,
            "text": True,
            "encoding": "utf-8",
            "errors": "replace",
            "timeout": 12,
        }
        if sys.platform.startswith("win"):
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            kwargs["startupinfo"] = startupinfo
        res = subprocess.run([exe_path, "--version"], **kwargs)
    except Exception as exc:
        env_obj.diagnostics.append(f"无法执行 {exe_path} --version: {exc}")
        return env_obj

    output = (res.stdout or "") + "\n" + (res.stderr or "")
    if res.returncode != 0:
        env_obj.diagnostics.append(f"{exe_path} --version 退出码异常 (rc={res.returncode})")
        return env_obj

    parsed = parse_gmx_version_output(output)
    env_obj.version = parsed["version"]
    env_obj.precision = parsed["precision"]
    env_obj.simd = parsed["simd"]
    env_obj.gpu = parsed["gpu"]
    env_obj.plumed = parsed["plumed"]
    env_obj.available = bool(parsed["version"]) or "gromacs" in output.lower()
    if env_obj.available:
        env_obj.score = _score_environment(parsed, kind)
    else:
        env_obj.diagnostics.append(f"{exe_path} 未返回标准 GROMACS 版本头")
    return env_obj


def _candidate_native_executables(app_root: Optional[Path]) -> List[tuple]:
    candidates: List[tuple] = []
    seen: set = set()

    def _add(path_str: str, source: str) -> None:
        if not path_str:
            return
        norm = os.path.abspath(path_str) if os.path.exists(path_str) else path_str
        key = norm.lower() if sys.platform.startswith("win") else norm
        if key not in seen:
            seen.add(key)
            candidates.append((path_str, source))

    # 1. Explicit env override
    env_exe = os.environ.get("GMX_EXE", "").strip()
    if env_exe:
        _add(env_exe, "env:GMX_EXE")

    # 2. System PATH
    for name in ("gmx", "gmx_mpi", "gmx_d"):
        found = shutil.which(name)
        if found:
            _add(found, f"PATH:{name}")

    # 3. Relative / GMX_ROOT_DIR local bundles
    roots: List[tuple] = []
    env_root = os.environ.get("GMX_ROOT_DIR", "").strip()
    if env_root:
        roots.append((Path(env_root), "env:GMX_ROOT_DIR"))
    if app_root is not None:
        roots.append((app_root, "app_root"))
        roots.append((app_root / "gromacs", "app_root/gromacs"))
    repo_root = Path(__file__).resolve().parents[2]
    roots.append((repo_root / "gromacs", "repo/gromacs"))

    exe_names = ("gmx.exe", "gmx", "gmx_mpi") if sys.platform.startswith("win") else ("gmx", "gmx_mpi", "gmx.exe")
    for root, label in roots:
        if not root.is_dir():
            continue
        for exe_name in exe_names:
            direct = root / "bin" / exe_name
            if direct.is_file():
                _add(str(direct), label)
        try:
            for sub in sorted(root.iterdir()):
                if not sub.is_dir() or sub.name.startswith("build-"):
                    continue
                for exe_name in exe_names:
                    cand = sub / "bin" / exe_name
                    if cand.is_file():
                        _add(str(cand), f"{label}/{sub.name}")
                        break
        except OSError:
            pass

    # 4. Standard POSIX / Linux install prefixes
    if not sys.platform.startswith("win"):
        for posix_path in (
            "/usr/local/gromacs/bin/gmx",
            "/usr/local/gromacs/bin/gmx_mpi",
            "/opt/gromacs/bin/gmx",
            "/usr/bin/gmx",
            "/usr/bin/gmx_mpi",
        ):
            if os.path.isfile(posix_path):
                _add(posix_path, "posix-standard")

    return candidates


def _probe_wsl_environments() -> tuple:
    from .wsl_gromacs_service import WslGromacsService

    envs: List[GromacsEnvironment] = []
    notes: List[str] = []
    distros = list_wsl_distros()
    env_distro = os.environ.get("GMX_WSL_DISTRO", "").strip()
    if env_distro and env_distro not in distros:
        distros.insert(0, env_distro)
    if not distros:
        if shutil.which("wsl"):
            notes.append("检测到 wsl 命令但未发现已注册的 Linux 发行版。")
        return envs, notes

    env_root = os.environ.get("GMX_WSL_ROOT", "/usr/local/gromacs").strip()
    env_script = os.environ.get("GMX_WSL_ENV_SCRIPT", "").strip()

    for distro in distros:
        svc = WslGromacsService(distro=distro, gromacs_root=env_root, env_script=env_script)
        if not svc.check_wsl_available():
            notes.append(f"WSL 发行版 {distro!r} 存在但 bash 不可响应。")
            continue

        # 先按配置路径 / PATH 探测
        script_q = shlex.quote(env_script) if env_script else "''"
        root_q = shlex.quote(f"{env_root.rstrip('/')}/bin")
        probe_cmd = (
            f"([ -f {script_q} ] && source {script_q} 2>/dev/null || true); "
            f"export PATH={root_q}:$PATH; "
            "command -v gmx || command -v gmx_mpi || true"
        )
        try:
            rc, out, _ = svc._run_wsl_command(["bash", "-lc", probe_cmd], timeout=12)
        except Exception as exc:
            notes.append(f"WSL {distro} 探测 GROMACS 失败: {exc}")
            continue

        resolved = (out or "").strip().splitlines()[0].strip() if (rc == 0 and (out or "").strip()) else ""
        if not resolved:
            notes.append(
                f"WSL 发行版 {distro!r} 可用，但未在 PATH 或 {env_root}/bin 中检测到 gmx；"
                "可设置 GMX_WSL_ROOT 或 GMX_WSL_ENV_SCRIPT (GMXRC)。"
            )
            continue

        try:
            vrc, vout, verr = svc._run_wsl_command([resolved, "--version"], timeout=15)
        except Exception as exc:
            notes.append(f"WSL {distro} 执行 {resolved} --version 失败: {exc}")
            continue

        text = (vout or "") + "\n" + (verr or "")
        parsed = parse_gmx_version_output(text)
        available = vrc == 0 and (bool(parsed["version"]) or "gromacs" in text.lower())
        envs.append(
            GromacsEnvironment(
                kind="wsl",
                executable=resolved,
                version=parsed["version"],
                precision=parsed["precision"],
                simd=parsed["simd"],
                gpu=parsed["gpu"],
                plumed=parsed["plumed"],
                distro=distro,
                available=available,
                source=f"wsl:{distro}",
                score=_score_environment(parsed, "wsl") if available else 0,
                diagnostics=[] if available else [f"WSL {distro} 中 {resolved} --version 返回异常"],
            )
        )
    return envs, notes


def probe_gromacs_environments(
    app_root: Optional[Path] = None,
    include_wsl: bool = True,
) -> Dict[str, Any]:
    """跨平台探测可用 GROMACS 环境并给出推荐与诊断建议。"""
    environments: List[GromacsEnvironment] = []
    diagnostics: List[str] = []
    recommendations: List[str] = []

    env_gmx = os.environ.get("GMX_EXE", "").strip()
    if env_gmx and not os.path.isfile(env_gmx):
        diagnostics.append(f"环境变量 GMX_EXE 指向的路径不存在: {env_gmx}")

    for exe_path, source in _candidate_native_executables(app_root):
        if not os.path.isfile(exe_path):
            continue
        env_obj = _probe_native_executable(exe_path, source)
        environments.append(env_obj)
        diagnostics.extend(env_obj.diagnostics)

    if include_wsl and sys.platform.startswith("win"):
        wsl_envs, wsl_notes = _probe_wsl_environments()
        environments.extend(wsl_envs)
        diagnostics.extend(wsl_notes)

    available_envs = [e for e in environments if e.available]
    recommended = max(available_envs, key=lambda e: e.score) if available_envs else None

    if recommended is None:
        if sys.platform.startswith("win"):
            recommendations.append(
                "未检测到可用 GROMACS：请在软件同级 gromacs/ 目录下放置 Windows 版 GROMACS，"
                "或设置 GMX_EXE / 配置 WSL2 Ubuntu 中的 Linux 版 GROMACS。"
            )
        else:
            recommendations.append(
                "未检测到可用 gmx：请先运行 `source /usr/local/gromacs/bin/GMXRC` 加入 PATH，"
                "或设置 GMX_EXE / GMX_ROOT_DIR。"
            )
    else:
        gpu_val = (recommended.gpu or "").lower()
        if gpu_val in ("", "disabled", "no", "none"):
            recommendations.append(
                f"当前推荐版本 ({recommended.version or recommended.executable}) 未启用 GPU 加速，"
                "大规模共混体系建议切换至 CUDA 编译版或 Linux/WSL2 GPU 版本。"
            )

    return {
        "platform": platform.system(),
        "machine": platform.machine(),
        "environments": [e.to_dict() for e in environments],
        "recommended": recommended.to_dict() if recommended else None,
        "diagnostics": diagnostics,
        "recommendations": recommendations,
    }


def format_environment_diagnostic_report(report: Dict[str, Any]) -> str:
    """将探测结果格式化为可读文本诊断报告。"""
    lines = [
        f"Platform: {report.get('platform', 'Unknown')} ({report.get('machine', '')})",
    ]
    rec = report.get("recommended")
    if rec:
        lines.append(
            f"Recommended: [{rec.get('kind')}] {rec.get('executable')} "
            f"(GROMACS {rec.get('version') or 'unknown'}, SIMD={rec.get('simd') or '-'}, "
            f"GPU={rec.get('gpu') or '-'}, PLUMED={rec.get('plumed') or '-'})"
        )
    else:
        lines.append("Recommended: None (no runnable gmx executable detected)")

    envs = report.get("environments") or []
    if envs:
        lines.append(f"Detected environments ({len(envs)}):")
        for idx, env in enumerate(envs, start=1):
            status = "OK" if env.get("available") else "INVALID"
            distro = f" distro={env['distro']}" if env.get("distro") else ""
            lines.append(
                f"  {idx}. [{status}] {env.get('kind')}{distro}: {env.get('executable')} "
                f"(ver={env.get('version') or '?'}, source={env.get('source')})"
            )

    for diag in report.get("diagnostics") or []:
        lines.append(f"Diagnostic: {diag}")
    for tip in report.get("recommendations") or []:
        lines.append(f"Recommendation: {tip}")

    return "\n".join(lines)

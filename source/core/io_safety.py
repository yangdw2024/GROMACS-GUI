# -*- coding: utf-8 -*-
"""
跨平台安全 I/O、编码解码、压缩包防穿越与子进程回收公共工具集。
遵循 WaveCraft ECOSYSTEM_DESIGN_AND_ENGINEERING_PLAYBOOK 安全与零硬编码基线。
"""

from __future__ import annotations

import hashlib
import ipaddress
import os
import re
import socket
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import List, Optional, Tuple
from urllib.parse import urlparse


_ALLOWED_GMX_BASENAMES = frozenset({
    "gmx",
    "gmx.exe",
    "gmx_mpi",
    "gmx_mpi.exe",
    "gmx_d",
    "gmx_d.exe",
    "gmx_thread_mpi",
    "gmx_thread_mpi.exe",
})


def decode_text_bytes(raw: bytes) -> str:
    """按 BOM 优先顺序安全解码文本字节：UTF-16LE/BE → UTF-8 BOM → UTF-8 → GBK。"""
    if not raw:
        return ""
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        try:
            return raw.decode("utf-16")
        except UnicodeDecodeError:
            return raw.decode("utf-16", errors="replace")
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw.decode("utf-8-sig", errors="replace")
    # 无 BOM 但含大量 NUL 字节的 Windows PowerShell UTF-16LE 输出
    if b"\x00" in raw[:256]:
        try:
            return raw.decode("utf-16-le")
        except UnicodeDecodeError:
            pass
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        pass
    try:
        return raw.decode("gbk")
    except UnicodeDecodeError:
        return raw.decode("utf-8", errors="replace")


def read_text_file_safe(path: str | Path, max_bytes: Optional[int] = None) -> str:
    """安全读取文本文件并兼容 UTF-16/UTF-8/GBK 编码；可选字节上限防 OOM。"""
    p = Path(path)
    with p.open("rb") as handle:
        raw = handle.read(max_bytes) if max_bytes is not None else handle.read()
    return decode_text_bytes(raw)


def calc_file_sha256(filepath: str | Path, chunk_size: int = 65536) -> str:
    """流式分块计算文件 SHA-256，避免大二进制文件整包读入内存。"""
    digest = hashlib.sha256()
    with Path(filepath).open("rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def resolve_within_dir(base_dir: str | Path, candidate: str) -> Path:
    """校验并解析目标路径必须严格位于 base_dir 之内（拦截 ..、绝对逃逸与控制字符）。"""
    if not isinstance(candidate, str) or not candidate.strip():
        raise ValueError("路径不能为空")
    if any(ch in candidate for ch in ("\x00", "\r", "\n")):
        raise ValueError("路径包含非法控制字符")

    base_resolved = Path(base_dir).resolve()
    cand_path = Path(candidate.strip())
    target_resolved = cand_path.resolve() if cand_path.is_absolute() else (base_resolved / cand_path).resolve()

    try:
        target_resolved.relative_to(base_resolved)
    except ValueError as exc:
        raise ValueError(f"路径越界被拦截: {candidate!r}") from exc
    return target_resolved


def safe_extract_zip(zip_file: zipfile.ZipFile, dest_dir: str | Path) -> List[str]:
    """安全解压 ZIP（防御 Zip Slip 目录穿越与符号链接逃逸）。"""
    dest_resolved = Path(dest_dir).resolve()
    dest_resolved.mkdir(parents=True, exist_ok=True)
    extracted: List[str] = []

    for info in zip_file.infolist():
        member_name = info.filename
        if not member_name or "\x00" in member_name:
            raise ValueError(f"压缩包包含非法文件名: {member_name!r}")
        # 拒绝 Unix 符号链接条目
        unix_mode = (info.external_attr >> 16) & 0o170000
        if unix_mode == 0o120000:
            raise ValueError(f"压缩包包含受禁止的符号链接条目: {member_name!r}")

        norm_name = member_name.replace("\\", "/")
        if norm_name.startswith("/") or re.match(r"^[A-Za-z]:", norm_name):
            raise ValueError(f"压缩包包含绝对路径条目: {member_name!r}")

        target = (dest_resolved / norm_name).resolve()
        try:
            target.relative_to(dest_resolved)
        except ValueError as exc:
            raise ValueError(f"检测到 Zip Slip 路径穿越条目: {member_name!r}") from exc

        zip_file.extract(info, path=str(dest_resolved))
        extracted.append(member_name)
    return extracted


def validate_gmx_executable_path(exe_path: str, work_dir: str = "") -> Tuple[bool, str]:
    """校验 GROMACS 可执行文件路径：白名单文件名 + 禁止指向工作/上传目录。"""
    if not exe_path or not isinstance(exe_path, str):
        return False, "可执行文件路径为空"
    if any(ch in exe_path for ch in ("\x00", "\r", "\n")):
        return False, "可执行文件路径包含非法控制字符"

    resolved = Path(exe_path.strip()).resolve()
    if resolved.name.lower() not in _ALLOWED_GMX_BASENAMES:
        return False, f"不受信任的可执行文件名: {resolved.name!r}（仅允许 gmx/gmx_mpi/gmx_d）"

    if work_dir:
        try:
            wd_resolved = Path(work_dir).resolve()
            resolved.relative_to(wd_resolved)
            return False, "出于安全隔离要求，禁止将工作目录内的文件设为 GROMACS 可执行程序"
        except ValueError:
            pass

    lower_parts = {part.lower() for part in resolved.parts}
    if "uploads" in lower_parts or "upload" in lower_parts:
        return False, "出于安全隔离要求，禁止将上传目录内的文件设为 GROMACS 可执行程序"

    return True, ""


def _is_forbidden_ip(ip_text: str) -> bool:
    ip_obj = ipaddress.ip_address(ip_text)
    return (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def validate_update_url(url: str) -> Tuple[bool, str]:
    """校验远程更新 URL：仅允许 https:// 并阻止指向私网/回环/链路本地 IP（DNS 失败 Fail-Closed）。"""
    if not url or not isinstance(url, str):
        return False, "更新地址为空"
    if any(ch in url for ch in ("\x00", "\r", "\n")):
        return False, "更新地址包含非法控制字符"

    parsed = urlparse(url.strip())
    if parsed.scheme.lower() != "https":
        return False, f"更新地址仅允许 https:// 协议（当前: {parsed.scheme!r}）"
    host = parsed.hostname
    if not host:
        return False, "更新地址缺少有效主机名"

    try:
        ip_literal = ipaddress.ip_address(host)
        if _is_forbidden_ip(str(ip_literal)):
            return False, f"禁止访问内网或本地地址: {host}"
        return True, ""
    except ValueError:
        pass

    try:
        infos = socket.getaddrinfo(host, parsed.port or 443, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        return False, f"DNS 解析失败（Fail-Closed）: {exc}"

    if not infos:
        return False, f"无法解析主机地址: {host}"
    for info in infos:
        ip_str = info[4][0]
        if _is_forbidden_ip(ip_str):
            return False, f"更新域名解析至受限内网地址: {ip_str}"
    return True, ""


def sanitize_filename(name: str, fallback: str = "download.bin") -> str:
    """清洗文件名，仅保留安全的单级文件名（剔除路径分隔符与控制字符）。"""
    if not name:
        return fallback
    cleaned = re.sub(r"[\x00-\x1f\x7f\"'<>|:*?]", "", name)
    base = Path(cleaned.replace("\\", "/")).name.strip(" .")
    return base or fallback


def kill_process_tree(process: Optional[subprocess.Popen]) -> None:
    """跨平台终止子进程及其派生子进程树，确保超时或取消后无孤儿进程。"""
    if process is None:
        return
    try:
        if process.poll() is not None:
            return
    except Exception:
        return

    pid = getattr(process, "pid", None)
    if sys.platform.startswith("win") and pid:
        try:
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(pid)],
                capture_output=True,
                timeout=8,
                startupinfo=startupinfo,
            )
        except Exception:
            pass
    else:
        try:
            import psutil  # type: ignore

            parent = psutil.Process(pid)
            for child in parent.children(recursive=True):
                try:
                    child.kill()
                except Exception:
                    pass
            parent.kill()
        except Exception:
            pass

    try:
        if process.poll() is None:
            process.kill()
    except Exception:
        pass
    try:
        process.wait(timeout=3)
    except Exception:
        pass


__all__ = [
    "decode_text_bytes",
    "read_text_file_safe",
    "calc_file_sha256",
    "resolve_within_dir",
    "safe_extract_zip",
    "validate_gmx_executable_path",
    "validate_update_url",
    "sanitize_filename",
    "kill_process_tree",
]

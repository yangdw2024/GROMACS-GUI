# -*- coding: utf-8 -*-
"""MolNova Sidecar 3D Engine Plugin (`molnova.scene.v1` + 600 DPI SSAO Publication Renderer)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
from typing import Any, Dict, Optional, Tuple

from core.io_safety import kill_process_tree
from plugins.viewport.protocol import (
    GroFrame,
    ViewportSceneState,
    export_molnova_scene_bundle,
    parse_gro_frame,
)

_ALLOWED_MOLNOVA_NAMES = frozenset({"molnova", "molnova.exe"})


def validate_molnova_executable_path(exe_path: str, work_dir: str = "") -> Tuple[bool, str]:
    if not exe_path or not isinstance(exe_path, str):
        return False, "MolNova executable path is empty"
    if any(ch in exe_path for ch in ("\x00", "\r", "\n")):
        return False, "Executable path contains illegal control characters"

    p = Path(exe_path.strip()).resolve()
    if p.name.lower() not in _ALLOWED_MOLNOVA_NAMES:
        return False, f"Untrusted executable basename: {p.name!r} (expected 'molnova' or 'molnova.exe')"
    if not p.is_file():
        return False, f"MolNova executable does not exist: {p}"

    if work_dir:
        try:
            p.relative_to(Path(work_dir).resolve())
            return False, "Security policy blocks executing MolNova binary from inside simulation work_dir"
        except ValueError:
            pass

    lower_parts = {part.lower() for part in p.parts}
    if "uploads" in lower_parts or "upload" in lower_parts:
        return False, "Security policy blocks executing MolNova binary from upload directories"
    return True, ""


def discover_molnova_executable(configured_path: str = "", work_dir: str = "") -> Optional[str]:
    candidates = [
        configured_path.strip() if configured_path else "",
        os.environ.get("MOLNOVA_EXE", "").strip(),
        shutil.which("molnova") or "",
    ]
    for cand in candidates:
        if not cand:
            continue
        ok, _ = validate_molnova_executable_path(cand, work_dir=work_dir)
        if ok:
            return str(Path(cand).resolve())
    return None


def _hidden_startupinfo() -> Any:
    if os.name == "nt":
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        return si
    return None


class MolNovaSidecarPlugin:
    def __init__(self, configured_exe: str = "", gui_version: str = "4.4.4") -> None:
        self._configured_exe = configured_exe
        self._gui_version = gui_version
        self._companion_proc: Optional[subprocess.Popen] = None
        self._cached_caps: Optional[Dict[str, Any]] = None

    def set_executable(self, exe_path: str) -> None:
        self._configured_exe = exe_path.strip()
        self._cached_caps = None

    def resolve_executable(self, work_dir: str = "") -> Optional[str]:
        return discover_molnova_executable(self._configured_exe, work_dir=work_dir)

    def is_available(self, work_dir: str = "") -> bool:
        return self.resolve_executable(work_dir=work_dir) is not None

    def probe_capabilities(self, work_dir: str = "", timeout: float = 15.0) -> Dict[str, Any]:
        if self._cached_caps is not None:
            return self._cached_caps
        exe = self.resolve_executable(work_dir=work_dir)
        if not exe:
            return {"available": False, "error": "MolNova executable not configured or found on PATH"}
        try:
            res = subprocess.run(
                [exe, "--capabilities-json", "-"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                startupinfo=_hidden_startupinfo(),
                shell=False,
            )
            if res.returncode != 0:
                return {"available": False, "executable": exe, "error": (res.stderr or res.stdout).strip()}
            data = json.loads(res.stdout)
            data["available"] = True
            data["executable"] = exe
            self._cached_caps = data
            return data
        except Exception as exc:
            return {"available": False, "executable": exe, "error": str(exc)}

    def render_offscreen_image(
        self,
        work_dir: str | Path,
        state: ViewportSceneState,
        out_image: str | Path,
        frame: Optional[GroFrame] = None,
        width: int = 960,
        height: int = 720,
        dpi: int = 150,
        transparent: bool = False,
        timeout: float = 45.0,
    ) -> Tuple[bool, str]:
        wd_str = str(work_dir)
        exe = self.resolve_executable(work_dir=wd_str)
        if not exe:
            return False, "未检测到 MolNova 可执行程序（可通过 MOLNOVA_EXE 或界面按钮指定）"

        parsed_frame = frame
        if parsed_frame is None and state.structure_path and Path(state.structure_path).suffix.lower() == ".gro":
            try:
                parsed_frame = parse_gro_frame(state.structure_path)
            except Exception:
                parsed_frame = None

        render_state = ViewportSceneState(
            structure_path=state.structure_path,
            trajectory_path=state.trajectory_path,
            topology_path=state.topology_path,
            ndx_path=state.ndx_path,
            frame_index=state.frame_index,
            highlighted_ndx_group=state.highlighted_ndx_group,
            highlighted_atoms_1based=set(state.highlighted_atoms_1based),
            sa_preview=state.sa_preview,
            background="transparent" if transparent else state.background,
            projection=state.projection,
            dpi=dpi,
            resolution=(width, height),
            title=state.title,
        )
        scene_json, _ = export_molnova_scene_bundle(
            work_dir=work_dir,
            state=render_state,
            frame=parsed_frame,
            gui_version=self._gui_version,
        )
        out_path = Path(out_image).resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)

        cmd = [
            exe,
            "render",
            "--scene",
            str(scene_json),
            "--render-out",
            str(out_path),
            "--width",
            str(int(width)),
            "--height",
            str(int(height)),
            "--dpi",
            str(int(dpi)),
            "--allow-external-paths",
        ]
        if transparent:
            cmd.append("--transparent")

        try:
            res = subprocess.run(
                cmd,
                cwd=str(scene_json.parent),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                startupinfo=_hidden_startupinfo(),
                shell=False,
            )
            if res.returncode == 0 and out_path.is_file() and out_path.stat().st_size > 0:
                return True, str(out_path)
            return False, (res.stderr or res.stdout or f"MolNova exited with code {res.returncode}").strip()
        except Exception as exc:
            return False, str(exc)

    def launch_companion_window(
        self,
        work_dir: str | Path,
        state: ViewportSceneState,
        frame: Optional[GroFrame] = None,
    ) -> Tuple[bool, str]:
        wd_str = str(work_dir)
        exe = self.resolve_executable(work_dir=wd_str)
        if not exe:
            return False, "未检测到 MolNova 可执行程序（请设置 MOLNOVA_EXE 或手动选择 molnova.exe）"

        scene_json, _ = export_molnova_scene_bundle(
            work_dir=work_dir,
            state=state,
            frame=frame,
            gui_version=self._gui_version,
        )
        self.stop_companion_window()
        try:
            self._companion_proc = subprocess.Popen(
                [exe, "--scene", str(scene_json), "--allow-external-paths"],
                cwd=str(scene_json.parent),
                shell=False,
            )
            return True, f"PID={self._companion_proc.pid} ({scene_json.name})"
        except Exception as exc:
            return False, str(exc)

    def stop_companion_window(self) -> None:
        if self._companion_proc is not None and self._companion_proc.poll() is None:
            try:
                kill_process_tree(self._companion_proc)
            except Exception:
                try:
                    self._companion_proc.terminate()
                except Exception:
                    pass
        self._companion_proc = None

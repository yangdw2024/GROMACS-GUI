# -*- coding: utf-8 -*-
"""Unified Dual-Engine MD Adapter (`GROMACS (gmx)` | `DynaMol (dynamol)`) & `telemetry.jsonl` Stream Parser.

Implements the OPV 8-repo ecosystem contract (`dynamol.run_bundle.v1` + `telemetry.jsonl`)
with zero machine-path hardcoding and fail-closed executable validation.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import shutil
import subprocess
from typing import Any, Dict, List, Optional

from core.io_safety import resolve_within_dir

ENGINE_GROMACS = "gromacs"
ENGINE_DYNAMOL = "dynamol"
SUPPORTED_ENGINES = (ENGINE_GROMACS, ENGINE_DYNAMOL)

_DYNAMOL_ALLOWED_NAMES = frozenset({"dynamol", "dynamol.exe", "dynamol-cli", "dynamol-cli.exe"})


def validate_dynamol_executable_path(exe_path: str, work_dir: Optional[str] = None) -> tuple[bool, str]:
    """Fail-closed validation for a `dynamol` binary path (blocks workspace/upload execution)."""
    raw = (exe_path or "").strip()
    if not raw:
        return False, "DynaMol 可执行路径为空"
    p = Path(raw).resolve()
    if not p.is_file():
        return False, f"DynaMol 可执行文件不存在: {raw}"
    if p.name.lower() not in _DYNAMOL_ALLOWED_NAMES:
        return False, f"不允许的可执行文件名: {p.name}（仅允许 dynamol / dynamol.exe）"
    if work_dir:
        try:
            wd = Path(work_dir).resolve()
            p.relative_to(wd)
            return False, "安全拦截：禁止从当前模拟工作目录执行外部引擎二进制文件"
        except ValueError:
            pass
    return True, "OK"


def probe_dynamol_executable(configured_path: str = "", work_dir: Optional[str] = None) -> Dict[str, Any]:
    """Dynamically detect `dynamol` binary via configured path, `DYNAMOL_BIN`/`DYNAMOL_EXE`, or `PATH`."""
    candidates: List[str] = []
    if configured_path and configured_path.strip():
        candidates.append(configured_path.strip())
    for env_key in ("DYNAMOL_BIN", "DYNAMOL_EXE"):
        val = (os.environ.get(env_key) or "").strip()
        if val:
            candidates.append(val)
    for name in ("dynamol", "dynamol.exe"):
        found = shutil.which(name)
        if found:
            candidates.append(found)

    seen = set()
    for cand in candidates:
        norm = str(Path(cand).resolve()) if os.path.exists(cand) else cand
        if norm in seen:
            continue
        seen.add(norm)
        ok, reason = validate_dynamol_executable_path(cand, work_dir=work_dir)
        if not ok:
            continue
        version_str = "detected"
        gpu_supported = False
        try:
            res = subprocess.run(
                [str(Path(cand).resolve()), "--version"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=6,
            )
            out = (res.stdout or res.stderr or "").strip()
            if out:
                version_str = out.splitlines()[0].strip()[:120]
                gpu_supported = ("cuda" in out.lower()) or ("gpu" in out.lower())
        except Exception:
            pass
        return {
            "available": True,
            "path": str(Path(cand).resolve()),
            "version": version_str,
            "gpu_supported": gpu_supported,
            "detail": f"DynaMol ready: {version_str}",
        }

    return {
        "available": False,
        "path": "",
        "version": "",
        "gpu_supported": False,
        "detail": (
            "未检测到 dynamol 可执行文件。请将 dynamol 加入 PATH 或设置环境变量 DYNAMOL_BIN，"
            "或切换回 GROMACS (gmx) 引擎。"
        ),
    }


@dataclass(frozen=True)
class TelemetrySample:
    """Single parsed telemetry record from `outputs/telemetry.jsonl`."""

    step: int
    time_ps: float
    temp_k: Optional[float] = None
    pot_kj: Optional[float] = None
    ns_per_day: Optional[float] = None
    vram_mib: Optional[float] = None
    evap_count: Optional[int] = None
    stage: str = ""

    def format_compact(self) -> str:
        parts = [f"step={self.step:,}", f"t={self.time_ps:.2f} ps"]
        if self.temp_k is not None:
            parts.append(f"T={self.temp_k:.1f} K")
        if self.pot_kj is not None:
            parts.append(f"Epot={self.pot_kj:.1f} kJ/mol")
        if self.ns_per_day is not None:
            parts.append(f"{self.ns_per_day:.1f} ns/day")
        if self.vram_mib is not None:
            parts.append(f"VRAM={self.vram_mib:.0f} MiB")
        if self.evap_count is not None:
            parts.append(f"evap={self.evap_count}")
        return " | ".join(parts)


def parse_telemetry_line(line: str) -> Optional[TelemetrySample]:
    """Parse one JSONL line from `telemetry.jsonl`; returns None on empty/partial/invalid JSON."""
    raw = (line or "").strip()
    if not raw or not raw.startswith("{"):
        return None
    try:
        obj = json.loads(raw)
    except (ValueError, TypeError):
        return None
    if not isinstance(obj, dict):
        return None

    def _opt_float(key: str) -> Optional[float]:
        v = obj.get(key)
        if v is None:
            return None
        try:
            return float(v)
        except (ValueError, TypeError):
            return None

    def _opt_int(key: str) -> Optional[int]:
        v = obj.get(key)
        if v is None:
            return None
        try:
            return int(v)
        except (ValueError, TypeError):
            return None

    step = _opt_int("step")
    time_ps = _opt_float("time_ps")
    if step is None and time_ps is None:
        return None
    return TelemetrySample(
        step=step if step is not None else 0,
        time_ps=time_ps if time_ps is not None else 0.0,
        temp_k=_opt_float("temp_k"),
        pot_kj=_opt_float("pot_kj"),
        ns_per_day=_opt_float("ns_per_day"),
        vram_mib=_opt_float("vram_mib"),
        evap_count=_opt_int("evap_count"),
        stage=str(obj.get("stage", "") or ""),
    )


class TelemetryStreamTailer:
    """Incremental byte-offset tailer for `outputs/telemetry.jsonl` (safe against partial writes)."""

    def __init__(self, jsonl_path: str | Path) -> None:
        self.path = Path(jsonl_path)
        self._offset: int = 0
        self.samples: List[TelemetrySample] = []

    @property
    def latest(self) -> Optional[TelemetrySample]:
        return self.samples[-1] if self.samples else None

    def reset(self) -> None:
        self._offset = 0
        self.samples.clear()

    def poll_new_samples(self, max_lines: int = 512) -> List[TelemetrySample]:
        if not self.path.is_file():
            return []
        try:
            size = self.path.stat().st_size
        except OSError:
            return []
        if size < self._offset:
            # File was truncated or recreated for a new run
            self._offset = 0
            self.samples.clear()
        if size == self._offset:
            return []

        added: List[TelemetrySample] = []
        try:
            with self.path.open("rb") as fh:
                fh.seek(self._offset)
                for _ in range(max_lines):
                    pos_before = fh.tell()
                    raw = fh.readline()
                    if not raw:
                        break
                    if not raw.endswith(b"\n"):
                        # Incomplete trailing line still being flushed; rewind and retry next tick
                        fh.seek(pos_before)
                        break
                    self._offset = fh.tell()
                    sample = parse_telemetry_line(raw.decode("utf-8", errors="replace"))
                    if sample is not None:
                        self.samples.append(sample)
                        added.append(sample)
        except OSError:
            return added
        return added


class MdEngineAdapter:
    """Unified adapter dispatching standard `.gro`/`.top`/`.mdp` workflows to `gmx` or `dynamol`."""

    def __init__(
        self,
        backend: str = ENGINE_GROMACS,
        gmx_exe: str = "",
        dynamol_exe: str = "",
    ) -> None:
        norm = (backend or ENGINE_GROMACS).strip().lower()
        self.backend = norm if norm in SUPPORTED_ENGINES else ENGINE_GROMACS
        self.gmx_exe = gmx_exe
        self.dynamol_exe = dynamol_exe

    @staticmethod
    def build_run_bundle_manifest(
        work_dir: str | Path,
        gro_file: str,
        top_file: str,
        mdp_file: str,
        engine: str = ENGINE_DYNAMOL,
        stage: str = "production",
        extra_meta: Optional[Dict[str, Any]] = None,
    ) -> Path:
        """Write a relative-path `dynamol.run_bundle.v1` `bundle.json` inside `work_dir`."""
        wd = Path(work_dir).resolve()
        wd.mkdir(parents=True, exist_ok=True)
        gro_p = resolve_within_dir(wd, gro_file)
        top_p = resolve_within_dir(wd, top_file)
        mdp_p = resolve_within_dir(wd, mdp_file)

        manifest: Dict[str, Any] = {
            "schema": "dynamol.run_bundle.v1",
            "engine": engine if engine in SUPPORTED_ENGINES else ENGINE_DYNAMOL,
            "stage": stage,
            "inputs": {
                "structure": gro_p.relative_to(wd).as_posix(),
                "topology": top_p.relative_to(wd).as_posix(),
                "mdp": mdp_p.relative_to(wd).as_posix(),
            },
            "outputs": {
                "telemetry_jsonl": "outputs/telemetry.jsonl",
                "molnova_scene": "outputs/molnova_scene.json",
            },
        }
        if extra_meta:
            manifest["metadata"] = dict(extra_meta)

        out_path = wd / "bundle.json"
        out_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return out_path

    @staticmethod
    def build_dynamol_run_command(
        dynamol_exe: str,
        gro_file: str,
        top_file: str,
        mdp_file: str,
        output_prefix: str = "md",
        use_gpu: bool = True,
        telemetry_jsonl: str = "outputs/telemetry.jsonl",
        molnova_scene: str = "outputs/molnova_scene.json",
        xvg_out_dir: str = "outputs",
    ) -> List[str]:
        """Build argv list for `dynamol run` reusing standard GROMACS `.gro`/`.top`/`.mdp`."""
        cmd = [
            dynamol_exe,
            "run",
            "--gro", gro_file,
            "--top", top_file,
            "--mdp", mdp_file,
            "--out", output_prefix,
            "--device", "cuda" if use_gpu else "cpu",
            "--telemetry-jsonl", telemetry_jsonl,
            "--molnova-scene", molnova_scene,
            "--xvg-out", xvg_out_dir,
        ]
        return cmd

    @staticmethod
    def build_dynamol_evap_command(
        dynamol_exe: str,
        gro_file: str,
        top_file: str,
        mdp_file: str,
        resname: str,
        delete_per_loop: int,
        total_loops: int,
        mode: str = "z_top",
        output_prefix: str = "evap_film",
        use_gpu: bool = True,
        telemetry_jsonl: str = "outputs/telemetry.jsonl",
        molnova_scene: str = "outputs/molnova_scene.json",
    ) -> List[str]:
        """Build single GPU-resident in-situ evaporation command (`dynamol run --evap-z ...`)."""
        z_side = "bottom" if "bottom" in (mode or "").lower() else "top"
        return [
            dynamol_exe,
            "run",
            "--gro", gro_file,
            "--top", top_file,
            "--mdp", mdp_file,
            "--out", output_prefix,
            "--device", "cuda" if use_gpu else "cpu",
            "--evap-z", z_side,
            "--evap-resname", resname,
            "--evap-batch", str(max(1, int(delete_per_loop))),
            "--evap-cycles", str(max(1, int(total_loops))),
            "--telemetry-jsonl", telemetry_jsonl,
            "--molnova-scene", molnova_scene,
        ]

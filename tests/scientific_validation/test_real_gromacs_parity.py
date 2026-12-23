# -*- coding: utf-8 -*-
"""Real GROMACS parity & end-to-end validation suite.

Automatically skips when no runnable `gmx` binary is available (e.g. standard CI).
When run locally with GROMACS installed, executes a real isolated EM run on a tiny
argon dimer in `tmp_path` and cross-checks:
  1. `probe_gromacs_environments()` & `parse_gmx_version_output()`
  2. Real `gmx grompp` -> `-maxwarn 0` clean compile
  3. Real `gmx mdrun` (CPU-safe flags) -> `validate_gro_structure()` + `validate_md_log()`
  4. Real `gmx energy` -> `parse_xvg_dataset()` -> `export_xvg_data_table()`
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path

import pytest

from core.env_diagnostics import parse_gmx_version_output, probe_gromacs_environments
from simulation.scientific_plotting import export_xvg_data_table, parse_xvg_dataset
from simulation.validation import validate_gro_structure, validate_md_log


def _find_real_gmx() -> str | None:
    report = probe_gromacs_environments(include_wsl=False)
    rec = report.get("recommended")
    if rec and rec.get("available") and rec.get("executable"):
        return str(rec["executable"])
    return None


@pytest.fixture(scope="module")
def gmx_exe() -> str:
    exe = _find_real_gmx()
    if not exe:
        pytest.skip("No runnable local GROMACS binary detected")
    return exe


def _run_gmx(gmx_exe: str, args: list[str], cwd: Path, stdin_text: str | None = None) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    gmx_bin_dir = str(Path(gmx_exe).parent)
    env["PATH"] = gmx_bin_dir + os.pathsep + env.get("PATH", "")
    startupinfo = None
    if os.name == "nt":
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    return subprocess.run(
        [gmx_exe, *args],
        input=stdin_text,
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
        startupinfo=startupinfo,
        shell=False,
    )


def test_real_gmx_version_header_contract(gmx_exe: str):
    res = _run_gmx(gmx_exe, ["--version"], Path.cwd())
    assert res.returncode == 0
    parsed = parse_gmx_version_output(res.stdout + "\n" + res.stderr)
    assert parsed["version"], "Expected non-empty GROMACS version header"


def _make_gmx_run_dir(gmx_exe: str, fallback: Path) -> tuple[Path, bool]:
    """Create a writable staging directory for real GROMACS runs (avoids Windows Low Integrity temp errors)."""
    if os.name == "nt":
        # Prefer repo-local scratch/ next to gromacs/ so Low Integrity gmx.exe can write mdout.mdp
        gmx_p = Path(gmx_exe).resolve()
        for parent in gmx_p.parents:
            if parent.name.lower() == "gromacs":
                scratch_root = parent.parent / "scratch"
                try:
                    run_dir = scratch_root / f"_parity_{uuid.uuid4().hex[:8]}"
                    run_dir.mkdir(parents=True, exist_ok=True)
                    return run_dir, True
                except OSError:
                    break
    return Path(tempfile.mkdtemp(prefix="gmx_parity_", dir=str(fallback))), True


def test_real_gmx_end_to_end_em_and_energy(gmx_exe: str, tmp_path: Path):
    run_dir, cleanup = _make_gmx_run_dir(gmx_exe, tmp_path)
    try:
        _run_real_gmx_em_and_energy(gmx_exe, run_dir)
    finally:
        if cleanup and run_dir.exists():
            shutil.rmtree(run_dir, ignore_errors=True)


def _run_real_gmx_em_and_energy(gmx_exe: str, work_dir: Path):
    gro = work_dir / "ar2.gro"
    gro.write_text(
        "Two Argon Atoms\n"
        "2\n"
        "    1AR      AR    1   1.000   1.000   1.000\n"
        "    2AR      AR    2   1.300   1.000   1.000\n"
        "   3.00000   3.00000   3.00000\n",
        encoding="utf-8",
    )

    top = work_dir / "ar2.top"
    top.write_text(
        "[ defaults ]\n"
        "1 2 yes 1.0 1.0\n\n"
        "[ atomtypes ]\n"
        "AR 18 39.948 0.000 A 0.3405 0.997\n\n"
        "[ moleculetype ]\n"
        "Argon 1\n\n"
        "[ atoms ]\n"
        "1 AR 1 AR AR 1 0.0 39.948\n\n"
        "[ system ]\n"
        "Two Argon Atoms\n\n"
        "[ molecules ]\n"
        "Argon 2\n",
        encoding="utf-8",
    )

    mdp = work_dir / "em.mdp"
    mdp.write_text(
        "integrator = steep\n"
        "emtol = 100.0\n"
        "emstep = 0.01\n"
        "nsteps = 50\n"
        "cutoff-scheme = Verlet\n"
        "nstlist = 10\n"
        "coulombtype = cut-off\n"
        "rcoulomb = 1.0\n"
        "rvdw = 1.0\n"
        "pbc = xyz\n",
        encoding="utf-8",
    )

    grompp = _run_gmx(
        gmx_exe,
        ["grompp", "-f", "em.mdp", "-c", "ar2.gro", "-p", "ar2.top", "-o", "em.tpr", "-maxwarn", "0"],
        work_dir,
    )
    assert grompp.returncode == 0, f"grompp failed:\n{grompp.stderr}"

    mdrun = _run_gmx(
        gmx_exe,
        ["mdrun", "-deffnm", "em", "-nt", "1", "-nb", "cpu", "-pme", "cpu"],
        work_dir,
    )
    assert mdrun.returncode == 0, f"mdrun failed:\n{mdrun.stderr}"

    gro_res = validate_gro_structure(str(work_dir / "em.gro"))
    assert gro_res.status == "PASS", f"GRO validation failed: {gro_res.issues}"

    log_res = validate_md_log(str(work_dir / "em.log"))
    assert log_res.status in ("PASS", "WARNING"), f"MD log blocked: {log_res.issues}"

    energy = _run_gmx(
        gmx_exe,
        ["energy", "-f", "em.edr", "-o", "potential.xvg"],
        work_dir,
        stdin_text="Potential\n0\n",
    )
    assert energy.returncode == 0, f"energy failed:\n{energy.stderr}"

    parsed = parse_xvg_dataset(str(work_dir / "potential.xvg"))
    assert len(parsed["x"]) >= 1
    assert len(parsed["y_series"]) == 1

    csv_path = export_xvg_data_table(str(work_dir / "potential.xvg"), str(work_dir / "potential.csv"), fmt="csv")
    assert Path(csv_path).is_file()

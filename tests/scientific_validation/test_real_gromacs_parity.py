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
import warnings
from pathlib import Path

import pytest

from core.env_diagnostics import parse_gmx_version_output, probe_gromacs_environments
from gui.dialogs.mdp_editor import MdpEditorDialog
from gui.dialogs.mdp_templates_data import MDP_TEMPLATES
from gui.qt_compat import QApplication
from gui.workers.data_extractor import DataExtractorThread
from simulation.mdp_builder import (
    build_annealing_mdp,
    build_em_mdp,
    build_full_annealing_mdp,
    build_full_em_mdp,
    build_full_ions_mdp,
    build_full_md_mdp,
    build_full_npt_mdp,
    build_full_nvt_mdp,
    build_full_sa_mdp,
    build_ions_mdp,
    build_md_mdp,
    build_npt_mdp,
    build_nvt_mdp,
)
from simulation.scientific_plotting import (
    export_xvg_data_table,
    parse_xvg_dataset,
    render_publication_xvg_figure,
)
from simulation.validation import (
    validate_gro_structure,
    validate_md_log,
    validate_mdp_parameters,
)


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


def test_real_gmx_sa_annealing_and_plotting_parity(gmx_exe: str, tmp_path: Path):
    """Verify GUI-generated SA MDP -> real GROMACS grompp/mdrun/energy -> zero-warning publication plot."""
    run_dir, cleanup = _make_gmx_run_dir(gmx_exe, tmp_path)
    try:
        _run_real_gmx_sa_and_plot(gmx_exe, run_dir)
    finally:
        if cleanup and run_dir.exists():
            shutil.rmtree(run_dir, ignore_errors=True)


def _run_real_gmx_sa_and_plot(gmx_exe: str, work_dir: Path):
    # 4 neutral polar dimers (8 atoms) in a 3.6 nm cubic box (> 2 * rvdw=1.5 nm) so PME runs with -maxwarn 0
    dimer_origins = [
        (0.9, 0.9, 0.9),
        (2.1, 0.9, 0.9),
        (0.9, 2.1, 2.1),
        (2.1, 2.1, 2.1),
    ]
    gro_lines = ["Four Neutral Polar Dimers SA Parity", f"{len(dimer_origins) * 2}"]
    atom_idx = 0
    for mol_idx, (x, y, z) in enumerate(dimer_origins, start=1):
        atom_idx += 1
        gro_lines.append(f"{mol_idx:5d}DON     C1{atom_idx:5d}{x:8.3f}{y:8.3f}{z:8.3f}")
        atom_idx += 1
        gro_lines.append(f"{mol_idx:5d}DON     C2{atom_idx:5d}{x + 0.140:8.3f}{y:8.3f}{z:8.3f}")
    gro_lines.append("   3.60000   3.60000   3.60000")
    (work_dir / "opv_dimer.gro").write_text("\n".join(gro_lines) + "\n", encoding="utf-8")

    (work_dir / "opv_dimer.top").write_text(
        "[ defaults ]\n"
        "1 2 yes 0.5 0.8333\n\n"
        "[ atomtypes ]\n"
        "CA 6 12.011 0.000 A 0.340 0.360\n\n"
        "[ moleculetype ]\n"
        "DON 1\n\n"
        "[ atoms ]\n"
        "1 CA 1 DON C1 1  0.150 12.011\n"
        "2 CA 1 DON C2 1 -0.150 12.011\n\n"
        "[ bonds ]\n"
        "1 2 1 0.140 250000.0\n\n"
        "[ system ]\n"
        "Four Neutral Polar Dimers SA Parity\n\n"
        "[ molecules ]\n"
        f"DON {len(dimer_origins)}\n",
        encoding="utf-8",
    )

    # Generate SA MDP via GROMACS-GUI's own builder and tailor for short NVT smoke parity
    raw_mdp = build_annealing_mdp("sa_parity", [0, 0.02, 0.04], [300, 420, 300], dt=0.002)
    sa_mdp = (
        raw_mdp.replace("nstenergy           = 1000", "nstenergy           = 5")
        .replace("nstlog              = 1000", "nstlog              = 5")
        .replace("continuation            = yes", "continuation            = no")
        .replace("Pcoupl          = Parrinello-Rahman", "Pcoupl          = no")
        .replace("gen_vel         = no", "gen_vel         = yes\ngen_temp        = 300\ngen_seed        = 42")
    )
    mdp_res = validate_mdp_parameters(sa_mdp)
    assert mdp_res.status == "PASS", f"SA MDP validation failed: {mdp_res.issues}"
    (work_dir / "sa_parity.mdp").write_text(sa_mdp, encoding="utf-8")

    grompp = _run_gmx(
        gmx_exe,
        ["grompp", "-f", "sa_parity.mdp", "-c", "opv_dimer.gro", "-p", "opv_dimer.top", "-o", "sa_parity.tpr", "-maxwarn", "0"],
        work_dir,
    )
    assert grompp.returncode == 0, f"SA grompp failed:\n{grompp.stderr}"
    assert "Ignoring obsolete mdp entry" not in grompp.stderr, f"Obsolete MDP entry remained:\n{grompp.stderr}"

    mdrun = _run_gmx(
        gmx_exe,
        ["mdrun", "-deffnm", "sa_parity", "-nt", "1", "-nb", "cpu", "-pme", "cpu"],
        work_dir,
    )
    assert mdrun.returncode == 0, f"SA mdrun failed:\n{mdrun.stderr}"

    gro_res = validate_gro_structure(str(work_dir / "sa_parity.gro"))
    assert gro_res.status == "PASS", f"SA GRO validation failed: {gro_res.issues}"

    log_res = validate_md_log(str(work_dir / "sa_parity.log"))
    assert log_res.status in ("PASS", "WARNING"), f"SA log blocked: {log_res.issues}"

    energy = _run_gmx(
        gmx_exe,
        ["energy", "-f", "sa_parity.edr", "-o", "sa_temp.xvg"],
        work_dir,
        stdin_text="Temperature\n0\n",
    )
    assert energy.returncode == 0, f"SA energy failed:\n{energy.stderr}"

    parsed = parse_xvg_dataset(str(work_dir / "sa_temp.xvg"))
    assert len(parsed["x"]) >= 3, f"Expected >= 3 energy frames, got {len(parsed['x'])}"
    assert len(parsed["y_series"]) == 1
    assert all(val > 0.0 for val in parsed["y_series"][0]), "Expected positive finite temperatures"

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", UserWarning)
        saved = render_publication_xvg_figure(
            str(work_dir / "sa_temp.xvg"),
            str(work_dir / "sa_temp.png"),
            preset_key="acs_bold",
            dpi=150,
            export_vector=False,
            title="OPV SA Temperature (H₂O / cm⁻¹)",
        )
    assert Path(saved[0]).is_file()
    assert not caught, f"Unexpected plotting warnings on real SA XVG: {[str(w.message) for w in caught]}"
def _write_opv_dimer_system(work_dir: Path) -> None:
    """Write a neutral 4-dimer polar OPV-like test system (8 atoms, 3.6 nm cubic box)."""
    dimer_origins = [
        (0.9, 0.9, 0.9),
        (2.1, 0.9, 0.9),
        (0.9, 2.1, 2.1),
        (2.1, 2.1, 2.1),
    ]
    gro_lines = ["Four Neutral Polar Dimers Parity", f"{len(dimer_origins) * 2}"]
    atom_idx = 0
    for mol_idx, (x, y, z) in enumerate(dimer_origins, start=1):
        atom_idx += 1
        gro_lines.append(f"{mol_idx:5d}DON     C1{atom_idx:5d}{x:8.3f}{y:8.3f}{z:8.3f}")
        atom_idx += 1
        gro_lines.append(f"{mol_idx:5d}DON     C2{atom_idx:5d}{x + 0.140:8.3f}{y:8.3f}{z:8.3f}")
    gro_lines.append("   3.60000   3.60000   3.60000")
    (work_dir / "opv_dimer.gro").write_text("\n".join(gro_lines) + "\n", encoding="utf-8")

    (work_dir / "opv_dimer.top").write_text(
        "[ defaults ]\n"
        "1 2 yes 0.5 0.8333\n\n"
        "[ atomtypes ]\n"
        "CA 6 12.011 0.000 A 0.340 0.360\n\n"
        "[ moleculetype ]\n"
        "DON 1\n\n"
        "[ atoms ]\n"
        "1 CA 1 DON C1 1  0.150 12.011\n"
        "2 CA 1 DON C2 1 -0.150 12.011\n\n"
        "[ bonds ]\n"
        "1 2 1 0.140 250000.0\n\n"
        "[ system ]\n"
        "Four Neutral Polar Dimers Parity\n\n"
        "[ molecules ]\n"
        f"DON {len(dimer_origins)}\n",
        encoding="utf-8",
    )


def _adapt_system_mdp(mdp_text: str) -> str:
    """Adapt Protein/Non-Protein template coupling groups to a single-group organic System."""
    return (
        mdp_text.replace("define      = -DPOSRES\n", "")
        .replace("tc-grps     = Protein Non-Protein", "tc-grps     = System")
        .replace("tau_t       = 0.1 0.1", "tau_t       = 0.1")
        .replace("ref_t       = 300 300", "ref_t       = 300")
        .replace("ref_t       = 300.0 300.0", "ref_t       = 300.0")
    )


def test_real_gmx_builder_templates_grompp_zero_warning_parity(gmx_exe: str, tmp_path: Path):
    """Verify all 5 simplified mdp_builder templates compile cleanly under real GROMACS grompp -maxwarn 0."""
    run_dir, cleanup = _make_gmx_run_dir(gmx_exe, tmp_path)
    try:
        _write_opv_dimer_system(run_dir)
        templates = {
            "ions": build_ions_mdp(),
            "em": build_em_mdp(),
            "nvt": _adapt_system_mdp(build_nvt_mdp(0.002, 300.0)),
            "npt": _adapt_system_mdp(build_npt_mdp(0.002, 300.0, 1.0)),
            "md": _adapt_system_mdp(build_md_mdp(0.002, 50, 300.0, 1.0)),
        }
        for name, mdp_text in templates.items():
            mdp_file = run_dir / f"{name}.mdp"
            mdp_file.write_text(mdp_text, encoding="utf-8")
            grompp = _run_gmx(
                gmx_exe,
                [
                    "grompp",
                    "-f",
                    f"{name}.mdp",
                    "-c",
                    "opv_dimer.gro",
                    "-p",
                    "opv_dimer.top",
                    "-o",
                    f"{name}.tpr",
                    "-maxwarn",
                    "0",
                ],
                run_dir,
            )
            assert grompp.returncode == 0, f"{name}.mdp grompp failed:\n{grompp.stderr}"
            combined_out = (grompp.stdout + "\n" + grompp.stderr).lower()
            assert "ignoring obsolete mdp entry" not in combined_out, (
                f"{name}.mdp triggered obsolete entry notice:\n{grompp.stderr}"
            )
            assert "deprecated" not in combined_out, (
                f"{name}.mdp triggered deprecation notice:\n{grompp.stderr}"
            )
    finally:
        if cleanup and run_dir.exists():
            shutil.rmtree(run_dir, ignore_errors=True)


def test_real_gmx_data_extractor_multi_series_parity(gmx_exe: str, tmp_path: Path):
    """Verify DataExtractorThread._extract_data() matches independent single-term gmx energy oracles."""
    app = QApplication.instance()
    if app is None:
        app = QApplication([])

    run_dir, cleanup = _make_gmx_run_dir(gmx_exe, tmp_path)
    try:
        _write_opv_dimer_system(run_dir)
        nvt_mdp = (
            _adapt_system_mdp(build_nvt_mdp(0.002, 300.0))
            .replace("nsteps      = 50000", "nsteps      = 20")
            .replace("nstenergy   = 5000", "nstenergy   = 5")
            .replace("nstlog      = 5000", "nstlog      = 5")
            + "gen-vel     = yes\ngen-temp    = 300\ngen-seed    = 42\n"
        )
        (run_dir / "nvt_mon.mdp").write_text(nvt_mdp, encoding="utf-8")

        grompp = _run_gmx(
            gmx_exe,
            [
                "grompp",
                "-f",
                "nvt_mon.mdp",
                "-c",
                "opv_dimer.gro",
                "-p",
                "opv_dimer.top",
                "-o",
                "nvt_mon.tpr",
                "-maxwarn",
                "0",
            ],
            run_dir,
        )
        assert grompp.returncode == 0, f"nvt_mon grompp failed:\n{grompp.stderr}"

        mdrun = _run_gmx(
            gmx_exe,
            ["mdrun", "-deffnm", "nvt_mon", "-nt", "1", "-nb", "cpu", "-pme", "cpu"],
            run_dir,
        )
        assert mdrun.returncode == 0, f"nvt_mon mdrun failed:\n{mdrun.stderr}"

        # Independent single-term gmx energy oracles
        pot_res = _run_gmx(
            gmx_exe,
            ["energy", "-f", "nvt_mon.edr", "-o", "oracle_pot.xvg"],
            run_dir,
            stdin_text="Potential\n0\n",
        )
        assert pot_res.returncode == 0, f"oracle Potential failed:\n{pot_res.stderr}"
        temp_res = _run_gmx(
            gmx_exe,
            ["energy", "-f", "nvt_mon.edr", "-o", "oracle_temp.xvg"],
            run_dir,
            stdin_text="Temperature\n0\n",
        )
        assert temp_res.returncode == 0, f"oracle Temperature failed:\n{temp_res.stderr}"

        oracle_pot = parse_xvg_dataset(str(run_dir / "oracle_pot.xvg"))
        oracle_temp = parse_xvg_dataset(str(run_dir / "oracle_temp.xvg"))

        # Multi-series extraction via DataExtractorThread (must map by @ sN legend, not stdin order)
        worker = DataExtractorThread()
        worker.set_gmx_exe(gmx_exe)
        worker.set_edr_path(str(run_dir / "nvt_mon.edr"), str(run_dir))

        extracted = worker._extract_data()
        assert len(extracted["time"]) >= 3
        assert extracted["time"] == pytest.approx(oracle_temp["x"], abs=1e-4)
        assert extracted["Temperature"] == pytest.approx(oracle_temp["y_series"][0], abs=1e-3)
        assert extracted["Potential"] == pytest.approx(oracle_pot["y_series"][0], abs=1e-3)
        assert all(val > 0.0 for val in extracted["Temperature"])

        # Second call with unchanged EDR emits 0 new points due to _last_time filtering
        incremental = worker._extract_data()
        assert incremental["time"] == []
    finally:
        if cleanup and run_dir.exists():
            shutil.rmtree(run_dir, ignore_errors=True)
def test_real_gmx_full_mdp_templates_grompp_zero_warning_parity(gmx_exe: str, tmp_path: Path):
    """Verify all 7 full mdp_builder templates compile cleanly under real GROMACS grompp -maxwarn 0."""
    run_dir, cleanup = _make_gmx_run_dir(gmx_exe, tmp_path)
    try:
        _write_opv_dimer_system(run_dir)
        templates = {
            "full_ions": build_full_ions_mdp(),
            "full_em": build_full_em_mdp(),
            "full_nvt": build_full_nvt_mdp(0.002, 300.0).replace("define        = -DPOSRES\n", ""),
            "full_npt": build_full_npt_mdp(0.002, 300.0, 1.0).replace("define        = -DPOSRES\n", ""),
            "full_md": build_full_md_mdp(0.002, 50, 300.0, 1.0),
            "full_sa": build_full_sa_mdp(),
            "full_annealing": build_full_annealing_mdp(),
        }
        for name, mdp_text in templates.items():
            mdp_file = run_dir / f"{name}.mdp"
            mdp_file.write_text(mdp_text, encoding="utf-8")
            grompp = _run_gmx(
                gmx_exe,
                [
                    "grompp",
                    "-f",
                    f"{name}.mdp",
                    "-c",
                    "opv_dimer.gro",
                    "-p",
                    "opv_dimer.top",
                    "-o",
                    f"{name}.tpr",
                    "-maxwarn",
                    "0",
                ],
                run_dir,
            )
            assert grompp.returncode == 0, f"{name}.mdp grompp failed:\n{grompp.stderr}"
            combined_out = (grompp.stdout + "\n" + grompp.stderr).lower()
            assert "ignoring obsolete mdp entry" not in combined_out, (
                f"{name}.mdp triggered obsolete entry notice:\n{grompp.stderr}"
            )
            assert "deprecated" not in combined_out, (
                f"{name}.mdp triggered deprecation notice:\n{grompp.stderr}"
            )
    finally:
        if cleanup and run_dir.exists():
            shutil.rmtree(run_dir, ignore_errors=True)
def test_real_gmx_editor_presets_grompp_zero_warning_parity(gmx_exe: str, tmp_path: Path):
    """Verify all 9 MdpEditorDialog presets serialize via generate_mdp() and compile with grompp -maxwarn 0."""
    app = QApplication.instance()
    if app is None:
        app = QApplication([])

    run_dir, cleanup = _make_gmx_run_dir(gmx_exe, tmp_path)
    dlg = MdpEditorDialog()
    try:
        _write_opv_dimer_system(run_dir)
        assert dlg.template_combo.count() - 1 == len(MDP_TEMPLATES)
        for combo_idx in range(1, dlg.template_combo.count()):
            preset_key = dlg.template_combo.itemData(combo_idx) or dlg.template_combo.itemText(combo_idx)
            dlg.template_combo.setCurrentIndex(combo_idx)
            mdp_text = dlg.generate_mdp()
            if "annealing" not in MDP_TEMPLATES[preset_key]:
                assert "annealing = single" not in mdp_text, (
                    f"Stale annealing parameter leaked into non-annealing preset {preset_key!r}"
                )
            mdp_name = f"preset_{combo_idx}.mdp"
            tpr_name = f"preset_{combo_idx}.tpr"
            (run_dir / mdp_name).write_text(mdp_text, encoding="utf-8")
            grompp = _run_gmx(
                gmx_exe,
                [
                    "grompp",
                    "-f",
                    mdp_name,
                    "-c",
                    "opv_dimer.gro",
                    "-p",
                    "opv_dimer.top",
                    "-o",
                    tpr_name,
                    "-maxwarn",
                    "0",
                ],
                run_dir,
            )
            assert grompp.returncode == 0, f"Preset {preset_key!r} grompp failed:\n{grompp.stderr}"
            combined_out = (grompp.stdout + "\n" + grompp.stderr).lower()
            assert "ignoring obsolete mdp entry" not in combined_out, (
                f"Preset {preset_key!r} triggered obsolete entry notice:\n{grompp.stderr}"
            )
            assert "deprecated" not in combined_out, (
                f"Preset {preset_key!r} triggered deprecation notice:\n{grompp.stderr}"
            )
    finally:
        dlg.close()
        dlg.deleteLater()
        if cleanup and run_dir.exists():
            shutil.rmtree(run_dir, ignore_errors=True)

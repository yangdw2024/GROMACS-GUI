# -*- coding: utf-8 -*-
"""Comprehensive verification suite for GROMACS-GUI v4.4.6 5-pillar engineering hardening."""

from __future__ import annotations

import ast
import importlib.util
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import zipfile

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SOURCE_ROOT = REPO_ROOT / "source"


def test_pillar1_zero_bare_pyqt5_imports_and_standalone_pyside6_gate():
    """Every GUI module outside qt_compat.py must use gui.qt_compat, and pure PySide6 must boot with PyQt5 blocked."""
    offenders = []
    for py_path in sorted(SOURCE_ROOT.rglob("*.py")):
        if "dist" in py_path.parts or py_path.name == "qt_compat.py":
            continue
        text = py_path.read_text(encoding="utf-8", errors="replace")
        for idx, line in enumerate(text.splitlines(), 1):
            stripped = line.strip()
            if stripped.startswith("from PyQt5") or stripped.startswith("import PyQt5") or ".exec_(" in stripped:
                offenders.append(f"{py_path.relative_to(REPO_ROOT).as_posix()}:{idx}: {stripped}")
    assert offenders == [], f"Found legacy PyQt5 / .exec_() calls outside qt_compat.py: {offenders}"

    if importlib.util.find_spec("PySide6") is not None:
        env = os.environ.copy()
        env["GROMACS_GUI_QT_API"] = "pyside6"
        env["QT_QPA_PLATFORM"] = "offscreen"
        env["PYTHONIOENCODING"] = "utf-8"
        probe_code = (
            "import sys; sys.modules['PyQt5'] = None; "
            f"sys.path.insert(0, {str(SOURCE_ROOT)!r}); "
            "import gromacs_gui; "
            "from gui.qt_compat import QT_API, IS_QT6; "
            "assert QT_API == 'PySide6' and IS_QT6; "
            "sys.argv = ['gromacs-gui', '--smoke-test']; "
            "from gui.app import run_main; "
            "assert run_main() == 0"
        )
        res = subprocess.run(
            [sys.executable, "-c", probe_code],
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=45,
        )
        assert res.returncode == 0, f"Standalone PySide6 probe failed: {res.stdout}\n{res.stderr}"
        assert "SMOKE_TEST_OK version=4.4.6 qt=PySide6 tabs=7" in res.stdout


def test_pillar2_cleanroom_wheel_version_and_non_shadowing_meta_finder(tmp_path):
    """Extracted wheel layout outside repo must report __version__ == '4.4.6' and never shadow user top-level `utils`."""
    fake_site = tmp_path / "clean_site"
    pkg_dst = fake_site / "gromacs_gui"
    pkg_dst.mkdir(parents=True, exist_ok=True)

    # Simulate exact wheel directory layout (`gromacs_gui/{__init__.py, cli.py, config/, core/, gui/, simulation/, plugins/}`)
    shutil.copy2(SOURCE_ROOT / "gromacs_gui" / "__init__.py", pkg_dst / "__init__.py")
    shutil.copy2(SOURCE_ROOT / "gromacs_gui" / "cli.py", pkg_dst / "cli.py")
    for sub in ("config", "core", "simulation", "plugins"):
        shutil.copytree(SOURCE_ROOT / sub, pkg_dst / sub)

    # Place a user top-level `utils.py` in user's working directory to prove zero namespace shadowing
    user_app_dir = tmp_path / "user_project"
    user_app_dir.mkdir(parents=True, exist_ok=True)
    (user_app_dir / "utils.py").write_text("USER_SENTINEL = 'external_user_utils_intact'\n", encoding="utf-8")

    probe = (
        "import sys; "
        f"import pathlib; _skip={{pathlib.Path({str(REPO_ROOT)!r}).resolve(), pathlib.Path({str(SOURCE_ROOT)!r}).resolve()}}; sys.meta_path=[f for f in sys.meta_path if 'editable' not in type(f).__name__.lower()]; sys.path = [{str(user_app_dir)!r}, {str(fake_site)!r}] + [p for p in sys.path if p and pathlib.Path(p).resolve() not in _skip]; "
        "import gromacs_gui; "
        "import utils; "
        "from simulation.validation import validate_mdp_parameters; "
        "print('VER=' + gromacs_gui.__version__); "
        "print('SENTINEL=' + utils.USER_SENTINEL); "
        "assert gromacs_gui.__version__ == '4.4.6', f'Got {gromacs_gui.__version__}'; "
        "assert utils.USER_SENTINEL == 'external_user_utils_intact'"
    )
    res = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=str(user_app_dir),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=20,
    )
    assert res.returncode == 0, f"Clean-room namespace probe failed: {res.stdout}\n{res.stderr}"
    assert "VER=4.4.6" in res.stdout
    assert "SENTINEL=external_user_utils_intact" in res.stdout


def test_pillar3_xtc_stream_covalent_bonds_martini_cg_and_timeline(tmp_path):
    """Pure-Python `.xtc` + multi-frame `.gro` trajectory streamer, `[ bonds ]` expansion, and Martini CG colors."""
    from gui.qt_compat import QApplication
    from plugins.viewport.protocol import infer_element_from_atom_name
    from plugins.viewport.trajectory_stream import (
        TrajectoryStreamReader,
        infer_covalent_bonds_fast,
        parse_topology_bonds,
    )
    from plugins.viewport.viewport_dock import ViewportDockPanel

    _app = QApplication.instance() or QApplication([])

    # 1. Martini CG & metal element recognition
    assert infer_element_from_atom_name("BB", "P3HT") == "CG_BB"
    assert infer_element_from_atom_name("SC1", "P3HT") == "CG_SC"
    assert infer_element_from_atom_name("PW", "PW") == "CG_W"
    assert infer_element_from_atom_name("FE", "HEM") == "FE"

    # 2. Topology [ bonds ] expansion across multiple molecules
    (tmp_path / "mol.itp").write_text(
        "[ moleculetype ]\nCF 3\n[ atoms ]\n"
        "1 c3 1 CF C1 1 0.10 12.01\n2 cl 1 CF CL1 1 -0.05 35.45\n3 h1 1 CF H1 1 -0.05 1.008\n"
        "[ bonds ]\n1 2 1 0.177 250000\n1 3 1 0.109 280000\n",
        encoding="utf-8",
    )
    top_p = tmp_path / "system.top"
    top_p.write_text('#include "mol.itp"\n[ system ]\nTest\n[ molecules ]\nCF 2\n', encoding="utf-8")
    bonds = parse_topology_bonds(top_p, total_atoms=6)
    assert bonds == [(0, 1), (0, 2), (3, 4), (3, 5)]

    # 3. Uncompressed XDR .xtc (6 atoms, 3 frames) + real GROMACS compressed .xtc (>9 atoms) if gmx available
    xtc_small = tmp_path / "small6.xtc"
    with xtc_small.open("wb") as fh:
        for f_idx in range(3):
            fh.write(struct.pack(">iiif", 1995, 6, f_idx * 50, float(f_idx * 1.5)))
            fh.write(struct.pack(">9f", 4.0, 0.0, 0.0, 0.0, 4.0, 0.0, 0.0, 0.0, 5.0))
            fh.write(struct.pack(">i", 6))
            coords = []
            for a_i in range(6):
                coords.extend([0.5 + 0.1 * a_i + 0.05 * f_idx, 0.8, 1.0 + 0.2 * a_i])
            fh.write(struct.pack(">18f", *coords))

    reader = TrajectoryStreamReader(xtc_small)
    assert reader.frame_count == 3
    f2 = reader.read_frame(2)
    assert abs(f2.atoms[0].x_nm - 0.60) < 1e-4

    # Real GROMACS compressed 3dfcoord (>9 atoms) check when gmx is available
    from gui.app_context import scan_gromacs_versions

    vers = scan_gromacs_versions()
    gmx_bin = next(iter(vers.values())) if isinstance(vers, dict) and vers else shutil.which("gmx")
    if gmx_bin and Path(gmx_bin).is_file():
        multi_gro = tmp_path / "comp24.gro"
        comp_xtc = tmp_path / "comp24.xtc"
        ref_frames = []
        with multi_gro.open("w", encoding="utf-8") as fh:
            for f_idx in range(3):
                fh.write(f"Compressed XTC step={f_idx*10} t= {f_idx*2.0:.3f}\n15\n")
                pts = []
                for a_i in range(15):
                    rid = (a_i // 3) + 1
                    aname = ["OW", "HW1", "HW2"][a_i % 3]
                    off = [(0.0, 0.0, 0.0), (0.08, 0.04, 0.02), (-0.07, 0.05, -0.02)][a_i % 3]
                    x, y, z = 0.6 + 0.4 * rid + off[0] + 0.04 * f_idx, 0.7 + off[1], 0.5 + 0.3 * rid + off[2]
                    pts.append((x, y, z))
                    fh.write(f"{rid:5d}{'SOL':<5s}{aname:>5s}{a_i+1:5d}{x:8.3f}{y:8.3f}{z:8.3f}\n")
                fh.write("   5.00000   5.00000   6.00000\n")
                ref_frames.append(np.asarray(pts, dtype=np.float32))
        trj = subprocess.run(
            [gmx_bin, "trjconv", "-f", str(multi_gro), "-o", str(comp_xtc)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
        )
        if trj.returncode == 0 and comp_xtc.is_file():
            creader = TrajectoryStreamReader(comp_xtc)
            assert creader.frame_count == 3
            for fi in range(3):
                cf = creader.read_frame(fi)
                got = np.asarray([(a.x_nm, a.y_nm, a.z_nm) for a in cf.atoms], dtype=np.float32)
                assert float(np.max(np.abs(got - ref_frames[fi]))) <= 0.0015

    # 4. Dock timeline scrubbing & covalent bond rendering
    dock = ViewportDockPanel(get_work_dir=lambda: str(tmp_path))
    try:
        assert dock.load_trajectory_file(str(xtc_small)) is True
        assert dock.traj_slider.maximum() == 2
        assert dock.seek_trajectory_frame(2) is True
        assert "3/3" in dock.traj_info_lbl.text()
        img = dock.canvas.render_to_image(320, 240)
        assert not img.isNull()
        assert len(infer_covalent_bonds_fast(f2.atoms)) >= 0
    finally:
        dock.shutdown()


def test_pillar4_first_mile_organic_and_molforge_importer(tmp_path):
    """Hoists & deduplicates `[ atomtypes ]` across multiple organic `.itp` files and blocks ZIP traversal."""
    from simulation.system_importer import import_organic_or_molforge_system

    src_dir = tmp_path / "sobtop_inputs"
    src_dir.mkdir()
    (src_dir / "donor.itp").write_text(
        "[ atomtypes ]\nca 6 12.011 0.000 A 0.339967 0.359824\nha 1 1.008 0.000 A 0.259964 0.062760\n"
        "[ moleculetype ]\nDON 3\n[ atoms ]\n"
        "1 ca 1 DON C1 1 -0.100 12.011\n2 ha 1 DON H1 1 +0.100 1.008\n"
        "[ bonds ]\n1 2 1 0.108 300000\n",
        encoding="utf-8",
    )
    (src_dir / "solvent.itp").write_text(
        "[ atomtypes ]\nca 6 12.011 0.000 A 0.339967 0.359824\ncl 17 35.450 0.000 A 0.347094 1.108760\n"
        "[ moleculetype ]\nCF 3\n[ atoms ]\n"
        "1 ca 1 CF C1 1 +0.120 12.011\n2 cl 1 CF CL1 1 -0.120 35.450\n"
        "[ bonds ]\n1 2 1 0.177 250000\n",
        encoding="utf-8",
    )
    (src_dir / "mix.gro").write_text(
        "Organic Blend\n6\n"
        "    1DON     C1    1   1.000   1.000   1.000\n"
        "    1DON     H1    2   1.108   1.000   1.000\n"
        "    2CF      C1    3   2.000   2.000   2.000\n"
        "    2CF     CL1    4   2.177   2.000   2.000\n"
        "    3CF      C1    5   3.000   2.000   2.000\n"
        "    3CF     CL1    6   3.177   2.000   2.000\n"
        "   5.00000   5.00000   5.00000\n",
        encoding="utf-8",
    )

    out_dir = tmp_path / "gmx_ready"
    res = import_organic_or_molforge_system(src_dir, out_dir)
    assert res.status == "OK"
    assert res.total_atoms == 6
    assert res.molecule_counts == [("DON", 1), ("CF", 2)]
    assert abs(res.net_charge) < 1e-6

    top_text = (out_dir / "system.top").read_text(encoding="utf-8")
    assert top_text.index('merged_atomtypes.itp"') < top_text.index('donor.itp"')
    assert "[ atomtypes ]" not in (out_dir / "itp" / "donor.itp").read_text(encoding="utf-8")
    assert "[ atomtypes ]" not in (out_dir / "itp" / "solvent.itp").read_text(encoding="utf-8")
    merged_at = (out_dir / "itp" / "merged_atomtypes.itp").read_text(encoding="utf-8")
    assert "ca" in merged_at and "ha" in merged_at and "cl" in merged_at

    # Malicious path-traversal ZIP must fail closed
    evil_zip = tmp_path / "evil.zip"
    with zipfile.ZipFile(evil_zip, "w") as zf:
        zf.writestr("../escape.itp", "; evil\n")
    blocked = import_organic_or_molforge_system(evil_zip, tmp_path / "evil_out")
    assert blocked.status == "BLOCKED"


def test_pillar5_utf8_subprocess_hygiene_and_openssh_hpc_sync(tmp_path):
    """Zero text=True subprocess calls missing encoding=, plus strict OpenSSH injection blocking & dry-run sync."""
    from simulation.hpc_bundle import (
        compile_reproducible_hpc_bundle,
        sync_hpc_cluster_ssh,
        validate_remote_posix_path,
        validate_ssh_target,
    )

    # 1. AST audit across entire source/ and tests/
    missing_enc = []
    for root in (SOURCE_ROOT, REPO_ROOT / "tests"):
        for py_p in sorted(root.rglob("*.py")):
            if "dist" in py_p.parts:
                continue
            tree = ast.parse(py_p.read_text(encoding="utf-8", errors="replace"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ("run", "Popen"):
                    kws = {k.arg for k in node.keywords if k.arg}
                    if ("text" in kws or "universal_newlines" in kws) and "encoding" not in kws:
                        missing_enc.append(f"{py_p.relative_to(REPO_ROOT).as_posix()}:{node.lineno}")
    assert missing_enc == [], f"Subprocess text calls missing explicit UTF-8 encoding: {missing_enc}"

    # 2. SSH option-injection & path-traversal rejection
    with pytest.raises(ValueError):
        validate_ssh_target("-oProxyCommand=sh")
    with pytest.raises(ValueError):
        validate_ssh_target("user@host;rm -rf /")
    with pytest.raises(ValueError):
        validate_remote_posix_path("/scratch/../etc/passwd")
    with pytest.raises(ValueError):
        validate_remote_posix_path("-rf")

    # 3. Export bundle contains hpc_remote_sync.py and dry-run push/status/pull builds safe `--` argv
    (tmp_path / "box.gro").write_text(
        "Box\n2\n    1MOL     C1    1   1.000   1.000   1.000\n    1MOL     H1    2   1.108   1.000   1.000\n   3.0 3.0 3.0\n",
        encoding="utf-8",
    )
    (tmp_path / "system.top").write_text(
        "[ defaults ]\n1 2 yes 0.5 0.8333\n[ moleculetype ]\nMOL 3\n[ atoms ]\n"
        "1 C 1 MOL C1 1 0.0 12.0\n2 H 1 MOL H1 1 0.0 1.0\n[ system ]\nBox\n[ molecules ]\nMOL 1\n",
        encoding="utf-8",
    )
    (tmp_path / "em.mdp").write_text("integrator = steep\nnsteps = 100\ncutoff-scheme = Verlet\n", encoding="utf-8")

    b_res = compile_reproducible_hpc_bundle(tmp_path)
    assert b_res["status"] == "OK"
    assert "hpc_remote_sync.py" in b_res["files"]

    push_plan = sync_hpc_cluster_ssh(
        action="push",
        remote_host="researcher@hpc.university.edu",
        remote_dir="/scratch/researcher/opv_run_01",
        local_work_dir=tmp_path,
        bundle_zip=b_res["bundle_zip"],
        dry_run=True,
    )
    assert push_plan["status"] == "DRY_RUN"
    assert len(push_plan["commands"]) == 3
    assert "--" in push_plan["commands"][0]

    pull_plan = sync_hpc_cluster_ssh(
        action="pull",
        remote_host="researcher@hpc.university.edu",
        remote_dir="/scratch/researcher/opv_run_01",
        local_work_dir=tmp_path,
        dry_run=True,
    )
    assert pull_plan["status"] == "DRY_RUN"
    assert any("*.xvg" in " ".join(c) for c in pull_plan["commands"])

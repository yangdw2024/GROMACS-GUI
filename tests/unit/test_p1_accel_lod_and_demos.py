# -*- coding: utf-8 -*-
"""Verification tests for P1 upgrades:
1. Optional XTC C-backend accelerator probe (`chemfiles`/`mdtraj`) + pure-Python fallback.
2. NativeQt3DCanvas large-system automatic LOD stride & badge guard.
3. End-to-end verification of both 5-minute demo bundles under `examples/demos/`.
"""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("MPLBACKEND", "Agg")


@pytest.fixture(scope="module")
def qapp():
    from gui.qt_compat import QtWidgets

    app = QtWidgets.QApplication.instance()
    if app is None:
        app = QtWidgets.QApplication(sys.argv[:1])
    return app


def test_xtc_accelerator_probe_and_fallback(tmp_path):
    from plugins.viewport.trajectory_stream import TrajectoryStreamReader, detect_xtc_accelerator

    detected = detect_xtc_accelerator()
    assert detected in {"chemfiles", "mdtraj", "pure_python"}

    gro = Path("examples/demos/01_quick_solution_md/water_box.gro")
    reader_gro = TrajectoryStreamReader(gro)
    assert reader_gro.active_backend == "gro_text"
    assert reader_gro.frame_count == 1

    # Explicit pure_python or missing C-backend on a dummy .xtc path should not crash __init__
    dummy_xtc = tmp_path / "empty.xtc"
    dummy_xtc.write_bytes(b"")
    reader_py = TrajectoryStreamReader(dummy_xtc, backend="pure_python")
    assert reader_py.active_backend == "pure_python"
    assert reader_py.frame_count == 0
    assert reader_py._read_xtc_frame_accelerated(0) is None


def test_native_3d_canvas_large_system_lod_guard(qapp):
    from gui.qt_compat import QtGui
    from plugins.viewport.protocol import GroAtom, GroFrame
    from plugins.viewport.viewport_dock import NativeQt3DCanvas

    canvas = NativeQt3DCanvas()
    canvas.resize(480, 320)

    # Small frame: no LOD decimation, not flagged as large
    small_atoms = [
        GroAtom(i + 1, 1, "MOL", "C1", "C", 0.1 * (i % 5), 0.1 * (i // 5), 0.5)
        for i in range(25)
    ]
    canvas.set_scene_data(GroFrame("small", small_atoms, (2.0, 2.0, 2.0)), bonds=[])
    img_small = QtGui.QImage(480, 320, QtGui.QImage.Format_ARGB32)
    painter = QtGui.QPainter(img_small)
    canvas._paint_scene(painter, 480, 320)
    painter.end()
    assert canvas.is_large_system is False
    assert canvas.last_lod_stride == 1

    # Large 36,000-atom frame: LOD stride >= 2 and large-system flag active
    n_large = 36_000
    large_atoms = [
        GroAtom(i + 1, (i // 5) + 1, "CF", "C1", "C", (i % 60) * 0.1, ((i // 60) % 60) * 0.1, (i // 3600) * 0.5)
        for i in range(n_large)
    ]
    canvas.set_scene_data(GroFrame("large", large_atoms, (6.0, 6.0, 6.0)), bonds=[])
    img_large = QtGui.QImage(480, 320, QtGui.QImage.Format_ARGB32)
    painter2 = QtGui.QPainter(img_large)
    canvas._paint_scene(painter2, 480, 320)
    painter2.end()
    assert canvas.is_large_system is True
    assert canvas.last_lod_stride >= 2


def test_demo01_quick_solution_end_to_end(tmp_path):
    from simulation.hpc_bundle import HpcJobConfig, compile_reproducible_hpc_bundle
    from simulation.scientific_plotting import render_publication_xvg_figure
    from simulation.validation import validate_gro_structure, validate_mdp_parameters

    demo_dir = Path("examples/demos/01_quick_solution_md")
    assert demo_dir.is_dir()

    gro_res = validate_gro_structure(str(demo_dir / "water_box.gro"))
    assert gro_res.status == "PASS"

    em_res = validate_mdp_parameters((demo_dir / "em.mdp").read_text(encoding="utf-8"), stage="em")
    assert em_res.status != "BLOCKED"

    npt_res = validate_mdp_parameters((demo_dir / "npt.mdp").read_text(encoding="utf-8"), stage="npt")
    assert npt_res.status == "PASS"

    out_zip = tmp_path / "demo01_hpc.zip"
    bundle = compile_reproducible_hpc_bundle(
        work_dir=demo_dir,
        output_zip=out_zip,
        job_config=HpcJobConfig(job_name="demo01_sol"),
    )
    assert out_zip.is_file()
    assert bundle["status"] in {"OK", "PASS"}

    out_png = tmp_path / "demo01_rmsd.png"
    out_files = render_publication_xvg_figure(
        xvg_path=str(demo_dir / "rmsd_sample.xvg"),
        output_path=str(out_png),
        plot_type="rmsd",
        palette_key="nature",
        dpi=150,
    )
    assert out_png.is_file()
    assert len(out_files) >= 1


def test_demo02_opv_solvent_evap_end_to_end(tmp_path):
    from plugins.viewport.protocol import compute_sa_deletion_preview, parse_gro_frame
    from simulation.hpc_bundle import HpcJobConfig, compile_reproducible_hpc_bundle
    from simulation.scientific_plotting import render_publication_xvg_figure
    from simulation.system_importer import import_organic_or_molforge_system
    from simulation.validation import validate_gro_structure, validate_mdp_parameters

    demo_dir = Path("examples/demos/02_opv_solvent_evap")
    assert demo_dir.is_dir()

    work_dir = tmp_path / "demo02_work"
    imp = import_organic_or_molforge_system(demo_dir, work_dir)
    assert imp.status == "OK", imp.error
    assert imp.total_atoms == 38
    assert abs(imp.net_charge) < 1e-6
    assert imp.molecule_counts == [("DON", 1), ("NFA", 1), ("CF", 6)]
    merged_path = work_dir / imp.merged_atomtypes_file
    assert merged_path.is_file()
    merged_text = merged_path.read_text(encoding="utf-8")
    # Overlapping atomtype `ca` from DON and NFA must be deduplicated cleanly
    assert sum(1 for ln in merged_text.splitlines() if ln.strip().startswith("ca ")) == 1

    # Copy SA MDP into imported work_dir and validate
    shutil.copy2(demo_dir / "sa_npt.mdp", work_dir / "sa_npt.mdp")
    assert validate_gro_structure(str(work_dir / "blend_init.gro")).status == "PASS"
    assert validate_mdp_parameters((work_dir / "sa_npt.mdp").read_text(encoding="utf-8"), stage="sa").status == "PASS"

    # Verify spatial z_top SA cutting plane deletes the 2 topmost CF molecules (10 atoms)
    frame = parse_gro_frame(work_dir / "blend_init.gro")
    sa_prev = compute_sa_deletion_preview(
        frame=frame,
        solvent_resname="CF",
        atoms_per_mol=5,
        delete_molecules=2,
        mode="z_top",
    )
    assert sa_prev.total_solvent_molecules == 6
    assert sa_prev.delete_molecules == 2
    assert len(sa_prev.deleted_atom_indices_1based) == 10

    # Compile SA HPC bundle
    out_zip = tmp_path / "demo02_opv_sa.zip"
    bundle = compile_reproducible_hpc_bundle(
        work_dir=work_dir,
        output_zip=out_zip,
        job_config=HpcJobConfig(
            job_name="demo02_opv_sa",
            sa_enabled=True,
            sa_solvent_resname="CF",
            sa_atoms_per_mol=5,
            sa_delete_per_loop=2,
            sa_total_loops=2,
            sa_mode="z_top",
        ),
    )
    assert out_zip.is_file()
    assert bundle["status"] in {"OK", "PASS"}

    # Plot OPV fragment RDF
    out_png = tmp_path / "demo02_rdf.png"
    out_files = render_publication_xvg_figure(
        xvg_path=str(demo_dir / "rdf_don_nfa.xvg"),
        output_path=str(out_png),
        plot_type="rdf",
        palette_key="opv_binary",
        dpi=150,
    )
    assert out_png.is_file()
    assert len(out_files) >= 1

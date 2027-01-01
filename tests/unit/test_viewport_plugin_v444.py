# -*- coding: utf-8 -*-
"""Comprehensive unit, IPC, GUI synchronization, and live MolNova interop tests for v4.4.4."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import sys
import pytest
from gui.qt_compat import QApplication

from plugins.viewport import (
    SCENE_SCHEMA_V1,
    LiveTrajectoryWatcher,
    MolNovaSidecarPlugin,
    ViewportIpcBridge,
    ViewportSceneState,
    compute_delete_count_from_z_cut,
    compute_sa_deletion_preview,
    export_molnova_scene_bundle,
    parse_gro_frame,
    parse_ndx_atom_map,
    validate_molnova_executable_path,
)

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _write_opv_blend_gro(path: Path) -> Path:
    """Create a synthetic OPV PM6 + BTP + 4 CF solvent molecules (5 atoms each) .gro box."""
    lines = ["OPV PM6:BTP:CF Thin-Film SA Test"]
    atoms = []
    serial = 1
    # 2 active-layer donor/acceptor atoms near middle Z=2.0 nm
    atoms.append((1, "PM6", "C1", serial, 1.0, 1.0, 2.0))
    serial += 1
    atoms.append((2, "BTP", "N1", serial, 2.0, 2.0, 2.1))
    serial += 1
    # 4 CF solvent molecules (5 atoms each = 20 atoms) at Z = 0.5, 1.5, 3.5, 4.5 nm
    for mol_i, z_val in enumerate([0.5, 1.5, 3.5, 4.5], start=3):
        for a_name, dx in [("C1", 0.0), ("H1", 0.05), ("CL1", -0.05), ("CL2", 0.02), ("CL3", -0.02)]:
            atoms.append((mol_i, "CF", a_name, serial, 1.5 + dx, 1.5, z_val))
            serial += 1

    lines.append(f"{len(atoms):5d}")
    for res_id, res_name, atom_name, idx, x, y, z in atoms:
        lines.append(f"{res_id:5d}{res_name:<5s}{atom_name:>5s}{idx:5d}{x:8.3f}{y:8.3f}{z:8.3f}")
    lines.append("   4.00000   4.00000   5.00000")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _write_sample_ndx(path: Path) -> Path:
    path.write_text(
        "[ System ]\n"
        + " ".join(str(i) for i in range(1, 23))
        + "\n[ Donor_PM6 ]\n1\n[ Acceptor_BTP ]\n2\n[ Solvent_CF ]\n"
        + " ".join(str(i) for i in range(3, 23))
        + "\n",
        encoding="utf-8",
    )
    return path


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication(sys.argv)


def test_gro_parser_sa_z_plane_and_molnova_scene_v1(tmp_path):
    gro = _write_opv_blend_gro(tmp_path / "blend.gro")
    ndx = _write_sample_ndx(tmp_path / "index.ndx")

    frame = parse_gro_frame(gro)
    assert frame.atom_count == 22
    assert frame.box_nm == (4.0, 4.0, 5.0)
    # Verify Chlorine vs Carbon element disambiguation
    elements = [a.element for a in frame.atoms]
    assert elements[0] == "C"
    assert elements[1] == "N"
    assert elements.count("CL") == 12

    ndx_map = parse_ndx_atom_map(ndx)
    assert ndx_map["Donor_PM6"] == [1]
    assert len(ndx_map["Solvent_CF"]) == 20

    # Top 2 CF molecules sit at Z = 4.5 and 3.5 nm
    sa_top = compute_sa_deletion_preview(frame, "CF", atoms_per_mol=5, delete_molecules=2, mode="z_top")
    assert sa_top.total_solvent_molecules == 4
    assert sa_top.delete_molecules == 2
    assert sa_top.z_cut_nm == pytest.approx(3.5)
    assert len(sa_top.deleted_atom_indices_1based) == 10

    # Inverse Z-slider calculation
    inv_cnt = compute_delete_count_from_z_cut(frame, "CF", atoms_per_mol=5, z_cut_nm=3.0, mode="z_top")
    assert inv_cnt == 2

    state = ViewportSceneState(
        structure_path=str(gro),
        highlighted_ndx_group="Donor_PM6",
        highlighted_atoms_1based={1},
        sa_preview=sa_top,
        dpi=600,
        background="transparent",
    )
    scene_path, manifest = export_molnova_scene_bundle(tmp_path, state, frame=frame)
    assert scene_path.is_file()
    assert manifest["schema"] == SCENE_SCHEMA_V1
    assert manifest["style_contract"] == "ecofig.style.v1"
    assert manifest["dpi"] == 600
    assert len(manifest["layers"]) == 3
    assert (tmp_path / ".gmx_gui_viewport" / "preview_tagged.gro").is_file()


def test_molnova_executable_security_guard(tmp_path):
    work_dir = tmp_path / "sim_work"
    work_dir.mkdir()
    safe_dir = tmp_path / "app_bin"
    safe_dir.mkdir()

    valid_bin = safe_dir / "molnova.exe"
    valid_bin.write_bytes(b"MZ" + b"\x00" * 64)
    assert validate_molnova_executable_path(str(valid_bin), str(work_dir))[0] is True

    evil_name = safe_dir / "cmd.exe"
    evil_name.write_bytes(b"MZ")
    assert validate_molnova_executable_path(str(evil_name), str(work_dir))[0] is False

    in_workdir = work_dir / "molnova.exe"
    in_workdir.write_bytes(b"MZ")
    assert validate_molnova_executable_path(str(in_workdir), str(work_dir))[0] is False


def test_ipc_bridge_auth_and_bidirectional_events():
    received = []

    def _on_cmd(cmd, payload):
        received.append((cmd, payload))
        return {"echo": cmd}

    bridge = ViewportIpcBridge(on_command=_on_cmd)
    assert bridge.start() is True
    try:
        info = bridge.connection_info()
        assert info["host"] == "127.0.0.1"
        assert info["port"] > 0

        if bridge.transport == "websocket":
            import websockets

            async def _exercise_ws():
                # 1. Unauthenticated request must return unauthorized
                async with websockets.connect(f"ws://127.0.0.1:{bridge.port}/viewport") as ws_unauth:
                    await ws_unauth.send(json.dumps({"cmd": "ping"}))
                    resp = json.loads(await ws_unauth.recv())
                    assert resp["ok"] is False and resp["error"] == "unauthorized"

                # 2. Token-authenticated client receives command ack and server broadcasts
                url = f"ws://127.0.0.1:{bridge.port}/viewport?token={bridge.token}"
                async with websockets.connect(url) as ws_ok:
                    await ws_ok.send(
                        json.dumps({"cmd": "sa.set_delete_count", "payload": {"delete_molecules": 3}})
                    )
                    ack = json.loads(await ws_ok.recv())
                    assert ack["ok"] is True
                    sent = bridge.broadcast_event("scene.sync", {"frame": 7})
                    assert sent >= 1
                    bcast = json.loads(await ws_ok.recv())
                    assert bcast["type"] == "scene.sync" and bcast["payload"]["frame"] == 7

            asyncio.run(_exercise_ws())
            assert received == [("sa.set_delete_count", {"delete_molecules": 3})]
    finally:
        bridge.stop()


def test_viewport_dock_canvas_and_main_window_bidirectional_sync(qapp, tmp_path):
    from gui.main_window import GromacsGUI

    _write_opv_blend_gro(tmp_path / "blend.gro")
    _write_sample_ndx(tmp_path / "index.ndx")

    win = GromacsGUI()
    win.setAttribute(QApplication.instance() and __import__("gui.qt_compat", fromlist=["Qt"]).Qt.WA_DontShowOnScreen, True)
    win.show()
    try:
        assert not win.viewport_dock.isVisible()
        win.path_edit.setText(str(tmp_path))
        win.md_tab.evap_resname.setText("CF")
        win.md_tab.evap_atoms_per_mol.setValue(5)
        win.md_tab.evap_delete_num.setValue(2)
        win.md_tab.evap_source.setCurrentIndex(2)  # z_top

        win.toggle_viewport_dock(True)
        qapp.processEvents()
        assert win.viewport_dock.isVisible()
        assert win.viewport_dock.ipc.is_running

        win.viewport_dock.sa_toggle_cb.setChecked(True)
        qapp.processEvents()
        assert "2/4 CF" in win.viewport_dock.sa_info_lbl.text()

        # Render offscreen QImage and verify non-uniform rendered pixels
        img = win.viewport_dock.canvas.render_to_image(480, 360)
        assert not img.isNull()
        center_colors = {img.pixel(x, y) for x in range(120, 360, 12) for y in range(90, 270, 12)}
        assert len(center_colors) > 3

        # Drag Z-plane slider to bottom (value=0 -> Z=0 -> all 4 CF molecules >= 0 deleted in z_top)
        win.viewport_dock.sa_z_slider.setValue(0)
        qapp.processEvents()
        assert win.md_tab.evap_delete_num.value() == 4

        # LiveTrajectoryWatcher detects a newly generated SA loop structure
        detected = []
        watcher = LiveTrajectoryWatcher(interval_ms=300)
        watcher.structure_updated.connect(detected.append)
        watcher.start_watching(str(tmp_path))
        loop_gro = _write_opv_blend_gro(tmp_path / "evap_loop_1.gro")
        watcher._poll_once()
        watcher.stop_watching()
        assert detected and Path(detected[0]).name == loop_gro.name
    finally:
        win.close()


def test_live_molnova_gpu_interop_if_available(tmp_path):
    """When MOLNOVA_EXE or PATH molnova is available, verify real 600 DPI offscreen GPU rendering."""
    plugin = MolNovaSidecarPlugin()
    if not plugin.is_available(work_dir=str(tmp_path)):
        pytest.skip("MolNova binary not configured via MOLNOVA_EXE or PATH")

    caps = plugin.probe_capabilities(work_dir=str(tmp_path))
    assert caps.get("available") is True
    assert SCENE_SCHEMA_V1 in caps.get("schemas", [])

    gro = _write_opv_blend_gro(tmp_path / "blend.gro")
    frame = parse_gro_frame(gro)
    sa = compute_sa_deletion_preview(frame, "CF", atoms_per_mol=5, delete_molecules=2, mode="z_top")
    state = ViewportSceneState(
        structure_path=str(gro),
        sa_preview=sa,
        dpi=600,
        background="transparent",
    )
    out_png = tmp_path / "figures_3d" / "opv_sa_600dpi.png"
    ok, detail = plugin.render_offscreen_image(
        work_dir=tmp_path,
        state=state,
        out_image=out_png,
        frame=frame,
        width=640,
        height=480,
        dpi=600,
        transparent=True,
    )
    assert ok is True, f"MolNova GPU render failed: {detail}"
    assert out_png.is_file() and out_png.stat().st_size > 2048

def test_native_canvas_modular_reexports_and_offscreen_render(qapp, tmp_path):
    """Verify NativeQt3DCanvas/LiveTrajectoryWatcher modularization and offscreen render."""
    import plugins.viewport as vp_pkg
    from plugins.viewport import native_canvas, viewport_dock

    assert viewport_dock.NativeQt3DCanvas is native_canvas.NativeQt3DCanvas
    assert viewport_dock.LiveTrajectoryWatcher is native_canvas.LiveTrajectoryWatcher
    assert vp_pkg.NativeQt3DCanvas is native_canvas.NativeQt3DCanvas
    assert vp_pkg.LiveTrajectoryWatcher is native_canvas.LiveTrajectoryWatcher

    gro = _write_opv_blend_gro(tmp_path / "blend_canvas.gro")
    frame = parse_gro_frame(gro)
    sa = compute_sa_deletion_preview(frame, "CF", atoms_per_mol=5, delete_molecules=2, mode="z_top")

    canvas = native_canvas.NativeQt3DCanvas()
    canvas.set_scene_data(frame, highlighted_atoms={1}, sa_preview=sa)
    canvas.yaw_deg = 15.0
    canvas.zoom = 2.0
    img = canvas.render_to_image(320, 240)
    assert not img.isNull()
    assert img.width() == 320 and img.height() == 240
    assert canvas.last_lod_stride == 1
    assert canvas.is_large_system is False

    canvas.reset_camera()
    assert canvas.yaw_deg == pytest.approx(-32.0)
    assert canvas.pitch_deg == pytest.approx(18.0)
    assert canvas.zoom == pytest.approx(1.0)
    assert canvas.pan_px == (0.0, 0.0)
    canvas.deleteLater()

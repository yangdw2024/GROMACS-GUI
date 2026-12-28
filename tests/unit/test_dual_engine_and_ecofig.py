# -*- coding: utf-8 -*-
"""Unit tests for dual-engine `MdEngineAdapter` (GROMACS | DynaMol), `telemetry.jsonl` tailer,
`ecofig.style.v1` plotting contract, and GUI engine switching.
"""

from __future__ import annotations

import json
import os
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


def test_dynamol_executable_validation_security_guard(tmp_path):
    from simulation.engine_adapter import validate_dynamol_executable_path

    work_dir = tmp_path / "work"
    work_dir.mkdir()
    ext_dir = tmp_path / "bin"
    ext_dir.mkdir()

    # Empty / missing
    ok, _ = validate_dynamol_executable_path("")
    assert not ok
    ok, _ = validate_dynamol_executable_path(str(ext_dir / "dynamol.exe"))
    assert not ok

    # Disallowed filename
    bad_exe = ext_dir / "cmd.exe"
    bad_exe.write_bytes(b"MZ" + b"\x00" * 64)
    ok, msg = validate_dynamol_executable_path(str(bad_exe))
    assert not ok and "不允许" in msg

    # Inside workspace (must be blocked)
    in_work = work_dir / "dynamol.exe"
    in_work.write_bytes(b"MZ" + b"\x00" * 64)
    ok, msg = validate_dynamol_executable_path(str(in_work), work_dir=str(work_dir))
    assert not ok and "安全拦截" in msg

    # Clean external binary (allowed)
    clean_exe = ext_dir / "dynamol.exe"
    clean_exe.write_bytes(b"MZ" + b"\x00" * 64)
    ok, msg = validate_dynamol_executable_path(str(clean_exe), work_dir=str(work_dir))
    assert ok and msg == "OK"


def test_md_engine_adapter_bundle_and_commands(tmp_path):
    from simulation.engine_adapter import ENGINE_DYNAMOL, MdEngineAdapter

    work_dir = tmp_path / "opv_run"
    work_dir.mkdir()
    (work_dir / "blend.gro").write_text("demo\n0\n1 1 1\n", encoding="utf-8")
    (work_dir / "system.top").write_text("[ system ]\ndemo\n", encoding="utf-8")
    (work_dir / "sa.mdp").write_text("integrator = md\n", encoding="utf-8")

    # Path traversal must fail closed
    with pytest.raises(ValueError):
        MdEngineAdapter.build_run_bundle_manifest(
            work_dir=work_dir,
            gro_file="../escape.gro",
            top_file="system.top",
            mdp_file="sa.mdp",
        )

    bundle_path = MdEngineAdapter.build_run_bundle_manifest(
        work_dir=work_dir,
        gro_file="blend.gro",
        top_file="system.top",
        mdp_file="sa.mdp",
        engine=ENGINE_DYNAMOL,
        stage="solvent_evaporation",
    )
    assert bundle_path.is_file()
    data = json.loads(bundle_path.read_text(encoding="utf-8"))
    assert data["schema"] == "dynamol.run_bundle.v1"
    assert data["engine"] == "dynamol"
    assert data["inputs"]["structure"] == "blend.gro"
    assert data["outputs"]["telemetry_jsonl"] == "outputs/telemetry.jsonl"

    run_cmd = MdEngineAdapter.build_dynamol_run_command(
        dynamol_exe="/opt/bin/dynamol",
        gro_file="blend.gro",
        top_file="system.top",
        mdp_file="sa.mdp",
        use_gpu=True,
    )
    assert run_cmd[:2] == ["/opt/bin/dynamol", "run"]
    assert "--device" in run_cmd and "cuda" in run_cmd
    assert "--telemetry-jsonl" in run_cmd

    evap_cmd = MdEngineAdapter.build_dynamol_evap_command(
        dynamol_exe="/opt/bin/dynamol",
        gro_file="blend.gro",
        top_file="system.top",
        mdp_file="sa.mdp",
        resname="CF",
        delete_per_loop=50,
        total_loops=10,
        mode="z_top",
        use_gpu=False,
    )
    assert "--evap-z" in evap_cmd and "top" in evap_cmd
    assert "--evap-resname" in evap_cmd and "CF" in evap_cmd
    assert "--device" in evap_cmd and "cpu" in evap_cmd


def test_telemetry_jsonl_incremental_tailer(tmp_path):
    from simulation.engine_adapter import TelemetryStreamTailer

    tpath = tmp_path / "outputs" / "telemetry.jsonl"
    tpath.parent.mkdir(parents=True)
    tailer = TelemetryStreamTailer(tpath)
    assert tailer.poll_new_samples() == []

    # Write 1 complete line + 1 partial line (without trailing newline)
    line1 = json.dumps({
        "step": 1000,
        "time_ps": 2.0,
        "temp_k": 300.2,
        "pot_kj": -12345.6,
        "ns_per_day": 145.7,
        "vram_mib": 1420,
        "evap_count": 50,
    })
    partial = '{"step": 2000, "time_ps": 4.0'
    tpath.write_text(line1 + "\n" + partial, encoding="utf-8")

    s1 = tailer.poll_new_samples()
    assert len(s1) == 1
    assert s1[0].step == 1000
    assert s1[0].evap_count == 50
    compact = s1[0].format_compact()
    assert "145.7 ns/day" in compact and "VRAM=1420 MiB" in compact and "evap=50" in compact

    # Finish flushing line 2
    with tpath.open("a", encoding="utf-8") as fh:
        fh.write(', "temp_k": 301.0, "evap_count": 100}\n')

    s2 = tailer.poll_new_samples()
    assert len(s2) == 1
    assert s2[0].step == 2000
    assert tailer.latest is not None and tailer.latest.evap_count == 100


def test_ecofig_style_v1_contract_and_palettes(tmp_path):
    from simulation.scientific_plotting import (
        JOURNAL_PRESETS,
        SCIENTIFIC_PALETTES,
        export_ecofig_style_v1,
    )

    assert "okabe_ito" in SCIENTIFIC_PALETTES
    assert "classic_br" in SCIENTIFIC_PALETTES
    for pre in ("acs_bold", "nature_clean", "transparent_pub", "cn_thesis"):
        assert pre in JOURNAL_PRESETS

    out_json = tmp_path / "ecofig_style.json"
    payload = export_ecofig_style_v1("okabe_ito", "acs_bold", dpi=600, output_path=str(out_json))
    assert payload["schema"] == "ecofig.style.v1"
    assert payload["palette"] == "okabe_ito"
    assert payload["preset"] == "acs_bold"
    assert payload["dpi"] == 600
    assert payload["colors"][0] == "#0072B2"
    assert out_json.is_file()


def test_md_tab_dynamol_in_situ_evap_dispatch(qapp, tmp_path):
    from gui.tabs.md_tab import MdTab

    work_dir = tmp_path / "sa_work"
    work_dir.mkdir()
    ext_bin = tmp_path / "ext_bin"
    ext_bin.mkdir()
    fake_dyn = ext_bin / "dynamol.exe"
    fake_dyn.write_bytes(b"MZ" + b"\x00" * 64)

    (work_dir / "blend.gro").write_text("demo\n0\n3 3 5\n", encoding="utf-8")
    (work_dir / "system.top").write_text("[ system ]\ndemo\n", encoding="utf-8")
    (work_dir / "sa.mdp").write_text("integrator = md\n", encoding="utf-8")

    dispatched = []
    tab = MdTab(
        get_work_dir=lambda: str(work_dir),
        get_engine_backend=lambda: "dynamol",
        get_dynamol_path=lambda: str(fake_dyn),
        get_sys_gpu_info=lambda: {"available": True},
    )
    tab.run_requested.connect(lambda cmd, wd, name: dispatched.append((cmd, wd, name)))
    tab.evap_gro_edit.setText("blend.gro")
    tab.evap_top_edit.setText("system.top")
    tab.evap_mdp_edit.setText("sa.mdp")
    tab.evap_resname.setText("CF")
    tab.evap_delete_num.setValue(25)
    tab.evap_loops.setValue(4)

    tab.run_evap_step()
    assert len(dispatched) == 1
    cmds, wd, title = dispatched[0]
    assert wd == str(work_dir)
    assert "DynaMol" in title
    assert cmds[0][0] == str(fake_dyn)
    assert "--evap-z" in cmds[0]
    assert (work_dir / "bundle.json").is_file()

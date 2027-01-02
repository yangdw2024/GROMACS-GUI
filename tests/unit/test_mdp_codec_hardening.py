# -*- coding: utf-8 -*-
"""Unit tests for MdpCodecMixin parsing, canonicalization, fault tolerance, and atomic I/O."""

import os
import sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "source"
if str(SOURCE) not in sys.path:
    sys.path.insert(0, str(SOURCE))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from gui.qt_compat import QApplication
from gui.dialogs.mdp_codec_mixin import _norm_mdp_key, _safe_mdp_float, _safe_mdp_int
from gui.dialogs.mdp_editor import MdpEditorDialog


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_parse_mdp_canonicalizes_keys_and_case_insensitive_combos(qapp):
    dlg = MdpEditorDialog()
    raw = (
        "Integrator = MD ; uppercase value\r\n"
        "coulombtype = pme\r\n"
        "pme-order = 6\r\n"
        "vdw_type = cut-off\r\n"
        "dispcorr = enerpres\r\n"
        "tcoupl = v-rescale\r\n"
        "tc_grps = System\r\n"
        "tau-t = 0.2\r\n"
        "ref-t = 310\r\n"
        "gen-vel = YES\r\n"
        "gen-temp = 310.5\r\n"
        "gen-seed = 42\r\n"
        "lincs-iter = 2\r\n"
        "lincs-order = 6\r\n"
        "annealing-npoints = 3\r\n"
        "annealing-time = 0 500 1000\r\n"
        "annealing-temp = 300 450 300\r\n"
    )
    dlg.parse_mdp(raw)

    assert dlg._updating is False
    assert dlg.integrator_combo.currentText().lower() == "md"
    assert dlg.coulombtype_combo.currentText().lower() == "pme"
    assert dlg.pme_order_spin.value() == 6
    assert dlg.vdw_type_combo.currentText().lower() == "cut-off"
    assert dlg.dispcorr_combo.currentText().lower() == "enerpres"
    assert dlg.tcoupl_combo.currentText().lower() == "v-rescale"
    assert dlg.tc_grps_edit.text() == "System"
    assert dlg.tau_t_edit.text() == "0.2"
    assert dlg.ref_t_edit.text() == "310"
    assert dlg.gen_vel_combo.currentText().lower() == "yes"
    assert dlg.gen_temp_spin.value() == pytest.approx(310.5)
    assert dlg.gen_seed_spin.value() == 42
    assert dlg.lincs_iter_spin.value() == 2
    assert dlg.lincs_order_spin.value() == 6
    assert dlg.annealing_npoints_spin.value() == 3
    assert dlg.annealing_time_edit.text() == "0 500 1000"
    assert dlg.annealing_temp_edit.text() == "300 450 300"
    dlg.close()


def test_parse_mdp_handles_scientific_notation_and_malformed_numbers_without_sticking(qapp):
    dlg = MdpEditorDialog()
    orig_dt = dlg.dt_spin.value()
    raw = (
        "nsteps = 1e5 ; valid scientific notation integer\n"
        "nstenergy = 5e3\n"
        "nstxout_compressed = 2.5e3\n"
        "dt = NaN\n"
        "rcoulomb = inf\n"
        "nstlog = not_a_number\n"
        "lincs_iter = 2.7\n"
    )
    dlg.parse_mdp(raw)

    assert dlg._updating is False
    assert dlg.nsteps_spin.value() == 100000
    assert dlg.nstenergy_spin.value() == 5000
    assert dlg.nstxtcout_spin.value() == 2500
    assert dlg.dt_spin.value() == pytest.approx(orig_dt)
    assert _norm_mdp_key("PME_Order") == "pme-order"
    assert _safe_mdp_int("1e5") == 100000
    assert _safe_mdp_int("2.7") is None
    assert _safe_mdp_float("NaN") is None
    assert _safe_mdp_float("inf") is None
    dlg.close()


def test_generate_and_parse_mdp_roundtrip(qapp):
    dlg = MdpEditorDialog()
    dlg.dt_spin.setValue(0.002)
    dlg.nsteps_spin.setValue(250000)
    dlg.rcoulomb_spin.setValue(1.2)
    dlg.rvdw_spin.setValue(1.2)
    dlg.tcoupl_combo.setCurrentText("V-rescale")
    dlg.tc_grps_edit.setText("Polymer Acceptor")
    dlg.tau_t_edit.setText("0.1 0.1")
    dlg.ref_t_edit.setText("300 300")
    generated = dlg.generate_mdp()

    dlg2 = MdpEditorDialog()
    dlg2.parse_mdp(generated)
    assert dlg2.dt_spin.value() == pytest.approx(0.002)
    assert dlg2.nsteps_spin.value() == 250000
    assert dlg2.rcoulomb_spin.value() == pytest.approx(1.2)
    assert dlg2.rvdw_spin.value() == pytest.approx(1.2)
    assert dlg2.tcoupl_combo.currentText().lower() == "v-rescale"
    assert dlg2.tc_grps_edit.text() == "Polymer Acceptor"
    assert dlg2.tau_t_edit.text() == "0.1 0.1"
    assert dlg2.ref_t_edit.text() == "300 300"
    dlg.close()
    dlg2.close()


def test_save_to_file_is_atomic_and_preserves_existing_file_on_error(qapp, tmp_path, monkeypatch):
    dlg = MdpEditorDialog()
    target = tmp_path / "md.mdp"
    target.write_text("; original mdp\nintegrator = steep\n", encoding="utf-8")

    # Happy path atomic write
    assert dlg.save_to_file(str(target)) is True
    saved = target.read_text(encoding="utf-8")
    assert "integrator =" in saved

    # Failure during replace must preserve existing content and leave no .tmp files
    target.write_text("; sentinel content\n", encoding="utf-8")

    def boom_replace(src, dst):
        raise OSError("simulated disk error")

    monkeypatch.setattr(os, "replace", boom_replace)
    assert dlg.save_to_file(str(target)) is False
    assert target.read_text(encoding="utf-8") == "; sentinel content\n"
    leftovers = list(tmp_path.glob(".mdp_*.tmp"))
    assert leftovers == []
    dlg.close()

# -*- coding: utf-8 -*-
"""Unit tests for ConfigStateService cross-language combo restore and i18n parity."""

import json
import re
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "source") not in sys.path:
    sys.path.insert(0, str(ROOT / "source"))

from gui.i18n import fill_box_type_combo, get_language, set_language, tr  # noqa: E402
from gui.qt_compat import QApplication, QComboBox  # noqa: E402
from gui.services.config_state_service import (  # noqa: E402
    ConfigStateService,
    _select_box_type_combo,
    _select_size_mode_combo,
)

CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def _ensure_qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication(["pytest"])
    return app


def test_box_type_and_size_mode_restore_across_languages():
    """Saved zh/en box_type and size_mode values restore cleanly in the opposite language."""
    _ensure_qapp()
    prev_lang = get_language()
    try:
        # Build English combos
        set_language("en")
        box_combo = QComboBox()
        fill_box_type_combo(box_combo, lang="en")
        mode_combo = QComboBox()
        mode_combo.addItem(tr("md_box_opt_margin", lang="en"), "margin")
        mode_combo.addItem(tr("md_box_opt_dims", lang="en"), "box")

        # Load legacy Chinese strings into English combos
        assert _select_box_type_combo(box_combo, "dodecahedron (十二面体)")
        assert box_combo.currentText().startswith("dodecahedron")
        assert _select_size_mode_combo(mode_combo, "按边长 (-box)")
        assert mode_combo.currentData() == "box"

        # Switch to Chinese combos and load English / canonical values
        set_language("zh")
        fill_box_type_combo(box_combo, lang="zh")
        mode_combo.setItemText(0, tr("md_box_opt_margin", lang="zh"))
        mode_combo.setItemText(1, tr("md_box_opt_dims", lang="zh"))

        assert _select_box_type_combo(box_combo, "octahedron (Octahedron)")
        assert box_combo.currentText().startswith("octahedron")
        assert _select_size_mode_combo(mode_combo, "margin")
        assert mode_combo.currentData() == "margin"
        assert _select_size_mode_combo(mode_combo, "By Dimensions (-box)")
        assert mode_combo.currentData() == "box"
    finally:
        set_language(prev_lang)


def test_config_state_service_english_logs_and_canonical_size_mode(tmp_path):
    """ConfigStateService emits zero-CJK logs in English mode and saves canonical size_mode."""
    _ensure_qapp()
    prev_lang = get_language()
    cfg_path = tmp_path / "workspace_cfg.json"

    class _DummySpin:
        def __init__(self, val):
            self._v = val

        def value(self):
            return self._v

        def setValue(self, v):
            self._v = v

        def setEnabled(self, _):
            pass

    class _DummyCheck:
        def __init__(self, val=False):
            self._v = val

        def isChecked(self):
            return self._v

        def setChecked(self, v):
            self._v = v

        def setEnabled(self, _):
            pass

    class _DummyEdit:
        def __init__(self, txt=""):
            self._t = txt

        def text(self):
            return self._t

        def setText(self, t):
            self._t = t

    class _DummyConfig:
        def get(self, _k, default=None):
            return default

    try:
        set_language("en")
        box_combo = QComboBox()
        fill_box_type_combo(box_combo, lang="en")
        box_combo.setCurrentIndex(2)  # dodecahedron

        mode_combo = QComboBox()
        mode_combo.addItem(tr("md_box_opt_margin", lang="en"), "margin")
        mode_combo.addItem(tr("md_box_opt_dims", lang="en"), "box")
        mode_combo.setCurrentIndex(1)  # box

        plain_combo = QComboBox()
        plain_combo.addItems(["auto", "amber99sb-ildn", "tip3p"])

        logs = []

        class _DummyGui:
            config = _DummyConfig()
            sys_memory_gb = 16.0
            sys_gpu_info = {"available": False}
            gmx_path = ""
            cfg_mem_limit = _DummyCheck(False)
            cfg_mem_value = _DummySpin(8.0)
            cfg_gpu = _DummyCheck(False)
            cfg_gpu_id = QComboBox()
            cfg_gpu_auto = _DummyCheck(True)
            cfg_nt = _DummySpin(4)
            path_edit = _DummyEdit(str(tmp_path))
            md_box_type = box_combo
            md_box_size_mode = mode_combo
            md_box_size = _DummySpin(1.0)
            md_box_a = _DummySpin(5.0)
            md_box_x = _DummySpin(2.0)
            md_box_y = _DummySpin(2.0)
            md_box_z = _DummySpin(2.0)
            md_angle_alpha = _DummySpin(90.0)
            md_angle_beta = _DummySpin(90.0)
            md_angle_gamma = _DummySpin(90.0)
            md_ff = plain_combo
            md_water = plain_combo
            md_ion_conc = _DummySpin(0.15)
            md_temp = _DummySpin(300.0)
            md_pressure = _DummySpin(1.0)
            md_dt = _DummySpin(0.002)
            md_nsteps = _DummySpin(50000)
            md_engine = plain_combo
            md_nt = _DummySpin(4)
            md_maxwarn = _DummySpin(0)
            md_pdb = _DummyEdit("")
            use_existing_top = _DummyCheck(False)
            se_gro_edit = _DummyEdit("input.gro")
            se_top_edit = _DummyEdit("topol.top")
            skip_editconf = _DummyCheck(False)
            skip_solvate = _DummyCheck(False)
            skip_genion = _DummyCheck(False)
            md_step_btns = {}

            def _get_work_dir(self):
                return str(tmp_path)

            def add_log(self, msg, level="info"):
                logs.append((msg, level))

            def _on_box_type_changed(self, _):
                pass

            def _on_use_existing_toggled(self, _):
                pass

            def _update_skip_steps_visibility(self):
                pass

            def set_language(self, lang):
                set_language(lang)

        gui = _DummyGui()
        svc = ConfigStateService(gui)

        svc.load_persistent_config()
        assert logs and not CJK_RE.search(logs[-1][0]), logs[-1][0]

        with patch(
            "gui.services.config_state_service.QFileDialog.getSaveFileName",
            return_value=(str(cfg_path), ""),
        ):
            svc.save_config()

        assert cfg_path.exists()
        saved = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert saved["global"]["size_mode"] == "box"
        assert saved["language"] == "en"
        assert not CJK_RE.search(logs[-1][0]), logs[-1][0]

        # Reset combos and reload from saved config
        box_combo.setCurrentIndex(0)
        mode_combo.setCurrentIndex(0)
        with patch(
            "gui.services.config_state_service.QFileDialog.getOpenFileName",
            return_value=(str(cfg_path), ""),
        ):
            svc.load_config()

        assert box_combo.currentText().startswith("dodecahedron")
        assert mode_combo.currentData() == "box"
        assert not CJK_RE.search(logs[-1][0]), logs[-1][0]
    finally:
        set_language(prev_lang)

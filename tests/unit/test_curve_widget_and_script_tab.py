# -*- coding: utf-8 -*-
"""Headless unit tests for CurveWidget and ScriptTab hardening."""

import json
import math
import os
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "source"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from gui.dialogs.simulation_monitor import SimulationMonitorDialog  # noqa: E402
from gui.i18n import get_language, set_language, tr  # noqa: E402
from gui.qt_compat import QApplication, QDialog, QImage  # noqa: E402
from gui.tabs.script_tab import ScriptTab  # noqa: E402
from gui.widgets.curve_widget import CurveWidget  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def test_curve_widget_rejects_non_finite_and_renders_large_constant_values(qapp):
    widget = CurveWidget(y_label="Temperature (K)")
    widget.resize(400, 240)

    # Reject NaN, inf, bool, and non-numeric inputs without poisoning state
    assert widget.add_point(0.0, float("nan")) is False
    assert widget.add_point(float("inf"), 300.0) is False
    assert widget.add_point(1.0, float("-inf")) is False
    assert widget.add_point("bad", 300.0) is False
    assert widget.add_point(True, 300.0) is False
    assert widget.add_point(1.0, False) is False
    assert widget.get_last_value() is None

    # Huge equal values where val + 1.0 == val must not trigger ZeroDivisionError
    huge = 1e18
    assert widget.add_point(huge, huge) is True
    assert widget.add_point(huge, huge) is True
    assert widget.get_last_value() == huge
    assert math.isfinite(widget._min_y) and math.isfinite(widget._max_y)
    assert widget._max_y > widget._min_y

    img = QImage(400, 240, QImage.Format_ARGB32)
    widget.render(img)

    widget.set_y_label("Potential Energy (kJ/mol)")
    assert widget._y_label == "Potential Energy (kJ/mol)"
    widget.clear()
    assert widget.get_last_value() is None
    widget.render(img)


def test_curve_widget_batch_ingestion_rolling_cap_and_single_repaint(qapp):
    widget = CurveWidget(y_label="Temperature (K)", max_points=50)
    widget.resize(360, 200)

    batch = [(float(i), 300.0 + i * 0.1) for i in range(80)]
    batch.extend([(81.0, float("nan")), (True, 310.0), ("bad",), (82.0, "oops")])

    with patch.object(widget, "update", wraps=widget.update) as mock_update:
        added = widget.add_points(batch)

    assert added == 80
    assert len(widget._data) == 50
    assert widget._data[0][0] == pytest.approx(30.0)
    assert widget.get_last_value() == pytest.approx(307.9)
    assert mock_update.call_count == 1

    # Polyline paint path renders cleanly
    img = QImage(360, 200, QImage.Format_ARGB32)
    widget.render(img)


def test_simulation_monitor_uses_batch_curve_updates(qapp, tmp_path):
    dlg = SimulationMonitorDialog(work_dir=str(tmp_path), gmx_exe="")
    try:
        times = [float(i) for i in range(100)]
        temps = [300.0 + 0.05 * i for i in range(100)]
        with patch.object(dlg.curve_temp, "update", wraps=dlg.curve_temp.update) as mock_upd:
            dlg._on_data_received({"time": times, "Temperature": temps})
        assert mock_upd.call_count == 1
        assert len(dlg.curve_temp._data) == 100
        assert dlg.curve_temp.get_last_value() == pytest.approx(304.95)
    finally:
        dlg.close()


def test_script_tab_english_apply_custom_template_and_reload_order(qapp, tmp_path):
    prev_lang = get_language()
    try:
        set_language("en")
        tab = ScriptTab(get_work_dir=lambda: str(tmp_path), get_gmx_path=lambda: "gmx")
        tab.retranslate_ui("en")

        # Select PowerShell first, then apply custom template storing canonical "Shell 命令"
        tab.script_type.setCurrentIndex(0)
        assert tab.script_type.currentData() == "PowerShell (.ps1)"
        tab.apply_custom_template({"name": "MyShell", "type": "Shell 命令", "content": "echo ok"})
        assert tab.script_type.currentData() == "Shell 命令"
        assert tab.script_edit.toPlainText() == "echo ok"

        # Malformed + valid entries in templates.json; reloaded buttons must sit before Manage button
        tmpl_file = tmp_path / "templates.json"
        tmpl_file.write_text(
            json.dumps(
                [
                    "not-a-dict",
                    {"name": "", "type": "Shell 命令", "content": "skip"},
                    {"name": "OPV-Custom", "type": "Shell 命令", "content": "echo custom"},
                ],
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        logs = []
        tab.log_requested.connect(lambda m, lvl: logs.append((m, lvl)))
        with (
            patch.object(tab, "_templates_json_path", return_value=str(tmpl_file)),
            patch("gui.tabs.script_tab.exec_dialog", return_value=QDialog.Accepted),
        ):
            tab.manage_templates()

        assert len(tab.custom_tmpl_btns) == 1
        assert tab.custom_tmpl_btns[0].text() == "OPV-Custom"
        custom_idx = tab.tmpl_row3.indexOf(tab.custom_tmpl_btns[0])
        manage_idx = tab.tmpl_row3.indexOf(tab.tmpl_btn_manage)
        assert 0 <= custom_idx < manage_idx
        assert any(msg == tr("script_log_tmpl_updated", lang="en") and lvl == "success" for msg, lvl in logs)
    finally:
        set_language(prev_lang)


def test_script_tab_posix_dispatch_and_localized_errors(qapp, tmp_path):
    prev_lang = get_language()
    try:
        set_language("en")
        tab = ScriptTab(get_work_dir=lambda: str(tmp_path), get_gmx_path=lambda: "gmx")
        tab.retranslate_ui("en")

        cmds = []
        logs = []
        tab.run_requested.connect(lambda c, w, s: cmds.append((c, w, s)))
        tab.log_requested.connect(lambda m, lvl: logs.append((m, lvl)))

        # Empty script emits localized English error
        tab.script_edit.clear()
        tab.run_script()
        assert len(cmds) == 0
        assert any(msg == tr("script_err_empty", lang="en") and lvl == "error" for msg, lvl in logs)

        # POSIX shell dispatch uses /bin/sh -c and localized step_name
        tab.script_type.setCurrentIndex(2)
        tab.script_edit.setPlainText("gmx --version")
        with patch("gui.tabs.script_tab.os.name", "posix"):
            tab.run_script()
        assert len(cmds) == 1
        assert cmds[0][0] == [["/bin/sh", "-c", "gmx --version"]]
        assert cmds[0][2] == tr("script_step_name", lang="en")
    finally:
        set_language(prev_lang)

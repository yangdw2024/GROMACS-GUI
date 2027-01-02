#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for SimulationMonitorDialog i18n and runtime data handling."""

import re
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

SOURCE_DIR = Path(__file__).resolve().parents[2] / "source"
if str(SOURCE_DIR) not in sys.path:
    sys.path.insert(0, str(SOURCE_DIR))

from gui.dialogs.simulation_monitor import SimulationMonitorDialog
from gui.i18n import get_language, set_language
from gui.qt_compat import QApplication, QGroupBox, QLabel, QPushButton

CJK_RE = re.compile(r"[\u4e00-\u9fff]")


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def _collect_dialog_texts(dlg: SimulationMonitorDialog) -> list[str]:
    texts = [dlg.windowTitle()]
    for grp in dlg.findChildren(QGroupBox):
        texts.append(grp.title())
    for lbl in dlg.findChildren(QLabel):
        texts.append(lbl.text())
    for btn in dlg.findChildren(QPushButton):
        texts.append(btn.text())
    for curve in (dlg.curve_temp, dlg.curve_press, dlg.curve_pot, dlg.curve_total):
        y_label = getattr(curve, "y_label", getattr(curve, "_y_label", ""))
        if y_label:
            texts.append(str(y_label))
    return texts


def test_simulation_monitor_english_zero_cjk_and_runtime_flow(qapp, tmp_path):
    prev_lang = get_language()
    try:
        set_language("en")
        dlg = SimulationMonitorDialog(work_dir=str(tmp_path), gmx_exe="")
        try:
            # 1. All visible static widgets & curve labels have zero CJK in English mode
            texts = _collect_dialog_texts(dlg)
            cjk_hits = [t for t in texts if CJK_RE.search(t)]
            assert not cjk_hits, f"Unexpected CJK in English SimulationMonitorDialog: {cjk_hits}"
            assert dlg.windowTitle() == "Real-Time Simulation Monitor"

            # 2. load_edr logs in English
            edr_file = tmp_path / "md.edr"
            edr_file.write_bytes(b"")
            dlg.load_edr(str(edr_file))
            assert dlg.edr_edit.text() == str(edr_file)
            assert "Loaded EDR file:" in dlg.log_edit.toPlainText()
            assert not CJK_RE.search(dlg.log_edit.toPlainText())

            # 3. _on_data_received updates value labels in English
            dlg._on_data_received(
                {
                    "time": [0.0, 1.0],
                    "Temperature": [298.5, 300.125],
                    "Pressure": [1.0, 1.050],
                    "Potential": [-12000.0, -12345.678],
                    "Total Energy": [-9000.0, -9123.456],
                }
            )
            assert dlg.lbl_temp.text() == "Temperature: 300.125 K"
            assert dlg.lbl_press.text() == "Pressure: 1.050 bar"
            assert dlg.lbl_pot.text() == "Potential Energy: -12345.678 kJ/mol"
            assert dlg.lbl_total.text() == "Total Energy: -9123.456 kJ/mol"

            # 3b. CurveWidget repaints cleanly with data and empty states
            dlg.curve_temp.resize(300, 180)
            dlg.curve_temp.grab()

            # 4. _on_clear resets labels and logs in English
            dlg._on_clear()
            assert dlg.lbl_temp.text() == "Temperature: -- K"
            assert dlg.lbl_press.text() == "Pressure: -- bar"
            assert dlg.lbl_pot.text() == "Potential Energy: -- kJ/mol"
            assert dlg.lbl_total.text() == "Total Energy: -- kJ/mol"
            assert "Data cleared" in dlg.log_edit.toPlainText()
            assert not CJK_RE.search(dlg.log_edit.toPlainText())
        finally:
            dlg.close()
    finally:
        set_language(prev_lang)


def test_simulation_monitor_start_validation_warnings_localized(qapp, tmp_path):
    prev_lang = get_language()
    try:
        set_language("en")
        dlg = SimulationMonitorDialog(work_dir=str(tmp_path), gmx_exe="")
        try:
            with patch("gui.dialogs.simulation_monitor.QMessageBox.warning") as mock_warn:
                dlg._on_start()
                mock_warn.assert_called_once()
                _, title, msg = mock_warn.call_args.args
                assert title == "Notice"
                assert "select an EDR file" in msg
                assert not CJK_RE.search(title + msg)

            dlg._edr_path = str(tmp_path / "missing.edr")
            with patch("gui.dialogs.simulation_monitor.QMessageBox.warning") as mock_warn:
                dlg._on_start()
                mock_warn.assert_called_once()
                _, title, msg = mock_warn.call_args.args
                assert title == "Notice"
                assert "does not exist" in msg
                assert not CJK_RE.search(title + msg)
        finally:
            dlg.close()
    finally:
        set_language(prev_lang)


def test_simulation_monitor_chinese_mode_parity(qapp, tmp_path):
    prev_lang = get_language()
    try:
        set_language("zh")
        dlg = SimulationMonitorDialog(work_dir=str(tmp_path), gmx_exe="")
        try:
            assert dlg.windowTitle() == "实时模拟监控面板"
            assert dlg.btn_start.text() == "开始监控"
            assert dlg.lbl_temp.text() == "温度: -- K"
            dlg._on_data_received(
                {
                    "time": [0.0],
                    "Temperature": [300.0],
                    "Pressure": [1.0],
                    "Potential": [-100.5],
                    "Total Energy": [-50.25],
                }
            )
            assert dlg.lbl_temp.text() == "温度: 300.000 K"
            assert dlg.lbl_total.text() == "总能量: -50.250 kJ/mol"
            dlg._on_clear()
            assert "已清空数据" in dlg.log_edit.toPlainText()
        finally:
            dlg.close()
    finally:
        set_language(prev_lang)


def test_simulation_monitor_filters_non_finite_and_malformed_data(qapp, tmp_path):
    prev_lang = get_language()
    try:
        set_language("en")
        dlg = SimulationMonitorDialog(work_dir=str(tmp_path), gmx_exe="")
        try:
            # Non-dict or malformed payloads must be safely ignored
            dlg._on_data_received(None)
            dlg._on_data_received("bad-payload")
            dlg._on_data_received({"time": "not-a-list"})

            dlg._on_data_received(
                {
                    "time": [0.0, float("nan"), 1.0, float("inf")],
                    "Temperature": [299.5, 350.0, float("nan"), 400.0],
                    "Pressure": [1.0, 2.0, float("inf"), 3.0],
                    "Potential": [-500.0, -600.0, "bad", -700.0],
                    "Total Energy": [-400.0, -450.0, True, -500.0],
                }
            )
            assert dlg.curve_temp.get_last_value() == pytest.approx(299.5)
            assert dlg.curve_press.get_last_value() == pytest.approx(1.0)
            assert dlg.curve_pot.get_last_value() == pytest.approx(-500.0)
            assert dlg.curve_total.get_last_value() == pytest.approx(-400.0)
            assert dlg.lbl_temp.text() == "Temperature: 299.500 K"
        finally:
            dlg.close()
    finally:
        set_language(prev_lang)


def test_simulation_monitor_thread_lifecycle_and_load_edr_guards(qapp, tmp_path):
    dlg = SimulationMonitorDialog(work_dir=str(tmp_path), gmx_exe="")
    try:
        # Whitespace/empty load_edr should be ignored without clobbering existing path
        edr_file = tmp_path / "prod.edr"
        edr_file.write_bytes(b"")
        dlg.load_edr(f"  {edr_file}  ")
        assert dlg._edr_path == str(edr_file)
        dlg.load_edr("   ")
        assert dlg._edr_path == str(edr_file)

        # Re-entrant _on_start while thread is running must be a no-op
        fake_thread = MagicMock()
        fake_thread.isRunning.return_value = True
        dlg._extract_thread = fake_thread
        dlg._set_monitoring_active(True)
        dlg._on_start()
        fake_thread.start.assert_not_called()

        # Worker finished signal restores idle UI controls
        dlg._on_thread_finished()
        assert dlg.btn_start.isEnabled() is True
        assert dlg.btn_stop.isEnabled() is False
        assert dlg.btn_browse.isEnabled() is True
        assert dlg.interval_spin.isEnabled() is True

        # closeEvent stops running thread cleanly
        dlg.close()
        fake_thread.stop.assert_called_once()
        fake_thread.wait.assert_called_once_with(3000)
    finally:
        dlg._extract_thread = None
        dlg.close()

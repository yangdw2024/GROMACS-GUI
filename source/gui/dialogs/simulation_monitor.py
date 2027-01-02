#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
实时模拟监控面板
"""

from datetime import datetime
import math
import os

from gui.qt_compat import Qt
from gui.qt_compat import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QGroupBox,
    QSpinBox, QScrollArea, QFileDialog, QGridLayout, QMessageBox, QPlainTextEdit,
    QDialog, QSplitter
)


from gui.qt_compat import QFont, QColor


from gui.widgets.curve_widget import CurveWidget


from gui.i18n import tr
from gui.workers.data_extractor import DataExtractorThread


def _as_finite_float(value):
    """Return a finite float or None for non-numeric / NaN / inf / bool values."""
    if isinstance(value, bool):
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) else None


# =============================================================================
# 实时模拟监控面板
# =============================================================================
class SimulationMonitorDialog(QDialog):
    def __init__(self, parent=None, work_dir="", gmx_exe=""):
        super().__init__(parent)
        self.setWindowTitle(tr("mon_title"))
        self.resize(900, 700)
        self._work_dir = work_dir
        self._edr_path = ""
        self._gmx_exe = gmx_exe
        self._extract_thread = None
        self._create_ui()

    def _create_ui(self):
        main_layout = QVBoxLayout(self)

        top_group = QGroupBox(tr("mon_grp_controls"))
        top_layout = QHBoxLayout(top_group)

        edr_label = QLabel(tr("mon_lbl_edr"))
        self.edr_edit = QLineEdit()
        self.edr_edit.setReadOnly(True)
        self.btn_browse = QPushButton(tr("mon_btn_browse"))
        self.btn_browse.clicked.connect(self._browse_edr)

        interval_label = QLabel(tr("mon_lbl_interval"))
        self.interval_spin = QSpinBox()
        self.interval_spin.setRange(1, 60)
        self.interval_spin.setValue(5)

        self.btn_start = QPushButton(tr("mon_btn_start"))
        self.btn_start.clicked.connect(self._on_start)
        self.btn_stop = QPushButton(tr("mon_btn_stop"))
        self.btn_stop.clicked.connect(self._on_stop)
        self.btn_stop.setEnabled(False)
        self.btn_clear = QPushButton(tr("mon_btn_clear"))
        self.btn_clear.clicked.connect(self._on_clear)

        top_layout.addWidget(edr_label)
        top_layout.addWidget(self.edr_edit, 1)
        top_layout.addWidget(self.btn_browse)
        top_layout.addSpacing(20)
        top_layout.addWidget(interval_label)
        top_layout.addWidget(self.interval_spin)
        top_layout.addSpacing(20)
        top_layout.addWidget(self.btn_start)
        top_layout.addWidget(self.btn_stop)
        top_layout.addWidget(self.btn_clear)

        main_layout.addWidget(top_group)

        curves_group = QGroupBox(tr("mon_grp_curves"))
        curves_layout = QVBoxLayout(curves_group)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_content = QWidget()
        scroll_layout = QVBoxLayout(scroll_content)
        scroll_layout.setSpacing(10)

        self.curve_temp = CurveWidget(y_label=tr("mon_curve_temp"), color=QColor(220, 50, 50))
        self.curve_press = CurveWidget(y_label=tr("mon_curve_press"), color=QColor(50, 100, 220))
        self.curve_pot = CurveWidget(y_label=tr("mon_curve_pot"), color=QColor(50, 180, 70))
        self.curve_total = CurveWidget(y_label=tr("mon_curve_total"), color=QColor(150, 50, 200))

        scroll_layout.addWidget(self.curve_temp)
        scroll_layout.addWidget(self.curve_press)
        scroll_layout.addWidget(self.curve_pot)
        scroll_layout.addWidget(self.curve_total)

        scroll_area.setWidget(scroll_content)
        curves_layout.addWidget(scroll_area)

        splitter = QSplitter(Qt.Vertical)
        splitter.addWidget(curves_group)

        bottom_box = QWidget()
        bottom_layout = QVBoxLayout(bottom_box)
        bottom_layout.setContentsMargins(0, 0, 0, 0)

        values_group = QGroupBox(tr("mon_grp_values"))
        values_layout = QGridLayout(values_group)

        self.lbl_temp = QLabel(tr("mon_val_temp_empty"))
        self.lbl_temp.setStyleSheet("color: #dc3232; font-weight: bold; font-size: 13px;")
        self.lbl_press = QLabel(tr("mon_val_press_empty"))
        self.lbl_press.setStyleSheet("color: #3264dc; font-weight: bold; font-size: 13px;")
        self.lbl_pot = QLabel(tr("mon_val_pot_empty"))
        self.lbl_pot.setStyleSheet("color: #32b446; font-weight: bold; font-size: 13px;")
        self.lbl_total = QLabel(tr("mon_val_total_empty"))
        self.lbl_total.setStyleSheet("color: #9632c8; font-weight: bold; font-size: 13px;")

        values_layout.addWidget(self.lbl_temp, 0, 0)
        values_layout.addWidget(self.lbl_press, 0, 1)
        values_layout.addWidget(self.lbl_pot, 1, 0)
        values_layout.addWidget(self.lbl_total, 1, 1)

        bottom_layout.addWidget(values_group)

        log_group = QGroupBox(tr("mon_grp_log"))
        log_layout = QVBoxLayout(log_group)
        self.log_edit = QPlainTextEdit()
        self.log_edit.setReadOnly(True)
        self.log_edit.setMaximumBlockCount(500)
        self.log_edit.setFont(QFont("Consolas", 9))
        log_layout.addWidget(self.log_edit)
        log_group.setMinimumHeight(80)
        bottom_layout.addWidget(log_group, 1)

        splitter.addWidget(bottom_box)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 1)
        main_layout.addWidget(splitter, 1)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        self.btn_close = QPushButton(tr("mon_btn_close"))
        self.btn_close.clicked.connect(self.reject)
        btn_layout.addWidget(self.btn_close)
        main_layout.addLayout(btn_layout)

    def _set_monitoring_active(self, active: bool) -> None:
        self.btn_start.setEnabled(not active)
        self.btn_stop.setEnabled(active)
        self.btn_browse.setEnabled(not active)
        self.interval_spin.setEnabled(not active)

    def _stop_extract_thread(self) -> None:
        if self._extract_thread and self._extract_thread.isRunning():
            self._extract_thread.stop()
            self._extract_thread.wait(3000)

    def _on_thread_finished(self) -> None:
        self._set_monitoring_active(False)

    def _browse_edr(self):
        start_dir = self._work_dir if self._work_dir else os.getcwd()
        filepath, _ = QFileDialog.getOpenFileName(
            self,
            tr("mon_dlg_select_edr"),
            start_dir,
            tr("mon_dlg_edr_filter"),
        )
        if filepath:
            self.load_edr(filepath)

    def load_edr(self, filepath):
        clean_path = str(filepath or "").strip()
        if not clean_path:
            return
        self._edr_path = clean_path
        self.edr_edit.setText(clean_path)
        self._append_log(tr("mon_log_loaded").format(path=clean_path))

    def _on_start(self):
        if self._extract_thread and self._extract_thread.isRunning():
            return
        if not self._edr_path:
            QMessageBox.warning(self, tr("mon_warn_title"), tr("mon_warn_no_edr"))
            return
        if not os.path.isfile(self._edr_path):
            QMessageBox.warning(self, tr("mon_warn_title"), tr("mon_warn_edr_missing"))
            return

        interval = self.interval_spin.value()

        if self._extract_thread is None:
            self._extract_thread = DataExtractorThread(self)
            self._extract_thread.data_signal.connect(self._on_data_received)
            self._extract_thread.error_signal.connect(self._on_error)
            self._extract_thread.log_signal.connect(self._append_log)
            self._extract_thread.finished.connect(self._on_thread_finished)

        self._extract_thread.set_gmx_exe(self._gmx_exe)
        self._extract_thread.set_edr_path(self._edr_path, self._work_dir)
        self._extract_thread.set_interval(interval)
        self._extract_thread.reset()
        self._extract_thread.start()

        self._set_monitoring_active(True)
        gmx_name = os.path.basename(self._gmx_exe) if self._gmx_exe else tr("mon_gmx_unset")
        self._append_log(tr("mon_log_started").format(gmx=gmx_name))

    def _on_stop(self):
        self._stop_extract_thread()
        self._set_monitoring_active(False)
        self._append_log(tr("mon_log_stopped"))

    def _on_clear(self):
        self.curve_temp.clear()
        self.curve_press.clear()
        self.curve_pot.clear()
        self.curve_total.clear()
        self.lbl_temp.setText(tr("mon_val_temp_empty"))
        self.lbl_press.setText(tr("mon_val_press_empty"))
        self.lbl_pot.setText(tr("mon_val_pot_empty"))
        self.lbl_total.setText(tr("mon_val_total_empty"))
        if self._extract_thread:
            self._extract_thread.reset()
        self._append_log(tr("mon_log_cleared"))

    def _on_data_received(self, data):
        if not isinstance(data, dict):
            return
        times = data.get("time", [])
        if not isinstance(times, (list, tuple)) or not times:
            return

        series_map = (
            ("Temperature", self.curve_temp),
            ("Pressure", self.curve_press),
            ("Potential", self.curve_pot),
            ("Total Energy", self.curve_total),
        )
        valid_times = [
            (i, t_val)
            for i, raw_t in enumerate(times)
            if (t_val := _as_finite_float(raw_t)) is not None
        ]
        if not valid_times:
            return

        for key, curve in series_map:
            vals = data.get(key, [])
            if not isinstance(vals, (list, tuple)) or not vals:
                continue
            batch = []
            for i, t_val in valid_times:
                if i < len(vals):
                    y_val = _as_finite_float(vals[i])
                    if y_val is not None:
                        batch.append((t_val, y_val))
            if batch:
                curve.add_points(batch)

        last_temp = self.curve_temp.get_last_value()
        last_press = self.curve_press.get_last_value()
        last_pot = self.curve_pot.get_last_value()
        last_total = self.curve_total.get_last_value()

        if last_temp is not None:
            self.lbl_temp.setText(tr("mon_val_temp_fmt").format(val=last_temp))
        if last_press is not None:
            self.lbl_press.setText(tr("mon_val_press_fmt").format(val=last_press))
        if last_pot is not None:
            self.lbl_pot.setText(tr("mon_val_pot_fmt").format(val=last_pot))
        if last_total is not None:
            self.lbl_total.setText(tr("mon_val_total_fmt").format(val=last_total))

    def _on_error(self, msg):
        self._append_log(f"[ERROR] {msg}")

    def _append_log(self, msg):
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_edit.appendPlainText(f"[{timestamp}] {msg}")
        scrollbar = self.log_edit.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def reject(self):
        self._stop_extract_thread()
        super().reject()

    def closeEvent(self, event):
        self._stop_extract_thread()
        super().closeEvent(event)

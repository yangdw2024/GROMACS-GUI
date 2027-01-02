# -*- coding: utf-8 -*-
"""Publication-grade XVG plotting, config persistence, and i18n mixin for AnalysisTab."""

import glob
import math
import os

from gui.qt_compat import (
    QMessageBox
)

from core.io_safety import resolve_within_dir
from simulation.scientific_plotting import (
    list_scientific_palettes,
    list_journal_presets,
    render_publication_xvg_figure,
)
from gui.i18n import tr
from gui.i18n_bind import retranslate_tree



def _safe_float(val):
    if isinstance(val, bool) or val is None:
        return None
    try:
        num = float(val)
    except (TypeError, ValueError):
        return None
    return num if math.isfinite(num) else None


def _safe_int(val):
    if isinstance(val, bool) or val is None:
        return None
    try:
        return int(val)
    except (TypeError, ValueError):
        return None


class AnalysisPlottingStateMixin:
    def generate_plot(self):
        wd = self._get_work_dir()
        if not wd:
            self.log_requested.emit(tr("ana_err_no_workdir"), "error")
            return

        try:
            import matplotlib
            matplotlib.use('Agg')
        except ImportError:
            QMessageBox.warning(self, tr("ana_warn_title"), tr("ana_plot_warn_no_mpl"))
            return

        xvg_file = self.plot_input.text().strip()
        xvg_candidate = (
            xvg_file if (xvg_file and os.path.isabs(xvg_file)) else os.path.join(wd, xvg_file)
        )
        if not xvg_file or not os.path.exists(xvg_candidate):
            xvg_files = glob.glob(os.path.join(wd, "*.xvg"))
            if not xvg_files:
                QMessageBox.warning(self, tr("ana_warn_title"), tr("ana_plot_warn_no_xvg"))
                return
            xvg_file = os.path.basename(xvg_files[0])
            self.plot_input.setText(xvg_file)

        plot_type = self.plot_type.currentData() or self.plot_type.currentText()
        xlabel = self.plot_xlabel.text().strip()
        ylabel = self.plot_ylabel.text().strip()
        title = self.plot_title.text().strip()
        output = self.plot_output.text().strip() or "plot.png"
        dpi = self.plot_dpi.value()
        palette_key = self.plot_palette.currentData() or "opv_binary"
        preset_key = self.plot_journal.currentData() or "origin_box"
        show_grid = self.plot_grid_cb.isChecked()
        export_vector = self.plot_vector_cb.isChecked()

        try:
            xvg_abs = str(resolve_within_dir(wd, xvg_file))
            output_path = str(resolve_within_dir(wd, output))
        except ValueError as exc:
            self.log_requested.emit(tr("ana_plot_err_path").format(err=exc), "error")
            return

        try:
            saved_paths = render_publication_xvg_figure(
                xvg_path=xvg_abs,
                output_path=output_path,
                plot_type=str(plot_type),
                xlabel=xlabel,
                ylabel=ylabel,
                title=title,
                palette_key=str(palette_key),
                preset_key=str(preset_key),
                dpi=dpi,
                show_grid=show_grid,
                export_vector=export_vector,
            )
            files_summary = ", ".join(os.path.basename(p) for p in saved_paths)
            self.log_requested.emit(
                tr("ana_plot_done").format(files=files_summary, dpi=dpi),
                "success",
            )
        except ValueError:
            QMessageBox.warning(self, tr("ana_warn_title"), tr("ana_plot_warn_no_data"))
        except Exception as e:
            self.log_requested.emit(tr("ana_plot_fail").format(err=str(e)), "error")

    def set_running_state(self, running: bool):
        for w in self.analysis_widgets.values():
            w["run_btn"].setEnabled(not running)
        self.file_check_btn.setEnabled(not running)
        self.file_status_btn.setEnabled(not running)
        self.plot_run_btn.setEnabled(not running)
        self.ed_run_btn.setEnabled(not running)
        self.batch_run_btn.setEnabled(not running)
        self.ndx_gen_btn.setEnabled(not running)
        self.rdf_frag_run_btn.setEnabled(not running)
        self.pairdist_run_btn.setEnabled(not running)

    def get_config(self) -> dict:
        cfg = {
            "ana_input_xtc": self.ana_input_xtc.text().strip(),
            "ana_input_tpr": self.ana_input_tpr.text().strip(),
            "ana_input_gro": self.ana_input_gro.text().strip(),
            "ana_input_edr": self.ana_input_edr.text().strip(),
            "ana_index": self.ana_index.text().strip(),
            "ana_b": self.ana_b.value(),
            "ana_e": self.ana_e.value(),
            "ana_dt": self.ana_dt.value(),
            "plot_type": self.plot_type.currentData() or self.plot_type.currentText(),
            "plot_xlabel": self.plot_xlabel.text().strip(),
            "plot_ylabel": self.plot_ylabel.text().strip(),
            "plot_title": self.plot_title.text().strip(),
            "plot_output": self.plot_output.text().strip(),
            "plot_dpi": self.plot_dpi.value(),
            "plot_palette": self.plot_palette.currentData(),
            "plot_journal": self.plot_journal.currentData(),
            "plot_grid": self.plot_grid_cb.isChecked(),
            "plot_vector": self.plot_vector_cb.isChecked(),
            "ed_terms": self.ed_terms.text().strip(),
            "ed_output": self.ed_output.text().strip(),
            "ed_range": self.ed_range.text().strip(),
            "tools": {}
        }
        for k, w in self.analysis_widgets.items():
            cfg["tools"][k] = {
                "out": w["out"].text().strip(),
                "sel": w["sel"].text().strip(),
                "ref": w["ref"].text().strip()
            }
        return cfg

    def set_config(self, data: dict):
        if not isinstance(data, dict):
            return
        if "ana_input_xtc" in data:
            self.ana_input_xtc.setText(str(data["ana_input_xtc"]))
        if "ana_input_tpr" in data:
            self.ana_input_tpr.setText(str(data["ana_input_tpr"]))
        if "ana_input_gro" in data:
            self.ana_input_gro.setText(str(data["ana_input_gro"]))
        if "ana_input_edr" in data:
            self.ana_input_edr.setText(str(data["ana_input_edr"]))
        if "ana_index" in data:
            self.ana_index.setText(str(data["ana_index"]))
        for key, spin in [
            ("ana_b", self.ana_b),
            ("ana_e", self.ana_e),
            ("ana_dt", self.ana_dt),
        ]:
            if key in data:
                val = _safe_float(data[key])
                if val is not None:
                    spin.setValue(val)
        if "plot_type" in data:
            raw_type = str(data["plot_type"])
            idx = self.plot_type.findData(raw_type)
            if idx < 0:
                idx = self.plot_type.findText(raw_type)
            if idx >= 0:
                self.plot_type.setCurrentIndex(idx)
        if "plot_xlabel" in data:
            self.plot_xlabel.setText(str(data["plot_xlabel"]))
        if "plot_ylabel" in data:
            self.plot_ylabel.setText(str(data["plot_ylabel"]))
        if "plot_title" in data:
            self.plot_title.setText(str(data["plot_title"]))
        if "plot_output" in data:
            self.plot_output.setText(str(data["plot_output"]))
        if "plot_dpi" in data:
            val = _safe_int(data["plot_dpi"])
            if val is not None:
                self.plot_dpi.setValue(val)
        if "plot_palette" in data:
            idx = self.plot_palette.findData(str(data["plot_palette"]))
            if idx >= 0:
                self.plot_palette.setCurrentIndex(idx)
        if "plot_journal" in data:
            idx = self.plot_journal.findData(str(data["plot_journal"]))
            if idx >= 0:
                self.plot_journal.setCurrentIndex(idx)
        if "plot_grid" in data:
            self.plot_grid_cb.setChecked(bool(data["plot_grid"]))
        if "plot_vector" in data:
            self.plot_vector_cb.setChecked(bool(data["plot_vector"]))
        if "ed_terms" in data:
            self.ed_terms.setText(str(data["ed_terms"]))
        if "ed_output" in data:
            self.ed_output.setText(str(data["ed_output"]))
        if "ed_range" in data:
            self.ed_range.setText(str(data["ed_range"]))
        if "tools" in data and isinstance(data["tools"], dict):
            for k, tool_data in data["tools"].items():
                if k in self.analysis_widgets and isinstance(tool_data, dict):
                    if "out" in tool_data:
                        self.analysis_widgets[k]["out"].setText(str(tool_data["out"]))
                    if "sel" in tool_data:
                        self.analysis_widgets[k]["sel"].setText(str(tool_data["sel"]))
                    if "ref" in tool_data:
                        self.analysis_widgets[k]["ref"].setText(str(tool_data["ref"]))


    def retranslate_ui(self, lang: str):
        """刷新本页全部可见文案；配色 / 排版规范下拉项按语言取对应标签。"""
        retranslate_tree(self, lang)

        # 配色 / 排版规范名称来自科研绘图配置模块，按语言取对应标签（itemData 键保持不变）
        for i, (_key, lbl_zh, lbl_en, _colors) in enumerate(list_scientific_palettes()):
            if i < self.plot_palette.count():
                self.plot_palette.setItemText(i, lbl_en if lang == "en" else lbl_zh)
        for i, (_key, lbl_zh, lbl_en) in enumerate(list_journal_presets()):
            if i < self.plot_journal.count():
                self.plot_journal.setItemText(i, lbl_en if lang == "en" else lbl_zh)

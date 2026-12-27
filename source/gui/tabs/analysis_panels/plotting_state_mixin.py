# -*- coding: utf-8 -*-
"""Publication-grade XVG plotting, config persistence, and i18n mixin for AnalysisTab."""

import os
import glob

from PyQt5.QtWidgets import (
    QMessageBox
)

from core.io_safety import resolve_within_dir
from simulation.scientific_plotting import (
    list_scientific_palettes,
    list_journal_presets,
    render_publication_xvg_figure,
)
from gui.i18n import tr



class AnalysisPlottingStateMixin:
    def generate_plot(self):
        wd = self._get_work_dir()
        if not wd:
            self.log_requested.emit("错误: 工作目录未设置", "error")
            return

        try:
            import matplotlib
            matplotlib.use('Agg')
        except ImportError:
            QMessageBox.warning(self, "警告", "未安装matplotlib！请运行: pip install matplotlib")
            return

        xvg_file = self.plot_input.text().strip()
        if not xvg_file or not os.path.exists(os.path.join(wd, xvg_file)):
            xvg_files = glob.glob(os.path.join(wd, "*.xvg"))
            if not xvg_files:
                QMessageBox.warning(self, "警告", "未找到xvg文件！")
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
                f"图表生成成功: {files_summary} ({dpi}dpi)", "success"
            )
        except ValueError:
            QMessageBox.warning(self, "警告", "xvg文件中没有有效数据！")
        except Exception as e:
            self.log_requested.emit(f"绘图失败: {str(e)}", "error")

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
            "plot_type": self.plot_type.currentText(),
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
        if "ana_b" in data:
            self.ana_b.setValue(float(data["ana_b"]))
        if "ana_e" in data:
            self.ana_e.setValue(float(data["ana_e"]))
        if "ana_dt" in data:
            self.ana_dt.setValue(float(data["ana_dt"]))
        if "plot_type" in data:
            idx = self.plot_type.findText(str(data["plot_type"]))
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
            self.plot_dpi.setValue(int(data["plot_dpi"]))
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
        self.common_group.setTitle(tr("ana_common_group", lang=lang))
        self.file_check_group.setTitle(tr("ana_file_group", lang=lang))
        self.energy_group.setTitle(tr("ana_energy_group", lang=lang))
        self.struct_group.setTitle(tr("ana_struct_group", lang=lang))
        self.interact_group.setTitle(tr("ana_interact_group", lang=lang))
        self.fragment_group.setTitle(tr("ana_fragment_group", lang=lang))
        self.advanced_group.setTitle(tr("ana_adv_group", lang=lang))
        self.plot_group.setTitle(tr("ana_plot_group", lang=lang))
        self.energy_decomp_group.setTitle(tr("ana_ed_group", lang=lang))
        self.batch_group.setTitle(tr("ana_batch_group", lang=lang))
        self.plot_desc.setText(tr("ana_plot_desc", lang=lang))
        self.plot_grid_cb.setText(tr("ana_plot_grid", lang=lang))
        self.plot_vector_cb.setText(tr("ana_plot_vector", lang=lang))
        self.plot_run_btn.setText(tr("ana_plot_btn", lang=lang))
        palettes = list_scientific_palettes()
        for i, (_key, lbl_zh, lbl_en, _colors) in enumerate(palettes):
            if i < self.plot_palette.count():
                self.plot_palette.setItemText(i, lbl_en if lang == "en" else lbl_zh)
        presets = list_journal_presets()
        for i, (_key, lbl_zh, lbl_en) in enumerate(presets):
            if i < self.plot_journal.count():
                self.plot_journal.setItemText(i, lbl_en if lang == "en" else lbl_zh)
        for w in self.analysis_widgets.values():
            w["run_btn"].setText(tr("run_tool", lang=lang))
        if lang == "en":
            self.plot_lbl_input.setText("Input File:")
            self.plot_lbl_type.setText("Chart Type:")
            self.plot_lbl_xlabel.setText("X Label:")
            self.plot_lbl_ylabel.setText("Y Label:")
            self.plot_lbl_title.setText("Title:")
            self.plot_lbl_palette.setText("Palette:")
            self.plot_lbl_journal.setText("Style Preset:")
            self.plot_lbl_output.setText("Output File:")
            self.plot_type.setItemText(0, "Line Chart")
            self.plot_type.setItemText(1, "Bar Chart")
            self.plot_type.setItemText(2, "Scatter Plot")
            self.plot_type.setItemText(3, "Multi-Series Comparison")
            self.batch_flow.setItemText(0, "Standard (RMSD + RMSF + RDF + MSD)")
            self.batch_flow.setItemText(1, "Structural Stability (RMSD + RMSF + Rg)")
            self.batch_flow.setItemText(2, "Interactions (RDF + H-Bond + Pairdist)")
            self.batch_flow.setItemText(3, "Diffusion (MSD + Density)")
            self.batch_flow.setItemText(4, "Full Suite (All)")
        else:
            self.plot_lbl_input.setText("输入文件:")
            self.plot_lbl_type.setText("图表类型:")
            self.plot_lbl_xlabel.setText("X轴标签:")
            self.plot_lbl_ylabel.setText("Y轴标签:")
            self.plot_lbl_title.setText("图表标题:")
            self.plot_lbl_palette.setText("期刊配色:")
            self.plot_lbl_journal.setText("排版规范:")
            self.plot_lbl_output.setText("输出图片:")
            self.plot_type.setItemText(0, "折线图 (Line)")
            self.plot_type.setItemText(1, "柱状图 (Bar)")
            self.plot_type.setItemText(2, "散点图 (Scatter)")
            self.plot_type.setItemText(3, "多曲线对比")
            self.batch_flow.setItemText(0, "标准流程 (RMSD + RMSF + g(r) + MSD)")
            self.batch_flow.setItemText(1, "结构稳定性 (RMSD + RMSF + Rg)")
            self.batch_flow.setItemText(2, "相互作用 (g(r) + 氢键 + 最近邻)")
            self.batch_flow.setItemText(3, "扩散动力学 (MSD + 密度)")
            self.batch_flow.setItemText(4, "全套分析 (全部)")

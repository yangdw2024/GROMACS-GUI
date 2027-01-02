# -*- coding: utf-8 -*-
"""
Part 5: 结果分析与可视化独立页面组件
从 main_window.py 拆分抽离。
负责：
1. 通用分析输入配置 (XTC / TPR / GRO / EDR / NDX, 起止时间与采样步长)
2. 轨迹文件与核心文件状态校验
3. 常用 GROMACS 分析工具：
   - 能量与热力学 (energy, density, msd)
   - 结构稳定性 (rms, rmsf, gyrate, distance, angle, pairdist)
   - 相互作用 (hbond, rdf, sasa, saltbr, do_dssp)
   - 高级分析方法 (covar, eigenvalue, principal, trajectory, cluster)
4. 片段分析系统：
   - 片段索引生成器 (make_ndx)
   - 批量片段-片段 RDF 分析
   - 最近邻距离分析 (pairdist)
5. 结果自动绘图系统 (matplotlib Agg 离屏出图)
6. 能量分解分析 (energy decomposition)
7. 多体系批量处理系统 (Batch Processing)
8. 命令统一通过信号 run_requested 上抛至主窗口统一任务调度器
"""

import os
from typing import Optional, Callable

from gui.qt_compat import pyqtSignal
from gui.qt_compat import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QLineEdit,
    QPushButton, QComboBox, QSpinBox, QDoubleSpinBox, QGroupBox, QScrollArea,
    QTableWidget, QTableWidgetItem, QFileDialog, QMessageBox, QCheckBox
)

from simulation.analysis import build_analysis_command
from simulation.scientific_plotting import (
    list_scientific_palettes,
    list_journal_presets,
)
from gui.i18n import tr
from gui.i18n_bind import (
    bind_headers, bind_items, bind_placeholder, bind_suffix, bind_text, bind_tooltip,
)

from gui.tabs.analysis_panels.fragment_batch_mixin import AnalysisFragmentBatchMixin
from gui.tabs.analysis_panels.plotting_state_mixin import AnalysisPlottingStateMixin


class AnalysisTab(AnalysisFragmentBatchMixin, AnalysisPlottingStateMixin, QWidget):
    """Part 5: 结果分析与可视化独立页面组件

    Signals:
        run_requested(cmd, work_dir, step_name, stdin_input): 请求主调度器执行构建好的命令链
        log_requested(message, level): 请求向主日志视口追加日志
    """

    run_requested = pyqtSignal(object, str, str, object)
    log_requested = pyqtSignal(str, str)

    def __init__(
        self,
        get_work_dir: Optional[Callable[[], str]] = None,
        get_gmx_path: Optional[Callable[[], str]] = None,
        parent: Optional[QWidget] = None
    ):
        super().__init__(parent)
        self._get_work_dir = get_work_dir or (lambda: os.getcwd())
        self._get_gmx_path = get_gmx_path or (lambda: "gmx")
        self.analysis_widgets = {}

        self._init_ui()

    def _adjust_brightness(self, hex_color: str, factor: float) -> str:
        hex_color = hex_color.lstrip('#')
        r = int(hex_color[0:2], 16)
        g = int(hex_color[2:4], 16)
        b = int(hex_color[4:6], 16)
        r = min(255, max(0, int(r * factor)))
        g = min(255, max(0, int(g * factor)))
        b = min(255, max(0, int(b * factor)))
        return f"#{r:02x}{g:02x}{b:02x}"

    def _browse_file(self, line_edit: QLineEdit, title_key: str = "fd_select_file", filter_key: str = "fd_all_files"):
        wd = self._get_work_dir() or os.getcwd()
        fname, _ = QFileDialog.getOpenFileName(self, tr(title_key), wd, tr(filter_key))
        if fname:
            abs_fname = os.path.abspath(fname)
            abs_wd = os.path.abspath(wd)
            if os.path.normcase(os.path.dirname(abs_fname)) == os.path.normcase(abs_wd):
                line_edit.setText(os.path.basename(abs_fname))
            else:
                line_edit.setText(fname)

    def _create_file_input(
        self,
        placeholder: str = "",
        default: str = "",
        filter_key: str = "fd_all_files",
        dialog_title_key: str = "fd_select_file",
        placeholder_key: str = None,
    ):
        """创建 输入框+浏览按钮 的水平布局组件, 返回 (line_edit, layout)

        placeholder: 字面占位符（文件名提示，永不翻译）；placeholder_key: 需随语言切换的占位符 i18n 键。
        """
        layout = QHBoxLayout()
        layout.setSpacing(4)
        line_edit = QLineEdit()
        if placeholder_key:
            bind_placeholder(line_edit, placeholder_key)
        elif placeholder:
            line_edit.setPlaceholderText(placeholder)
        if default:
            line_edit.setText(default)
        btn = bind_text(QPushButton(), "browse_short")
        btn.setFixedWidth(55)
        bind_tooltip(btn, "fd_browse_tip")
        btn.setProperty("role", "browseBtn")
        btn.clicked.connect(lambda: self._browse_file(line_edit, dialog_title_key, filter_key))
        layout.addWidget(line_edit, stretch=1)
        layout.addWidget(btn)
        return line_edit, layout

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        layout.addWidget(scroll)

        content = QWidget()
        scroll.setWidget(content)
        vbox = QVBoxLayout(content)
        vbox.setSpacing(12)
        vbox.setContentsMargins(8, 10, 8, 10)

        # 1. 通用分析参数
        self.common_group = bind_text(QGroupBox(), "ana_common_group")
        cgrid = QGridLayout(self.common_group)

        self.ana_input_xtc, ana_xtc_layout = self._create_file_input(
            "md.xtc", "md.xtc", "fd_traj_filter", "fd_traj_title"
        )
        self.ana_input_tpr, ana_tpr_layout = self._create_file_input(
            "md.tpr", "md.tpr", "fd_tpr_filter", "fd_tpr_title"
        )
        self.ana_input_gro, ana_gro_layout = self._create_file_input(
            "md.gro", "md.gro", "fd_gro_filter", "fd_gro_title"
        )
        self.ana_input_edr, ana_edr_layout = self._create_file_input(
            "md.edr", "md.edr", "fd_edr_filter", "fd_edr_title"
        )
        self.ana_index, ana_idx_layout = self._create_file_input(
            "", "", "fd_ndx_filter", "fd_ndx_title", placeholder_key="ph_index_optional"
        )
        self.ana_b = QDoubleSpinBox()
        self.ana_b.setRange(0, 100000)
        self.ana_b.setValue(0)
        self.ana_b.setDecimals(1)
        self.ana_b.setSuffix(" ps")
        self.ana_e = bind_suffix(QDoubleSpinBox(), "suffix_ps_to_end")
        self.ana_e.setRange(0, 100000)
        self.ana_e.setValue(0)
        self.ana_e.setDecimals(1)
        self.ana_dt = bind_suffix(QDoubleSpinBox(), "suffix_ps_all")
        self.ana_dt.setRange(0, 100000)
        self.ana_dt.setValue(0)
        self.ana_dt.setDecimals(1)

        cgrid.addWidget(bind_text(QLabel(), "lbl_traj_file"), 0, 0)
        cgrid.addLayout(ana_xtc_layout, 0, 1)
        cgrid.addWidget(bind_text(QLabel(), "lbl_run_input"), 0, 2)
        cgrid.addLayout(ana_tpr_layout, 0, 3)

        cgrid.addWidget(bind_text(QLabel(), "lbl_struct_file"), 1, 0)
        cgrid.addLayout(ana_gro_layout, 1, 1)
        cgrid.addWidget(bind_text(QLabel(), "lbl_energy_file"), 1, 2)
        cgrid.addLayout(ana_edr_layout, 1, 3)

        cgrid.addWidget(bind_text(QLabel(), "lbl_index_file"), 2, 0)
        cgrid.addLayout(ana_idx_layout, 2, 1)
        cgrid.addWidget(bind_text(QLabel(), "lbl_start_time"), 2, 2)
        cgrid.addWidget(self.ana_b, 2, 3)

        cgrid.addWidget(bind_text(QLabel(), "lbl_end_time"), 3, 0)
        cgrid.addWidget(self.ana_e, 3, 1)
        cgrid.addWidget(bind_text(QLabel(), "ana_lbl_time_interval"), 3, 2)
        cgrid.addWidget(self.ana_dt, 3, 3)

        vbox.addWidget(self.common_group)

        # 2. 文件管理与校验
        self.file_check_group = bind_text(QGroupBox(), "ana_file_group")
        self.file_check_group.setProperty("role", "phaseGroup")
        file_check_layout = QVBoxLayout(self.file_check_group)
        file_check_layout.setSpacing(8)

        file_check_desc = bind_text(QLabel(), "ana_file_check_desc")
        file_check_desc.setWordWrap(True)
        file_check_desc.setProperty("role", "desc")
        file_check_layout.addWidget(file_check_desc)

        file_check_grid = QGridLayout()
        file_check_grid.setSpacing(6)

        self.file_check_btn = bind_text(QPushButton(), "ana_btn_file_check")
        self.file_check_btn.setProperty("role", "actionBtn")
        self.file_check_btn.clicked.connect(self.run_file_check)
        file_check_grid.addWidget(self.file_check_btn, 0, 0)

        self.file_status_btn = bind_text(QPushButton(), "ana_btn_file_status")
        self.file_status_btn.setProperty("role", "secondaryTool")
        self.file_status_btn.clicked.connect(self.check_file_status)
        file_check_grid.addWidget(self.file_status_btn, 0, 1)

        file_check_layout.addLayout(file_check_grid)
        vbox.addWidget(self.file_check_group)

        self.analysis_widgets = {}

        # 3. 能量与热力学分析
        self.energy_group = bind_text(QGroupBox(), "ana_energy_group")
        self.energy_group.setProperty("role", "phaseGroup")
        energy_layout = QVBoxLayout(self.energy_group)
        energy_layout.setSpacing(6)

        energy_analyses = [
            ("energy", "ana_tool_energy_title", "ana_tool_energy_desc", "energy.xvg", "#E65100"),
            ("density", "ana_tool_density_title", "ana_tool_density_desc", "density.xvg", "#EF6C00"),
            ("msd", "ana_tool_msd_title", "ana_tool_msd_desc", "msd.xvg", "#F57C00"),
        ]

        for key, title_key, desc_key, default_out, color in energy_analyses:
            grp = bind_text(QGroupBox(), title_key)
            grp.setProperty("role", "toolCard")
            g = QGridLayout(grp)
            g.addWidget(bind_text(QLabel(), desc_key), 0, 0, 1, 4)

            out_edit = QLineEdit(default_out)
            sel_edit = QLineEdit()
            bind_placeholder(sel_edit, "ph_select_resname")
            ref_edit = QLineEdit()
            bind_placeholder(ref_edit, "ph_ref_optional")

            run_btn = bind_text(QPushButton(), "run_tool")
            run_btn.setProperty("role", "actionBtn")

            g.addWidget(bind_text(QLabel(), "lbl_output_file"), 1, 0)
            g.addWidget(out_edit, 1, 1)
            g.addWidget(bind_text(QLabel(), "lbl_select_group"), 1, 2)
            g.addWidget(sel_edit, 1, 3)
            g.addWidget(run_btn, 2, 0, 1, 4)

            self.analysis_widgets[key] = {
                "out": out_edit,
                "sel": sel_edit,
                "ref": ref_edit,
                "run_btn": run_btn
            }
            run_btn.clicked.connect(lambda checked=False, k=key: self.run_analysis(k))
            energy_layout.addWidget(grp)

        vbox.addWidget(self.energy_group)

        # 4. 结构稳定性分析
        self.struct_group = bind_text(QGroupBox(), "ana_struct_group")
        self.struct_group.setProperty("role", "phaseGroup")
        struct_layout = QVBoxLayout(self.struct_group)
        struct_layout.setSpacing(6)

        struct_analyses = [
            ("rms", "ana_tool_rms_title", "ana_tool_rms_desc", "rmsd.xvg", "#1976D2"),
            ("rmsf", "ana_tool_rmsf_title", "ana_tool_rmsf_desc", "rmsf.xvg", "#1565C0"),
            ("gyrate", "ana_tool_gyrate_title", "ana_tool_gyrate_desc", "gyrate.xvg", "#0D47A1"),
            ("distance", "ana_tool_distance_title", "ana_tool_distance_desc", "distance.xvg", "#1565C0"),
            ("angle", "ana_tool_angle_title", "ana_tool_angle_desc", "angle.xvg", "#0D47A1"),
            ("pairdist", "ana_tool_pairdist_title", "ana_tool_pairdist_desc", "pairdist.xvg", "#1976D2"),
        ]

        for key, title_key, desc_key, default_out, color in struct_analyses:
            grp = bind_text(QGroupBox(), title_key)
            grp.setProperty("role", "toolCard")
            g = QGridLayout(grp)
            g.addWidget(bind_text(QLabel(), desc_key), 0, 0, 1, 4)

            out_edit = QLineEdit(default_out)
            sel_edit = QLineEdit()
            bind_placeholder(sel_edit, "ph_select_resname")
            ref_edit = QLineEdit()
            bind_placeholder(ref_edit, "ph_ref_optional")

            run_btn = bind_text(QPushButton(), "run_tool")
            run_btn.setProperty("role", "actionBtn")

            g.addWidget(bind_text(QLabel(), "lbl_output_file"), 1, 0)
            g.addWidget(out_edit, 1, 1)
            g.addWidget(bind_text(QLabel(), "lbl_select_group"), 1, 2)
            g.addWidget(sel_edit, 1, 3)

            if key in ["rms", "rmsf", "distance", "angle", "cluster"]:
                g.addWidget(bind_text(QLabel(), "lbl_ref_group2"), 2, 0)
                g.addWidget(ref_edit, 2, 1)
                g.addWidget(run_btn, 2, 2, 1, 2)
            else:
                g.addWidget(run_btn, 2, 0, 1, 4)

            self.analysis_widgets[key] = {
                "out": out_edit,
                "sel": sel_edit,
                "ref": ref_edit,
                "run_btn": run_btn
            }
            run_btn.clicked.connect(lambda checked=False, k=key: self.run_analysis(k))
            struct_layout.addWidget(grp)

        vbox.addWidget(self.struct_group)

        # 5. 相互作用分析
        self.interact_group = bind_text(QGroupBox(), "ana_interact_group")
        self.interact_group.setProperty("role", "phaseGroup")
        interact_layout = QVBoxLayout(self.interact_group)
        interact_layout.setSpacing(6)

        interact_analyses = [
            ("hbond", "ana_tool_hbond_title", "ana_tool_hbond_desc", "hbond.xvg", "#2E7D32"),
            ("rdf", "ana_tool_rdf_title", "ana_tool_rdf_desc", "rdf.xvg", "#388E3C"),
            ("sasa", "ana_tool_sasa_title", "ana_tool_sasa_desc", "sasa.xvg", "#1B5E20"),
            ("saltbr", "ana_tool_saltbr_title", "ana_tool_saltbr_desc", "saltbr.xvg", "#2E7D32"),
            ("do_dssp", "ana_tool_dodssp_title", "ana_tool_dodssp_desc", "dssp.xpm", "#388E3C"),
        ]

        for key, title_key, desc_key, default_out, color in interact_analyses:
            grp = bind_text(QGroupBox(), title_key)
            grp.setProperty("role", "toolCard")
            g = QGridLayout(grp)
            g.addWidget(bind_text(QLabel(), desc_key), 0, 0, 1, 4)

            out_edit = QLineEdit(default_out)
            sel_edit = QLineEdit()
            bind_placeholder(sel_edit, "ph_select_resname")
            ref_edit = QLineEdit()
            bind_placeholder(ref_edit, "ph_ref_optional")

            run_btn = bind_text(QPushButton(), "run_tool")
            run_btn.setProperty("role", "actionBtn")

            g.addWidget(bind_text(QLabel(), "lbl_output_file"), 1, 0)
            g.addWidget(out_edit, 1, 1)
            g.addWidget(bind_text(QLabel(), "lbl_select_group"), 1, 2)
            g.addWidget(sel_edit, 1, 3)
            g.addWidget(run_btn, 2, 0, 1, 4)

            self.analysis_widgets[key] = {
                "out": out_edit,
                "sel": sel_edit,
                "ref": ref_edit,
                "run_btn": run_btn
            }
            run_btn.clicked.connect(lambda checked=False, k=key: self.run_analysis(k))
            interact_layout.addWidget(grp)

        # 细化针对性提示（占位符以 i18n 键绑定，随语言切换刷新）
        if "energy" in self.analysis_widgets:
            bind_placeholder(self.analysis_widgets["energy"]["sel"], "ana_ph_energy_sel")
        if "rdf" in self.analysis_widgets:
            bind_placeholder(self.analysis_widgets["rdf"]["sel"], "ana_ph_rdf_sel")
        if "pairdist" in self.analysis_widgets:
            bind_placeholder(self.analysis_widgets["pairdist"]["sel"], "ana_ph_pairdist_sel")
        if "cluster" in self.analysis_widgets:
            bind_placeholder(self.analysis_widgets["cluster"]["sel"], "ana_ph_cluster_sel")
        if "density" in self.analysis_widgets:
            bind_placeholder(self.analysis_widgets["density"]["sel"], "ana_ph_density_sel")
        if "rms" in self.analysis_widgets:
            bind_placeholder(self.analysis_widgets["rms"]["sel"], "ana_ph_rms_sel")
            bind_placeholder(self.analysis_widgets["rms"]["ref"], "ana_ph_rms_ref")
        if "rmsf" in self.analysis_widgets:
            bind_placeholder(self.analysis_widgets["rmsf"]["sel"], "ana_ph_group_all_atoms")
        if "gyrate" in self.analysis_widgets:
            bind_placeholder(self.analysis_widgets["gyrate"]["sel"], "ana_ph_group_all_atoms")
        if "sasa" in self.analysis_widgets:
            bind_placeholder(self.analysis_widgets["sasa"]["sel"], "ana_ph_group_all_atoms")
        if "hbond" in self.analysis_widgets:
            bind_placeholder(self.analysis_widgets["hbond"]["sel"], "ana_ph_hbond_sel")
        if "distance" in self.analysis_widgets:
            bind_placeholder(self.analysis_widgets["distance"]["sel"], "ana_ph_distance_sel")
            bind_placeholder(self.analysis_widgets["distance"]["ref"], "ana_ph_distance_ref")
        if "angle" in self.analysis_widgets:
            bind_placeholder(self.analysis_widgets["angle"]["sel"], "ana_ph_angle_sel")
        if "msd" in self.analysis_widgets:
            bind_placeholder(self.analysis_widgets["msd"]["sel"], "ana_ph_msd_sel")
            bind_placeholder(self.analysis_widgets["msd"]["ref"], "ana_ph_msd_ref")
        if "do_dssp" in self.analysis_widgets:
            bind_placeholder(self.analysis_widgets["do_dssp"]["sel"], "ana_ph_protein_group")
        if "saltbr" in self.analysis_widgets:
            bind_placeholder(self.analysis_widgets["saltbr"]["sel"], "ana_ph_protein_group")

        vbox.addWidget(self.interact_group)

        # 6. 片段分析
        self.fragment_group = bind_text(QGroupBox(), "ana_fragment_group")
        self.fragment_group.setProperty("role", "phaseGroup")
        fragment_layout = QVBoxLayout(self.fragment_group)
        fragment_layout.setSpacing(8)

        # 子模块A: 片段索引生成器
        ndx_gen_group = bind_text(QGroupBox(), "ana_ndxgen_group")
        ndx_gen_group.setProperty("role", "toolCard")
        ndx_gen_layout = QGridLayout(ndx_gen_group)
        ndx_gen_layout.setSpacing(5)

        ndx_gen_layout.addWidget(bind_text(QLabel(), "ana_lbl_mol_type"), 0, 0)
        self.ndx_gen_type = bind_items(QComboBox(), [
            "ana_moltype_donor", "ana_moltype_acceptor", "ana_moltype_solvent", "ana_moltype_additive", "ana_moltype_custom",
        ])
        ndx_gen_layout.addWidget(self.ndx_gen_type, 0, 1)

        ndx_gen_layout.addWidget(bind_text(QLabel(), "ana_lbl_nmol"), 0, 2)
        self.ndx_gen_nmol = QSpinBox()
        self.ndx_gen_nmol.setRange(1, 10000)
        self.ndx_gen_nmol.setValue(50)
        ndx_gen_layout.addWidget(self.ndx_gen_nmol, 0, 3)

        ndx_gen_layout.addWidget(bind_text(QLabel(), "ana_lbl_atoms_per_mol"), 1, 0)
        self.ndx_gen_natom = QSpinBox()
        self.ndx_gen_natom.setRange(1, 10000)
        self.ndx_gen_natom.setValue(626)
        ndx_gen_layout.addWidget(self.ndx_gen_natom, 1, 1)

        ndx_gen_layout.addWidget(bind_text(QLabel(), "ana_lbl_atom_offset"), 1, 2)
        self.ndx_gen_offset = QSpinBox()
        self.ndx_gen_offset.setRange(0, 1000000)
        self.ndx_gen_offset.setValue(0)
        ndx_gen_layout.addWidget(self.ndx_gen_offset, 1, 3)

        ndx_gen_layout.addWidget(bind_text(QLabel(), "ana_lbl_fragment_def"), 2, 0, 1, 4)
        self.ndx_gen_table = QTableWidget()
        self.ndx_gen_table.setColumnCount(2)
        bind_headers(self.ndx_gen_table, ["ana_hdr_frag_name", "ana_hdr_frag_ranges"])
        self.ndx_gen_table.horizontalHeader().setStretchLastSection(True)
        self.ndx_gen_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.ndx_gen_table.setMinimumHeight(120)
        self.ndx_gen_table.setRowCount(2)
        self.ndx_gen_table.setItem(0, 0, QTableWidgetItem("s1_BDT"))
        self.ndx_gen_table.setItem(0, 1, QTableWidgetItem("1-22,24-27,30-31,34-37,39-42,45-46,50-51,81-89,91-92,94-121"))
        self.ndx_gen_table.setItem(1, 0, QTableWidgetItem("s1_BDD"))
        self.ndx_gen_table.setItem(1, 1, QTableWidgetItem("23,28-29,32-33,38,43-44,47-49,52-80,90,93,122-157"))
        ndx_gen_layout.addWidget(self.ndx_gen_table, 3, 0, 1, 4)

        ndx_table_btn_layout = QHBoxLayout()
        self.ndx_add_row_btn = bind_text(QPushButton(), "ana_btn_add_frag")
        self.ndx_del_row_btn = bind_text(QPushButton(), "ana_btn_del_frag")
        self.ndx_clear_btn = bind_text(QPushButton(), "ana_btn_clear")
        self.ndx_load_def_btn = bind_text(QPushButton(), "ana_btn_load_frag_def")
        ndx_table_btn_layout.addWidget(self.ndx_add_row_btn)
        ndx_table_btn_layout.addWidget(self.ndx_del_row_btn)
        ndx_table_btn_layout.addWidget(self.ndx_clear_btn)
        ndx_table_btn_layout.addWidget(self.ndx_load_def_btn)
        ndx_table_btn_layout.addStretch()
        ndx_gen_layout.addLayout(ndx_table_btn_layout, 4, 0, 1, 4)

        ndx_gen_layout.addWidget(bind_text(QLabel(), "lbl_output_name"), 5, 0)
        self.ndx_gen_output = QLineEdit("fragment.ndx")
        ndx_gen_layout.addWidget(self.ndx_gen_output, 5, 1, 1, 2)
        self.ndx_gen_btn = bind_text(QPushButton(), "ana_btn_gen_ndx")
        self.ndx_gen_btn.setProperty("role", "actionBtn")
        ndx_gen_layout.addWidget(self.ndx_gen_btn, 5, 3)

        self.ndx_add_row_btn.clicked.connect(lambda: self.ndx_gen_table.insertRow(self.ndx_gen_table.rowCount()))
        self.ndx_del_row_btn.clicked.connect(self.remove_ndx_row)
        self.ndx_clear_btn.clicked.connect(lambda: self.ndx_gen_table.setRowCount(0))
        self.ndx_load_def_btn.clicked.connect(self.load_fragment_definition)
        self.ndx_gen_btn.clicked.connect(self.generate_fragment_ndx)

        fragment_layout.addWidget(ndx_gen_group)

        # 子模块B: 片段-片段 RDF 分析
        rdf_frag_group = bind_text(QGroupBox(), "ana_rdf_frag_group")
        rdf_frag_group.setProperty("role", "toolCard")
        rdf_frag_layout = QGridLayout(rdf_frag_group)
        rdf_frag_layout.setSpacing(5)

        rdf_frag_layout.addWidget(bind_text(QLabel(), "lbl_index_file"), 0, 0)
        self.rdf_frag_ndx_input, rdf_frag_ndx_layout = self._create_file_input(
            "fragment.ndx", "fragment.ndx", "fd_ndx_filter", "fd_ndx_title"
        )
        rdf_frag_layout.addLayout(rdf_frag_ndx_layout, 0, 1, 1, 3)

        rdf_frag_layout.addWidget(bind_text(QLabel(), "ana_lbl_ref_group"), 1, 0)
        self.rdf_frag_ref = QLineEdit()
        bind_placeholder(self.rdf_frag_ref, "ana_ph_frag_ref")
        rdf_frag_layout.addWidget(self.rdf_frag_ref, 1, 1)

        rdf_frag_layout.addWidget(bind_text(QLabel(), "ana_lbl_sel_group"), 1, 2)
        self.rdf_frag_sel = QLineEdit()
        bind_placeholder(self.rdf_frag_sel, "ana_ph_frag_sel")
        rdf_frag_layout.addWidget(self.rdf_frag_sel, 1, 3)

        rdf_frag_layout.addWidget(bind_text(QLabel(), "lbl_compute_type"), 2, 0)
        self.rdf_frag_seltype = bind_items(QComboBox(), [
            "ana_rdftype_molcom", "ana_rdftype_atom", "ana_rdftype_rescom", "ana_rdftype_molcom_nointra",
        ])
        rdf_frag_layout.addWidget(self.rdf_frag_seltype, 2, 1)

        rdf_frag_layout.addWidget(bind_text(QLabel(), "ana_lbl_radial_res"), 2, 2)
        self.rdf_frag_bin = QDoubleSpinBox()
        self.rdf_frag_bin.setRange(0.001, 1.0)
        self.rdf_frag_bin.setValue(0.01)
        self.rdf_frag_bin.setDecimals(3)
        self.rdf_frag_bin.setSuffix(" nm")
        rdf_frag_layout.addWidget(self.rdf_frag_bin, 2, 3)

        rdf_frag_layout.addWidget(bind_text(QLabel(), "lbl_start_time"), 3, 0)
        self.rdf_frag_b = QDoubleSpinBox()
        self.rdf_frag_b.setRange(0, 100000)
        self.rdf_frag_b.setValue(0)
        self.rdf_frag_b.setDecimals(1)
        self.rdf_frag_b.setSuffix(" ps")
        rdf_frag_layout.addWidget(self.rdf_frag_b, 3, 1)

        rdf_frag_layout.addWidget(bind_text(QLabel(), "lbl_end_time"), 3, 2)
        self.rdf_frag_e = bind_suffix(QDoubleSpinBox(), "suffix_ps_to_end")
        self.rdf_frag_e.setRange(0, 100000)
        self.rdf_frag_e.setValue(0)
        self.rdf_frag_e.setDecimals(1)
        rdf_frag_layout.addWidget(self.rdf_frag_e, 3, 3)

        rdf_frag_layout.addWidget(bind_text(QLabel(), "ana_lbl_output_dir"), 4, 0)
        self.rdf_frag_outdir = QLineEdit("fragment_RDF")
        rdf_frag_layout.addWidget(self.rdf_frag_outdir, 4, 1, 1, 2)

        self.rdf_frag_run_btn = bind_text(QPushButton(), "ana_btn_rdf_batch")
        self.rdf_frag_run_btn.setProperty("role", "actionBtn")
        rdf_frag_layout.addWidget(self.rdf_frag_run_btn, 4, 3)
        self.rdf_frag_run_btn.clicked.connect(self.run_fragment_rdf_batch)

        fragment_layout.addWidget(rdf_frag_group)

        # 子模块C: 最近邻距离分析
        pairdist_group = bind_text(QGroupBox(), "ana_pairdist_group")
        pairdist_group.setProperty("role", "toolCard")
        pairdist_layout = QGridLayout(pairdist_group)
        pairdist_layout.setSpacing(5)

        pairdist_layout.addWidget(bind_text(QLabel(), "ana_lbl_ref_group_short"), 0, 0)
        self.pairdist_ref = QLineEdit()
        bind_placeholder(self.pairdist_ref, "ana_ph_frag_ref_single")
        pairdist_layout.addWidget(self.pairdist_ref, 0, 1)

        pairdist_layout.addWidget(bind_text(QLabel(), "lbl_select_group"), 0, 2)
        self.pairdist_sel = QLineEdit()
        bind_placeholder(self.pairdist_sel, "ana_ph_frag_sel_single")
        pairdist_layout.addWidget(self.pairdist_sel, 0, 3)

        pairdist_layout.addWidget(bind_text(QLabel(), "lbl_compute_type"), 1, 0)
        self.pairdist_type = bind_items(QComboBox(), ["ana_pdtype_min", "ana_pdtype_max"])
        self.pairdist_type.addItem("maxdist")
        pairdist_layout.addWidget(self.pairdist_type, 1, 1)

        pairdist_layout.addWidget(bind_text(QLabel(), "lbl_output_file"), 1, 2)
        self.pairdist_out = QLineEdit("pairdist.xvg")
        pairdist_layout.addWidget(self.pairdist_out, 1, 3)

        self.pairdist_run_btn = bind_text(QPushButton(), "ana_btn_pairdist")
        self.pairdist_run_btn.setProperty("role", "actionBtn")
        pairdist_layout.addWidget(self.pairdist_run_btn, 2, 0, 1, 4)
        self.pairdist_run_btn.clicked.connect(self.run_pairdist_analysis)

        fragment_layout.addWidget(pairdist_group)
        vbox.addWidget(self.fragment_group)

        # 7. 高级分析方法
        self.advanced_group = bind_text(QGroupBox(), "ana_adv_group")
        self.advanced_group.setProperty("role", "phaseGroup")
        advanced_layout = QVBoxLayout(self.advanced_group)
        advanced_layout.setSpacing(6)

        advanced_analyses = [
            ("covar", "ana_tool_covar_title", "ana_tool_covar_desc", "covar.xvg", "#6A1B9A"),
            ("eigenvalue", "ana_tool_eigenvalue_title", "ana_tool_eigenvalue_desc", "eigenval.xvg", "#7B1FA2"),
            ("principal", "ana_tool_principal_title", "ana_tool_principal_desc", "pc.xvg", "#6A1B9A"),
            ("trajectory", "ana_tool_trajectory_title", "ana_tool_trajectory_desc", "proj.xvg", "#7B1FA2"),
            ("cluster", "ana_tool_cluster_title", "ana_tool_cluster_desc", "cluster.xpm", "#6A1B9A"),
        ]

        for key, title_key, desc_key, default_out, color in advanced_analyses:
            grp = bind_text(QGroupBox(), title_key)
            grp.setProperty("role", "toolCard")
            g = QGridLayout(grp)
            g.addWidget(bind_text(QLabel(), desc_key), 0, 0, 1, 4)

            out_edit = QLineEdit(default_out)
            sel_edit = QLineEdit()
            bind_placeholder(sel_edit, "ph_select_resname")
            ref_edit = QLineEdit()
            bind_placeholder(ref_edit, "ph_ref_optional")

            run_btn = bind_text(QPushButton(), "run_tool")
            run_btn.setProperty("role", "actionBtn")

            g.addWidget(bind_text(QLabel(), "lbl_output_file"), 1, 0)
            g.addWidget(out_edit, 1, 1)
            g.addWidget(bind_text(QLabel(), "lbl_select_group"), 1, 2)
            g.addWidget(sel_edit, 1, 3)

            if key in ["rms", "rmsf", "distance", "angle", "cluster"]:
                g.addWidget(bind_text(QLabel(), "lbl_ref_group2"), 2, 0)
                g.addWidget(ref_edit, 2, 1)
                g.addWidget(run_btn, 2, 2, 1, 2)
            else:
                g.addWidget(run_btn, 2, 0, 1, 4)

            self.analysis_widgets[key] = {
                "out": out_edit,
                "sel": sel_edit,
                "ref": ref_edit,
                "run_btn": run_btn
            }
            run_btn.clicked.connect(lambda checked=False, k=key: self.run_analysis(k))
            advanced_layout.addWidget(grp)

        vbox.addWidget(self.advanced_group)

        # 8. 结果自动绘图 (科研出版级)
        self.plot_group = bind_text(QGroupBox(), "ana_plot_group")
        self.plot_group.setProperty("role", "phaseGroup")
        plot_layout = QVBoxLayout(self.plot_group)
        plot_layout.setSpacing(8)

        self.plot_desc = bind_text(QLabel(), "ana_plot_desc")
        self.plot_desc.setWordWrap(True)
        self.plot_desc.setProperty("role", "desc")
        plot_layout.addWidget(self.plot_desc)

        plot_grid = QGridLayout()
        plot_grid.setSpacing(6)

        self.plot_lbl_input = bind_text(QLabel(), "ana_lbl_plot_input")
        plot_grid.addWidget(self.plot_lbl_input, 0, 0)
        self.plot_input, plot_input_layout = self._create_file_input(
            "*.xvg", "", "fd_xvg_filter", "fd_xvg_title"
        )
        plot_grid.addLayout(plot_input_layout, 0, 1, 1, 3)

        self.plot_lbl_type = bind_text(QLabel(), "ana_lbl_plot_type")
        plot_grid.addWidget(self.plot_lbl_type, 1, 0)
        self.plot_type = QComboBox()
        self.plot_type.addItem("line", "line")
        self.plot_type.addItem("bar", "bar")
        self.plot_type.addItem("scatter", "scatter")
        self.plot_type.addItem("multi", "multi")
        bind_items(self.plot_type, ["ana_plot_type_line", "ana_plot_type_bar", "ana_plot_type_scatter", "ana_plot_type_multi"])
        plot_grid.addWidget(self.plot_type, 1, 1)

        self.plot_lbl_xlabel = bind_text(QLabel(), "ana_lbl_plot_xlabel")
        plot_grid.addWidget(self.plot_lbl_xlabel, 1, 2)
        self.plot_xlabel = QLineEdit("Time (ns)")
        plot_grid.addWidget(self.plot_xlabel, 1, 3)

        self.plot_lbl_ylabel = bind_text(QLabel(), "ana_lbl_plot_ylabel")
        plot_grid.addWidget(self.plot_lbl_ylabel, 2, 0)
        self.plot_ylabel = QLineEdit("Value")
        plot_grid.addWidget(self.plot_ylabel, 2, 1)

        self.plot_lbl_title = bind_text(QLabel(), "ana_lbl_plot_title")
        plot_grid.addWidget(self.plot_lbl_title, 2, 2)
        self.plot_title = QLineEdit("")
        plot_grid.addWidget(self.plot_title, 2, 3)

        self.plot_lbl_palette = bind_text(QLabel(), "ana_lbl_plot_palette")
        plot_grid.addWidget(self.plot_lbl_palette, 3, 0)
        self.plot_palette = QComboBox()
        for key, lbl_zh, _lbl_en, _colors in list_scientific_palettes():
            self.plot_palette.addItem(lbl_zh, key)
        plot_grid.addWidget(self.plot_palette, 3, 1)

        self.plot_lbl_journal = bind_text(QLabel(), "ana_lbl_plot_journal")
        plot_grid.addWidget(self.plot_lbl_journal, 3, 2)
        self.plot_journal = QComboBox()
        for key, lbl_zh, _lbl_en in list_journal_presets():
            self.plot_journal.addItem(lbl_zh, key)
        plot_grid.addWidget(self.plot_journal, 3, 3)

        self.plot_lbl_output = bind_text(QLabel(), "ana_lbl_plot_output")
        plot_grid.addWidget(self.plot_lbl_output, 4, 0)
        self.plot_output = QLineEdit("plot.png")
        plot_grid.addWidget(self.plot_output, 4, 1, 1, 2)

        self.plot_dpi = QSpinBox()
        self.plot_dpi.setRange(150, 1200)
        self.plot_dpi.setValue(600)
        self.plot_dpi.setSuffix(" dpi")
        plot_grid.addWidget(self.plot_dpi, 4, 3)

        plot_opts_row = QHBoxLayout()
        plot_opts_row.setSpacing(12)
        self.plot_grid_cb = bind_text(QCheckBox(), "ana_plot_grid")
        self.plot_grid_cb.setChecked(False)
        self.plot_vector_cb = bind_text(QCheckBox(), "ana_plot_vector")
        self.plot_vector_cb.setChecked(True)
        plot_opts_row.addWidget(self.plot_grid_cb)
        plot_opts_row.addWidget(self.plot_vector_cb)
        plot_opts_row.addStretch()
        plot_grid.addLayout(plot_opts_row, 5, 0, 1, 4)

        plot_layout.addLayout(plot_grid)

        self.plot_run_btn = bind_text(QPushButton(), "ana_plot_btn")
        self.plot_run_btn.setProperty("role", "actionBtn")
        self.plot_run_btn.clicked.connect(self.generate_plot)
        plot_layout.addWidget(self.plot_run_btn)

        vbox.addWidget(self.plot_group)

        # 9. 能量分解分析
        self.energy_decomp_group = bind_text(QGroupBox(), "ana_ed_group")
        self.energy_decomp_group.setProperty("role", "phaseGroup")
        energy_decomp_layout = QVBoxLayout(self.energy_decomp_group)
        energy_decomp_layout.setSpacing(8)

        energy_decomp_desc = bind_text(QLabel(), "ana_ed_desc")
        energy_decomp_desc.setWordWrap(True)
        energy_decomp_desc.setProperty("role", "desc")
        energy_decomp_layout.addWidget(energy_decomp_desc)

        ed_grid = QGridLayout()
        ed_grid.setSpacing(6)

        ed_grid.addWidget(bind_text(QLabel(), "ana_lbl_energy_terms"), 0, 0)
        self.ed_terms = QLineEdit("Potential Kinetic-Energy Pressure Temperature Density")
        bind_placeholder(self.ed_terms, "ana_ph_energy_terms")
        ed_grid.addWidget(self.ed_terms, 0, 1, 1, 3)

        ed_grid.addWidget(bind_text(QLabel(), "lbl_output_file"), 1, 0)
        self.ed_output = QLineEdit("energy.xvg")
        ed_grid.addWidget(self.ed_output, 1, 1)

        ed_grid.addWidget(bind_text(QLabel(), "ana_lbl_analysis_range"), 1, 2)
        self.ed_range = QLineEdit("")
        bind_placeholder(self.ed_range, "ana_ph_analysis_range")
        ed_grid.addWidget(self.ed_range, 1, 3)

        energy_decomp_layout.addLayout(ed_grid)

        self.ed_run_btn = bind_text(QPushButton(), "ana_btn_extract_energy")
        self.ed_run_btn.setProperty("role", "actionBtn")
        self.ed_run_btn.clicked.connect(self.run_energy_decomposition)
        energy_decomp_layout.addWidget(self.ed_run_btn)

        vbox.addWidget(self.energy_decomp_group)

        # 10. 批量处理系统
        self.batch_group = bind_text(QGroupBox(), "ana_batch_group")
        self.batch_group.setProperty("role", "phaseGroup")
        batch_layout = QVBoxLayout(self.batch_group)
        batch_layout.setSpacing(8)

        batch_desc = bind_text(QLabel(), "ana_batch_desc")
        batch_desc.setWordWrap(True)
        batch_desc.setProperty("role", "desc")
        batch_layout.addWidget(batch_desc)

        batch_grid = QGridLayout()
        batch_grid.setSpacing(6)

        batch_grid.addWidget(bind_text(QLabel(), "ana_lbl_system_list"), 0, 0)
        self.batch_table = QTableWidget()
        self.batch_table.setColumnCount(3)
        bind_headers(self.batch_table, ["ana_hdr_workdir", "ana_hdr_tpr", "ana_hdr_traj"])
        self.batch_table.horizontalHeader().setStretchLastSection(True)
        self.batch_table.setMinimumHeight(120)
        batch_grid.addWidget(self.batch_table, 0, 1, 1, 3)

        batch_btn_layout = QHBoxLayout()
        self.batch_add_btn = bind_text(QPushButton(), "ana_btn_add_system")
        self.batch_del_btn = bind_text(QPushButton(), "ana_btn_del_system")
        self.batch_clear_btn = bind_text(QPushButton(), "ana_btn_clear")
        self.batch_load_dir_btn = bind_text(QPushButton(), "ana_btn_load_dir")
        batch_btn_layout.addWidget(self.batch_add_btn)
        batch_btn_layout.addWidget(self.batch_del_btn)
        batch_btn_layout.addWidget(self.batch_clear_btn)
        batch_btn_layout.addWidget(self.batch_load_dir_btn)
        batch_btn_layout.addStretch()
        batch_grid.addLayout(batch_btn_layout, 1, 1, 1, 3)

        batch_grid.addWidget(bind_text(QLabel(), "ana_lbl_analysis_flow"), 2, 0)
        self.batch_flow = QComboBox()
        self.batch_flow.addItem("std", "std")
        self.batch_flow.addItem("struct", "struct")
        self.batch_flow.addItem("interact", "interact")
        self.batch_flow.addItem("diff", "diff")
        self.batch_flow.addItem("all", "all")
        bind_items(self.batch_flow, ["ana_flow_std", "ana_flow_struct", "ana_flow_interact", "ana_flow_diff", "ana_flow_all"])
        batch_grid.addWidget(self.batch_flow, 2, 1, 1, 2)

        self.batch_run_btn = bind_text(QPushButton(), "ana_btn_batch_run")
        self.batch_run_btn.setProperty("role", "primaryRun")
        batch_grid.addWidget(self.batch_run_btn, 2, 3)

        batch_layout.addLayout(batch_grid)

        self.batch_add_btn.clicked.connect(self.add_batch_system)
        self.batch_del_btn.clicked.connect(self.remove_batch_system)
        self.batch_clear_btn.clicked.connect(lambda: self.batch_table.setRowCount(0))
        self.batch_load_dir_btn.clicked.connect(self.load_batch_from_directory)
        self.batch_run_btn.clicked.connect(self.run_batch_processing)

        vbox.addWidget(self.batch_group)
        vbox.addStretch()

    def run_file_check(self):
        """校验轨迹文件完整性"""
        wd = self._get_work_dir()
        if not wd:
            self.log_requested.emit(tr("ana_err_no_workdir"), "error")
            return
        xtc = self.ana_input_xtc.text().strip() or "md.xtc"
        tpr = self.ana_input_tpr.text().strip() or "md.tpr"

        xtc_path = xtc if os.path.isabs(xtc) else os.path.join(wd, xtc)
        if not os.path.exists(xtc_path):
            QMessageBox.warning(
                self,
                tr("ana_warn_title"),
                tr("ana_warn_missing_xtc").format(path=xtc),
            )
            return

        cmd = [self._get_gmx_path(), "check", "-f", xtc, "-s", tpr]
        self.run_requested.emit([cmd], wd, tr("ana_step_file_check"), None)

    def check_file_status(self):
        """检查分析所需的核心文件是否存在"""
        wd = self._get_work_dir()
        if not wd:
            self.log_requested.emit(tr("ana_err_no_workdir"), "error")
            return

        required_files = [
            ("tpr", tr("ana_status_lbl_tpr"), self.ana_input_tpr.text().strip() or "md.tpr"),
            ("xtc", tr("ana_status_lbl_xtc"), self.ana_input_xtc.text().strip() or "md.xtc"),
            ("ndx", tr("ana_status_lbl_ndx"), self.ana_index.text().strip() or "index.ndx"),
            ("gro", tr("ana_status_lbl_gro"), self.ana_input_gro.text().strip() or "ref.gro"),
        ]

        status_msg = [tr("ana_status_header"), ""]
        all_ok = True
        for role, name, fname in required_files:
            path = fname if os.path.isabs(fname) else os.path.join(wd, fname)
            exists = os.path.exists(path)
            size = os.path.getsize(path) if exists else 0
            status = tr("ana_status_exists") if exists else tr("ana_status_missing")
            size_str = f" ({size/1024/1024:.1f} MB)" if exists else ""
            status_msg.append(f"{name}: {fname} {status}{size_str}")
            if not exists and role in ("tpr", "xtc"):
                all_ok = False

        status_msg.append("")
        status_msg.append(
            tr("ana_status_all_ok") if all_ok else tr("ana_status_some_missing")
        )
        self.log_requested.emit("\n".join(status_msg), "info" if all_ok else "warning")

    def run_analysis(self, key: str, custom_wd: Optional[str] = None):
        wd = custom_wd or self._get_work_dir()
        if not wd:
            self.log_requested.emit(tr("ana_err_no_workdir"), "error")
            return

        gmx = self._get_gmx_path()
        files = {
            "wd": wd,
            "tpr": self.ana_input_tpr.text().strip() or "md.tpr",
            "xtc": self.ana_input_xtc.text().strip() or "md.xtc",
            "gro": self.ana_input_gro.text().strip() or "md.gro",
            "edr": self.ana_input_edr.text().strip() or "md.edr",
            "ndx": self.ana_index.text().strip(),
        }
        if key not in self.analysis_widgets:
            self.log_requested.emit(tr("ana_err_unknown_type").format(key=key), "error")
            return

        w = self.analysis_widgets[key]
        opts = {
            "b": self.ana_b.value(),
            "e": self.ana_e.value(),
            "dt": self.ana_dt.value(),
            "sel": w["sel"].text().strip(),
            "ref": w["ref"].text().strip(),
            "out": w["out"].text().strip(),
        }

        result = build_analysis_command(key, gmx, files, opts)
        if result is None:
            self.log_requested.emit(tr("ana_err_unknown_type").format(key=key), "error")
            return
        cmd, step_name, stdin_in = result
        self.run_requested.emit([cmd], wd, step_name, stdin_in)

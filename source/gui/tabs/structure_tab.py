# -*- coding: utf-8 -*-
"""
Part 2: 结构处理工具独立页面组件
从 main_window.py 拆分抽离。
负责：
1. 结构输入与索引文件选择 (PDB/GRO/NDX)
2. 核心结构准备：gmx make_ndx (含快捷原子组选择表达式)、pdb2gmx、editconf、genrestr、genconf
3. 结构转换与验证：格式转换/盒子编辑、gmx check 结构校验、gmx dump 信息查看
4. 显式接口解耦：通过 get_md_ff 注入获取力场参数，不跨层直接访问父对象
5. 命令构建并通过统一信号 run_requested 上抛至主窗口任务调度器
6. 国际化：全部可见文案通过 gui.i18n_bind 声明式绑定，retranslate_ui 一键刷新
"""

import os
from typing import Optional, Callable

from gui.qt_compat import pyqtSignal
from gui.qt_compat import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QLineEdit,
    QPushButton, QGroupBox, QScrollArea, QFileDialog, QMessageBox
)

from simulation.analysis import build_structure_tool_command
from gui.i18n import tr
from gui.i18n_bind import bind_placeholder, bind_text, bind_tooltip, retranslate_tree

class StructureTab(QWidget):
    """Part 2: 结构处理工具独立页面组件

    Signals:
        run_requested(cmd, work_dir, step_name): 请求主调度器执行构建好的命令链
        log_requested(message, level): 请求向主日志视口追加日志
    """

    run_requested = pyqtSignal(object, str, str)
    log_requested = pyqtSignal(str, str)

    def __init__(
        self,
        get_work_dir: Optional[Callable[[], str]] = None,
        get_gmx_path: Optional[Callable[[], str]] = None,
        get_md_ff: Optional[Callable[[], str]] = None,
        parent: Optional[QWidget] = None
    ):
        super().__init__(parent)
        self._get_work_dir = get_work_dir or (lambda: os.getcwd())
        self._get_gmx_path = get_gmx_path or (lambda: "gmx")
        self._get_md_ff = get_md_ff or (lambda: "")
        self.struc_widgets = {}

        self._init_ui()

    def _browse_file(self, line_edit: QLineEdit, title_key: str = "fd_select_file", filter_key: str = "fd_all_files"):
        """通用文件浏览对话框（标题 / 过滤器按点击时的当前语言解析）"""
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

        # 通用参数
        self.common_group = bind_text(QGroupBox(), "struc_common_group")
        cgrid = QGridLayout(self.common_group)

        self.struc_input, struc_input_layout = self._create_file_input(
            "protein.pdb", "protein.pdb", "fd_pdb_filter", "fd_select_input_struct"
        )
        self.struc_index, struc_idx_layout = self._create_file_input(
            "", "", "fd_ndx_filter", "fd_ndx_title", placeholder_key="ph_index_optional"
        )

        cgrid.addWidget(bind_text(QLabel(), "struc_lbl_input_struct"), 0, 0)
        cgrid.addLayout(struc_input_layout, 0, 1)
        cgrid.addWidget(bind_text(QLabel(), "lbl_index_file"), 0, 2)
        cgrid.addLayout(struc_idx_layout, 0, 3)

        vbox.addWidget(self.common_group)

        # === 第零组: 有机光电分子 / MolForge / Sobtop / ACPYPE 体系包一键导入 ===
        self.bundle_import_group = bind_text(QGroupBox(), "struc_bundle_group")
        self.bundle_import_group.setProperty("role", "phaseGroup")
        bgrid = QGridLayout(self.bundle_import_group)
        self.bundle_src_edit = QLineEdit()
        bind_placeholder(self.bundle_src_edit, "struc_ph_bundle_src")
        b_dir_btn = bind_text(QPushButton(), "struc_btn_pick_dir")
        b_dir_btn.setProperty("role", "browseBtn")
        b_dir_btn.clicked.connect(self._browse_bundle_dir)
        b_zip_btn = bind_text(QPushButton(), "struc_btn_pick_zip")
        b_zip_btn.setProperty("role", "browseBtn")
        b_zip_btn.clicked.connect(self._browse_bundle_zip)
        self.import_bundle_btn = bind_text(QPushButton(), "struc_btn_import_bundle")
        self.import_bundle_btn.setProperty("role", "primaryRun")
        self.import_bundle_btn.clicked.connect(self._run_import_bundle)
        bgrid.addWidget(bind_text(QLabel(), "struc_lbl_bundle_src"), 0, 0)
        bgrid.addWidget(self.bundle_src_edit, 0, 1)
        bgrid.addWidget(b_dir_btn, 0, 2)
        bgrid.addWidget(b_zip_btn, 0, 3)
        bgrid.addWidget(self.import_bundle_btn, 0, 4)
        vbox.addWidget(self.bundle_import_group)

        self.struc_widgets = {}

        # === 第一组: 核心结构准备 ===
        self.prep_group = bind_text(QGroupBox(), "struc_prep_group")
        self.prep_group.setProperty("role", "phaseGroup")
        prep_layout = QVBoxLayout(self.prep_group)
        prep_layout.setSpacing(8)

        # 创建索引 (gmx make_ndx)
        ndx_grp = bind_text(QGroupBox(), "struc_ndx_group")
        ndx_grp.setProperty("role", "toolCard")
        ndx_g = QGridLayout(ndx_grp)
        ndx_g.addWidget(bind_text(QLabel(), "struc_ndx_desc"), 0, 0, 1, 4)

        ndx_out_edit = QLineEdit("index.ndx")
        ndx_opt_edit = QLineEdit()
        bind_placeholder(ndx_opt_edit, "ph_select_resname")

        ndx_run_btn = bind_text(QPushButton(), "struc_btn_run_ndx")
        ndx_run_btn.setProperty("role", "primaryRun")

        ndx_struc_edit, ndx_struc_layout = self._create_file_input(
            "input.gro", "", "fd_gro_filter", "fd_gro_title"
        )
        ndx_g.addWidget(bind_text(QLabel(), "struc_lbl_input_struct"), 1, 0)
        ndx_g.addLayout(ndx_struc_layout, 1, 1)
        ndx_g.addWidget(bind_text(QLabel(), "lbl_output_file"), 1, 2)
        ndx_g.addWidget(ndx_out_edit, 1, 3)

        ndx_g.addWidget(bind_text(QLabel(), "struc_lbl_quick_select"), 2, 0)
        ndx_btn_layout = QHBoxLayout()
        ndx_btns = [
            ("struc_ndx_quick_protein", "-select 'protein'"),
            ("struc_ndx_quick_ligand", "-select 'resname LIG'"),
            ("struc_ndx_quick_water", "-select 'resname SOL'"),
            ("struc_ndx_quick_ion", "-select 'resname NA CL'"),
            ("struc_ndx_quick_backbone", "-select 'backbone'"),
            ("struc_ndx_quick_sidechain", "-select 'sidechain'"),
        ]
        for btn_key, select_expr in ndx_btns:
            btn = bind_text(QPushButton(), btn_key)
            btn.setProperty("role", "secondaryTool")
            btn.clicked.connect(lambda checked=False, expr=select_expr: ndx_opt_edit.setText(expr))
            ndx_btn_layout.addWidget(btn)
        ndx_g.addLayout(ndx_btn_layout, 2, 1, 1, 3)

        ndx_g.addWidget(bind_text(QLabel(), "struc_lbl_custom_select"), 3, 0)
        ndx_custom_edit = QLineEdit()
        bind_placeholder(ndx_custom_edit, "struc_ph_ndx_custom")
        ndx_apply_btn = bind_text(QPushButton(), "struc_btn_apply")
        ndx_apply_btn.setProperty("role", "secondaryTool")
        ndx_apply_btn.clicked.connect(lambda: ndx_opt_edit.setText(ndx_custom_edit.text()))
        ndx_g.addWidget(ndx_custom_edit, 3, 1, 1, 2)
        ndx_g.addWidget(ndx_apply_btn, 3, 3)

        ndx_g.addWidget(bind_text(QLabel(), "lbl_extra_options"), 4, 0)
        ndx_g.addWidget(ndx_opt_edit, 4, 1, 1, 2)
        ndx_g.addWidget(ndx_run_btn, 4, 3)

        self.struc_widgets["gmx make_ndx"] = {
            "out": ndx_out_edit,
            "opt": ndx_opt_edit,
            "run_btn": ndx_run_btn,
            "ndx_struc": ndx_struc_edit,
            "custom": ndx_custom_edit
        }
        ndx_run_btn.clicked.connect(lambda: self.run_structure_tool("gmx make_ndx"))
        prep_layout.addWidget(ndx_grp)

        # (工具键, 标题 i18n 键, 描述 i18n 键, 默认输出文件, 主题色)
        prep_tools = [
            ("editconf", "struc_tool_editconf_title", "struc_tool_editconf_desc", "protein_edit.gro", "#00897B"),
            ("pdb2gmx", "struc_tool_pdb2gmx_title", "struc_tool_pdb2gmx_desc", "protein.gro", "#00897B"),
            ("gmx genrestr", "struc_tool_genrestr_title", "struc_tool_genrestr_desc", "posre.itp", "#00897B"),
            ("genconf", "struc_tool_genconf_title", "struc_tool_genconf_desc", "protein_multi.gro", "#00897B"),
        ]

        for key, title_key, desc_key, default_out, color in prep_tools:
            grp = bind_text(QGroupBox(), title_key)
            grp.setProperty("role", "toolCard")
            g = QGridLayout(grp)
            g.addWidget(bind_text(QLabel(), desc_key), 0, 0, 1, 4)

            out_edit = QLineEdit(default_out)
            opt_edit = QLineEdit()
            bind_placeholder(opt_edit, "ph_extra_opts_optional")

            run_btn = bind_text(QPushButton(), "run_tool")
            run_btn.setProperty("role", "actionBtn")

            g.addWidget(bind_text(QLabel(), "lbl_output_file"), 1, 0)
            g.addWidget(out_edit, 1, 1)
            g.addWidget(bind_text(QLabel(), "lbl_extra_options"), 1, 2)
            g.addWidget(opt_edit, 1, 3)
            g.addWidget(run_btn, 2, 0, 1, 4)

            self.struc_widgets[key] = {
                "out": out_edit,
                "opt": opt_edit,
                "run_btn": run_btn
            }
            run_btn.clicked.connect(lambda checked=False, k=key: self.run_structure_tool(k))
            prep_layout.addWidget(grp)

        vbox.addWidget(self.prep_group)

        # === 第二组: 结构转换与验证 ===
        self.convert_group = bind_text(QGroupBox(), "struc_convert_group")
        self.convert_group.setProperty("role", "phaseGroup")
        convert_layout = QVBoxLayout(self.convert_group)
        convert_layout.setSpacing(8)

        convert_tools = [
            ("editconf_convert", "struc_tool_convert_title", "struc_tool_convert_desc", "output.gro", "#1976D2"),
            ("gmx check", "struc_tool_check_title", "struc_tool_check_desc", "check_report.txt", "#1565C0"),
            ("gmx dump", "struc_tool_dump_title", "struc_tool_dump_desc", "dump_output.txt", "#0D47A1"),
        ]

        for key, title_key, desc_key, default_out, color in convert_tools:
            grp = bind_text(QGroupBox(), title_key)
            grp.setProperty("role", "toolCard")
            g = QGridLayout(grp)
            g.addWidget(bind_text(QLabel(), desc_key), 0, 0, 1, 4)

            out_edit = QLineEdit(default_out)
            opt_edit = QLineEdit()
            bind_placeholder(opt_edit, "struc_ph_extra_opts_conv")
            bind_tooltip(opt_edit, "struc_tip_extra_opts")

            run_btn = bind_text(QPushButton(), "run_tool")
            run_btn.setProperty("role", "actionBtn")

            g.addWidget(bind_text(QLabel(), "lbl_output_file"), 1, 0)
            g.addWidget(out_edit, 1, 1)
            g.addWidget(bind_text(QLabel(), "lbl_extra_options"), 1, 2)
            g.addWidget(opt_edit, 1, 3)
            g.addWidget(run_btn, 2, 0, 1, 4)

            self.struc_widgets[key] = {
                "out": out_edit,
                "opt": opt_edit,
                "run_btn": run_btn
            }
            run_btn.clicked.connect(lambda checked=False, k=key: self.run_structure_tool(k))
            convert_layout.addWidget(grp)

        vbox.addWidget(self.convert_group)

        # 提示信息
        self.tip_label = bind_text(QLabel(), "struc_tip")
        self.tip_label.setProperty("role", "warningBanner")
        vbox.addWidget(self.tip_label)
        vbox.addStretch()

    def run_structure_tool(self, key: str):
        wd = self._get_work_dir()
        if not wd:
            self.log_requested.emit(tr("struc_err_no_workdir"), "error")
            return

        gmx = self._get_gmx_path()
        files = {
            "wd": wd,
            "inp": self.struc_input.text().strip() or "protein.pdb",
            "ndx": self.struc_index.text().strip(),
        }
        if key not in self.struc_widgets:
            self.log_requested.emit(
                tr("struc_err_unknown_tool").format(key=key),
                "error",
            )
            return

        w = self.struc_widgets[key]
        out = w["out"].text().strip()
        opt = w["opt"].text().strip()

        # pdb2gmx 需要力场，make_ndx 可选 ndx 输入；editconf_convert 复用 editconf 构建器
        md_ff = self._get_md_ff()
        ndx_inp_val = w.get("ndx_struc", None)
        if ndx_inp_val is not None:
            ndx_inp_val = ndx_inp_val.text().strip()

        tool_key = "editconf" if key == "editconf_convert" else key
        result = build_structure_tool_command(
            tool_key, gmx, files, out, opt, md_ff=md_ff, ndx_inp_val=ndx_inp_val
        )
        if result is None:
            self.log_requested.emit(
                tr("struc_err_unknown_tool").format(key=key),
                "error",
            )
            return
        cmd, step_name = result
        self.run_requested.emit([cmd], wd, step_name)

    def set_running_state(self, running: bool):
        if hasattr(self, "import_bundle_btn"):
            self.import_bundle_btn.setEnabled(not running)
        for w in self.struc_widgets.values():
            w["run_btn"].setEnabled(not running)

    def get_config(self) -> dict:
        cfg = {
            "struc_input": self.struc_input.text().strip(),
            "struc_index": self.struc_index.text().strip(),
            "tools": {}
        }
        for k, w in self.struc_widgets.items():
            cfg["tools"][k] = {
                "out": w["out"].text().strip(),
                "opt": w["opt"].text().strip()
            }
            if "ndx_struc" in w:
                cfg["tools"][k]["ndx_struc"] = w["ndx_struc"].text().strip()
            if "custom" in w:
                cfg["tools"][k]["custom"] = w["custom"].text().strip()
        return cfg

    def set_config(self, data: dict):
        if not isinstance(data, dict):
            return
        if "struc_input" in data:
            self.struc_input.setText(str(data["struc_input"]))
        if "struc_index" in data:
            self.struc_index.setText(str(data["struc_index"]))
        if "tools" in data and isinstance(data["tools"], dict):
            for k, tool_data in data["tools"].items():
                if k in self.struc_widgets and isinstance(tool_data, dict):
                    if "out" in tool_data:
                        self.struc_widgets[k]["out"].setText(str(tool_data["out"]))
                    if "opt" in tool_data:
                        self.struc_widgets[k]["opt"].setText(str(tool_data["opt"]))
                    if "ndx_struc" in tool_data and "ndx_struc" in self.struc_widgets[k]:
                        self.struc_widgets[k]["ndx_struc"].setText(str(tool_data["ndx_struc"]))
                    if "custom" in tool_data and "custom" in self.struc_widgets[k]:
                        self.struc_widgets[k]["custom"].setText(str(tool_data["custom"]))

    def retranslate_ui(self, lang: str):
        """刷新本页全部可见文案（标签 / 按钮 / 分组标题 / 占位符 / tooltip）。"""
        retranslate_tree(self, lang)

    def _browse_bundle_dir(self):
        wd = self._get_work_dir() or os.getcwd()
        d = QFileDialog.getExistingDirectory(self, tr("struc_dlg_pick_bundle_dir"), wd)
        if d:
            self.bundle_src_edit.setText(d)

    def _browse_bundle_zip(self):
        wd = self._get_work_dir() or os.getcwd()
        f, _ = QFileDialog.getOpenFileName(self, tr("struc_dlg_pick_bundle_zip"), wd, tr("fd_zip_filter"))
        if f:
            self.bundle_src_edit.setText(f)

    def _run_import_bundle(self):
        src = self.bundle_src_edit.text().strip()
        if not src:
            QMessageBox.warning(
                self,
                tr("struc_warn_no_bundle_title"),
                tr("struc_warn_no_bundle_msg"),
            )
            return
        wd = self._get_work_dir() or os.getcwd()
        from simulation.system_importer import import_organic_or_molforge_system

        res = import_organic_or_molforge_system(src, wd)
        if res.status != "OK":
            self.log_requested.emit(
                tr("struc_log_import_fail").format(err=res.error),
                "error",
            )
            QMessageBox.critical(
                self,
                tr("struc_err_import_title"),
                tr("struc_err_import_msg").format(err=res.error),
            )
            return
        self.struc_input.setText(res.gro_file)
        msg = tr("struc_log_import_done").format(
            mode=res.mode,
            gro=res.gro_file,
            atoms=res.total_atoms,
            top=res.top_file,
            charge=res.net_charge,
        )
        self.log_requested.emit(msg, "success")
        for w_msg in res.warnings:
            self.log_requested.emit(
                tr("struc_log_import_warn").format(msg=w_msg),
                "warning",
            )

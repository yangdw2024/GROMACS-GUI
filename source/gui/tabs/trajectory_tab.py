# -*- coding: utf-8 -*-
"""
Part 4: 轨迹预处理与轨迹工具独立页面组件
从 main_window.py 拆分抽离。
负责：
1. 基础轨迹文件输入 (XTC/TPR/NDX)
2. 轨迹预处理五步流水线 (PBC修复、体系居中、旋转/平移拟合、时间截取、降采样)
3. 常用轨迹工具 (trjconv, trjcat, trjorder, trjreshape, trjreduce, trjcluster, trjstrip)
4. 将生成命令通过统一信号 run_requested 上抛至主窗口任务调度器
5. 国际化：全部可见文案通过 gui.i18n_bind 声明式绑定，retranslate_ui 一键刷新；
   下拉项首 token（mol / rot+trans 等）参与命令拼装，翻译不改变生成的 GROMACS 命令
"""

import math
import os
import subprocess
from typing import Optional, Callable

from gui.qt_compat import pyqtSignal
from gui.qt_compat import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QLineEdit,
    QPushButton, QComboBox, QDoubleSpinBox, QGroupBox, QScrollArea,
    QFileDialog, QMessageBox
)

from simulation.analysis import (
    build_trajectory_tool_command,
    build_preprocessing_commands
)
from gui.i18n import tr
from gui.i18n_bind import (
    bind_items, bind_placeholder, bind_suffix, bind_text, bind_tooltip, retranslate_tree,
)

def _safe_float(val) -> Optional[float]:
    if isinstance(val, bool) or val is None:
        return None
    try:
        num = float(val)
    except (TypeError, ValueError):
        return None
    return num if math.isfinite(num) else None


def _select_combo_by_text_or_token(combo: QComboBox, raw_val) -> None:
    text = str(raw_val).strip()
    if not text:
        return
    idx = combo.findText(text)
    if idx >= 0:
        combo.setCurrentIndex(idx)
        return
    token = text.split()[0].lower()
    for i in range(combo.count()):
        item_text = combo.itemText(i).strip()
        if item_text and item_text.split()[0].lower() == token:
            combo.setCurrentIndex(i)
            return


class TrajectoryTab(QWidget):
    """Part 4: 轨迹处理与预处理流水线独立页面组件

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
        parent: Optional[QWidget] = None
    ):
        super().__init__(parent)
        self._get_work_dir = get_work_dir or (lambda: os.getcwd())
        self._get_gmx_path = get_gmx_path or (lambda: "gmx")
        self.traj_widgets = {}

        self._init_ui()

    def _browse_file(self, line_edit: QLineEdit, title_key: str = "fd_select_file", filter_key: str = "fd_all_files"):
        """通用文件浏览对话框，在工作目录内使用相对文件名，否则填完整路径（标题 / 过滤器按点击时语言解析）"""
        wd = self._get_work_dir() or os.getcwd()
        fname, _ = QFileDialog.getOpenFileName(self, tr(title_key), wd, tr(filter_key))
        if fname:
            if fname.startswith(wd + os.sep) or fname.startswith(wd + "/"):
                line_edit.setText(os.path.basename(fname))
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

        # 1. 通用参数区
        self.common_group = bind_text(QGroupBox(), "traj_common_group")
        cgrid = QGridLayout(self.common_group)

        self.traj_input, traj_input_layout = self._create_file_input(
            "md.xtc", "md.xtc", "fd_traj_filter", "fd_traj_title"
        )
        self.traj_tpr, traj_tpr_layout = self._create_file_input(
            "md.tpr", "md.tpr", "fd_tpr_filter", "fd_tpr_title"
        )
        self.traj_index, traj_idx_layout = self._create_file_input(
            "", "", "fd_ndx_filter", "fd_ndx_title", placeholder_key="ph_index_optional"
        )

        cgrid.addWidget(bind_text(QLabel(), "traj_lbl_input_traj"), 0, 0)
        cgrid.addLayout(traj_input_layout, 0, 1)
        cgrid.addWidget(bind_text(QLabel(), "lbl_tpr_file"), 0, 2)
        cgrid.addLayout(traj_tpr_layout, 0, 3)

        cgrid.addWidget(bind_text(QLabel(), "lbl_index_file"), 1, 0)
        cgrid.addLayout(traj_idx_layout, 1, 1)

        vbox.addWidget(self.common_group)

        # 2. 预处理流水线
        self.prep_group = bind_text(QGroupBox(), "traj_prep_group")
        self.prep_group.setProperty("role", "phaseGroup")
        prep_layout = QVBoxLayout(self.prep_group)
        prep_layout.setSpacing(8)

        self.prep_desc = bind_text(QLabel(), "traj_prep_desc")
        self.prep_desc.setWordWrap(True)
        self.prep_desc.setProperty("role", "desc")
        prep_layout.addWidget(self.prep_desc)

        prep_grid = QGridLayout()
        prep_grid.setSpacing(6)

        # Step 1: PBC修复
        prep_grid.addWidget(bind_text(QLabel(), "traj_step1_pbc"), 0, 0)
        self.prep_pbc = bind_items(QComboBox(), [
            "traj_pbc_mol", "traj_pbc_res", "traj_pbc_atom",
            "traj_pbc_nojump", "traj_pbc_whole", "traj_pbc_cluster",
        ])
        prep_grid.addWidget(self.prep_pbc, 0, 1)

        # Step 2: 体系居中
        prep_grid.addWidget(bind_text(QLabel(), "traj_step2_center"), 0, 2)
        self.prep_center = QLineEdit("Protein")
        bind_placeholder(self.prep_center, "traj_ph_center_group")
        prep_grid.addWidget(self.prep_center, 0, 3)

        # Step 3: 拟合
        prep_grid.addWidget(bind_text(QLabel(), "traj_step3_fit"), 1, 0)
        self.prep_fit = bind_items(QComboBox(), [
            "traj_fit_rottrans", "traj_fit_trans", "traj_fit_rot", "traj_fit_none",
        ])
        prep_grid.addWidget(self.prep_fit, 1, 1)

        prep_grid.addWidget(bind_text(QLabel(), "traj_lbl_fit_ref"), 1, 2)
        self.prep_fit_ref = QLineEdit("Protein")
        bind_placeholder(self.prep_fit_ref, "traj_ph_fit_ref")
        prep_grid.addWidget(self.prep_fit_ref, 1, 3)

        # Step 4: 截取时间
        prep_grid.addWidget(bind_text(QLabel(), "traj_step4_start"), 2, 0)
        self.prep_b = bind_suffix(QDoubleSpinBox(), "suffix_ps_from_start")
        self.prep_b.setRange(0, 1000000)
        self.prep_b.setValue(0)
        self.prep_b.setDecimals(1)
        prep_grid.addWidget(self.prep_b, 2, 1)

        prep_grid.addWidget(bind_text(QLabel(), "traj_lbl_end_time_ps"), 2, 2)
        self.prep_e = bind_suffix(QDoubleSpinBox(), "suffix_ps_to_end")
        self.prep_e.setRange(0, 1000000)
        self.prep_e.setValue(0)
        self.prep_e.setDecimals(1)
        prep_grid.addWidget(self.prep_e, 2, 3)

        # Step 5: 降采样
        prep_grid.addWidget(bind_text(QLabel(), "traj_step5_dt"), 3, 0)
        self.prep_dt = bind_suffix(QDoubleSpinBox(), "suffix_ps_no_downsample")
        self.prep_dt.setRange(0, 100000)
        self.prep_dt.setValue(0)
        self.prep_dt.setDecimals(1)
        prep_grid.addWidget(self.prep_dt, 3, 1)

        prep_grid.addWidget(bind_text(QLabel(), "lbl_output_name"), 3, 2)
        self.prep_output = QLineEdit("md_clean.xtc")
        prep_grid.addWidget(self.prep_output, 3, 3)

        prep_layout.addLayout(prep_grid)

        # 运行按钮
        self.prep_run_btn = bind_text(QPushButton(), "traj_prep_btn")
        self.prep_run_btn.setProperty("role", "primaryRun")
        self.prep_run_btn.clicked.connect(self.run_preprocessing_pipeline)
        prep_layout.addWidget(self.prep_run_btn)

        vbox.addWidget(self.prep_group)

        # 3. 各独立轨迹工具 (工具键, 标题 i18n 键, 描述 i18n 键, 默认输出文件)
        tools = [
            ("trjconv", "traj_tool_trjconv_title", "traj_tool_trjconv_desc", "md_fit.xtc"),
            ("trjcat", "traj_tool_trjcat_title", "traj_tool_trjcat_desc", "combined.xtc"),
            ("trjorder", "traj_tool_trjorder_title", "traj_tool_trjorder_desc", "ordered.xtc"),
            ("trjreshape", "traj_tool_trjreshape_title", "traj_tool_trjreshape_desc", "reshaped.xtc"),
            ("trjreduce", "traj_tool_trjreduce_title", "traj_tool_trjreduce_desc", "reduced.xtc"),
            ("trjcluster", "traj_tool_trjcluster_title", "traj_tool_trjcluster_desc", "cluster.pdb"),
            ("trjstrip", "traj_tool_trjstrip_title", "traj_tool_trjstrip_desc", "protein.xtc"),
        ]

        self.traj_widgets = {}
        for key, title_key, desc_key, default_out in tools:
            grp = bind_text(QGroupBox(), title_key)
            grp.setProperty("role", "toolCard")
            g = QGridLayout(grp)
            g.addWidget(bind_text(QLabel(), desc_key), 0, 0, 1, 4)

            out_edit = QLineEdit(default_out)
            opt_edit = QLineEdit()
            bind_placeholder(opt_edit, "traj_ph_tool_opts")

            run_btn = bind_text(QPushButton(), "run_tool")
            run_btn.setProperty("role", "actionBtn")

            g.addWidget(bind_text(QLabel(), "lbl_output_file"), 1, 0)
            g.addWidget(out_edit, 1, 1)
            g.addWidget(bind_text(QLabel(), "lbl_extra_options"), 1, 2)
            g.addWidget(opt_edit, 1, 3)

            g.addWidget(run_btn, 2, 0, 1, 4)

            self.traj_widgets[key] = {
                "out": out_edit,
                "opt": opt_edit,
                "run_btn": run_btn
            }
            run_btn.clicked.connect(lambda checked=False, k=key: self.run_trajectory_tool(k))
            vbox.addWidget(grp)

        vbox.addStretch()

    def run_preprocessing_pipeline(self):
        """一键执行轨迹预处理五步法"""
        wd = self._get_work_dir()
        if not wd:
            self.log_requested.emit(tr("traj_err_no_workdir"), "error")
            return

        gmx = self._get_gmx_path()
        xtc = self.traj_input.text().strip() or "md.xtc"
        tpr = self.traj_tpr.text().strip() or "md.tpr"
        ndx = self.traj_index.text().strip()

        # 检查输入文件（兼容绝对路径与相对路径）
        xtc_path = xtc if os.path.isabs(xtc) else os.path.join(wd, xtc)
        tpr_path = tpr if os.path.isabs(tpr) else os.path.join(wd, tpr)
        if not os.path.exists(xtc_path):
            QMessageBox.warning(
                self,
                tr("traj_warn_title"),
                tr("traj_warn_missing_xtc").format(path=xtc),
            )
            return
        if not os.path.exists(tpr_path):
            QMessageBox.warning(
                self,
                tr("traj_warn_title"),
                tr("traj_warn_missing_tpr").format(path=tpr),
            )
            return

        params = {
            "wd": wd, "xtc": xtc, "tpr": tpr, "ndx": ndx,
            "pbc_mode": self.prep_pbc.currentText().split()[0],
            "center_group": self.prep_center.text().strip(),
            "fit_mode": self.prep_fit.currentText().split()[0],
            "fit_ref": self.prep_fit_ref.text().strip(),
            "b": self.prep_b.value(), "e": self.prep_e.value(),
            "dt": self.prep_dt.value(),
            "output": self.prep_output.text().strip() or "md_clean.xtc",
        }
        commands = build_preprocessing_commands(gmx, params)

        self.log_requested.emit(
            tr("traj_log_prep_start").format(xtc=xtc, output=params["output"]),
            "info",
        )
        temp_files = []
        try:
            for i, (cmd, step_name, echo_prefix, out_file) in enumerate(commands, 1):
                self.log_requested.emit(f"[{i}/{len(commands)}] {step_name}", "info")
                if out_file.startswith("_prep_"):
                    temp_files.append(os.path.join(wd, out_file))
                if echo_prefix:
                    # 安全解析 "echo 0 0 | " 形式为 stdin 文本，禁止 shell=True
                    cleaned = echo_prefix.strip().rstrip("|").strip()
                    if cleaned.lower().startswith("echo "):
                        cleaned = cleaned[5:].strip()
                    stdin_text = "\n".join(cleaned.split()) + "\n" if cleaned else None
                    self.log_requested.emit(
                        tr("traj_log_exec").format(cmd=" ".join(str(x) for x in cmd)),
                        "cmd",
                    )
                    try:
                        startupinfo = None
                        if os.name == "nt":
                            startupinfo = subprocess.STARTUPINFO()
                            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                        result = subprocess.run(
                            [str(x) for x in cmd],
                            input=stdin_text,
                            shell=False,
                            cwd=wd,
                            capture_output=True,
                            text=True,
                            encoding="utf-8",
                            errors="replace",
                            timeout=3600,
                            startupinfo=startupinfo,
                        )
                        if result.returncode == 0:
                            self.log_requested.emit(
                                tr("traj_log_step_done").format(step=step_name),
                                "success",
                            )
                        else:
                            err = (
                                result.stderr[:500]
                                if result.stderr
                                else tr("traj_log_unknown_err")
                            )
                            self.log_requested.emit(
                                tr("traj_log_step_fail").format(step=step_name, err=err),
                                "error",
                            )
                            return
                    except Exception as e:
                        self.log_requested.emit(
                            tr("traj_log_step_exc").format(step=step_name, err=str(e)),
                            "error",
                        )
                        return
                else:
                    self.run_requested.emit([cmd], wd, step_name)
        finally:
            # 仅在整条流水线结束或中止后统一清理 _prep_* 中间文件，避免误删下一步输入
            for tmp_path in temp_files:
                if os.path.exists(tmp_path):
                    try:
                        os.remove(tmp_path)
                    except OSError:
                        pass

        self.log_requested.emit(
            tr("traj_log_prep_done").format(output=params["output"]),
            "success",
        )

    def run_trajectory_tool(self, key: str):
        wd = self._get_work_dir()
        if not wd:
            self.log_requested.emit(tr("traj_err_no_workdir"), "error")
            return

        gmx = self._get_gmx_path()
        files = {
            "wd": wd,
            "inp": self.traj_input.text().strip() or "md.xtc",
            "tpr": self.traj_tpr.text().strip() or "md.tpr",
            "ndx": self.traj_index.text().strip(),
        }
        if key not in self.traj_widgets:
            self.log_requested.emit(
                tr("traj_err_unknown_tool").format(key=key),
                "error",
            )
            return

        w = self.traj_widgets[key]
        opt = w["opt"].text().strip()

        result = build_trajectory_tool_command(key, gmx, files, opt)
        if result is None:
            self.log_requested.emit(
                tr("traj_err_unknown_tool").format(key=key),
                "error",
            )
            return
        cmd, step_name = result
        self.run_requested.emit([cmd], wd, step_name)

    def set_running_state(self, running: bool):
        if hasattr(self, "prep_run_btn"):
            self.prep_run_btn.setEnabled(not running)
        for w in self.traj_widgets.values():
            w["run_btn"].setEnabled(not running)

    def get_config(self) -> dict:
        cfg = {
            "traj_input": self.traj_input.text().strip(),
            "traj_tpr": self.traj_tpr.text().strip(),
            "traj_index": self.traj_index.text().strip(),
            "prep_pbc": self.prep_pbc.currentText(),
            "prep_center": self.prep_center.text().strip(),
            "prep_fit": self.prep_fit.currentText(),
            "prep_fit_ref": self.prep_fit_ref.text().strip(),
            "prep_b": self.prep_b.value(),
            "prep_e": self.prep_e.value(),
            "prep_dt": self.prep_dt.value(),
            "prep_output": self.prep_output.text().strip(),
            "tools": {}
        }
        for k, w in self.traj_widgets.items():
            cfg["tools"][k] = {
                "out": w["out"].text().strip(),
                "opt": w["opt"].text().strip()
            }
        return cfg

    def set_config(self, data: dict):
        if not isinstance(data, dict):
            return
        if "traj_input" in data:
            self.traj_input.setText(str(data["traj_input"]))
        if "traj_tpr" in data:
            self.traj_tpr.setText(str(data["traj_tpr"]))
        if "traj_index" in data:
            self.traj_index.setText(str(data["traj_index"]))
        if "prep_pbc" in data:
            _select_combo_by_text_or_token(self.prep_pbc, data["prep_pbc"])
        if "prep_center" in data:
            self.prep_center.setText(str(data["prep_center"]))
        if "prep_fit" in data:
            _select_combo_by_text_or_token(self.prep_fit, data["prep_fit"])
        if "prep_fit_ref" in data:
            self.prep_fit_ref.setText(str(data["prep_fit_ref"]))
        if "prep_b" in data:
            val = _safe_float(data["prep_b"])
            if val is not None:
                self.prep_b.setValue(val)
        if "prep_e" in data:
            val = _safe_float(data["prep_e"])
            if val is not None:
                self.prep_e.setValue(val)
        if "prep_dt" in data:
            val = _safe_float(data["prep_dt"])
            if val is not None:
                self.prep_dt.setValue(val)
        if "prep_output" in data:
            self.prep_output.setText(str(data["prep_output"]))
        if "tools" in data and isinstance(data["tools"], dict):
            for k, tool_data in data["tools"].items():
                if k in self.traj_widgets and isinstance(tool_data, dict):
                    if "out" in tool_data:
                        self.traj_widgets[k]["out"].setText(str(tool_data["out"]))
                    if "opt" in tool_data:
                        self.traj_widgets[k]["opt"].setText(str(tool_data["opt"]))

    def retranslate_ui(self, lang: str):
        """刷新本页全部可见文案（标签 / 分组 / 下拉项 / 占位符 / 单位后缀 / 按钮）。"""
        retranslate_tree(self, lang)

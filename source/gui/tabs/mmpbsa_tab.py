# -*- coding: utf-8 -*-
"""
Part 6: MMPBSA 结合自由能计算独立页面组件 (已完整治理 Issue #5)
负责：
1. 输入文件配置 (tpr, xtc, ndx, top) 及实际 NDX 组自动解析与受体/配体索引组选择；
2. 采样参数与时间->帧精确换算 (start_ps, end_ps, interval_ps, traj_dt_ps) 并生成 mmpbsa.in；
3. 并行计算控制 (MPI mpirun -np) 与结果图表参数导出规格 (mmpbsa_plot_spec.json)；
4. 外部 gmx_MMPBSA 环境前置探测与缺失阻断；
5. 非蛋白/有机电子材料体系实验性提示声明。
"""

import json
import math
import os
from typing import Optional, Callable

from gui.qt_compat import pyqtSignal
from gui.qt_compat import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QLineEdit,
    QPushButton, QComboBox, QSpinBox, QDoubleSpinBox, QGroupBox, QScrollArea
)

from simulation.analysis import (
    build_mmpbsa_command,
    build_mmpbsa_input_file,
    convert_ps_to_mmpbsa_frames,
    detect_gmx_mmpbsa_runner,
    parse_ndx_groups,
)
from gui.i18n import tr
from gui.i18n_bind import bind_suffix, bind_text, bind_tooltip, retranslate_tree


def _safe_float(val) -> Optional[float]:
    if isinstance(val, bool) or val is None:
        return None
    try:
        num = float(val)
    except (TypeError, ValueError):
        return None
    return num if math.isfinite(num) else None


def _safe_int(val) -> Optional[int]:
    if isinstance(val, bool) or val is None:
        return None
    try:
        return int(val)
    except (TypeError, ValueError):
        return None


class MmpbsaTab(QWidget):
    """MMPBSA 结合自由能计算页面组件

    Signals:
        run_requested(cmd, work_dir, step_name): 请求主调度器执行构建好的命令链
        log_requested(message, level): 请求向主日志视口追加日志
    """

    run_requested = pyqtSignal(object, str, str)
    log_requested = pyqtSignal(str, str)

    def __init__(
        self,
        get_work_dir: Optional[Callable[[], str]] = None,
        detect_runner: Optional[Callable[[], tuple]] = None,
        parent: Optional[QWidget] = None
    ):
        super().__init__(parent)
        self._get_work_dir = get_work_dir or (lambda: os.getcwd())
        self._detect_runner = detect_runner or detect_gmx_mmpbsa_runner
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        layout.addWidget(scroll)

        content = QWidget()
        scroll.setWidget(content)
        vbox = QVBoxLayout(content)
        vbox.setSpacing(14)
        vbox.setContentsMargins(8, 10, 8, 10)

        self.info_label = bind_text(QLabel(), "mmpbsa_info")
        self.info_label.setWordWrap(True)
        self.info_label.setProperty("role", "desc")
        vbox.addWidget(self.info_label)

        self.exp_banner = bind_text(QLabel(), "mmpbsa_exp_banner")
        self.exp_banner.setWordWrap(True)
        self.exp_banner.setProperty("role", "warningBanner")
        vbox.addWidget(self.exp_banner)

        # 1. 输入文件与索引组
        self.inp_group = bind_text(QGroupBox(), "mmpbsa_inp_group")
        igrid = QGridLayout(self.inp_group)

        self.mmpbsa_tpr = QLineEdit("md.tpr")
        self.mmpbsa_xtc = QLineEdit("md.xtc")
        self.mmpbsa_index = QLineEdit("index.ndx")
        self.mmpbsa_top = QLineEdit("topol.top")

        self.mmpbsa_rec_group = QLineEdit("1")
        bind_tooltip(self.mmpbsa_rec_group, "mmpbsa_tip_rec_group")
        self.mmpbsa_lig_group = QLineEdit("13")
        bind_tooltip(self.mmpbsa_lig_group, "mmpbsa_tip_lig_group")
        self.mmpbsa_scan_ndx_btn = bind_text(QPushButton(), "mmpbsa_btn_scan_ndx")
        self.mmpbsa_scan_ndx_btn.setProperty("role", "secondaryTool")
        self.mmpbsa_scan_ndx_btn.clicked.connect(self.scan_ndx_groups)

        igrid.addWidget(bind_text(QLabel(), "lbl_run_input"), 0, 0)
        igrid.addWidget(self.mmpbsa_tpr, 0, 1)
        igrid.addWidget(bind_text(QLabel(), "lbl_traj_file"), 0, 2)
        igrid.addWidget(self.mmpbsa_xtc, 0, 3)

        igrid.addWidget(bind_text(QLabel(), "lbl_index_file"), 1, 0)
        igrid.addWidget(self.mmpbsa_index, 1, 1)
        igrid.addWidget(bind_text(QLabel(), "mmpbsa_lbl_top_file"), 1, 2)
        igrid.addWidget(self.mmpbsa_top, 1, 3)

        igrid.addWidget(bind_text(QLabel(), "mmpbsa_lbl_rec_group"), 2, 0)
        igrid.addWidget(self.mmpbsa_rec_group, 2, 1)
        igrid.addWidget(bind_text(QLabel(), "mmpbsa_lbl_lig_group"), 2, 2)
        igrid.addWidget(self.mmpbsa_lig_group, 2, 3)
        igrid.addWidget(self.mmpbsa_scan_ndx_btn, 3, 0, 1, 4)

        vbox.addWidget(self.inp_group)

        # 2. 采样与计算参数
        self.sam_group = bind_text(QGroupBox(), "mmpbsa_sam_group")
        sgrid = QGridLayout(self.sam_group)

        self.mmpbsa_start = QDoubleSpinBox()
        self.mmpbsa_start.setRange(0, 1000000)
        self.mmpbsa_start.setValue(0)
        self.mmpbsa_start.setDecimals(1)
        self.mmpbsa_start.setSuffix(" ps")

        self.mmpbsa_end = bind_suffix(QDoubleSpinBox(), "suffix_ps_to_end")
        self.mmpbsa_end.setRange(0, 1000000)
        self.mmpbsa_end.setValue(0)
        self.mmpbsa_end.setDecimals(1)

        self.mmpbsa_interval = QDoubleSpinBox()
        self.mmpbsa_interval.setRange(1, 100000)
        self.mmpbsa_interval.setValue(1000)
        self.mmpbsa_interval.setDecimals(0)
        self.mmpbsa_interval.setSuffix(" ps")

        self.mmpbsa_traj_dt = bind_suffix(QDoubleSpinBox(), "suffix_ps_per_frame")
        self.mmpbsa_traj_dt.setDecimals(2)
        self.mmpbsa_traj_dt.setRange(0.01, 100000.0)
        self.mmpbsa_traj_dt.setValue(10.0)
        bind_tooltip(self.mmpbsa_traj_dt, "mmpbsa_tip_traj_dt")

        self.mmpbsa_nt = QSpinBox()
        self.mmpbsa_nt.setRange(1, 64)
        self.mmpbsa_nt.setValue(4)

        sgrid.addWidget(bind_text(QLabel(), "mmpbsa_lbl_start_time"), 0, 0)
        sgrid.addWidget(self.mmpbsa_start, 0, 1)
        sgrid.addWidget(bind_text(QLabel(), "mmpbsa_lbl_end_time"), 0, 2)
        sgrid.addWidget(self.mmpbsa_end, 0, 3)

        sgrid.addWidget(bind_text(QLabel(), "mmpbsa_lbl_interval"), 1, 0)
        sgrid.addWidget(self.mmpbsa_interval, 1, 1)
        sgrid.addWidget(bind_text(QLabel(), "mmpbsa_lbl_traj_dt"), 1, 2)
        sgrid.addWidget(self.mmpbsa_traj_dt, 1, 3)

        sgrid.addWidget(bind_text(QLabel(), "mmpbsa_lbl_nt"), 2, 0)
        sgrid.addWidget(self.mmpbsa_nt, 2, 1)

        vbox.addWidget(self.sam_group)

        # 3. 结果图片输出设置
        self.img_group = bind_text(QGroupBox(), "mmpbsa_img_group")
        imgrid = QGridLayout(self.img_group)

        self.mmpbsa_fmt = QComboBox()
        self.mmpbsa_fmt.addItems(["png", "pdf", "svg", "jpg", "tiff"])

        self.mmpbsa_width = QDoubleSpinBox()
        self.mmpbsa_width.setRange(1, 50)
        self.mmpbsa_width.setValue(8)
        self.mmpbsa_width.setDecimals(1)
        self.mmpbsa_width.setSuffix(" inch")

        self.mmpbsa_height = QDoubleSpinBox()
        self.mmpbsa_height.setRange(1, 50)
        self.mmpbsa_height.setValue(6)
        self.mmpbsa_height.setDecimals(1)
        self.mmpbsa_height.setSuffix(" inch")

        imgrid.addWidget(bind_text(QLabel(), "mmpbsa_lbl_fmt"), 0, 0)
        imgrid.addWidget(self.mmpbsa_fmt, 0, 1)
        imgrid.addWidget(bind_text(QLabel(), "mmpbsa_lbl_width"), 0, 2)
        imgrid.addWidget(self.mmpbsa_width, 0, 3)

        imgrid.addWidget(bind_text(QLabel(), "mmpbsa_lbl_height"), 1, 0)
        imgrid.addWidget(self.mmpbsa_height, 1, 1)

        vbox.addWidget(self.img_group)

        # 4. 运行按钮
        run_layout = QHBoxLayout()
        self.mmpbsa_run_btn = bind_text(QPushButton(), "mmpbsa_run_btn")
        self.mmpbsa_run_btn.setProperty("role", "primaryRun")
        self.mmpbsa_run_btn.setMinimumHeight(34)
        self.mmpbsa_run_btn.clicked.connect(self.run_mmpbsa)
        run_layout.addStretch()
        run_layout.addWidget(self.mmpbsa_run_btn)
        run_layout.addStretch()
        vbox.addLayout(run_layout)

        vbox.addStretch()

    def scan_ndx_groups(self):
        wd = self._get_work_dir()
        if not wd:
            return []
        ndx_name = self.mmpbsa_index.text().strip() or "index.ndx"
        ndx_path = ndx_name if os.path.isabs(ndx_name) else os.path.join(wd, ndx_name)
        groups = parse_ndx_groups(ndx_path)
        if not groups:
            self.log_requested.emit(
                tr("mmpbsa_warn_no_ndx").format(path=ndx_path),
                "warning",
            )
            return []
        summary = ", ".join(f"{idx}:{name}" for idx, name in groups)
        self.log_requested.emit(
            tr("mmpbsa_log_ndx_done").format(count=len(groups), summary=summary),
            "info",
        )
        return groups

    def run_mmpbsa(self):
        wd = self._get_work_dir()
        if not wd:
            return

        # 1. 前置环境检测
        runner_prefix, env_msg = self._detect_runner()
        if not runner_prefix:
            self.log_requested.emit(env_msg, "error")
            return

        files = {
            "tpr": self.mmpbsa_tpr.text().strip() or "md.tpr",
            "xtc": self.mmpbsa_xtc.text().strip() or "md.xtc",
            "ndx": self.mmpbsa_index.text().strip() or "index.ndx",
            "top": self.mmpbsa_top.text().strip() or "topol.top",
        }

        rec_grp = self.mmpbsa_rec_group.text().strip()
        lig_grp = self.mmpbsa_lig_group.text().strip()
        if not rec_grp or not lig_grp:
            self.log_requested.emit(tr("mmpbsa_err_missing_groups"), "error")
            return

        # 若 NDX 存在且用户输入为数字，校验证实索引组号有效
        ndx_path = files["ndx"] if os.path.isabs(files["ndx"]) else os.path.join(wd, files["ndx"])
        if os.path.isfile(ndx_path):
            groups = parse_ndx_groups(ndx_path)
            valid_ids = {str(idx) for idx, _ in groups}
            valid_names = {name for _, name in groups}
            for label, val in [
                (tr("mmpbsa_grp_rec"), rec_grp),
                (tr("mmpbsa_grp_lig"), lig_grp),
            ]:
                if val not in valid_ids and val not in valid_names:
                    self.log_requested.emit(
                        tr("mmpbsa_err_invalid_group").format(
                            label=label,
                            val=val,
                            ndx=files["ndx"],
                            max_idx=max(0, len(groups) - 1),
                        ),
                        "error",
                    )
                    return

        # 2. 时间 -> 帧数严格换算并写出 mmpbsa.in
        try:
            start_f, end_f, interval_f = convert_ps_to_mmpbsa_frames(
                self.mmpbsa_start.value(),
                self.mmpbsa_end.value(),
                self.mmpbsa_interval.value(),
                self.mmpbsa_traj_dt.value()
            )
        except ValueError as exc:
            self.log_requested.emit(
                tr("mmpbsa_err_sampling").format(err=exc),
                "error",
            )
            return

        mmpbsa_in_content = build_mmpbsa_input_file({
            "startframe": start_f,
            "endframe": end_f,
            "interval": interval_f,
        })
        mmpbsa_in_path = os.path.join(wd, "mmpbsa.in")
        plot_spec_path = os.path.join(wd, "mmpbsa_plot_spec.json")
        try:
            with open(mmpbsa_in_path, "w", encoding="utf-8") as f:
                f.write(mmpbsa_in_content)

            # 保存绘图导出偏好设置，供后处理读取
            with open(plot_spec_path, "w", encoding="utf-8") as f:
                json.dump({
                    "format": self.mmpbsa_fmt.currentText(),
                    "width_inch": self.mmpbsa_width.value(),
                    "height_inch": self.mmpbsa_height.value(),
                }, f, indent=2)
        except OSError as exc:
            self.log_requested.emit(
                tr("mmpbsa_err_io").format(err=exc),
                "error",
            )
            return

        options = {
            "input_file": "mmpbsa.in",
            "receptor_group": rec_grp,
            "ligand_group": lig_grp,
            "nt": self.mmpbsa_nt.value(),
            "runner_prefix": runner_prefix,
        }
        cmd, step_name = build_mmpbsa_command(files, options=options)

        self.log_requested.emit("=" * 60, "cmd")
        self.log_requested.emit(f"{step_name} | {env_msg}", "cmd")
        self.log_requested.emit(
            tr("mmpbsa_log_frames").format(
                start_f=start_f,
                end_f=end_f or "END",
                interval_f=interval_f,
                traj_dt=self.mmpbsa_traj_dt.value(),
                rec_grp=rec_grp,
                lig_grp=lig_grp,
            ),
            "info",
        )
        self.log_requested.emit("=" * 60, "cmd")

        self.run_requested.emit([cmd], wd, step_name)

    def set_running_state(self, running: bool):
        self.mmpbsa_run_btn.setEnabled(not running)

    def get_config(self) -> dict:
        return {
            "tpr": self.mmpbsa_tpr.text().strip(),
            "xtc": self.mmpbsa_xtc.text().strip(),
            "ndx": self.mmpbsa_index.text().strip(),
            "top": self.mmpbsa_top.text().strip(),
            "rec_group": self.mmpbsa_rec_group.text().strip(),
            "lig_group": self.mmpbsa_lig_group.text().strip(),
            "start": self.mmpbsa_start.value(),
            "end": self.mmpbsa_end.value(),
            "interval": self.mmpbsa_interval.value(),
            "traj_dt": self.mmpbsa_traj_dt.value(),
            "nt": self.mmpbsa_nt.value(),
            "fmt": self.mmpbsa_fmt.currentText(),
            "width": self.mmpbsa_width.value(),
            "height": self.mmpbsa_height.value(),
        }

    def set_config(self, data: dict):
        if not isinstance(data, dict):
            return
        if "tpr" in data:
            self.mmpbsa_tpr.setText(str(data["tpr"]))
        if "xtc" in data:
            self.mmpbsa_xtc.setText(str(data["xtc"]))
        if "ndx" in data:
            self.mmpbsa_index.setText(str(data["ndx"]))
        if "top" in data:
            self.mmpbsa_top.setText(str(data["top"]))
        if "rec_group" in data:
            self.mmpbsa_rec_group.setText(str(data["rec_group"]))
        if "lig_group" in data:
            self.mmpbsa_lig_group.setText(str(data["lig_group"]))
        for key, spin in [
            ("start", self.mmpbsa_start),
            ("end", self.mmpbsa_end),
            ("interval", self.mmpbsa_interval),
            ("traj_dt", self.mmpbsa_traj_dt),
            ("width", self.mmpbsa_width),
            ("height", self.mmpbsa_height),
        ]:
            if key in data:
                val = _safe_float(data[key])
                if val is not None:
                    spin.setValue(val)
        if "nt" in data:
            val = _safe_int(data["nt"])
            if val is not None:
                self.mmpbsa_nt.setValue(val)
        if "fmt" in data:
            idx = self.mmpbsa_fmt.findText(str(data["fmt"]))
            if idx >= 0:
                self.mmpbsa_fmt.setCurrentIndex(idx)

    def retranslate_ui(self, lang: str):
        """刷新本页全部可见文案（横幅 / 分组 / 字段标签 / tooltip / 单位后缀 / 按钮）。"""
        retranslate_tree(self, lang)

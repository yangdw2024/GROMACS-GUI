# -*- coding: utf-8 -*-
"""
Part 1: 基础与全流程 MD 模拟独立页面组件
从 main_window.py 拆分抽离。
负责：
1. 任务模式预设栏 (Workflow Mode Preset)：OPV 薄膜 / 溶液小分子 / 蛋白大分子一键预设
2. 4 阶段流水线状态条 (Pipeline Stepper)：点击阶段快速定位到对应卡片
3. 全局模拟参数 (力场、水模型、盒子类型与尺度、温度/压力/步长/总步数、引擎/线程)
4. 已有拓扑复用与步骤跳过状态机控制
5. Step 1-4 结构准备、EM 能量最小化、NVT/NPT 平衡、生产 MD 模拟卡片与多步全自动流
6. 第五阶段: 溶剂/添加剂蒸发 (SA 逐轮结构继承与检查点续跑)
7. 第六阶段: 退火模拟 (曲线表格编辑、退火 MDP 生成与执行)
8. 全部计算命令通过统一信号 run_requested 上抛至主窗口任务调度器
"""

import os
import shutil
from pathlib import Path
from typing import Optional, Callable, List

from gui.qt_compat import pyqtSignal
from gui.qt_compat import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QLineEdit,
    QPushButton, QComboBox, QSpinBox, QDoubleSpinBox, QGroupBox, QScrollArea,
    QCheckBox, QTableWidget, QTableWidgetItem, QHeaderView, QFileDialog, QFrame
)

from simulation.md_runner import (
    MAXWARN_HARD_CAP
)
from gui.i18n import tr, fill_box_type_combo
from gui.tabs.md_panels.step_cards_mixin import style_chip

from gui.tabs.md_panels.md_execution_mixin import MdExecutionMixin
from gui.tabs.md_panels.sa_anneal_mixin import MdSaAnnealMixin
from gui.tabs.md_panels.step_cards_mixin import MdStepCardsMixin


# =============================================================================
# 任务模式预设 (Workflow Mode Presets)
# =============================================================================
WORKFLOW_MODE_PRESETS = {
    # (a) OPV 有机薄膜 / SA 退火：复用已有拓扑，适合有机薄膜的热力学参数，并引导至 SA 蒸发阶段
    "opv_film": {
        "label_key": "wf_mode_opv_film",
        "hint_key": "wf_hint_opv_film",
        "ff": None,
        "water": None,
        "use_existing_top": True,
        "nsteps": 500000,
        "temp": 300.0,
        "pressure": 1.0,
        "dt": 0.002,
        "ion_conc": 0.0,
        "box_type_key": None,
        "stage": "prod_sa",
    },
    # (b) 常规溶液 / 小分子 MD：OPLS-AA + TIP3P 标准溶液预设
    "solution_md": {
        "label_key": "wf_mode_solution_md",
        "hint_key": "wf_hint_solution_md",
        "ff": "oplsaa",
        "water": "tip3p",
        "use_existing_top": False,
        "nsteps": 500000,
        "temp": 300.0,
        "pressure": 1.0,
        "dt": 0.002,
        "ion_conc": 0.15,
        "box_type_key": "md_box_cubic",
        "stage": "prep",
    },
    # (c) 蛋白 / 生物大分子 MD：现代标准 amber99sb-ildn + tip3p，500,000 步 (1 ns)
    "protein_md": {
        "label_key": "wf_mode_protein_md",
        "hint_key": "wf_hint_protein_md",
        "ff": "amber99sb-ildn",
        "water": "tip3p",
        "use_existing_top": False,
        "nsteps": 500000,
        "temp": 300.0,
        "pressure": 1.0,
        "dt": 0.002,
        "ion_conc": 0.15,
        "box_type_key": "md_box_dodecahedron",
        "stage": "prep",
    },
}

WORKFLOW_MODE_ORDER = ("opv_film", "solution_md", "protein_md")

# =============================================================================
# 4 阶段流水线 (Pipeline Stepper)
# =============================================================================
PIPELINE_STAGES = (
    ("prep", "pipe_stage_prep", "pipe_stage_prep_tip"),
    ("em", "pipe_stage_em", "pipe_stage_em_tip"),
    ("equil", "pipe_stage_equil", "pipe_stage_equil_tip"),
    ("prod_sa", "pipe_stage_prod", "pipe_stage_prod_tip"),
)

# 现代默认力场 / 水模型（amber03 + spc 保留在下拉框中兼容历史配置）
DEFAULT_FORCE_FIELD = "amber99sb-ildn"
DEFAULT_WATER_MODEL = "tip3p"
DEFAULT_NSTEPS = 500000  # 1 ns @ 2 fs，避免新手误开 50,000,000 步 (100 ns)


class MdTab(MdStepCardsMixin, MdSaAnnealMixin, MdExecutionMixin, QWidget):
    """Part 1: 分子动力学全流程模拟独立页面组件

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
        get_mdrun_extra: Optional[Callable[[bool], List[str]]] = None,
        get_sys_cpu_cores: Optional[Callable[[], int]] = None,
        get_sys_gpu_info: Optional[Callable[[], dict]] = None,
        open_mdp_editor: Optional[Callable[[str], None]] = None,
        get_last_grompp_warnings: Optional[Callable[[], List[str]]] = None,
        get_engine_backend: Optional[Callable[[], str]] = None,
        get_dynamol_path: Optional[Callable[[], str]] = None,
        parent: Optional[QWidget] = None
    ):
        super().__init__(parent)
        self._get_work_dir = get_work_dir or (lambda: os.getcwd())
        self._get_gmx_path = get_gmx_path or (lambda: "gmx")
        self._get_mdrun_extra = get_mdrun_extra or (lambda is_em=False: [])
        self._get_sys_cpu_cores = get_sys_cpu_cores or (lambda: 4)
        self._get_sys_gpu_info = get_sys_gpu_info or (lambda: {"available": False})
        self._open_mdp_editor = open_mdp_editor or (lambda t: None)
        self._get_last_grompp_warnings = get_last_grompp_warnings or (lambda: [])
        self._get_engine_backend = get_engine_backend or (lambda: "gromacs")
        self._get_dynamol_path = get_dynamol_path or (lambda: "")
        self._maxwarn_override_reason: Optional[str] = None
        self.md_step_btns = {}
        self.current_workflow_mode: str = "protein_md"
        self.current_pipeline_stage: str = "prep"
        self.workflow_mode_btns: dict = {}
        self.pipeline_stage_btns: dict = {}
        self._file_input_widgets: list = []
        self._demo02_state: Optional[dict] = None  # Demo 02 载入状态（成功元数据 / 错误键），供切换语言时重渲染

        self._init_ui()

    def _browse_file(self, line_edit: QLineEdit, title: str = None, file_filter: str = None):
        wd = self._get_work_dir() or os.getcwd()
        fname, _ = QFileDialog.getOpenFileName(
            self, title or tr("fd_select_file"), wd, file_filter or tr("fd_all_files")
        )
        if fname:
            if fname.startswith(wd + os.sep) or fname.startswith(wd + "/"):
                line_edit.setText(os.path.basename(fname))
            else:
                line_edit.setText(fname)

    def _create_file_input(
        self,
        placeholder: str,
        default: str = "",
        filter_key: str = "fd_all_files",
        dialog_title_key: str = "fd_select_file",
    ):
        layout = QHBoxLayout()
        layout.setSpacing(4)
        line_edit = QLineEdit()
        line_edit.setPlaceholderText(tr(placeholder))
        if default:
            line_edit.setText(default)
        btn = QPushButton(tr("browse_short"))
        btn.setFixedWidth(55)
        btn.setToolTip(tr("fd_browse_tip"))
        btn.setProperty("role", "browseBtn")
        btn.clicked.connect(lambda: self._browse_file(line_edit, tr(dialog_title_key), tr(filter_key)))
        layout.addWidget(line_edit, stretch=1)
        layout.addWidget(btn)
        # 登记供 retranslate_ui 刷新浏览按钮与占位文案
        self._file_input_widgets.append((line_edit, btn, placeholder))
        return line_edit, layout

    # -------------------------------------------------------------------------
    # 任务模式预设栏 & 4 阶段流水线状态条
    # -------------------------------------------------------------------------
    def _create_workflow_mode_bar(self) -> QGroupBox:
        bar = QGroupBox()
        bar.setObjectName("workflowModeBar")
        bar.setProperty("role", "toolCard")
        bar.setToolTip(tr("pipe_tip"))
        outer = QVBoxLayout(bar)
        outer.setContentsMargins(10, 4, 10, 4)
        outer.setSpacing(4)
        layout = QHBoxLayout()
        layout.setSpacing(6)

        self.wf_mode_lbl = QLabel(tr("wf_mode_label"))
        self.wf_mode_lbl.setProperty("role", "desc")
        layout.addWidget(self.wf_mode_lbl)

        self.workflow_mode_btns = {}
        for mode_key in WORKFLOW_MODE_ORDER:
            preset = WORKFLOW_MODE_PRESETS[mode_key]
            btn = QPushButton(tr(preset["label_key"]))
            btn.setObjectName(f"workflowMode_{mode_key}")
            btn.setProperty("role", "envBadge")
            btn.setToolTip(tr(f"wf_tip_{mode_key}"))
            btn.clicked.connect(lambda checked=False, k=mode_key: self.apply_workflow_mode(k))
            layout.addWidget(btn)
            self.workflow_mode_btns[mode_key] = btn

        self.workflow_hint_lbl = QLabel(tr(WORKFLOW_MODE_PRESETS[self.current_workflow_mode]["hint_key"]))
        self.workflow_hint_lbl.setProperty("role", "desc")
        self.workflow_hint_lbl.setWordWrap(True)
        layout.addWidget(self.workflow_hint_lbl, stretch=1)

        # 一键载入内置 Demo 02（OPV 溶剂蒸发）：主屏常驻可见，点击后自动切至 OPV 薄膜模式并回填 SA 参数
        self.load_demo02_btn = QPushButton(tr("demo02_btn"))
        self.load_demo02_btn.setObjectName("loadDemo02Btn")
        self.load_demo02_btn.setProperty("role", "actionBtn")
        self.load_demo02_btn.setToolTip(tr("demo02_btn_tip"))
        self.load_demo02_btn.clicked.connect(lambda: self.load_builtin_demo02())
        layout.addWidget(self.load_demo02_btn)
        outer.addLayout(layout)

        # Demo 02 导入 / 校验状态实时回显（初始隐藏，载入后显示；文案由 _demo02_state 按当前语言渲染）
        self.demo02_status_lbl = QLabel("")
        self.demo02_status_lbl.setObjectName("demo02StatusLbl")
        self.demo02_status_lbl.setProperty("role", "warningBanner")
        self.demo02_status_lbl.setWordWrap(True)
        self.demo02_status_lbl.setVisible(False)
        outer.addWidget(self.demo02_status_lbl)
        return bar

    def _create_pipeline_stepper(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("pipelineStepper")
        frame.setToolTip(tr("pipe_tip"))
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(10, 0, 10, 0)
        layout.setSpacing(4)

        self.pipe_label_lbl = QLabel(tr("pipe_label"))
        self.pipe_label_lbl.setProperty("role", "desc")
        layout.addWidget(self.pipe_label_lbl)

        self.pipeline_stage_btns = {}
        for idx, (stage_key, label_key, tip_key) in enumerate(PIPELINE_STAGES):
            if idx > 0:
                arrow = QLabel("→")
                arrow.setProperty("role", "desc")
                layout.addWidget(arrow)
            btn = QPushButton(tr(label_key))
            btn.setObjectName(f"pipelineStage_{stage_key}")
            btn.setProperty("role", "envBadge")
            btn.setToolTip(tr(tip_key))
            btn.clicked.connect(lambda checked=False, k=stage_key: self.set_pipeline_stage(k, scroll=True))
            layout.addWidget(btn)
            self.pipeline_stage_btns[stage_key] = btn
        layout.addStretch(1)
        return frame

    def apply_workflow_mode(self, mode_key: str) -> str:
        """一键应用任务模式预设：力场 / 水模型 / 拓扑复用 / 步数 / 热力学参数 / 盒子类型，并高亮引导阶段。"""
        preset = WORKFLOW_MODE_PRESETS.get(mode_key)
        if preset is None:
            raise KeyError(f"Unknown workflow mode: {mode_key}")
        self.current_workflow_mode = mode_key

        if preset["ff"]:
            idx = self.md_ff.findText(preset["ff"])
            if idx >= 0:
                self.md_ff.setCurrentIndex(idx)
        if preset["water"]:
            idx = self.md_water.findText(preset["water"])
            if idx >= 0:
                self.md_water.setCurrentIndex(idx)
        if preset["box_type_key"]:
            idx = self.md_box_type.findText(tr(preset["box_type_key"]))
            if idx >= 0:
                self.md_box_type.setCurrentIndex(idx)

        self.md_nsteps.setValue(int(preset["nsteps"]))
        self.md_temp.setValue(float(preset["temp"]))
        self.md_pressure.setValue(float(preset["pressure"]))
        self.md_dt.setValue(float(preset["dt"]))
        self.md_ion_conc.setValue(float(preset["ion_conc"]))

        self.use_existing_top.blockSignals(True)
        self.use_existing_top.setChecked(bool(preset["use_existing_top"]))
        self.use_existing_top.blockSignals(False)
        self._on_use_existing_toggled(self.use_existing_top.isChecked())

        for key, btn in self.workflow_mode_btns.items():
            style_chip(btn, key == mode_key)
        self.workflow_hint_lbl.setText(tr(preset["hint_key"]))
        self.opv_guide_banner.setVisible(mode_key == "opv_film")
        self.set_pipeline_stage(preset["stage"])
        self.log_requested.emit(tr("wf_applied_log").format(name=tr(preset["label_key"])), "info")
        return mode_key

    def set_pipeline_stage(self, stage_key: str, scroll: bool = False) -> None:
        """更新流水线状态条的当前阶段高亮；scroll=True 时同步滚动到对应阶段卡片。"""
        if stage_key not in self.pipeline_stage_btns:
            raise KeyError(f"Unknown pipeline stage: {stage_key}")
        self.current_pipeline_stage = stage_key
        for key, btn in self.pipeline_stage_btns.items():
            style_chip(btn, key == stage_key)
        if scroll:
            self.scroll_to_stage(stage_key)

    def scroll_to_stage(self, stage_key: str) -> None:
        """将滚动区域定位到指定阶段的卡片组（OPV 模式下第 4 阶段指向 SA 蒸发/退火）。"""
        if stage_key == "prod_sa":
            target = self.evap_phase if self.current_workflow_mode == "opv_film" else self.prod_phase
        else:
            target = {
                "prep": self.prep_phase,
                "em": self.em_phase,
                "equil": self.equil_phase,
            }[stage_key]
        self._scroll_area.ensureWidgetVisible(target, 0, 8)

    # -------------------------------------------------------------------------
    # 一键载入内置 Demo 02 (OPV 溶剂蒸发) + 实时状态回显
    # -------------------------------------------------------------------------
    @staticmethod
    def _builtin_demo02_dir() -> Path:
        """内置示例目录：相对仓库根目录解析 (source/gui/tabs/md_tab.py → parents[3])。"""
        return Path(__file__).resolve().parents[3] / "examples" / "demos" / "02_opv_solvent_evap"

    def _render_demo02_status(self, lang: str = None) -> None:
        """按当前语言渲染 Demo 02 状态回显；未载入过时保持隐藏。"""
        state = getattr(self, "_demo02_state", None)
        if not state:
            self.demo02_status_lbl.setText("")
            self.demo02_status_lbl.setVisible(False)
            return
        if state.get("ok"):
            text = tr("demo02_status_ok", lang=lang).format(
                atoms=state["atoms"], attypes=state["attypes"], gro=state["gro"], mdp=state["mdp"]
            )
        else:
            err = tr(state["err_key"], lang=lang).format(**state["err_kwargs"])
            text = tr("demo02_status_err", lang=lang).format(err=err)
        self.demo02_status_lbl.setText(text)
        self.demo02_status_lbl.setVisible(True)

    def _set_demo02_error(self, err_key: str, **kwargs) -> None:
        """记录 Demo 02 载入错误（仅存键与参数，便于切换语言时重新渲染）并回显 + 上抛 error 日志。"""
        self._demo02_state = {"ok": False, "err_key": err_key, "err_kwargs": dict(kwargs)}
        self._render_demo02_status()
        err_text = tr(err_key).format(**kwargs)
        self.log_requested.emit(tr("demo02_log_failed").format(err=err_text), "error")

    def load_builtin_demo02(self, target_dir=None) -> bool:
        """一键载入内置 Demo 02 (OPV 溶剂蒸发)。

        流程：定位 examples/demos/02_opv_solvent_evap → 切换至 opv_film 模式 → 导入体系（自动提升去重
        [ atomtypes ]）→ 复制 sa_npt.mdp → 校验 GRO / MDP → 回填 SA 蒸发真实字段 → 回显真实元数据
        （原子数 / 原子类型数 / 校验状态）→ 定位到第 4 阶段。

        Args:
            target_dir: 导入目标目录；默认 <当前工作目录>/demo02_opv_work。

        Returns:
            bool: 导入并回填成功返回 True；示例目录缺失 / 导入失败 / 异常时回显错误并返回 False。
        """
        from simulation.system_importer import import_organic_or_molforge_system
        from simulation.validation import validate_gro_structure, validate_mdp_parameters

        demo_dir = self._builtin_demo02_dir()
        if not demo_dir.is_dir():
            self._set_demo02_error("demo02_err_missing", path=str(demo_dir))
            return False
        try:
            self.apply_workflow_mode("opv_film")

            if target_dir is not None:
                work_dir = Path(target_dir)
            else:
                work_dir = Path(self._get_work_dir() or os.getcwd()) / "demo02_opv_work"
            work_dir.mkdir(parents=True, exist_ok=True)

            imp = import_organic_or_molforge_system(demo_dir, work_dir)
            if imp.status != "OK":
                self._set_demo02_error("demo02_err_import", err=imp.error or imp.status)
                return False

            src_mdp, dst_mdp = demo_dir / "sa_npt.mdp", work_dir / "sa_npt.mdp"
            if src_mdp.resolve() != dst_mdp.resolve():
                shutil.copy2(src_mdp, dst_mdp)

            gro_path = work_dir / "blend_init.gro"
            mdp_path = work_dir / "sa_npt.mdp"
            gro_res = validate_gro_structure(str(gro_path))
            mdp_res = validate_mdp_parameters(mdp_path.read_text(encoding="utf-8"), stage="sa")

            # 回填 SA 蒸发真实字段：z_top 切割面，每轮删除顶部 2 个 CF，共 2 轮（合计 4 个分子）
            self.evap_mode.setCurrentIndex(0)
            self.evap_gro_edit.setText(str(gro_path))
            self.evap_top_edit.setText(str(work_dir / "system.top"))
            self.evap_mdp_edit.setText(str(mdp_path))
            self.evap_resname.setText("CF")
            self.evap_atoms_per_mol.setValue(5)
            z_top_idx = self.evap_source.findData("z_top")
            self.evap_source.setCurrentIndex(z_top_idx if z_top_idx >= 0 else 0)
            self.evap_delete_num.setValue(2)
            self.evap_loops.setValue(2)
            self.evap_prefix.setText("demo02_evap")

            # 原子类型提升数：统计导入器真实写出的 merged_atomtypes.itp（非注释、非节头行），不伪造数字
            n_atomtypes = 0
            if imp.merged_atomtypes_file:
                merged_path = work_dir / imp.merged_atomtypes_file
                if merged_path.is_file():
                    n_atomtypes = sum(
                        1 for ln in merged_path.read_text(encoding="utf-8").splitlines()
                        if ln.strip() and not ln.strip().startswith(";") and not ln.strip().startswith("[")
                    )

            self._demo02_state = {
                "ok": True,
                "atoms": int(imp.total_atoms),
                "attypes": n_atomtypes,
                "gro": gro_res.status,
                "mdp": mdp_res.status,
            }
            self._render_demo02_status()

            mols_txt = " ".join(f"{name}:{cnt}" for name, cnt in imp.molecule_counts)
            level = "info" if "BLOCKED" not in (gro_res.status, mdp_res.status) else "warning"
            self.log_requested.emit(
                tr("demo02_log_ok").format(
                    atoms=imp.total_atoms, mols=mols_txt, gro=gro_res.status, mdp=mdp_res.status, workdir=str(work_dir)
                ),
                level,
            )
            self.update_sa_status_banner()
            self.set_pipeline_stage("prod_sa", scroll=True)
            return True
        except Exception as exc:
            self._set_demo02_error("demo02_err_exception", err=str(exc))
            return False

    # -------------------------------------------------------------------------
    # SA 蒸发循环状态横幅（随蒸发配置实时联动）
    # -------------------------------------------------------------------------
    def update_sa_status_banner(self, lang: str = None) -> str:
        """按当前蒸发配置生成双语 SA 循环状态摘要并刷新 sa_status_lbl，返回当前文案。

        批次模式：方向 · 残基 · 原子/分子 · 每轮删除数 · 轮数 · 合计目标分子数 (delete × loops) · 续跑起始轮；
        一次性模式：方向 · 残基 · 原子/分子 · 一次性删除全部。
        """
        src_data = str(self.evap_source.currentData() or "bottom")
        dir_key = {
            "bottom": "sa_dir_bottom",
            "top": "sa_dir_top",
            "z_top": "sa_dir_z_top",
            "z_bottom": "sa_dir_z_bottom",
        }.get(src_data, "sa_dir_z_top")
        resname = self.evap_resname.text().strip() or "-"
        atoms = self.evap_atoms_per_mol.value()
        if self.evap_mode.currentIndex() == 0:
            delete = self.evap_delete_num.value()
            loops = self.evap_loops.value()
            restart = ""
            if self.evap_restart_check.isChecked():
                restart = tr("sa_status_restart", lang=lang).format(start=self.evap_start_loop.value())
            text = tr("sa_status_batch", lang=lang).format(
                direction=tr(dir_key, lang=lang), resname=resname, atoms=atoms,
                delete=delete, loops=loops, total=delete * loops, restart=restart,
            )
        else:
            text = tr("sa_status_all", lang=lang).format(
                direction=tr(dir_key, lang=lang), resname=resname, atoms=atoms
            )
        self.sa_status_lbl.setText(text)
        return text

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(6)
        layout.setContentsMargins(0, 0, 0, 0)

        self._scroll_area = QScrollArea()
        self._scroll_area.setWidgetResizable(True)
        layout.addWidget(self._scroll_area)

        content = QWidget()
        self._scroll_area.setWidget(content)
        vbox = QVBoxLayout(content)
        vbox.setSpacing(12)
        vbox.setContentsMargins(8, 10, 8, 10)

        # 1. 全局模拟参数
        self.common_group = QGroupBox(tr("md_global_group"))
        ggrid = QGridLayout(self.common_group)
        ggrid.setSpacing(6)

        self.md_ff = QComboBox()
        self.md_ff.addItems([
            "amber03", "amber94", "amber96", "amber99", "amber99sb",
            "amber99sb-ildn", "amberGS", "amber14sb", "amber19sb",
            "charmm27", "gromos43a1", "gromos43a2", "gromos45a3",
            "gromos53a5", "gromos53a6", "gromos54a7", "oplsaa",
            "gaff", "gaff2"
        ])
        self.md_ff.setCurrentText(DEFAULT_FORCE_FIELD)
        self.md_ff.setToolTip(tr("md_ff_tip"))

        self.md_water = QComboBox()
        self.md_water.addItems(["spc", "spce", "tip3p", "tip4p", "tip4pew", "tip5p", "opc", "opc3"])
        self.md_water.setCurrentText(DEFAULT_WATER_MODEL)

        self.md_box_type = QComboBox()
        fill_box_type_combo(self.md_box_type)
        self.md_box_type.currentTextChanged.connect(self._on_box_type_changed)

        self.md_box_size_mode = QComboBox()
        self.md_box_size_mode.addItem(tr("md_box_opt_margin"), "margin")
        self.md_box_size_mode.addItem(tr("md_box_opt_dims"), "box")
        self.md_box_size_mode.currentTextChanged.connect(self._on_box_size_mode_changed)

        self.md_box_size = QDoubleSpinBox()
        self.md_box_size.setRange(0.5, 50.0)
        self.md_box_size.setValue(1.0)
        self.md_box_size.setDecimals(2)
        self.md_box_size.setSuffix(" nm")

        self.md_box_a = QDoubleSpinBox()
        self.md_box_a.setRange(0.1, 500.0)
        self.md_box_a.setValue(5.0)
        self.md_box_a.setDecimals(2)
        self.md_box_a.setSuffix(" nm")
        self.md_box_a.setVisible(False)

        self.md_box_x = QDoubleSpinBox()
        self.md_box_x.setRange(0.5, 500.0)
        self.md_box_x.setValue(1.0)
        self.md_box_x.setDecimals(2)
        self.md_box_x.setSuffix(" nm")
        self.md_box_x.setVisible(False)

        self.md_box_y = QDoubleSpinBox()
        self.md_box_y.setRange(0.5, 500.0)
        self.md_box_y.setValue(1.5)
        self.md_box_y.setDecimals(2)
        self.md_box_y.setSuffix(" nm")
        self.md_box_y.setVisible(False)

        self.md_box_z = QDoubleSpinBox()
        self.md_box_z.setRange(0.5, 500.0)
        self.md_box_z.setValue(2.0)
        self.md_box_z.setDecimals(2)
        self.md_box_z.setSuffix(" nm")
        self.md_box_z.setVisible(False)

        self.md_angle_alpha = QDoubleSpinBox()
        self.md_angle_alpha.setRange(1.0, 179.0)
        self.md_angle_alpha.setValue(90.0)
        self.md_angle_alpha.setDecimals(1)
        self.md_angle_alpha.setSuffix(" °")
        self.md_angle_alpha.setVisible(False)

        self.md_angle_beta = QDoubleSpinBox()
        self.md_angle_beta.setRange(1.0, 179.0)
        self.md_angle_beta.setValue(90.0)
        self.md_angle_beta.setDecimals(1)
        self.md_angle_beta.setSuffix(" °")
        self.md_angle_beta.setVisible(False)

        self.md_angle_gamma = QDoubleSpinBox()
        self.md_angle_gamma.setRange(1.0, 179.0)
        self.md_angle_gamma.setValue(90.0)
        self.md_angle_gamma.setDecimals(1)
        self.md_angle_gamma.setSuffix(" °")
        self.md_angle_gamma.setVisible(False)

        self.md_princ = QCheckBox(tr("md_princ"))
        self.md_princ.setChecked(False)
        self.md_princ.setToolTip(tr("md_tip_princ_protein"))

        self.md_ion_conc = QDoubleSpinBox()
        self.md_ion_conc.setRange(0.0, 5.0)
        self.md_ion_conc.setValue(0.15)
        self.md_ion_conc.setDecimals(3)
        self.md_ion_conc.setSuffix(" M")

        self.md_temp = QDoubleSpinBox()
        self.md_temp.setRange(1.0, 1000.0)
        self.md_temp.setValue(300.0)
        self.md_temp.setDecimals(1)
        self.md_temp.setSuffix(" K")

        self.md_pressure = QDoubleSpinBox()
        self.md_pressure.setRange(0.1, 100000.0)
        self.md_pressure.setValue(1.0)
        self.md_pressure.setDecimals(2)
        self.md_pressure.setSuffix(" bar")

        self.md_dt = QDoubleSpinBox()
        self.md_dt.setDecimals(4)
        self.md_dt.setRange(0.0001, 0.01)
        self.md_dt.setValue(0.002)
        self.md_dt.setSuffix(" ps")

        self.md_nsteps = QSpinBox()
        self.md_nsteps.setRange(100, 500000000)
        self.md_nsteps.setValue(DEFAULT_NSTEPS)
        self.md_nsteps.setSingleStep(100000)

        gpu_info = self._get_sys_gpu_info()
        cpu_cores = max(1, int(self._get_sys_cpu_cores()))

        self.md_engine = QComboBox()
        self.md_engine.addItems(["auto", "gpu", "cpu"])
        default_engine = "gpu" if gpu_info.get("available") else "cpu"
        self.md_engine.setCurrentText(default_engine)

        self.md_nt = QSpinBox()
        safe_cores = min(6, cpu_cores)
        self.md_nt.setRange(1, cpu_cores)
        self.md_nt.setValue(safe_cores)
        self.md_nt.setToolTip(tr("md_tip_nt").format(n=cpu_cores))

        self.md_pdb, md_pdb_layout = self._create_file_input(
            "protein.pdb", "protein.pdb",
            "fd_pdb_filter",
            "fd_select_input_pdb"
        )

        self.lbl_ff = QLabel(tr("md_ff"))
        ggrid.addWidget(self.lbl_ff, 0, 0)
        ggrid.addWidget(self.md_ff, 0, 1)
        self.lbl_water = QLabel(tr("md_water"))
        ggrid.addWidget(self.lbl_water, 0, 2)
        ggrid.addWidget(self.md_water, 0, 3)

        self.lbl_box_type = QLabel(tr("md_box_type"))
        ggrid.addWidget(self.lbl_box_type, 1, 0)
        ggrid.addWidget(self.md_box_type, 1, 1)
        self.lbl_box_mode = QLabel(tr("md_box_mode"))
        ggrid.addWidget(self.lbl_box_mode, 1, 2)
        ggrid.addWidget(self.md_box_size_mode, 1, 3)

        self.lbl_box_size = QLabel(tr("md_box_dist"))
        ggrid.addWidget(self.lbl_box_size, 6, 0)
        ggrid.addWidget(self.md_box_size, 6, 1, 1, 3)

        self.lbl_box_a = QLabel(tr("md_lbl_box_len"))
        self.lbl_box_a.setVisible(False)
        ggrid.addWidget(self.lbl_box_a, 7, 0)
        self.md_box_a.setVisible(False)
        ggrid.addWidget(self.md_box_a, 7, 1, 1, 3)

        self.lbl_box_x = QLabel(tr("md_lbl_box_x"))
        self.lbl_box_x.setVisible(False)
        ggrid.addWidget(self.lbl_box_x, 8, 0)
        self.md_box_x.setVisible(False)
        ggrid.addWidget(self.md_box_x, 8, 1)
        self.lbl_box_y = QLabel(tr("md_lbl_box_y"))
        self.lbl_box_y.setVisible(False)
        ggrid.addWidget(self.lbl_box_y, 8, 2)
        self.md_box_y.setVisible(False)
        ggrid.addWidget(self.md_box_y, 8, 3)

        self.lbl_box_z = QLabel(tr("md_lbl_box_z"))
        self.lbl_box_z.setVisible(False)
        ggrid.addWidget(self.lbl_box_z, 9, 0)
        self.md_box_z.setVisible(False)
        ggrid.addWidget(self.md_box_z, 9, 1)

        self.lbl_angle_alpha = QLabel(tr("md_lbl_angle_alpha"))
        self.lbl_angle_alpha.setVisible(False)
        ggrid.addWidget(self.lbl_angle_alpha, 10, 0)
        self.md_angle_alpha.setVisible(False)
        ggrid.addWidget(self.md_angle_alpha, 10, 1)
        self.lbl_angle_beta = QLabel(tr("md_lbl_angle_beta"))
        self.lbl_angle_beta.setVisible(False)
        ggrid.addWidget(self.lbl_angle_beta, 10, 2)
        self.md_angle_beta.setVisible(False)
        ggrid.addWidget(self.md_angle_beta, 10, 3)

        self.lbl_angle_gamma = QLabel(tr("md_lbl_angle_gamma"))
        self.lbl_angle_gamma.setVisible(False)
        ggrid.addWidget(self.lbl_angle_gamma, 11, 0)
        self.md_angle_gamma.setVisible(False)
        ggrid.addWidget(self.md_angle_gamma, 11, 1)
        ggrid.addWidget(self.md_princ, 11, 2, 1, 2)

        self.use_existing_top = QCheckBox(tr("md_use_existing"))
        self.use_existing_top.setChecked(False)
        self.use_existing_top.setToolTip(tr("md_tip_use_existing"))
        ggrid.addWidget(self.use_existing_top, 12, 0, 1, 2)

        self.skip_solvate = QCheckBox(tr("md_skip_solvate"))
        self.skip_solvate.setChecked(False)
        self.skip_solvate.setToolTip(tr("md_tip_skip_solvate"))
        ggrid.addWidget(self.skip_solvate, 13, 0)

        self.skip_genion = QCheckBox(tr("md_skip_genion"))
        self.skip_genion.setChecked(False)
        self.skip_genion.setToolTip(tr("md_tip_skip_genion"))
        ggrid.addWidget(self.skip_genion, 13, 1)

        self.skip_editconf = QCheckBox(tr("md_skip_editconf"))
        self.skip_editconf.setChecked(False)
        self.skip_editconf.setToolTip(tr("md_tip_skip_editconf"))
        ggrid.addWidget(self.skip_editconf, 14, 0)

        self.lbl_ion = QLabel(tr("md_ion_conc"))
        ggrid.addWidget(self.lbl_ion, 2, 0)
        ggrid.addWidget(self.md_ion_conc, 2, 1)
        self.lbl_temp = QLabel(tr("md_temp"))
        ggrid.addWidget(self.lbl_temp, 2, 2)
        ggrid.addWidget(self.md_temp, 2, 3)

        self.lbl_press = QLabel(tr("md_press"))
        ggrid.addWidget(self.lbl_press, 3, 0)
        ggrid.addWidget(self.md_pressure, 3, 1)
        self.lbl_dt = QLabel(tr("md_dt"))
        ggrid.addWidget(self.lbl_dt, 3, 2)
        ggrid.addWidget(self.md_dt, 3, 3)

        self.lbl_nsteps = QLabel(tr("md_nsteps"))
        ggrid.addWidget(self.lbl_nsteps, 4, 0)
        ggrid.addWidget(self.md_nsteps, 4, 1)
        self.lbl_engine = QLabel(tr("md_engine"))
        ggrid.addWidget(self.lbl_engine, 4, 2)
        ggrid.addWidget(self.md_engine, 4, 3)

        self.lbl_nt = QLabel(tr("md_nt"))
        ggrid.addWidget(self.lbl_nt, 5, 0)
        ggrid.addWidget(self.md_nt, 5, 1)
        self.lbl_pdb = QLabel(tr("md_pdb"))
        ggrid.addWidget(self.lbl_pdb, 5, 2)
        ggrid.addLayout(md_pdb_layout, 5, 3)

        self.md_maxwarn = QSpinBox()
        self.md_maxwarn.setRange(0, MAXWARN_HARD_CAP)
        self.md_maxwarn.setValue(0)
        self.md_maxwarn.setToolTip(tr("md_tip_maxwarn"))
        self.lbl_maxwarn = QLabel(tr("md_maxwarn"))
        ggrid.addWidget(self.lbl_maxwarn, 15, 0)
        ggrid.addWidget(self.md_maxwarn, 15, 1)

        vbox.addWidget(self.common_group)

        self.md_step_btns = {}

        # === 第一阶段: 结构准备 ===
        self.prep_phase = QGroupBox(tr("md_phase_prep"))
        self.prep_phase.setProperty("role", "phaseGroup")
        prep_layout = QVBoxLayout(self.prep_phase)
        prep_layout.setSpacing(6)

        step1 = self._create_step_group(
            "Step 1: 生成拓扑 (pdb2gmx)",
            "从 PDB 文件生成拓扑结构",
            ["输入PDB:", "输出GRO:", "拓扑TOP:", "位置限制ITP:"],
            ["protein.pdb", "protein.gro", "topol.top", "posre.itp"]
        )
        self.step1_widget = step1
        prep_layout.addWidget(step1)

        self.step1_existing = QGroupBox(tr("md_step1_existing_title"))
        self.step1_existing.setProperty("role", "toolCard")
        self.step1_existing.setVisible(False)
        se_layout = QGridLayout(self.step1_existing)
        se_layout.setSpacing(6)
        self.se_desc_lbl = QLabel(tr("md_step1_existing_desc"))
        self.se_desc_lbl.setProperty("role", "desc")
        se_layout.addWidget(self.se_desc_lbl, 0, 0, 1, 4)

        self.se_gro_lbl = QLabel(tr("md_lbl_struct_in"))
        se_layout.addWidget(self.se_gro_lbl, 1, 0)
        self.se_gro_edit, se_gro_layout = self._create_file_input("md_ph_se_gro", "input.gro", "fd_struct_gro_pdb_filter", "fd_select_gro_pdb")
        se_layout.addLayout(se_gro_layout, 1, 1, 1, 3)

        self.se_top_lbl = QLabel(tr("md_lbl_top_in"))
        se_layout.addWidget(self.se_top_lbl, 2, 0)
        self.se_top_edit, se_top_layout = self._create_file_input("md_ph_se_top", "topol.top", "fd_struct_top_itp_filter", "fd_select_top")
        se_layout.addLayout(se_top_layout, 2, 1, 1, 3)

        self.se_run_btn = QPushButton(tr("md_step1_existing_btn"))
        self.se_run_btn.setProperty("role", "actionBtn")
        self.se_run_btn.clicked.connect(lambda: self.run_md_step("Step 1"))
        se_layout.addWidget(self.se_run_btn, 3, 0, 1, 4)

        prep_layout.addWidget(self.step1_existing)

        self.use_existing_top.toggled.connect(self._on_use_existing_toggled)
        self.skip_editconf.toggled.connect(self._on_skip_toggled)
        self.skip_solvate.toggled.connect(self._on_skip_toggled)
        self.skip_genion.toggled.connect(self._on_skip_toggled)

        step2 = self._create_editconf_step()
        prep_layout.addWidget(step2)

        step3 = self._create_step_group(
            "Step 3: 溶剂化 (solvate)",
            "向盒子中添加溶剂水分子",
            ["输入GRO:", "输出GRO:", "输出TOP:"],
            ["", "protein_solv.gro", "topol.top"]
        )
        prep_layout.addWidget(step3)

        step4 = self._create_step_group(
            "Step 4: 添加离子 (genion)",
            "用离子替换溶剂分子以中和体系",
            ["输入GRO:", "输出GRO:", "输出TOP:", "输出MDP:"],
            ["", "protein_ions.gro", "topol.top", "ions.mdp"]
        )
        prep_layout.addWidget(step4)

        vbox.addWidget(self.prep_phase)

        # === 第二阶段: 能量最小化 ===
        self.em_phase = QGroupBox(tr("md_phase_em"))
        self.em_phase.setProperty("role", "phaseGroup")
        em_layout = QVBoxLayout(self.em_phase)
        em_layout.setSpacing(6)

        step5 = self._create_step_group(
            "Step 5: grompp (EM)",
            "编译能量最小化输入文件",
            ["输入MDP:", "输入GRO:", "输出TPR:"],
            ["em.mdp", "protein_ions.gro", "em.tpr"]
        )
        em_layout.addWidget(step5)

        step6 = self._create_step_group(
            "Step 6: 能量最小化 (mdrun EM)",
            "执行能量最小化消除不良接触",
            ["输入TPR:", "输出GRO:", "输出EDR:", "输出LOG:"],
            ["em.tpr", "em.gro", "em.edr", "em.log"]
        )
        em_layout.addWidget(step6)

        vbox.addWidget(self.em_phase)

        # === 第三阶段: 平衡模拟 ===
        self.equil_phase = QGroupBox(tr("md_phase_equil"))
        self.equil_phase.setProperty("role", "phaseGroup")
        equil_layout = QVBoxLayout(self.equil_phase)
        equil_layout.setSpacing(6)

        step7 = self._create_step_group(
            "Step 7: grompp (NVT)",
            "编译NVT平衡输入文件",
            ["输入MDP:", "输入GRO:", "输出TPR:"],
            ["nvt.mdp", "em.gro", "nvt.tpr"]
        )
        equil_layout.addWidget(step7)

        step8 = self._create_step_group(
            "Step 8: NVT 平衡 (mdrun NVT)",
            "恒定体积和温度下平衡",
            ["输入TPR:", "输出TRR/XTC:", "输出EDR:", "输出LOG:"],
            ["nvt.tpr", "nvt.xtc", "nvt.edr", "nvt.log"]
        )
        equil_layout.addWidget(step8)

        step9 = self._create_step_group(
            "Step 9: grompp (NPT)",
            "编译NPT平衡输入文件",
            ["输入MDP:", "输入GRO/CPR:", "输出TPR:"],
            ["npt.mdp", "nvt.gro", "npt.tpr"]
        )
        equil_layout.addWidget(step9)

        step10 = self._create_step_group(
            "Step 10: NPT 平衡 (mdrun NPT)",
            "恒定压力和温度下平衡",
            ["输入TPR:", "输出TRR/XTC:", "输出EDR:", "输出LOG:"],
            ["npt.tpr", "npt.xtc", "npt.edr", "npt.log"]
        )
        equil_layout.addWidget(step10)

        vbox.addWidget(self.equil_phase)

        # === 第四阶段: 生产模拟 ===
        self.prod_phase = QGroupBox(tr("md_phase_prod"))
        self.prod_phase.setProperty("role", "phaseGroup")
        prod_layout = QVBoxLayout(self.prod_phase)
        prod_layout.setSpacing(6)

        step11 = self._create_step_group(
            "Step 11: grompp (MD)",
            "编译生产模拟输入文件",
            ["输入MDP:", "输入GRO/CPR:", "输出TPR:"],
            ["md.mdp", "npt.gro", "md.tpr"]
        )
        prod_layout.addWidget(step11)

        step12 = self._create_step_group(
            "Step 12: 生产模拟 (mdrun MD)",
            "执行最终生产模拟",
            ["输入TPR:", "输出TRR/XTC:", "输出EDR:", "输出LOG:"],
            ["md.tpr", "md.xtc", "md.edr", "md.log"]
        )
        prod_layout.addWidget(step12)

        vbox.addWidget(self.prod_phase)

        # === 第五阶段: 溶剂/添加剂蒸发 ===
        self.evap_phase = QGroupBox(tr("md_phase_evap"))
        self.evap_phase.setProperty("role", "phaseGroup")
        evap_layout = QVBoxLayout(self.evap_phase)
        evap_layout.setSpacing(8)

        self.opv_guide_banner = QLabel(tr("md_opv_guide"))
        self.opv_guide_banner.setProperty("role", "warningBanner")
        self.opv_guide_banner.setWordWrap(True)
        self.opv_guide_banner.setVisible(False)
        evap_layout.addWidget(self.opv_guide_banner)

        # SA 蒸发循环状态横幅：随下方蒸发配置实时联动（方向 / 残基 / 原子数 / 每轮删除数 / 轮数 / 合计目标 / 续跑起点）
        self.sa_status_lbl = QLabel("")
        self.sa_status_lbl.setObjectName("saStatusLabel")
        self.sa_status_lbl.setProperty("role", "warningBanner")
        self.sa_status_lbl.setWordWrap(True)
        self.sa_status_lbl.setToolTip(tr("sa_status_tip"))
        evap_layout.addWidget(self.sa_status_lbl)

        evap_config = QGroupBox(tr("md_evap_config"))
        self.evap_config_group = evap_config
        evap_grid = QGridLayout(evap_config)
        evap_grid.setSpacing(6)

        self.lbl_evap_mode = QLabel(tr("md_evap_mode_label"))
        evap_grid.addWidget(self.lbl_evap_mode, 0, 0)
        self.evap_mode = QComboBox()
        self.evap_mode.addItems([tr("md_evap_mode_batch"), tr("md_evap_mode_all")])
        evap_grid.addWidget(self.evap_mode, 0, 1, 1, 3)

        self.lbl_evap_gro = QLabel(tr("md_lbl_gro_in"))
        evap_grid.addWidget(self.lbl_evap_gro, 1, 0)
        self.evap_gro_edit, gro_layout = self._create_file_input("md_ph_evap_gro", "npt2.gro", "fd_gro_filter", "fd_gro_title")
        evap_grid.addLayout(gro_layout, 1, 1, 1, 3)

        self.lbl_evap_top = QLabel(tr("md_lbl_top_file"))
        evap_grid.addWidget(self.lbl_evap_top, 2, 0)
        self.evap_top_edit, top_layout = self._create_file_input("md_ph_evap_top", "topol.top", "fd_top_filter", "fd_top_title")
        evap_grid.addLayout(top_layout, 2, 1, 1, 3)

        self.lbl_evap_mdp = QLabel(tr("md_lbl_mdp_file"))
        evap_grid.addWidget(self.lbl_evap_mdp, 3, 0)
        self.evap_mdp_edit, mdp_layout = self._create_file_input("md_ph_evap_mdp", "npt-sa.mdp", "fd_mdp_filter", "fd_mdp_title")
        evap_grid.addLayout(mdp_layout, 3, 1, 1, 3)

        self.lbl_evap_resname = QLabel(tr("md_lbl_resname"))
        evap_grid.addWidget(self.lbl_evap_resname, 4, 0)
        self.evap_resname = QLineEdit("CF")
        self.evap_resname.setFixedWidth(80)
        evap_grid.addWidget(self.evap_resname, 4, 1)

        self.lbl_evap_atoms = QLabel(tr("md_lbl_atoms_per_mol"))
        evap_grid.addWidget(self.lbl_evap_atoms, 4, 2)
        self.evap_atoms_per_mol = QSpinBox()
        self.evap_atoms_per_mol.setRange(1, 1000)
        self.evap_atoms_per_mol.setValue(5)
        evap_grid.addWidget(self.evap_atoms_per_mol, 4, 3)

        self.lbl_evap_source = QLabel(tr("md_lbl_evap_source"))
        evap_grid.addWidget(self.lbl_evap_source, 5, 0)
        self.evap_source = QComboBox()
        self.evap_source.addItem(tr("md_evap_src_bottom"), "bottom")
        self.evap_source.addItem(tr("md_evap_src_top"), "top")
        self.evap_source.addItem(tr("md_evap_src_z_top"), "z_top")
        self.evap_source.addItem(tr("md_evap_src_z_bottom"), "z_bottom")
        evap_grid.addWidget(self.evap_source, 5, 1, 1, 3)

        self.evap_label_delete = QLabel(tr("md_lbl_delete_per_loop"))
        evap_grid.addWidget(self.evap_label_delete, 6, 0)
        self.evap_delete_num = QSpinBox()
        self.evap_delete_num.setRange(1, 100000)
        self.evap_delete_num.setValue(100)
        evap_grid.addWidget(self.evap_delete_num, 6, 1)

        self.evap_label_loops = QLabel(tr("md_lbl_loops"))
        evap_grid.addWidget(self.evap_label_loops, 6, 2)
        self.evap_loops = QSpinBox()
        self.evap_loops.setRange(1, 100000)
        self.evap_loops.setValue(500)
        evap_grid.addWidget(self.evap_loops, 6, 3)

        self.lbl_evap_prefix = QLabel(tr("md_lbl_out_prefix"))
        evap_grid.addWidget(self.lbl_evap_prefix, 7, 0)
        self.evap_prefix = QLineEdit("evap")
        evap_grid.addWidget(self.evap_prefix, 7, 1, 1, 3)

        self.evap_restart_check = QCheckBox(tr("md_evap_restart"))
        evap_grid.addWidget(self.evap_restart_check, 8, 0)

        self.evap_start_loop_label = QLabel(tr("md_lbl_start_loop"))
        self.evap_start_loop_label.setVisible(False)
        evap_grid.addWidget(self.evap_start_loop_label, 8, 1)

        self.evap_start_loop = QSpinBox()
        self.evap_start_loop.setRange(1, 100000)
        self.evap_start_loop.setValue(1)
        self.evap_start_loop.setVisible(False)
        evap_grid.addWidget(self.evap_start_loop, 8, 2)

        self.evap_mode.currentIndexChanged.connect(self._on_evap_mode_changed)
        self.evap_restart_check.stateChanged.connect(self._on_evap_restart_changed)

        self.evap_mode.setCurrentIndex(0)
        self._on_evap_mode_changed()

        # SA 状态横幅联动：任一蒸发配置变化即刷新
        for signal in (
            self.evap_mode.currentIndexChanged, self.evap_source.currentIndexChanged,
            self.evap_atoms_per_mol.valueChanged, self.evap_delete_num.valueChanged,
            self.evap_loops.valueChanged, self.evap_start_loop.valueChanged,
        ):
            signal.connect(lambda *_args: self.update_sa_status_banner())
        self.evap_resname.textChanged.connect(lambda *_args: self.update_sa_status_banner())
        self.evap_restart_check.toggled.connect(lambda _checked: self.update_sa_status_banner())
        self.update_sa_status_banner()

        evap_layout.addWidget(evap_config)

        self.evap_tip_lbl = QLabel(tr("md_evap_tip"))
        self.evap_tip_lbl.setProperty("role", "desc")
        self.evap_tip_lbl.setWordWrap(True)
        evap_layout.addWidget(self.evap_tip_lbl)

        self.evap_run_btn = QPushButton(tr("md_evap_start"))
        self.evap_run_btn.setProperty("role", "primaryRun")
        self.evap_run_btn.clicked.connect(self.run_evap_step)
        evap_layout.addWidget(self.evap_run_btn)

        vbox.addWidget(self.evap_phase)

        # === 第六阶段: 退火模拟 ===
        self.anneal_phase = QGroupBox(tr("md_phase_anneal"))
        self.anneal_phase.setProperty("role", "phaseGroup")
        anneal_layout = QVBoxLayout(self.anneal_phase)
        anneal_layout.setSpacing(8)

        anneal_config = QGroupBox(tr("md_anneal_config"))
        self.anneal_config_group = anneal_config
        anneal_grid = QGridLayout(anneal_config)
        anneal_grid.setSpacing(6)

        self.lbl_anneal_gro = QLabel(tr("md_lbl_gro_in"))
        anneal_grid.addWidget(self.lbl_anneal_gro, 0, 0)
        self.anneal_gro_edit, ag_layout = self._create_file_input("md_ph_evap_gro", "npt.gro", "fd_gro_filter", "fd_gro_title")
        anneal_grid.addLayout(ag_layout, 0, 1, 1, 3)

        self.lbl_anneal_top = QLabel(tr("md_lbl_top_file"))
        anneal_grid.addWidget(self.lbl_anneal_top, 1, 0)
        self.anneal_top_edit, at_layout = self._create_file_input("md_ph_evap_top", "topol.top", "fd_top_filter", "fd_top_title")
        anneal_grid.addLayout(at_layout, 1, 1, 1, 3)

        self.lbl_anneal_prefix = QLabel(tr("md_lbl_out_prefix"))
        anneal_grid.addWidget(self.lbl_anneal_prefix, 2, 0)
        self.anneal_prefix = QLineEdit("anneal")
        anneal_grid.addWidget(self.anneal_prefix, 2, 1)

        self.lbl_anneal_mode = QLabel(tr("md_anneal_mode_label"))
        anneal_grid.addWidget(self.lbl_anneal_mode, 2, 2)
        self.anneal_mode = QComboBox()
        self.anneal_mode.addItems([tr("md_anneal_mode_single"), tr("md_anneal_mode_periodic")])
        anneal_grid.addWidget(self.anneal_mode, 2, 3)

        self.anneal_curve_lbl = QLabel(tr("md_anneal_curve_label"))
        self.anneal_curve_lbl.setProperty("role", "desc")
        anneal_grid.addWidget(self.anneal_curve_lbl, 3, 0, 1, 4)

        self.anneal_table = QTableWidget(7, 2)
        self.anneal_table.setHorizontalHeaderLabels([tr("md_anneal_col_time"), tr("md_anneal_col_temp")])
        self.anneal_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.anneal_table.setMinimumHeight(160)
        default_times = ["0", "100", "300", "500", "700", "900", "1000"]
        default_temps = ["300", "373", "373", "373", "373", "300", "300"]
        for i in range(7):
            self.anneal_table.setItem(i, 0, QTableWidgetItem(default_times[i]))
            self.anneal_table.setItem(i, 1, QTableWidgetItem(default_temps[i]))
        anneal_grid.addWidget(self.anneal_table, 4, 0, 1, 4)

        table_btn_layout = QHBoxLayout()
        self.anneal_add_row_btn = QPushButton(tr("md_add_row"))
        self.anneal_add_row_btn.setProperty("role", "secondaryTool")
        self.anneal_add_row_btn.clicked.connect(lambda: self.anneal_table.insertRow(self.anneal_table.rowCount()))
        table_btn_layout.addWidget(self.anneal_add_row_btn)

        self.anneal_del_row_btn = QPushButton(tr("md_del_row"))
        self.anneal_del_row_btn.setProperty("role", "secondaryTool")
        self.anneal_del_row_btn.clicked.connect(lambda: self.anneal_table.removeRow(self.anneal_table.currentRow()) if self.anneal_table.currentRow() >= 0 else None)
        table_btn_layout.addWidget(self.anneal_del_row_btn)

        self.anneal_reset_btn = QPushButton(tr("md_reset_curve"))
        self.anneal_reset_btn.setProperty("role", "secondaryTool")
        self.anneal_reset_btn.clicked.connect(self._reset_anneal_curve)
        table_btn_layout.addWidget(self.anneal_reset_btn)

        table_btn_layout.addStretch()
        anneal_grid.addLayout(table_btn_layout, 5, 0, 1, 4)

        self.anneal_tip_lbl = QLabel(tr("md_anneal_tip"))
        self.anneal_tip_lbl.setProperty("role", "desc")
        self.anneal_tip_lbl.setWordWrap(True)
        anneal_grid.addWidget(self.anneal_tip_lbl, 6, 0, 1, 4)

        anneal_layout.addWidget(anneal_config)

        self.anneal_run_btn = QPushButton(tr("md_anneal_start"))
        self.anneal_run_btn.setProperty("role", "primaryRun")
        self.anneal_run_btn.clicked.connect(self.run_anneal_step)
        anneal_layout.addWidget(self.anneal_run_btn)

        vbox.addWidget(self.anneal_phase)
        vbox.addStretch()

        # === 顶部固定区：任务模式预设栏 + 4 阶段流水线状态条（不随内容滚动） ===
        self.workflow_mode_bar = self._create_workflow_mode_bar()
        self.pipeline_stepper = self._create_pipeline_stepper()
        layout.insertWidget(0, self.pipeline_stepper)
        layout.insertWidget(0, self.workflow_mode_bar)
        self.apply_workflow_mode(self.current_workflow_mode)

    # -------------------------------------------------------------------------
    # 国际化：动态切换中英文（级联至 Step 卡片与已有执行混入）
    # -------------------------------------------------------------------------
    def retranslate_ui(self, lang: str):
        super().retranslate_ui(lang)
        self._retranslate_step_cards(lang)
        for line_edit, btn, placeholder_key in self._file_input_widgets:
            line_edit.setPlaceholderText(tr(placeholder_key, lang=lang))
            btn.setText(tr("browse_short", lang=lang))
            btn.setToolTip(tr("fd_browse_tip", lang=lang))
        for btn in self.findChildren(QPushButton):
            if btn.property("role") == "browseBtn":
                btn.setText(tr("browse_short", lang=lang))
                btn.setToolTip(tr("fd_browse_tip", lang=lang))

        self.lbl_box_size.setText(tr("md_box_dist", lang=lang))
        self.lbl_box_a.setText(tr("md_lbl_box_len", lang=lang))
        self.lbl_box_x.setText(tr("md_lbl_box_x", lang=lang))
        self.lbl_box_y.setText(tr("md_lbl_box_y", lang=lang))
        self.lbl_box_z.setText(tr("md_lbl_box_z", lang=lang))
        self.lbl_angle_alpha.setText(tr("md_lbl_angle_alpha", lang=lang))
        self.lbl_angle_beta.setText(tr("md_lbl_angle_beta", lang=lang))
        self.lbl_angle_gamma.setText(tr("md_lbl_angle_gamma", lang=lang))
        self.md_princ.setToolTip(tr("md_tip_princ_protein", lang=lang))
        self.use_existing_top.setText(tr("md_use_existing", lang=lang))
        self.use_existing_top.setToolTip(tr("md_tip_use_existing", lang=lang))
        self.skip_solvate.setText(tr("md_skip_solvate", lang=lang))
        self.skip_solvate.setToolTip(tr("md_tip_skip_solvate", lang=lang))
        self.skip_genion.setText(tr("md_skip_genion", lang=lang))
        self.skip_genion.setToolTip(tr("md_tip_skip_genion", lang=lang))
        self.skip_editconf.setText(tr("md_skip_editconf", lang=lang))
        self.skip_editconf.setToolTip(tr("md_tip_skip_editconf", lang=lang))
        self.md_ff.setToolTip(tr("md_ff_tip", lang=lang))
        cpu_cores = max(1, int(self._get_sys_cpu_cores()))
        self.md_nt.setToolTip(tr("md_tip_nt", lang=lang).format(n=cpu_cores))
        self.md_maxwarn.setToolTip(tr("md_tip_maxwarn", lang=lang))
        self.md_box_size_mode.setItemText(0, tr("md_box_opt_margin", lang=lang))
        self.md_box_size_mode.setItemText(1, tr("md_box_opt_dims", lang=lang))
        fill_box_type_combo(self.md_box_type, lang=lang)
        self._on_box_type_changed(self.md_box_type.currentText())

        self.step1_existing.setTitle(tr("md_step1_existing_title", lang=lang))
        self.se_desc_lbl.setText(tr("md_step1_existing_desc", lang=lang))
        self.se_gro_lbl.setText(tr("md_lbl_struct_in", lang=lang))
        self.se_top_lbl.setText(tr("md_lbl_top_in", lang=lang))
        self.se_run_btn.setText(tr("md_step1_existing_btn", lang=lang))

        self.opv_guide_banner.setText(tr("md_opv_guide", lang=lang))
        self.evap_config_group.setTitle(tr("md_evap_config", lang=lang))
        self.lbl_evap_mode.setText(tr("md_evap_mode_label", lang=lang))
        self.evap_mode.setItemText(0, tr("md_evap_mode_batch", lang=lang))
        self.evap_mode.setItemText(1, tr("md_evap_mode_all", lang=lang))
        self.lbl_evap_gro.setText(tr("md_lbl_gro_in", lang=lang))
        self.lbl_evap_top.setText(tr("md_lbl_top_file", lang=lang))
        self.lbl_evap_mdp.setText(tr("md_lbl_mdp_file", lang=lang))
        self.lbl_evap_resname.setText(tr("md_lbl_resname", lang=lang))
        self.lbl_evap_atoms.setText(tr("md_lbl_atoms_per_mol", lang=lang))
        self.lbl_evap_source.setText(tr("md_lbl_evap_source", lang=lang))
        self.evap_source.setItemText(0, tr("md_evap_src_bottom", lang=lang))
        self.evap_source.setItemText(1, tr("md_evap_src_top", lang=lang))
        self.evap_source.setItemText(2, tr("md_evap_src_z_top", lang=lang))
        self.evap_source.setItemText(3, tr("md_evap_src_z_bottom", lang=lang))
        self.evap_label_delete.setText(tr("md_lbl_delete_per_loop", lang=lang))
        self.evap_label_loops.setText(tr("md_lbl_loops", lang=lang))
        self.lbl_evap_prefix.setText(tr("md_lbl_out_prefix", lang=lang))
        self.evap_restart_check.setText(tr("md_evap_restart", lang=lang))
        self.evap_start_loop_label.setText(tr("md_lbl_start_loop", lang=lang))
        self.evap_tip_lbl.setText(tr("md_evap_tip", lang=lang))
        self.evap_run_btn.setText(tr("md_evap_start", lang=lang))

        self.anneal_config_group.setTitle(tr("md_anneal_config", lang=lang))
        self.lbl_anneal_gro.setText(tr("md_lbl_gro_in", lang=lang))
        self.lbl_anneal_top.setText(tr("md_lbl_top_file", lang=lang))
        self.lbl_anneal_prefix.setText(tr("md_lbl_out_prefix", lang=lang))
        self.lbl_anneal_mode.setText(tr("md_anneal_mode_label", lang=lang))
        self.anneal_mode.setItemText(0, tr("md_anneal_mode_single", lang=lang))
        self.anneal_mode.setItemText(1, tr("md_anneal_mode_periodic", lang=lang))
        self.anneal_curve_lbl.setText(tr("md_anneal_curve_label", lang=lang))
        self.anneal_table.setHorizontalHeaderLabels([tr("md_anneal_col_time", lang=lang), tr("md_anneal_col_temp", lang=lang)])
        self.anneal_add_row_btn.setText(tr("md_add_row", lang=lang))
        self.anneal_del_row_btn.setText(tr("md_del_row", lang=lang))
        self.anneal_reset_btn.setText(tr("md_reset_curve", lang=lang))
        self.anneal_tip_lbl.setText(tr("md_anneal_tip", lang=lang))
        self.anneal_run_btn.setText(tr("md_anneal_start", lang=lang))

        # 任务模式预设栏 & 流水线状态条
        self.wf_mode_lbl.setText(tr("wf_mode_label", lang=lang))
        for mode_key, btn in self.workflow_mode_btns.items():
            preset = WORKFLOW_MODE_PRESETS[mode_key]
            btn.setText(tr(preset["label_key"], lang=lang))
            btn.setToolTip(tr(f"wf_tip_{mode_key}", lang=lang))
        self.workflow_hint_lbl.setText(tr(WORKFLOW_MODE_PRESETS[self.current_workflow_mode]["hint_key"], lang=lang))
        self.workflow_mode_bar.setToolTip(tr("pipe_tip", lang=lang))
        self.pipe_label_lbl.setText(tr("pipe_label", lang=lang))
        self.pipeline_stepper.setToolTip(tr("pipe_tip", lang=lang))
        for stage_key, label_key, tip_key in PIPELINE_STAGES:
            self.pipeline_stage_btns[stage_key].setText(tr(label_key, lang=lang))
            self.pipeline_stage_btns[stage_key].setToolTip(tr(tip_key, lang=lang))

        # Sprint 4: Demo 02 载入按钮 / 状态回显 与 SA 蒸发循环状态横幅
        self.load_demo02_btn.setText(tr("demo02_btn", lang=lang))
        self.load_demo02_btn.setToolTip(tr("demo02_btn_tip", lang=lang))
        self._render_demo02_status(lang)
        self.sa_status_lbl.setToolTip(tr("sa_status_tip", lang=lang))
        self.update_sa_status_banner(lang)

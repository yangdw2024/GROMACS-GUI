# -*- coding: utf-8 -*-
"""
Part 1 Workflow Mode Presets, 4-Stage Pipeline Stepper, One-Click Built-in
Demo 02 (OPV Solvent Evaporation) Loader, and Reactive SA Status Banner Mixin.

Extracted from ``source/gui/tabs/md_tab.py`` to keep ``MdTab`` modular and
below 900 lines while preserving 100% backward compatibility.
"""

import os
import shutil
from pathlib import Path

from gui.qt_compat import (
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)
from gui.i18n import tr
from gui.tabs.md_panels.step_cards_mixin import style_chip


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


class MdWorkflowPresetsMixin:
    """Workflow Mode Preset bar, 4-stage Pipeline Stepper, Demo 02 OPV loader,
    and reactive SA annealing status banner for MdTab."""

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
        """内置示例目录：相对仓库根目录解析 (source/gui/tabs/md_panels/workflow_presets_mixin.py → parents[4])。"""
        return Path(__file__).resolve().parents[4] / "examples" / "demos" / "02_opv_solvent_evap"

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

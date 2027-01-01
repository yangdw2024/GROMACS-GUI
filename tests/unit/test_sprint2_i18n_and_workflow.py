# -*- coding: utf-8 -*-
"""
Sprint 2 回归测试：100% EN/ZH 国际化清零 + 任务模式预设栏 + 4 阶段流水线状态条。

覆盖：
(a) 启动 GromacsGUI 并切换 set_language("en") 后，展开 3D 视口，递归扫描顶栏 / 左侧导航 /
    Part 1 可见文本（标签、按钮、下拉项、占位符、复选框、表格表头、菜单项、提示）与 3D 视口插件，
    不再残留未翻译的中文字符；切回 zh 后中文文案恢复。
(b) 3 种 Workflow Mode 预设（opv_film / solution_md / protein_md）正确更新力场 / 拓扑复用 /
    步数 / 热力学参数 / 盒子类型 / 阶段高亮。
(c) 4 阶段 Pipeline Stepper 控件存在、可点击定位，并能响应语言与主题切换。
"""

import os
import re
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

_SOURCE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "source"))
if _SOURCE_DIR not in sys.path:
    sys.path.insert(0, _SOURCE_DIR)

from gui.qt_compat import (  # noqa: E402
    QLabel, QPushButton, QComboBox, QCheckBox, QGroupBox, QLineEdit,
    QSpinBox, QDoubleSpinBox, QTableWidget, QToolButton, QWidget,
)

CJK_RE = re.compile(r"[\u4e00-\u9fff]")

# 有意保留的双语文案：语言切换按钮本身显示目标语言名称（中文 / English），tooltip 同理
_ALLOWED_EN_TEXTS = {"中文", "Switch UI Language (中文 / English)"}


@pytest.fixture(scope="module")
def qapp():
    from gui.qt_compat import QtWidgets
    app = QtWidgets.QApplication.instance()
    if app is None:
        app = QtWidgets.QApplication(sys.argv)
    return app


@pytest.fixture(scope="module")
def gui(qapp):
    from gui.main_window import GromacsGUI
    from gui.i18n import set_language

    set_language("zh")
    win = GromacsGUI()
    win.show()
    win.toggle_viewport_dock()
    yield win
    set_language("zh")
    try:
        win.viewport_dock.shutdown()
    except Exception:
        pass
    win.close()


# ---------------------------------------------------------------------------
# 扫描工具
# ---------------------------------------------------------------------------
def _widget_texts(widget):
    """返回一个控件上所有用户可见文案（文本 / 标题 / 占位符 / 下拉项 / 表头 / 后缀）。"""
    if isinstance(widget, QGroupBox):
        return [widget.title()]
    if isinstance(widget, QLabel):
        return [widget.text()]
    if isinstance(widget, (QPushButton, QCheckBox, QToolButton)):
        return [widget.text()]
    if isinstance(widget, QLineEdit):
        return [widget.placeholderText()]
    if isinstance(widget, (QSpinBox, QDoubleSpinBox)):
        return [widget.suffix(), widget.prefix()]
    if isinstance(widget, QComboBox):
        return [widget.itemText(i) for i in range(widget.count())]
    if isinstance(widget, QTableWidget):
        return [
            widget.horizontalHeaderItem(i).text()
            for i in range(widget.columnCount())
            if widget.horizontalHeaderItem(i) is not None
        ]
    return []


def _iter_widgets(root):
    yield root
    yield from root.findChildren(QWidget)


def collect_chinese_leaks(root, allow=_ALLOWED_EN_TEXTS):
    """递归收集 root 下所有可见文案 / tooltip 中残留的中文（允许列表除外）。"""
    leaks = []
    if root is None:
        return leaks
    for w in _iter_widgets(root):
        for text in _widget_texts(w):
            if text and CJK_RE.search(text) and text not in allow:
                leaks.append((type(w).__name__, w.objectName(), text))
        tip = w.toolTip()
        if tip and CJK_RE.search(tip) and tip not in allow:
            leaks.append((type(w).__name__, w.objectName(), "tooltip:" + tip))
    return leaks


def _menu_action_texts(menu):
    return [a.text() for a in menu.actions() if a.text()]


# ---------------------------------------------------------------------------
# (a) 英文模式 100% 无中文残留
# ---------------------------------------------------------------------------
def test_en_mode_has_no_chinese_leak_in_shell_part1_and_viewport(gui):
    from gui.i18n import get_language

    gui.set_language("en")
    assert get_language() == "en"

    roots = {
        "topHeaderBar": gui.findChild(QWidget, "topHeaderBar"),
        "workdirBar": gui.findChild(QWidget, "workdirBar"),
        "sysConfigDrawer": gui.sys_config_drawer,
        "leftNavRail": gui.left_nav_rail,
        "md_tab": gui.md_tab,
        "viewport_dock": gui.viewport_dock,
        "console": gui.right_panel,
    }
    for name, root in roots.items():
        assert root is not None, name
        leaks = collect_chinese_leaks(root)
        assert not leaks, f"[{name}] 英文模式残留中文: {leaks}"

    # 顶部标签页与“更多”菜单项
    for i in range(gui.tab_widget.count()):
        assert not CJK_RE.search(gui.tab_widget.tabText(i)), gui.tab_widget.tabText(i)
    for action_text in _menu_action_texts(gui.more_tools_menu):
        assert not CJK_RE.search(action_text), action_text
    assert gui.theme_menu.title() and not CJK_RE.search(gui.theme_menu.title())
    for act in gui.theme_actions.values():
        assert not CJK_RE.search(act.text()), act.text()

    # 明确点检用户点名的控件
    assert gui.gpu_badge_btn.text().startswith(("GPU", "CPU"))
    assert "核" not in gui.gpu_badge_btn.text()
    assert gui.viewport_nav_btn.text() == "🧊 Live 3D Viewport"
    assert gui.md_tab.md_box_type.itemText(0) == "cubic"
    assert all("(" not in gui.md_tab.md_box_type.itemText(i) for i in range(gui.md_tab.md_box_type.count()))
    step2 = gui.md_tab.md_step_btns["Step 2"]
    assert all("(" not in step2["box_type_combo"].itemText(i) for i in range(step2["box_type_combo"].count()))
    vp = gui.viewport_dock
    assert vp.title_lbl.text() == "🧊 Live 3D Viewport Plugin"
    assert vp.backend_combo.itemText(0) == "Built-in Interactive 3D"
    assert vp.molnova_win_btn.text() == "Launch MolNova"
    assert vp.pub_render_btn.text() == "600 DPI 3D Export"
    assert vp.refresh_btn.text() == "Refresh"
    assert vp.cfg_molnova_btn.text() == "Set MolNova..."
    assert vp.ndx_combo.itemText(0) == "NDX: All Atoms"
    assert vp.sa_toggle_cb.text() == "SA Z-Cut Plane"
    assert vp.traj_info_lbl.text() == "Single-frame structure"
    assert vp.status_lbl.text().startswith("IPC: ")
    for info in gui.md_tab.md_step_btns.values():
        assert info["run_btn"].text() == "Run Step"
        for btn in info.get("browse_btns", []):
            assert btn.text() == "Browse"
    assert gui.md_tab.md_step_btns["Step 1"]["group"].title() == "Step 1: Generate Topology (pdb2gmx)"
    assert gui.md_tab.md_step_btns["Step 12"]["group"].title() == "Step 12: Production MD (mdrun MD)"
    assert gui.md_tab.md_step_btns["Step 8"]["labels"] == ["输入TPR:", "输出TRR/XTC:", "输出EDR:", "输出LOG:"]  # 规范标签保持稳定


def test_zh_round_trip_restores_chinese_texts(gui):
    gui.set_language("zh")
    assert gui.viewport_nav_btn.text() == "🧊 3D 实时视口"
    assert gui.md_tab.md_box_type.itemText(0) == "cubic (立方体)"
    assert gui.md_tab.md_step_btns["Step 1"]["group"].title() == "Step 1: 生成拓扑 (pdb2gmx)"
    assert gui.md_tab.md_step_btns["Step 1"]["browse_btns"][0].text() == "浏览"
    assert gui.viewport_dock.title_lbl.text() == "🧊 实时 3D 视口插件"
    assert gui.viewport_dock.ndx_combo.itemText(0) == "NDX: 全部原子"
    status_txt = gui.viewport_dock.status_lbl.text()
    assert ("待机" in status_txt) or ("已就绪" in status_txt) or ("未配置" in status_txt)
    gui.set_language("en")


def test_i18n_dictionary_complete_for_sprint2_keys():
    from gui.i18n import TRANSLATIONS

    required = [
        "vp_title", "vp_backend_native", "vp_open_molnova", "vp_pub_render", "vp_refresh", "vp_set_molnova",
        "vp_ndx_all_atoms", "vp_sa_toggle", "vp_ipc_footer_standby", "vp_frame_prefix",
        "badge_cpu_cores", "unit_cores", "nav_viewport_btn",
        "md_box_cubic", "md_box_triclinic", "md_box_dodecahedron", "md_box_octahedron", "md_box_rectangular",
        "md_step1_title", "md_step12_title", "md_lbl_trr_xtc", "md_restart_check",
        "wf_mode_label", "wf_mode_opv_film", "wf_mode_solution_md", "wf_mode_protein_md",
        "pipe_label", "pipe_stage_prep", "pipe_stage_em", "pipe_stage_equil", "pipe_stage_prod",
    ]
    for key in required:
        assert key in TRANSLATIONS, key
        assert TRANSLATIONS[key]["zh"] and TRANSLATIONS[key]["en"], key
        assert CJK_RE.search(TRANSLATIONS[key]["zh"]), key


def test_cpu_badge_english_and_chinese(gui):
    gui.set_language("en")
    gui.sys_gpu_info = {"available": False, "names": []}
    gui._adapt_responsive_topbar(gui.width())
    assert gui.gpu_badge_btn.text() == f"CPU: {gui.sys_cpu_cores} cores"
    assert gui.cfg_nt.suffix() == " cores"
    gui.set_language("zh")
    gui._adapt_responsive_topbar(gui.width())
    assert gui.gpu_badge_btn.text() == f"CPU: {gui.sys_cpu_cores} 核"
    assert gui.cfg_nt.suffix() == " 核"
    gui.set_language("en")


# ---------------------------------------------------------------------------
# (b) Workflow Mode 预设
# ---------------------------------------------------------------------------
def test_workflow_mode_defaults_and_protein_preset(gui):
    from gui.tabs.md_tab import WORKFLOW_MODE_PRESETS

    md = gui.md_tab
    assert set(WORKFLOW_MODE_PRESETS) == {"opv_film", "solution_md", "protein_md"}
    assert md.current_workflow_mode == "protein_md"
    assert md.md_ff.currentText() == "amber99sb-ildn"
    assert md.md_water.currentText() == "tip3p"
    assert md.md_nsteps.value() == 500000
    assert md.md_ff.findText("amber03") >= 0  # 兼容历史配置
    assert md.use_existing_top.isChecked() is False


def test_workflow_mode_solution_preset(gui):
    md = gui.md_tab
    assert md.apply_workflow_mode("solution_md") == "solution_md"
    assert md.current_workflow_mode == "solution_md"
    assert md.md_ff.currentText() == "oplsaa"
    assert md.md_water.currentText() == "tip3p"
    assert md.use_existing_top.isChecked() is False
    assert md.step1_existing.isHidden()
    assert not md.step1_widget.isHidden()
    assert md.md_nsteps.value() == 500000
    assert md.md_temp.value() == 300.0 and md.md_pressure.value() == 1.0 and md.md_dt.value() == 0.002
    assert md.md_ion_conc.value() == pytest.approx(0.15)
    assert md.md_box_type.currentText() == "cubic"  # 英文模式
    assert md.current_pipeline_stage == "prep"
    assert md.opv_guide_banner.isHidden()


def test_workflow_mode_opv_film_preset_guides_to_sa_evaporation(gui):
    md = gui.md_tab
    assert md.apply_workflow_mode("opv_film") == "opv_film"
    assert md.use_existing_top.isChecked() is True
    assert not md.step1_existing.isHidden()
    assert md.step1_widget.isHidden()
    assert md.lbl_ff.isHidden() and md.md_ff.isHidden()
    assert md.md_nsteps.value() == 500000
    assert md.md_temp.value() == 300.0
    assert md.md_pressure.value() == 1.0
    assert md.md_dt.value() == 0.002
    assert md.md_ion_conc.value() == 0.0
    assert md.current_pipeline_stage == "prod_sa"
    assert not md.opv_guide_banner.isHidden()
    assert md.opv_guide_banner.property("role") == "warningBanner"
    assert "SA" in md.workflow_hint_lbl.text()


def test_workflow_mode_protein_preset_restores_modern_defaults(gui):
    md = gui.md_tab
    md.apply_workflow_mode("opv_film")
    md.apply_workflow_mode("protein_md")
    assert md.md_ff.currentText() == "amber99sb-ildn"
    assert md.md_water.currentText() == "tip3p"
    assert md.use_existing_top.isChecked() is False
    assert md.step1_existing.isHidden()
    assert md.md_box_type.currentText() == "dodecahedron"
    assert md.md_nsteps.value() == 500000  # 1 ns，而非 50000000
    assert md.current_pipeline_stage == "prep"
    assert md.opv_guide_banner.isHidden()


def test_workflow_mode_chips_highlight_and_click_applies(gui):
    md = gui.md_tab
    for mode_key, btn in md.workflow_mode_btns.items():
        btn.click()
        assert md.current_workflow_mode == mode_key
        for other_key, other_btn in md.workflow_mode_btns.items():
            expected = "accentBtn" if other_key == mode_key else "envBadge"
            assert other_btn.property("role") == expected, (other_key, other_btn.property("role"))
        assert CJK_RE.search(md.workflow_hint_lbl.text()) or "K" in md.workflow_hint_lbl.text()
    with pytest.raises(KeyError):
        md.apply_workflow_mode("not_a_mode")


# ---------------------------------------------------------------------------
# (c) 4 阶段流水线状态条
# ---------------------------------------------------------------------------
def test_pipeline_stepper_exists_with_four_stages(gui):
    from gui.tabs.md_tab import PIPELINE_STAGES

    md = gui.md_tab
    assert [s[0] for s in PIPELINE_STAGES] == ["prep", "em", "equil", "prod_sa"]
    assert set(md.pipeline_stage_btns) == {"prep", "em", "equil", "prod_sa"}
    for stage_key, label_key, _tip in PIPELINE_STAGES:
        btn = md.pipeline_stage_btns[stage_key]
        assert btn.objectName() == f"pipelineStage_{stage_key}"
        assert btn.text() and not CJK_RE.search(btn.text())
    assert md.pipeline_stepper.findChild(QWidget, "pipelineStepper") is None  # 容器自身不是嵌套子控件
    assert md.pipeline_stepper.objectName() == "pipelineStepper"
    assert md.workflow_mode_bar.objectName() == "workflowModeBar"
    # 两个条都位于滚动区域之外（固定在 Part 1 顶部）
    assert md.workflow_mode_bar.parentWidget() is md or md.workflow_mode_bar.parentWidget() is None
    assert md.pipeline_stepper.parentWidget() is md or md.pipeline_stepper.parentWidget() is None


def test_pipeline_stepper_click_sets_stage_and_scrolls(gui):
    md = gui.md_tab
    md.apply_workflow_mode("protein_md")
    md.pipeline_stage_btns["em"].click()
    assert md.current_pipeline_stage == "em"
    assert md.pipeline_stage_btns["em"].property("role") == "accentBtn"
    assert md.pipeline_stage_btns["prep"].property("role") == "envBadge"
    md.scroll_to_stage("equil")
    md.scroll_to_stage("prod_sa")
    md.apply_workflow_mode("opv_film")
    md.scroll_to_stage("prod_sa")  # OPV 模式下应定位到 SA 蒸发阶段
    assert md.current_pipeline_stage == "prod_sa"
    with pytest.raises(KeyError):
        md.set_pipeline_stage("nope")


def test_pipeline_stepper_follows_language_switch(gui):
    from gui.i18n import tr

    md = gui.md_tab
    gui.set_language("zh")
    expected_zh = ["1. 结构与拓扑", "2. 能量最小化 EM", "3. NVT/NPT 平衡", "4. 生产 MD / SA 退火"]
    assert [md.pipeline_stage_btns[k].text() for k in ("prep", "em", "equil", "prod_sa")] == expected_zh
    assert md.wf_mode_lbl.text() == "任务模式:"
    assert md.workflow_mode_btns["opv_film"].text() == "🧪 OPV 有机薄膜 / SA 退火"
    assert CJK_RE.search(md.workflow_hint_lbl.text())
    gui.set_language("en")
    expected_en = ["1. Structure & Topology", "2. Energy Minimization EM", "3. NVT/NPT Equilibration", "4. Production MD / SA Annealing"]
    assert [md.pipeline_stage_btns[k].text() for k in ("prep", "em", "equil", "prod_sa")] == expected_en
    assert md.wf_mode_lbl.text() == "Workflow Mode:"
    assert md.workflow_mode_btns["opv_film"].text() == tr("wf_mode_opv_film", lang="en")
    assert not CJK_RE.search(md.workflow_hint_lbl.text())


def test_pipeline_stepper_and_chips_follow_theme_switch(gui):
    from gui.themes import list_themes

    md = gui.md_tab
    theme_names = [key for key, _ in list_themes()]
    assert "dark" in theme_names and "light" in theme_names
    gui.apply_theme("light")
    for key, btn in md.pipeline_stage_btns.items():
        expected = "accentBtn" if key == md.current_pipeline_stage else "envBadge"
        assert btn.property("role") == expected
    assert md.workflow_mode_btns[md.current_workflow_mode].property("role") == "accentBtn"
    if "ivory" in theme_names:
        gui.apply_theme("ivory")
        assert md.pipeline_stage_btns["prep"].property("role") in ("accentBtn", "envBadge")
    gui.apply_theme("dark")
    # 主题切换后文案不受影响
    assert md.pipeline_stage_btns["prep"].text() == "1. Structure & Topology"


def test_ver_combo_not_detected_placeholder_follows_language_switch(gui):
    """CI/无 GROMACS 环境下 ver_combo 的未检测占位项必须随语言切换同步更新。"""
    from gui.i18n import tr

    zh_nd = tr("gmx_not_detected_full", lang="zh")
    en_nd = tr("gmx_not_detected_full", lang="en")
    orig_items = [(gui.ver_combo.itemText(i), gui.ver_combo.itemData(i)) for i in range(gui.ver_combo.count())]
    orig_label = gui.gmx_version_label
    try:
        gui.ver_combo.blockSignals(True)
        gui.ver_combo.clear()
        gui.ver_combo.addItem(zh_nd, "")
        gui.ver_combo.blockSignals(False)
        gui.gmx_version_label = zh_nd

        gui.set_language("en")
        assert gui.ver_combo.itemText(0) == en_nd
        assert gui.gmx_version_label == en_nd
        assert not CJK_RE.search(gui.ver_combo.itemText(0))

        gui.set_language("zh")
        assert gui.ver_combo.itemText(0) == zh_nd
        assert gui.gmx_version_label == zh_nd
    finally:
        gui.ver_combo.blockSignals(True)
        gui.ver_combo.clear()
        for text, data in orig_items:
            gui.ver_combo.addItem(text, data)
        gui.ver_combo.blockSignals(False)
        gui.gmx_version_label = orig_label
        gui.set_language("en")

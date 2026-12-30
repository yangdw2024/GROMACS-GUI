# -*- coding: utf-8 -*-
"""
Sprint 3 回归测试：Part 1-7 全部标签页 EN 模式零中文字符 + ZH 往返无损。

覆盖：
(a) set_language("en") + win.retranslate_ui("en") 后，递归扫描 7 个标签页中所有 QLabel / QPushButton /
    QGroupBox / QCheckBox / QRadioButton / QComboBox 下拉项 / QTableWidget 水平表头，以及 QLineEdit /
    QPlainTextEdit 占位符、控件 tooltip、QSpinBox / QDoubleSpinBox 后缀 —— 不得残留任何 [\\u4e00-\\u9fff]；
(b) 每个标签页可独立调用 retranslate_ui("en") 完成自刷新（不依赖主窗口级联）；
(c) 切回 "zh" 后中文文案完整恢复，且用户已填写的表单数值 / 下拉索引 / 文本不丢失；
(d) TRANSLATIONS 中每个键均具备非空 zh 与 en。

用户内容（脚本编辑器正文、QLineEdit 文件名、QTableWidget 单元格、自定义模板按钮）不属于 UI 文案，
不在翻译与扫描范围内 —— 科学命令标志、文件名、残基名、力场 ID 永不翻译。
"""

import re

import pytest

from gui.i18n import TRANSLATIONS, set_language, tr
from gui.qt_compat import (
    QCheckBox, QComboBox, QDoubleSpinBox, QGroupBox, QLabel, QLineEdit, QPlainTextEdit,
    QPushButton, QRadioButton, QSpinBox, QTableWidget, QToolButton, QWidget,
)

CJK_RE = re.compile(r"[\u4e00-\u9fff]")

# (标签页名称, GromacsGUI 上的属性名, 标签页类)
TAB_SPECS = [
    ("Part 1: MD Simulation", "md_tab", None),  # Part 1 由 md_tab 组装，含在主窗口扫描中
    ("Part 2: Structure Prep", "struc_tab", "gui.tabs.structure_tab.StructureTab"),
    ("Part 3: Adv. Sampling", "advanced_tab", "gui.tabs.advanced_tab.AdvancedTab"),
    ("Part 4: Trajectory", "traj_tab", "gui.tabs.trajectory_tab.TrajectoryTab"),
    ("Part 5: Analysis", "analysis_tab", "gui.tabs.analysis_tab.AnalysisTab"),
    ("Part 6: MMPBSA", "mmpbsa_tab", "gui.tabs.mmpbsa_tab.MmpbsaTab"),
    ("Part 7: Custom Scripts", "script_tab", "gui.tabs.script_tab.ScriptTab"),
]


# ---------------------------------------------------------------------------
# 扫描工具
# ---------------------------------------------------------------------------
def _widget_visible_texts(widget):
    """返回一个控件上所有“面向用户显示”的文案 (来源, 文本)。"""
    out = []
    if isinstance(widget, QGroupBox):
        out.append(("title", widget.title()))
    elif isinstance(widget, QLabel):
        out.append(("text", widget.text()))
    elif isinstance(widget, (QPushButton, QCheckBox, QRadioButton, QToolButton)):
        out.append(("text", widget.text()))
    if isinstance(widget, (QLineEdit, QPlainTextEdit)):
        out.append(("placeholder", widget.placeholderText()))
    if isinstance(widget, (QSpinBox, QDoubleSpinBox)):
        out.append(("suffix", widget.suffix()))
        out.append(("prefix", widget.prefix()))
    if isinstance(widget, QComboBox):
        for i in range(widget.count()):
            out.append((f"item[{i}]", widget.itemText(i)))
    if isinstance(widget, QTableWidget):
        for i in range(widget.columnCount()):
            item = widget.horizontalHeaderItem(i)
            if item is not None:
                out.append((f"hheader[{i}]", item.text()))
    out.append(("tooltip", widget.toolTip()))
    return out


def collect_chinese_leaks(root):
    """递归扫描 root 及其全部子孙控件，返回含中文字符的 (控件类名, 来源, 文案) 列表。

    带 i18n_user_content 动态属性的控件（用户自定义模板按钮等用户内容）跳过。
    """
    leaks = []
    widgets = [root] + root.findChildren(QWidget)
    for w in widgets:
        if w.property("i18n_user_content"):
            continue
        for source, text in _widget_visible_texts(w):
            if text and CJK_RE.search(text):
                leaks.append((type(w).__name__, source, text))
    return leaks, len(widgets)


def _describe(leaks):
    return "\n".join(f"  - {cls}.{source}: {text!r}" for cls, source, text in leaks[:40])


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def gui(qapp):
    """模块级共享主窗口（构造需探测 gmx，较慢）。用毕恢复中文并关闭。"""
    from gui.main_window import GromacsGUI

    win = GromacsGUI()
    yield win
    try:
        win.set_language("zh")
    finally:
        win.close()


@pytest.fixture(scope="module")
def qapp():
    from gui.qt_compat import QtWidgets

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    yield app


# ---------------------------------------------------------------------------
# (a) 主窗口级联：7 个标签页 EN 模式零中文
# ---------------------------------------------------------------------------
def test_en_mode_zero_chinese_in_all_seven_tabs(gui):
    gui.set_language("en")
    gui.retranslate_ui("en")

    summary = []
    for part_name, attr, _cls in TAB_SPECS:
        root = getattr(gui, attr)
        leaks, scanned = collect_chinese_leaks(root)
        # 防止空扫描导致“假通过”
        assert scanned > 10, f"{part_name}: 仅扫描到 {scanned} 个控件，扫描器可能失效"
        summary.append(f"{part_name}: {len(leaks)} leaked / {scanned} scanned")
        assert not leaks, f"{part_name} EN 模式仍残留 {len(leaks)} 个中文文案:\n{_describe(leaks)}"
    print("\n".join(summary))


def test_en_mode_core_widget_classes_zero_chinese(gui):
    """按任务要求逐类核对：QLabel / QPushButton / QGroupBox / QCheckBox / QRadioButton / QComboBox 下拉项。"""
    gui.set_language("en")
    gui.retranslate_ui("en")

    for part_name, attr, _cls in TAB_SPECS:
        root = getattr(gui, attr)
        bad = []
        for w in root.findChildren(QWidget):
            if isinstance(w, QGroupBox) and CJK_RE.search(w.title()):
                bad.append(("QGroupBox", w.title()))
            if isinstance(w, QLabel) and CJK_RE.search(w.text()):
                bad.append(("QLabel", w.text()))
            if isinstance(w, (QPushButton, QCheckBox, QRadioButton)) and CJK_RE.search(w.text()):
                bad.append((type(w).__name__, w.text()))
            if isinstance(w, QComboBox):
                for i in range(w.count()):
                    if CJK_RE.search(w.itemText(i)):
                        bad.append((f"QComboBox[{i}]", w.itemText(i)))
            if isinstance(w, QTableWidget):
                for i in range(w.columnCount()):
                    item = w.horizontalHeaderItem(i)
                    if item is not None and CJK_RE.search(item.text()):
                        bad.append((f"QTableWidget header[{i}]", item.text()))
        assert not bad, f"{part_name} 核心控件类仍残留中文: {bad}"


def test_en_mode_spot_checks(gui):
    """抽查代表性控件确实被翻译（防止“全部清空”式假通过）。"""
    gui.set_language("en")
    gui.retranslate_ui("en")

    assert gui.struc_tab.common_group.title() == tr("struc_common_group", lang="en")
    assert gui.struc_tab.struc_widgets["editconf"]["run_btn"].text() == "Run"
    assert gui.advanced_tab.umbrella_group.title() == tr("adv_umb_group", lang="en")
    assert gui.traj_tab.prep_pbc.itemText(2) == "atom (whole atoms)"
    assert gui.traj_tab.prep_pbc.currentText().split()[0] in {"mol", "res", "atom", "nojump", "whole", "cluster"}
    assert gui.analysis_tab.ndx_gen_type.itemText(0) == "Donor"
    assert gui.analysis_tab.batch_table.horizontalHeaderItem(0).text() == "Working Directory"
    assert gui.mmpbsa_tab.mmpbsa_end.suffix() == " ps (0=to end)"
    assert gui.mmpbsa_tab.mmpbsa_rec_group.toolTip() == tr("mmpbsa_tip_rec_group", lang="en")
    assert gui.script_tab.script_type.itemText(2) == "Shell Command"
    assert gui.script_tab.script_type.itemData(2) == "Shell 命令"  # itemData 保持稳定，命令拼装不受影响
    assert "# Example" in gui.script_tab.script_edit.placeholderText()
    assert gui.struc_tab.struc_index.placeholderText() == "index.ndx (optional)"


# ---------------------------------------------------------------------------
# (b) 每个标签页可独立 retranslate_ui("en")
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("part_name, _attr, cls_path", TAB_SPECS[1:], ids=[s[0] for s in TAB_SPECS[1:]])
def test_each_tab_retranslate_standalone_en_zero_chinese(qapp, part_name, _attr, cls_path):
    import importlib

    module_name, class_name = cls_path.rsplit(".", 1)
    cls = getattr(importlib.import_module(module_name), class_name)
    kwargs = {"get_work_dir": lambda: ".", "get_gmx_path": lambda: "gmx"}
    if class_name == "StructureTab":
        kwargs["get_md_ff"] = lambda: "amber99sb-ildn"
    if class_name == "MmpbsaTab":
        kwargs = {"get_work_dir": lambda: ".", "detect_runner": lambda: ([], "")}

    set_language("zh")
    tab = cls(**kwargs)
    try:
        zh_leaks_before, _ = collect_chinese_leaks(tab)
        assert zh_leaks_before, f"{part_name}: ZH 初始状态未发现中文文案，扫描器可能失效"
        tab.retranslate_ui("en")
        leaks, scanned = collect_chinese_leaks(tab)
        assert scanned > 10
        assert not leaks, f"{part_name} 独立 retranslate_ui('en') 后仍残留中文:\n{_describe(leaks)}"
        tab.retranslate_ui("zh")
        leaks_zh, _ = collect_chinese_leaks(tab)
        assert leaks_zh, f"{part_name}: 切回 zh 后未恢复中文文案"
    finally:
        tab.deleteLater()
        set_language("zh")


# ---------------------------------------------------------------------------
# (c) ZH 往返：中文恢复 + 表单值不丢失
# ---------------------------------------------------------------------------
def test_zh_round_trip_restores_chinese_and_keeps_values(gui):
    gui.set_language("zh")
    gui.retranslate_ui("zh")

    # 填入用户值
    s = gui.struc_tab
    s.struc_input.setText("ligand.pdb")
    s.struc_index.setText("index_compact.ndx")
    s.struc_widgets["editconf"]["opt"].setText("-c")
    s.struc_widgets["pdb2gmx"]["out"].setText("processed.gro")
    t = gui.traj_tab
    t.prep_b.setValue(250.0)
    t.prep_e.setValue(9000.0)
    t.prep_pbc.setCurrentIndex(2)
    t.prep_fit.setCurrentIndex(1)
    t.prep_center.setText("System")
    a = gui.analysis_tab
    a.ana_b.setValue(100.0)
    a.ana_e.setValue(5000.0)
    a.ndx_gen_type.setCurrentIndex(1)
    a.rdf_frag_seltype.setCurrentIndex(3)
    a.plot_type.setCurrentIndex(2)
    a.batch_flow.setCurrentIndex(1)
    a.ed_terms.setText("Potential Temperature")
    m = gui.mmpbsa_tab
    m.mmpbsa_rec_group.setText("3")
    m.mmpbsa_lig_group.setText("14")
    m.mmpbsa_traj_dt.setValue(5.0)
    sc = gui.script_tab
    sc.script_edit.setPlainText("gmx check -f md.tpr")
    sc.script_type.setCurrentIndex(2)

    # 切到 EN：值不丢
    gui.set_language("en")
    gui.retranslate_ui("en")
    assert s.struc_input.text() == "ligand.pdb"
    assert s.struc_widgets["editconf"]["opt"].text() == "-c"
    assert t.prep_b.value() == 250.0 and t.prep_e.value() == 9000.0
    assert t.prep_pbc.currentIndex() == 2 and t.prep_fit.currentIndex() == 1
    assert a.ana_b.value() == 100.0 and a.ana_e.value() == 5000.0
    assert a.ndx_gen_type.currentIndex() == 1 and a.rdf_frag_seltype.currentIndex() == 3
    assert a.plot_type.currentData() == "scatter" and a.batch_flow.currentData() == "struct"
    assert m.mmpbsa_rec_group.text() == "3" and m.mmpbsa_traj_dt.value() == 5.0
    assert sc.script_edit.toPlainText() == "gmx check -f md.tpr"
    assert sc.script_type.currentIndex() == 2

    # 切回 ZH：中文恢复且值仍在
    gui.set_language("zh")
    gui.retranslate_ui("zh")
    assert s.common_group.title() == tr("struc_common_group", lang="zh")
    assert s.prep_group.title() == tr("struc_prep_group", lang="zh")
    assert s.struc_widgets["editconf"]["run_btn"].text() == "运行"
    assert s.bundle_import_group.title() == tr("struc_bundle_group", lang="zh")
    assert s.struc_widgets["gmx make_ndx"]["run_btn"].text() == "运行创建索引"
    assert gui.advanced_tab.umb_run_btn.text() == tr("adv_umb_btn", lang="zh")
    assert t.prep_pbc.itemText(2) == "atom (原子完整)"
    assert t.prep_pbc.currentText().split()[0] == "atom"
    assert t.prep_b.suffix() == " ps (0=从头)"
    assert a.ndx_gen_type.itemText(0) == "给体 (Donor)"
    assert a.batch_table.horizontalHeaderItem(0).text() == "工作目录"
    assert a.ndx_gen_btn.text() == "生成片段索引文件"
    assert m.exp_banner.text() == tr("mmpbsa_exp_banner", lang="zh")
    assert m.mmpbsa_traj_dt.suffix() == " ps/帧"
    assert sc.tmpl_group.title() == tr("script_tmpl_group", lang="zh")
    assert sc.script_type.itemText(2) == "Shell 命令"
    assert "# 示例" in sc.script_edit.placeholderText()

    # 值仍未丢失
    assert s.struc_input.text() == "ligand.pdb"
    assert s.struc_index.text() == "index_compact.ndx"
    assert s.struc_widgets["pdb2gmx"]["out"].text() == "processed.gro"
    assert t.prep_b.value() == 250.0 and t.prep_e.value() == 9000.0
    assert t.prep_pbc.currentIndex() == 2 and t.prep_center.text() == "System"
    assert a.ana_b.value() == 100.0 and a.ndx_gen_type.currentIndex() == 1
    assert a.ed_terms.text() == "Potential Temperature"
    assert m.mmpbsa_lig_group.text() == "14" and m.mmpbsa_traj_dt.value() == 5.0
    assert sc.script_edit.toPlainText() == "gmx check -f md.tpr"


def test_repeated_language_switching_is_stable(gui):
    """多次往返后文案与下拉数据保持稳定（无重复累加 / 无丢失）。"""
    counts_before = {
        "prep_pbc": gui.traj_tab.prep_pbc.count(),
        "ndx_gen_type": gui.analysis_tab.ndx_gen_type.count(),
        "plot_type": gui.analysis_tab.plot_type.count(),
        "batch_flow": gui.analysis_tab.batch_flow.count(),
        "script_type": gui.script_tab.script_type.count(),
    }
    for lang in ("en", "zh", "en", "zh"):
        gui.set_language(lang)
        gui.retranslate_ui(lang)
    counts_after = {
        "prep_pbc": gui.traj_tab.prep_pbc.count(),
        "ndx_gen_type": gui.analysis_tab.ndx_gen_type.count(),
        "plot_type": gui.analysis_tab.plot_type.count(),
        "batch_flow": gui.analysis_tab.batch_flow.count(),
        "script_type": gui.script_tab.script_type.count(),
    }
    assert counts_before == counts_after
    assert gui.traj_tab.prep_pbc.itemText(0) == "mol (分子完整)"
    assert gui.analysis_tab.plot_type.itemData(0) == "line"
    assert gui.analysis_tab.batch_flow.itemData(1) == "struct"
    assert gui.script_tab.script_type.itemData(2) == "Shell 命令"


# ---------------------------------------------------------------------------
# (d) 字典完整性
# ---------------------------------------------------------------------------
def test_translations_dictionary_has_nonempty_zh_and_en_for_every_key():
    assert isinstance(TRANSLATIONS, dict) and len(TRANSLATIONS) > 0
    problems = []
    for key, entry in TRANSLATIONS.items():
        if not isinstance(entry, dict):
            problems.append((key, "entry 不是 dict"))
            continue
        zh = entry.get("zh")
        en = entry.get("en")
        if not isinstance(zh, str) or not zh.strip():
            problems.append((key, f"zh 缺失或为空: {zh!r}"))
        if not isinstance(en, str) or not en.strip():
            problems.append((key, f"en 缺失或为空: {en!r}"))
    assert not problems, f"TRANSLATIONS 存在 {len(problems)} 个不完整条目: {problems[:20]}"


def test_sprint3_keys_exist_and_translate():
    """Sprint 3 新增的代表性键在两种语言下均可解析（tr 不应回退为键名本身）。"""
    keys = [
        "lbl_output_file", "ph_index_optional", "suffix_ps_to_end",
        "struc_ndx_group", "struc_btn_run_ndx", "struc_tool_editconf_title",
        "adv_lbl_pull_type", "adv_lbl_plumed_file",
        "traj_pbc_mol", "traj_fit_rottrans", "traj_tool_trjconv_title",
        "ana_tool_rms_title", "ana_hdr_frag_name", "ana_rdftype_molcom_nointra", "ana_flow_all",
        "mmpbsa_exp_banner", "mmpbsa_btn_scan_ndx", "suffix_ps_per_frame",
        "script_tmpl_em", "script_type_shell", "script_editor_ph_head",
    ]
    for key in keys:
        for lang in ("zh", "en"):
            text = tr(key, lang=lang)
            assert text and text != key, f"{key} 在 {lang} 下未正确解析: {text!r}"

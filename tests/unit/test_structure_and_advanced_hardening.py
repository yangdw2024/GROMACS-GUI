# -*- coding: utf-8 -*-
"""Round 30: StructureTab & AdvancedTab 缺陷修复、配置/IO 容错与中英本地化单测。"""

from unittest.mock import patch

import pytest

from gui.i18n import set_language
from gui.qt_compat import QApplication
from gui.tabs.advanced_tab import AdvancedTab
from gui.tabs.structure_tab import StructureTab


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def test_structure_editconf_cards_are_distinct_and_locked_together(qapp, tmp_path):
    """验证结构准备区 editconf 与转换区 editconf_convert 互不覆盖，独立派发且同步锁定。"""
    set_language("zh")
    tab = StructureTab(
        get_work_dir=lambda: str(tmp_path),
        get_gmx_path=lambda: "gmx",
    )

    assert "editconf" in tab.struc_widgets
    assert "editconf_convert" in tab.struc_widgets
    assert tab.struc_widgets["editconf"]["out"].text() == "protein_edit.gro"
    assert tab.struc_widgets["editconf_convert"]["out"].text() == "output.gro"

    cmds = []
    tab.run_requested.connect(lambda c, w, s: cmds.append((c, w, s)))

    tab.struc_widgets["editconf"]["out"].setText("boxed.gro")
    tab.struc_widgets["editconf_convert"]["out"].setText("converted.pdb")

    tab.run_structure_tool("editconf")
    tab.run_structure_tool("editconf_convert")

    assert len(cmds) == 2
    assert "boxed.gro" in cmds[0][0][0]
    assert "converted.pdb" in cmds[1][0][0]

    # 运行锁应同时禁用两张卡片以及体系导入按钮
    tab.set_running_state(True)
    assert not tab.struc_widgets["editconf"]["run_btn"].isEnabled()
    assert not tab.struc_widgets["editconf_convert"]["run_btn"].isEnabled()
    assert not tab.import_bundle_btn.isEnabled()

    tab.set_running_state(False)
    assert tab.struc_widgets["editconf"]["run_btn"].isEnabled()
    assert tab.struc_widgets["editconf_convert"]["run_btn"].isEnabled()
    assert tab.import_bundle_btn.isEnabled()


def test_structure_tab_english_i18n_and_browse_normalization(qapp, tmp_path):
    """验证 StructureTab 英文模式本地化提示与跨平台路径规范化。"""
    set_language("en")
    try:
        tab = StructureTab(
            get_work_dir=lambda: str(tmp_path),
            get_gmx_path=lambda: "gmx",
        )
        tab.retranslate_ui("en")
        logs = []
        tab.log_requested.connect(lambda m, lvl: logs.append((m, lvl)))

        tab.run_structure_tool("nonexistent_tool")
        assert any("Unknown structure tool: nonexistent_tool" in m and lvl == "error" for m, lvl in logs)

        with patch("gui.tabs.structure_tab.QMessageBox.warning") as mock_warn:
            tab.bundle_src_edit.setText("")
            tab._run_import_bundle()
            assert mock_warn.call_count == 1
            assert mock_warn.call_args[0][1] == "No Source Specified"

        # Windows 风格正斜杠路径在工作目录下应正确缩短为文件名
        posix_style = (str(tmp_path) + "/donor.gro").replace("\\", "/")
        with patch("gui.tabs.structure_tab.QFileDialog.getOpenFileName", return_value=(posix_style, "")):
            tab._browse_file(tab.struc_input)
        assert tab.struc_input.text() == "donor.gro"
    finally:
        set_language("zh")


def test_advanced_tab_custom_plumed_file_abf_guard_io_and_corrupt_config(qapp, tmp_path):
    """验证 AdvancedTab 使用自定义 meta_plumed、ABF 区间校验、写文件 OSError 护栏、损坏配置容错及英文日志。"""
    set_language("en")
    try:
        tab = AdvancedTab(
            get_work_dir=lambda: str(tmp_path),
            get_gmx_path=lambda: "gmx",
            get_mdrun_extra=lambda: ["-nt", "2"],
        )
        tab.retranslate_ui("en")

        cmds = []
        logs = []
        tab.run_requested.connect(lambda c, w, s: cmds.append((c, w, s)))
        tab.log_requested.connect(lambda m, lvl: logs.append((m, lvl)))

        # 1. 自定义 meta_plumed 应透传至 mdrun -plumed，而非硬编码 plumed.dat
        tab.meta_plumed.setText("custom_meta.dat")
        tab.run_metadynamics()
        assert len(cmds) == 1
        assert "-plumed" in cmds[0][0][0]
        assert cmds[0][0][0][cmds[0][0][0].index("-plumed") + 1] == "custom_meta.dat"
        assert cmds[0][2] == "Metadynamics Simulation"

        # 2. ABF min >= max 时应阻断写入并输出英文错误日志
        logs.clear()
        tab.abf_min.setValue(5.0)
        tab.abf_max.setValue(2.0)
        tab.generate_plumed_abf()
        assert not (tmp_path / "plumed_abf.dat").exists()
        assert any("ABF parameter error" in m and lvl == "error" for m, lvl in logs)

        # 3. 写文件遇到 OSError 应捕获并输出英文错误日志
        logs.clear()
        with patch("builtins.open", side_effect=OSError("readonly fs")):
            tab.generate_plumed_meta()
        assert any("Failed to write advanced simulation input file: readonly fs" in m and lvl == "error" for m, lvl in logs)

        # 4. 损坏配置容错
        tab.set_config(
            {
                "umb_pull_force": "bad",
                "umb_pull_start": None,
                "umb_pull_end": float("nan"),
                "umb_pull_nwindows": "ten",
                "wham_temp": float("inf"),
                "meta_biasfactor": False,
                "meta_height": "high",
                "meta_sigma": None,
                "abf_min": "a",
                "abf_max": "b",
                "abf_nbins": None,
            }
        )
        assert tab.umb_pull_nwindows.value() >= 2
        assert tab.abf_nbins.value() >= 10
    finally:
        set_language("zh")

# -*- coding: utf-8 -*-
"""Round 31: AnalysisTab 及片段/批处理/绘图 Mixin 的边界容错、跨语言配置与本地化单测。"""

from unittest.mock import patch

import pytest

from gui.i18n import set_language
from gui.qt_compat import QApplication, QTableWidgetItem
from gui.tabs.analysis_tab import AnalysisTab


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def test_analysis_batch_skips_invalid_first_row_without_crash(qapp, tmp_path):
    """验证批处理表首行目录无效或为空时，目标工作目录回退到首个有效体系目录而非崩溃或误用无效目录。"""
    set_language("en")
    try:
        valid_dir = tmp_path / "sys_valid"
        valid_dir.mkdir()

        tab = AnalysisTab(
            get_work_dir=lambda: str(tmp_path),
            get_gmx_path=lambda: "gmx",
        )
        tab.retranslate_ui("en")

        cmds = []
        logs = []
        tab.run_requested.connect(lambda c, w, s, i: cmds.append((c, w, s, i)))
        tab.log_requested.connect(lambda m, lvl: logs.append((m, lvl)))

        tab.batch_table.setRowCount(2)
        # 第 0 行目录不存在
        tab.batch_table.setItem(0, 0, QTableWidgetItem(str(tmp_path / "missing_sys")))
        tab.batch_table.setItem(0, 1, QTableWidgetItem("md.tpr"))
        tab.batch_table.setItem(0, 2, QTableWidgetItem("md.xtc"))
        # 第 1 行有效
        tab.batch_table.setItem(1, 0, QTableWidgetItem(str(valid_dir)))
        tab.batch_table.setItem(1, 1, QTableWidgetItem("md.tpr"))
        tab.batch_table.setItem(1, 2, QTableWidgetItem("md.xtc"))

        tab.run_batch_processing()

        assert len(cmds) == 1
        assert cmds[0][1] == str(valid_dir)
        assert "Batch Analysis" in cmds[0][2]
        assert any("[Skipped] Directory does not exist" in m for m, _ in logs)
        assert any("Skipped 1 invalid system" in m for m, _ in logs)
    finally:
        set_language("zh")


def test_analysis_energy_decomp_range_syntax_and_fragment_range_validation(qapp, tmp_path):
    """验证能量分解未闭合引号与空能量项阻断，以及片段索引逆序/越界范围校验与空表阻断。"""
    set_language("en")
    try:
        (tmp_path / "md.edr").touch()
        tab = AnalysisTab(
            get_work_dir=lambda: str(tmp_path),
            get_gmx_path=lambda: "gmx",
        )
        tab.retranslate_ui("en")

        logs = []
        tab.log_requested.connect(lambda m, lvl: logs.append((m, lvl)))

        # 1. 未闭合引号不应抛 ValueError 崩溃
        tab.ed_terms.setText("Potential")
        tab.ed_range.setText("-b '100")
        tab.run_energy_decomposition()
        assert any("Invalid analysis range arguments" in m and lvl == "error" for m, lvl in logs)

        # 2. 空能量项输出警告
        logs.clear()
        tab.ed_terms.setText("   ")
        tab.ed_range.setText("")
        tab.run_energy_decomposition()
        assert any("Please enter at least one energy term" in m and lvl == "warning" for m, lvl in logs)

        # 3. 片段索引逆序范围 (10-5) 应报错阻断而非写出空组
        logs.clear()
        tab.ndx_gen_table.setRowCount(1)
        tab.ndx_gen_table.setItem(0, 0, QTableWidgetItem("BadFrag"))
        tab.ndx_gen_table.setItem(0, 1, QTableWidgetItem("10-5"))
        tab.generate_fragment_ndx()
        assert not (tmp_path / "fragment.ndx").exists()
        assert any("Failed to parse atom range for fragment 'BadFrag'" in m and lvl == "error" for m, lvl in logs)

        # 4. 全部空白行时应弹窗提示而非写出空文件
        tab.ndx_gen_table.setRowCount(1)
        tab.ndx_gen_table.setItem(0, 0, QTableWidgetItem("   "))
        tab.ndx_gen_table.setItem(0, 1, QTableWidgetItem("   "))
        with patch("gui.tabs.analysis_panels.fragment_batch_mixin.QMessageBox.warning") as mock_warn:
            tab.generate_fragment_ndx()
            assert mock_warn.call_count == 1
        assert not (tmp_path / "fragment.ndx").exists()
    finally:
        set_language("zh")


def test_analysis_plot_path_guard_cross_language_config_and_english_status(qapp, tmp_path):
    """验证绘图路径穿越错误与无数据错误区分、plot_type 跨语言恢复、损坏数值容错与英文文件状态报告。"""
    set_language("en")
    try:
        tab = AnalysisTab(
            get_work_dir=lambda: str(tmp_path),
            get_gmx_path=lambda: "gmx",
        )
        tab.retranslate_ui("en")
        logs = []
        tab.log_requested.connect(lambda m, lvl: logs.append((m, lvl)))

        # 1. 英文文件状态检查
        tab.check_file_status()
        assert any("=== File Status Check ===" in m for m, _ in logs)
        assert any("Some core files are missing" in m for m, _ in logs)

        # 2. plot_type 使用 canonical data key 跨语言恢复 + 损坏数值容错
        tab.set_config(
            {
                "ana_b": "bad",
                "ana_e": None,
                "ana_dt": float("nan"),
                "plot_dpi": "high",
                "plot_type": "scatter",
            }
        )
        assert tab.plot_type.currentData() == "scatter"
        assert tab.get_config()["plot_type"] == "scatter"

        # 3. 路径穿越输出文件应触发路径非法错误而非“无有效数据”弹窗
        (tmp_path / "ok.xvg").write_text("0.0 1.0\n1.0 2.0\n", encoding="utf-8")
        tab.plot_input.setText("ok.xvg")
        tab.plot_output.setText("../../escape.png")
        logs.clear()
        with patch("gui.tabs.analysis_panels.plotting_state_mixin.QMessageBox.warning") as mock_warn:
            tab.generate_plot()
            assert mock_warn.call_count == 0
        assert any("Invalid plot path" in m and lvl == "error" for m, lvl in logs)
    finally:
        set_language("zh")

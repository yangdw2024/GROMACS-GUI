# -*- coding: utf-8 -*-
"""Round 32: MdTab & md_panels hardening, triclinic/use_existing UI visibility,
annealing physical range guards, PySide6 restart toggle, and English i18n parity tests.
"""

import os
import re
import sys
import unittest.mock as mock
import pytest

from gui.i18n import set_language
from gui.qt_compat import QApplication, QTableWidgetItem
from gui.tabs.md_tab import MdTab

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

_CJK_RE = re.compile(r"[\u4e00-\u9fff]")


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    return app


def _make_tab(tmp_path):
    fake_gmx = tmp_path / "gmx.exe"
    fake_gmx.write_text("dummy", encoding="utf-8")
    return MdTab(
        get_work_dir=lambda: str(tmp_path),
        get_gmx_path=lambda: str(fake_gmx),
        get_mdrun_extra=lambda is_em=False: ["-nt", "4", "-nb", "cpu"],
        get_sys_cpu_cores=lambda: 8,
        get_sys_gpu_info=lambda: {"available": False},
    )


def test_md_box_triclinic_visibility_use_existing_restore_and_browse_path(qapp, tmp_path):
    """验证 triclinic + box 模式下显示边长 a 控件、取消复用拓扑后正确恢复几何控件、以及 _browse_file 路径归一化。"""
    set_language("zh")
    tab = _make_tab(tmp_path)

    # 切到 triclinic + 按盒子边长 (-box)
    tri_idx = next(
        i for i in range(tab.md_box_type.count())
        if "triclinic" in tab.md_box_type.itemText(i).lower()
    )
    tab.md_box_type.setCurrentIndex(tri_idx)
    tab.md_box_size_mode.setCurrentIndex(1)

    assert tab.lbl_box_a.isVisibleTo(tab)
    assert tab.md_box_a.isVisibleTo(tab)
    assert tab.md_angle_alpha.isVisibleTo(tab)

    # 勾选再取消 use_existing_top：勾选时隐藏，取消后应恢复 triclinic 边长与角度控件
    tab.use_existing_top.setChecked(True)
    assert not tab.lbl_box_mode.isVisibleTo(tab)
    assert not tab.md_box_a.isVisibleTo(tab)

    tab.use_existing_top.setChecked(False)
    assert tab.lbl_box_mode.isVisibleTo(tab)
    assert tab.lbl_box_a.isVisibleTo(tab)
    assert tab.md_box_a.isVisibleTo(tab)
    assert tab.md_angle_alpha.isVisibleTo(tab)

    # _browse_file 正斜杠路径位于工作目录内时应归一化为文件名
    fwd_path = str(tmp_path / "system.pdb").replace("\\", "/")
    with mock.patch("gui.tabs.md_tab.QFileDialog.getOpenFileName", return_value=(fwd_path, "")):
        tab._browse_file(tab.md_pdb)
    assert tab.md_pdb.text() == "system.pdb"


def test_md_anneal_curve_physical_guards_and_evap_restart_pyside6(qapp, tmp_path):
    """验证退火曲线拦截 NaN/负时间/非正温度并按 1-based 序号报错，以及 PySide6 整数状态下的续跑勾选联动。"""
    set_language("en")
    try:
        (tmp_path / "npt.gro").write_text("Test\n0\n1.0 1.0 1.0\n", encoding="utf-8")
        (tmp_path / "topol.top").write_text("[ system ]\nTest\n", encoding="utf-8")

        tab = _make_tab(tmp_path)
        tab.retranslate_ui("en")
        cmds = []
        logs = []
        tab.run_requested.connect(lambda c, w, s: cmds.append((c, w, s)))
        tab.log_requested.connect(lambda m, lvl: logs.append((m, lvl)))

        # 1. NaN 拦截
        tab.anneal_table.setRowCount(2)
        tab.anneal_table.setItem(0, 0, QTableWidgetItem("0"))
        tab.anneal_table.setItem(0, 1, QTableWidgetItem("nan"))
        tab.anneal_table.setItem(1, 0, QTableWidgetItem("100"))
        tab.anneal_table.setItem(1, 1, QTableWidgetItem("300"))
        tab.run_anneal_step()
        assert len(cmds) == 0
        assert any("Row 1" in m and not _CJK_RE.search(m) for m, lvl in logs if lvl == "error")

        # 2. 负时间 / 非正温度拦截
        logs.clear()
        tab.anneal_table.setItem(0, 0, QTableWidgetItem("-5"))
        tab.anneal_table.setItem(0, 1, QTableWidgetItem("300"))
        tab.run_anneal_step()
        assert len(cmds) == 0
        assert any("out of physical range" in m and not _CJK_RE.search(m) for m, lvl in logs if lvl == "error")

        logs.clear()
        tab.anneal_table.setItem(0, 0, QTableWidgetItem("0"))
        tab.anneal_table.setItem(0, 1, QTableWidgetItem("0"))
        tab.run_anneal_step()
        assert len(cmds) == 0
        assert any("out of physical range" in m for m, lvl in logs if lvl == "error")

        # 3. 非递增时间应报告 point 2（1-based）
        logs.clear()
        tab.anneal_table.setItem(0, 0, QTableWidgetItem("100"))
        tab.anneal_table.setItem(0, 1, QTableWidgetItem("300"))
        tab.anneal_table.setItem(1, 0, QTableWidgetItem("50"))
        tab.anneal_table.setItem(1, 1, QTableWidgetItem("350"))
        tab.run_anneal_step()
        assert len(cmds) == 0
        assert any("point 2" in m and not _CJK_RE.search(m) for m, lvl in logs if lvl == "error")

        # 4. 合法退火 + periodic 模式（按索引判定，不依赖文本）
        logs.clear()
        tab.anneal_table.setItem(0, 0, QTableWidgetItem("0"))
        tab.anneal_table.setItem(1, 0, QTableWidgetItem("200"))
        tab.anneal_mode.setCurrentIndex(1)
        tab.run_anneal_step()
        assert len(cmds) == 1
        assert cmds[0][2] == "Annealing Simulation"
        assert re.search(r"annealing\s*=\s*periodic", (tmp_path / "anneal.mdp").read_text(encoding="utf-8"))

        # 5. PySide6 stateChanged 传入整数 2/0 时，续跑起始轮控件随勾选与批处理模式同步显隐
        tab.evap_mode.setCurrentIndex(0)
        tab.evap_restart_check.setChecked(True)
        tab._on_evap_restart_changed(2)
        assert tab.evap_start_loop.isVisibleTo(tab)
        tab.evap_mode.setCurrentIndex(1)
        assert not tab.evap_start_loop.isVisibleTo(tab)
    finally:
        set_language("zh")


def test_md_execution_and_evap_english_i18n_logs(qapp, tmp_path):
    """验证英文模式下 MdExecutionMixin 与 MdSaAnnealMixin 的错误/审计/模板/步骤名均无硬编码中文残留。"""
    set_language("en")
    try:
        tab = _make_tab(tmp_path)
        tab.retranslate_ui("en")
        cmds = []
        logs = []
        tab.run_requested.connect(lambda c, w, s: cmds.append((c, w, s)))
        tab.log_requested.connect(lambda m, lvl: logs.append((m, lvl)))

        # 未知步骤
        tab.run_md_step("Step 99")
        assert any("Unknown step" in m and not _CJK_RE.search(m) for m, lvl in logs if lvl == "error")

        # maxwarn 拦截
        logs.clear()
        tab.md_maxwarn.setValue(1)
        tab._maxwarn_override_reason = ""
        tab.run_md_step("Step 5")
        assert len(cmds) == 0
        assert any("Safety Guard" in m and not _CJK_RE.search(m) for m, lvl in logs if lvl == "error")

        # 完整 MD 流程英文步骤名
        tab.md_maxwarn.setValue(0)
        tab.run_all_md()
        assert len(cmds) == 1
        assert cmds[0][2] == "Full MD Pipeline"

        # 生成 MDP 模板英文日志
        logs.clear()
        tab.generate_mdp_template("em")
        assert any("Generated MDP template" in m and not _CJK_RE.search(m) for m, lvl in logs if lvl == "success")

        # 蒸发缺失文件英文报错
        logs.clear()
        tab.run_evap_step()
        assert any("file not found" in m and not _CJK_RE.search(m) for m, lvl in logs if lvl == "error")
    finally:
        set_language("zh")

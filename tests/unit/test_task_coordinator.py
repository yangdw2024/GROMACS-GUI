# -*- coding: utf-8 -*-
"""Round 33: TaskCoordinator unit tests covering memory-limit opt-in pre-check,
mmpbsa_tab running-state sync, worker work_dir physics check, error diagnosis fallback,
and English-mode localization parity.
"""

import os
import re
import sys
import types
import unittest.mock as mock
import pytest

from gui.i18n import set_language
from gui.qt_compat import QApplication, QWidget
from gui.services.task_coordinator import TaskCoordinator

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

_CJK_RE = re.compile(r"[\u4e00-\u9fff]")


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    return app


class _DummyVal:
    def __init__(self, v):
        self._v = v

    def value(self):
        return self._v

    def setValue(self, v):
        self._v = v

    def setEnabled(self, _v):
        pass

    def setVisible(self, _v):
        pass


class _DummyCheck:
    def __init__(self, checked=False, enabled=True):
        self._c = checked
        self._e = enabled

    def isChecked(self):
        return self._c

    def isEnabled(self):
        return self._e

    def setEnabled(self, v):
        self._e = v


class _DummyCombo:
    def __init__(self, text="", data=None):
        self._t = text
        self._d = data

    def currentText(self):
        return self._t

    def currentData(self):
        return self._d

    def setEnabled(self, _v):
        pass


class _DummyBtn:
    def __init__(self):
        self.enabled = True

    def setEnabled(self, v):
        self.enabled = v


class _DummyStatusBar:
    def __init__(self):
        self.last_msg = ""

    def showMessage(self, msg):
        self.last_msg = msg


class _DummyTab:
    def __init__(self):
        self.running_states = []

    def set_running_state(self, running):
        self.running_states.append(running)


class _DummyGui(QWidget):
    def __init__(self, tmp_path):
        super().__init__()
        self.logs = []
        self._status = _DummyStatusBar()
        self._wd = str(tmp_path)
        fake_gmx = tmp_path / "gmx.exe"
        fake_gmx.write_bytes(b"x" * 2048)
        self.gmx_path = str(fake_gmx)
        self.sys_memory_gb = 16.0
        self.sys_gpu_info = {"available": False}
        self.sys_gmx_versions = {}
        self.ver_combo = _DummyCombo("gmx-2026")
        self.cfg_nt = _DummyVal(4)
        self.cfg_mem_limit = _DummyCheck(checked=False)
        self.cfg_mem_value = _DummyVal(0.1)  # 无效值，但未勾选限制时不应拦截
        self.cfg_gpu = _DummyCheck(checked=False, enabled=False)
        self.cfg_gpu_id = _DummyCombo("0", 0)
        self.cfg_gpu_auto = _DummyCheck(checked=True)
        self.run_all_btn = _DummyBtn()
        self.stop_btn = _DummyBtn()
        self.progress_bar = _DummyVal(0)
        self.md_step_btns = {}
        self.analysis_widgets = {}
        self.traj_widgets = {}
        self.struc_widgets = {}
        self.mmpbsa_run_btn = _DummyBtn()
        self.mmpbsa_tab = _DummyTab()
        self.umb_run_btn = _DummyBtn()
        self.wham_run_btn = _DummyBtn()
        self.meta_run_btn = _DummyBtn()
        self.meta_gen_btn = _DummyBtn()
        self.abf_gen_btn = _DummyBtn()
        self.worker = None
        self._recent_errors = []
        self._last_diagnoses = []
        self._last_grompp_warnings = []
        self._current_command = ""
        self._error_diagnoser = types.SimpleNamespace(diagnose=lambda _e, _c: [])
        self.path_edit = types.SimpleNamespace(text=lambda: "")

    def _get_work_dir(self):
        return self._wd

    def add_log(self, msg, level="info"):
        self.logs.append((msg, level))

    def statusBar(self):
        return self._status

    def _set_running_state(self, running):
        self.tc.set_running_state(running)


def test_precheck_skips_memory_limit_when_unchecked_and_blocks_when_checked(qapp, tmp_path):
    """验证未勾选内存限制时忽略 cfg_mem_value，勾选后按系统内存上限拦截并支持英文提示。"""
    set_language("en")
    try:
        gui = _DummyGui(tmp_path)
        tc = TaskCoordinator(gui)
        gui.tc = tc

        # 未勾选内存限制 -> 即使 cfg_mem_value=0.1 也应放行
        assert tc.global_pre_check("run") is True

        # 勾选内存限制且超过系统物理内存 -> 拦截并输出纯英文消息
        gui.cfg_mem_limit = _DummyCheck(checked=True)
        gui.cfg_mem_value = _DummyVal(64.0)
        with mock.patch("gui.services.task_coordinator.QMessageBox.warning") as mock_warn:
            assert tc.global_pre_check("run") is False
            assert mock_warn.call_count == 1
            title, body = mock_warn.call_args[0][1], mock_warn.call_args[0][2]
            assert not _CJK_RE.search(title)
            assert "exceeds system RAM" in body and not _CJK_RE.search(body)
    finally:
        set_language("zh")


def test_set_running_state_syncs_mmpbsa_tab_and_localizes_status_bar(qapp, tmp_path):
    """验证 set_running_state 同步锁定 mmpbsa_tab，且状态栏文案随语言切换。"""
    set_language("en")
    try:
        gui = _DummyGui(tmp_path)
        tc = TaskCoordinator(gui)
        gui.tc = tc

        tc.set_running_state(True)
        assert gui.mmpbsa_tab.running_states == [True]
        assert gui.statusBar().last_msg == "Running..."

        tc.set_running_state(False)
        assert gui.mmpbsa_tab.running_states == [True, False]
        assert gui.statusBar().last_msg == "Ready"
    finally:
        set_language("zh")


def test_on_finished_uses_worker_workdir_clears_state_and_localizes_outcomes(qapp, tmp_path):
    """验证 on_finished 优先采用 worker.work_dir 校验物理日志、清理尾随状态并支持英文结局日志。"""
    set_language("en")
    try:
        gui = _DummyGui(tmp_path)
        tc = TaskCoordinator(gui)
        gui.tc = tc

        # 1. 成功且 worker.work_dir 独立于 path_edit -> 仍能捕获 md.log 物理告警
        run_dir = tmp_path / "custom_run"
        run_dir.mkdir()
        (run_dir / "md.log").write_text("Step 100\nLINCS WARNING\n", encoding="utf-8")
        gui._current_command = "gmx mdrun -deffnm md"
        gui.worker = types.SimpleNamespace(outcome_status="success", work_dir=str(run_dir))
        tc._active_step_name = "MD"
        tc._telemetry_tailer = object()

        fake_issue = types.SimpleNamespace(severity="WARN", message="LINCS warning detected")
        with mock.patch("gui.services.task_coordinator.validate_md_log", return_value=types.SimpleNamespace(issues=[fake_issue])):
            tc.on_finished(True)

        assert tc._active_step_name == ""
        assert tc._telemetry_tailer is None
        assert gui.worker is None
        assert any("Task completed successfully!" in m for m, lvl in gui.logs if lvl == "success")
        assert any("[Physics Check]" in m and not _CJK_RE.search(m) for m, lvl in gui.logs if lvl == "warning")

        # 2. stopped / unknown / stop_run 英文日志
        gui.logs.clear()
        gui.worker = types.SimpleNamespace(outcome_status="stopped")
        tc.on_finished(False)
        assert any("Task stopped by user" in m and not _CJK_RE.search(m) for m, lvl in gui.logs if lvl == "warning")

        gui.logs.clear()
        tc.stop_run()
        assert any("No task is currently running" in m and not _CJK_RE.search(m) for m, lvl in gui.logs if lvl == "info")
    finally:
        set_language("zh")


def test_show_error_diagnosis_informs_user_when_no_pattern_matches(qapp, tmp_path):
    """验证存在未匹配错误文本时 show_error_diagnosis 仍提示无诊断结果而非静默无响应。"""
    set_language("en")
    try:
        gui = _DummyGui(tmp_path)
        tc = TaskCoordinator(gui)
        gui.tc = tc
        gui._recent_errors = ["unrecognized custom error line"]
        gui._last_diagnoses = []

        with mock.patch("gui.services.task_coordinator.QMessageBox.information") as mock_info:
            tc.show_error_diagnosis()
            assert mock_info.call_count == 1
            title, body = mock_info.call_args[0][1], mock_info.call_args[0][2]
            assert not _CJK_RE.search(title)
            assert not _CJK_RE.search(body)
    finally:
        set_language("zh")

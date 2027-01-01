# -*- coding: utf-8 -*-
"""Headless unit tests for HelpDialog."""

import re

import pytest

from gui.dialogs.help_dialog import HelpDialog
from gui.i18n import get_language, set_language
from gui.qt_compat import QApplication, QTextEdit

_CJK_RE = re.compile(r"[\u4e00-\u9fff]")


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@pytest.fixture
def restore_lang():
    prev = get_language()
    yield
    set_language(prev)


def test_help_dialog_english_mode_zero_cjk_and_accurate_gromacs_docs(qapp, restore_lang):
    set_language("en")
    dlg = HelpDialog(parent=None)
    try:
        assert not _CJK_RE.search(dlg.windowTitle())
        assert not _CJK_RE.search(dlg.close_btn.text())
        assert dlg.tab_widget.count() == 6

        all_text = []
        for idx in range(dlg.tab_widget.count()):
            tab_title = dlg.tab_widget.tabText(idx)
            assert not _CJK_RE.search(tab_title)
            editor = dlg.tab_widget.widget(idx).findChild(QTextEdit)
            assert editor is not None
            assert editor.isReadOnly()
            body = editor.toPlainText()
            assert body.strip()
            assert not _CJK_RE.search(body)
            all_text.append(body)

        combined = "\n".join(all_text)
        # Verify corrected GROMACS 2026 units and commands
        assert "0.002 ps" in combined
        assert "gmx select" in combined
        assert "make_ndx -f protein.gro -o index.ndx -select" not in combined
    finally:
        dlg.close()
        dlg.deleteLater()


def test_help_dialog_chinese_mode_all_tabs_populated(qapp, restore_lang):
    set_language("zh")
    dlg = HelpDialog(parent=None)
    try:
        assert dlg.windowTitle() == "帮助说明"
        assert dlg.close_btn.text() == "关闭"
        assert dlg.tab_widget.count() == 6
        mdp_editor = dlg.tab_widget.widget(4).findChild(QTextEdit)
        assert mdp_editor is not None
        assert "0.002 ps" in mdp_editor.toPlainText()
        assert "时间步长（fs）" not in mdp_editor.toPlainText()
    finally:
        dlg.close()
        dlg.deleteLater()

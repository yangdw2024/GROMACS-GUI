# -*- coding: utf-8 -*-
"""Headless unit tests for CustomTemplateDialog."""

import json
import re

import pytest

from gui.dialogs.custom_template import CustomTemplateDialog
from gui.i18n import get_language, set_language
from gui.qt_compat import QApplication, QGroupBox, QLabel, QMessageBox, QPushButton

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


def test_custom_template_dialog_english_ui_zero_cjk(qapp, tmp_path, restore_lang):
    set_language("en")
    tpl_file = tmp_path / "templates.json"
    dlg = CustomTemplateDialog(parent=None, templates_file=str(tpl_file))
    try:
        assert not _CJK_RE.search(dlg.windowTitle())
        assert not _CJK_RE.search(dlg.name_edit.placeholderText())
        for grp in dlg.findChildren(QGroupBox):
            assert not _CJK_RE.search(grp.title())
        for lbl in dlg.findChildren(QLabel):
            assert not _CJK_RE.search(lbl.text())
        for btn in dlg.findChildren(QPushButton):
            assert not _CJK_RE.search(btn.text())
    finally:
        dlg.close()
        dlg.deleteLater()


def test_custom_template_delete_cancel_preserves_selection(qapp, tmp_path, monkeypatch, restore_lang):
    set_language("en")
    tpl_file = tmp_path / "templates.json"
    initial = [{"name": "OPV_Anneal", "type": "Shell", "content": "gmx mdrun -deffnm sa"}]
    tpl_file.write_text(json.dumps(initial), encoding="utf-8")

    monkeypatch.setattr(QMessageBox, "question", lambda *args, **kwargs: QMessageBox.No)

    dlg = CustomTemplateDialog(parent=None, templates_file=str(tpl_file))
    try:
        dlg.template_list.setCurrentRow(0)
        assert dlg._current_index == 0
        assert dlg.name_edit.text() == "OPV_Anneal"

        # Clicking No must keep the template, selection, and editor fields intact
        dlg._on_delete()
        assert len(dlg.get_templates()) == 1
        assert dlg._current_index == 0
        assert dlg.name_edit.text() == "OPV_Anneal"
        assert dlg.content_edit.toPlainText() == "gmx mdrun -deffnm sa"
    finally:
        dlg.close()
        dlg.deleteLater()


def test_custom_template_save_failure_uses_critical_not_nonexistent_error(
    qapp, tmp_path, monkeypatch, restore_lang
):
    set_language("en")
    tpl_file = tmp_path / "templates.json"
    dlg = CustomTemplateDialog(parent=None, templates_file=str(tpl_file))
    critical_calls = []

    monkeypatch.setattr(dlg, "_save_templates", lambda: False)
    monkeypatch.setattr(
        QMessageBox,
        "critical",
        lambda parent, title, msg: critical_calls.append((title, msg)),
    )

    try:
        dlg.name_edit.setText("FailingTpl")
        dlg.content_edit.setPlainText("echo test")
        # Previously raised AttributeError: QMessageBox has no attribute 'error'
        dlg._on_save()
        assert len(critical_calls) == 1
        assert critical_calls[0][0] == "Error"
        assert not _CJK_RE.search(critical_calls[0][1])
    finally:
        dlg.close()
        dlg.deleteLater()


def test_custom_template_handles_corrupt_non_list_json(qapp, tmp_path, restore_lang):
    set_language("zh")
    tpl_file = tmp_path / "templates.json"
    tpl_file.write_text('{"unexpected": true}', encoding="utf-8")

    dlg = CustomTemplateDialog(parent=None, templates_file=str(tpl_file))
    try:
        assert dlg.get_templates() == []
        assert dlg.template_list.count() == 0
    finally:
        dlg.close()
        dlg.deleteLater()

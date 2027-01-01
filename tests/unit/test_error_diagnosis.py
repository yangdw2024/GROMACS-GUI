# -*- coding: utf-8 -*-
"""Headless unit tests for ErrorDiagnoser and ErrorDiagnosisDialog."""

import re

import pytest

from gui.dialogs.error_diagnosis import ErrorDiagnoser, ErrorDiagnosisDialog
from gui.i18n import get_language, set_language
from gui.qt_compat import QApplication, QGroupBox, QLabel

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


def test_diagnoser_matches_real_gromacs_lincs_warnings_zh_and_en(restore_lang):
    diagnoser = ErrorDiagnoser()
    sample = "Fatal error:\nToo many LINCS warnings (1000)\nStep 12, time 0.024 (ps)  LINCS WARNING"

    set_language("zh")
    res_zh = diagnoser.diagnose(sample)
    assert any(r["error_type"] == "约束问题" for r in res_zh)

    set_language("en")
    res_en = diagnoser.diagnose(sample)
    assert any(r["error_type"] == "Constraint / LINCS Error" for r in res_en)
    for item in res_en:
        assert not _CJK_RE.search(item["error_type"])
        assert not _CJK_RE.search(item["description"])
        assert all(not _CJK_RE.search(s) for s in item["suggestions"])


def test_diagnoser_handles_unknown_and_empty_inputs(restore_lang):
    diagnoser = ErrorDiagnoser()

    set_language("en")
    res_none = diagnoser.diagnose(None)
    assert len(res_none) == 1
    assert res_none[0]["error_type"] == "Unknown Error"
    assert not _CJK_RE.search(res_none[0]["description"])

    set_language("zh")
    res_empty = diagnoser.diagnose("")
    assert len(res_empty) == 1
    assert res_empty[0]["error_type"] == "未知错误"


def test_error_diagnosis_dialog_en_parity_and_html_escape(qapp, restore_lang):
    set_language("en")
    diagnoses = [
        {
            "error_type": "Invalid Argument",
            "description": "Bad <option> flag",
            "suggestions": ["Use gmx <command> -h"],
            "severity": "high",
            "matched_text": "unknown option <-foo>",
        }
    ]
    dlg = ErrorDiagnosisDialog(parent=None, diagnoses=diagnoses)
    try:
        assert not _CJK_RE.search(dlg.windowTitle())
        assert not _CJK_RE.search(dlg.btn_copy.text())
        assert not _CJK_RE.search(dlg.btn_close.text())

        groups = dlg.findChildren(QGroupBox)
        assert groups
        for grp in groups:
            assert not _CJK_RE.search(grp.title())

        labels = dlg.findChildren(QLabel)
        label_texts = [lbl.text() for lbl in labels]
        assert all(not _CJK_RE.search(t) for t in label_texts)
        # Angle brackets in matched_text/description must be HTML-escaped so Qt does not strip them
        assert any("&lt;-foo&gt;" in t for t in label_texts)
        assert any("&lt;option&gt;" in t for t in label_texts)

        summary = dlg._generate_summary_text()
        assert "Error Diagnosis Report" in summary
        assert "Invalid Argument" in summary
        assert "[High]" in summary
        assert not _CJK_RE.search(summary)
    finally:
        dlg.close()
        dlg.deleteLater()


def test_error_diagnosis_dialog_copy_safe_without_parent(qapp, restore_lang):
    set_language("en")
    diagnoses = ErrorDiagnoser().diagnose("Fatal error: File topol.top not found")
    dlg = ErrorDiagnosisDialog(parent=None, diagnoses=diagnoses)
    try:
        # Must not crash when parent is None
        dlg._on_copy()
        clip = QApplication.clipboard()
        if clip is not None:
            assert "File Not Found" in clip.text()
    finally:
        dlg.close()
        dlg.deleteLater()

# -*- coding: utf-8 -*-
"""Headless unit tests for CapabilityNotice and DiagnosticsCleanupMixin."""

import os
import subprocess
import time
from types import SimpleNamespace

import pytest

from gui.i18n import get_language, set_language, tr
from gui.services.diagnostics_cleanup_mixin import (
    DiagnosticsCleanupMixin,
    _gromacs_gpu_supported,
)
from gui.widgets.capability_notice import CapabilityNotice


@pytest.fixture(scope="module")
def qapp():
    from gui.qt_compat import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    yield app


class _DummyHost(DiagnosticsCleanupMixin):
    def __init__(self, gui):
        self._gui = gui


def _make_fake_gui(gmx_path: str = "", gpu_enabled: bool = True, nt: int = 4):
    logs = []

    class _Check:
        def __init__(self, val):
            self._v = val

        def isChecked(self):
            return self._v

    class _Combo:
        def currentData(self):
            return "0"

    class _Spin:
        def __init__(self, val):
            self._v = val

        def value(self):
            return self._v

    gui = SimpleNamespace(
        gmx_path=gmx_path,
        gmx_version_label="GROMACS 2026.3",
        cfg_gpu=_Check(gpu_enabled),
        cfg_gpu_id=_Combo(),
        cfg_gpu_auto=_Check(True),
        cfg_nt=_Spin(nt),
        sys_cpu_info={"name": "Test CPU", "simd_support": ["avx2"], "avx2": True, "avx512": False},
        sys_cpu_cores=8,
        sys_memory_gb=32,
        sys_gpu_info={"available": False, "names": [], "memories": [], "ids": [], "cuda_version": "N/A", "all_gpus": []},
        sys_gmx_versions={},
        logs=logs,
        add_log=lambda msg, level="info": logs.append((level, msg)),
    )
    return gui


def test_capability_notice_i18n_and_set_content_reset(qapp):
    prev = get_language()
    try:
        set_language("en")
        notice = CapabilityNotice("Summary", "Detailed fix")
        assert notice._toggle_btn.text() == tr("notice_btn_details")
        notice.toggle()
        assert notice.is_expanded() is True
        assert notice._toggle_btn.text() == tr("notice_btn_collapse")

        # Switching language while expanded updates button label cleanly.
        set_language("zh")
        notice.retranslate_ui()
        assert notice._toggle_btn.text() == tr("notice_btn_collapse")

        # Clearing detail while expanded must collapse AND reset button label so
        # restoring detail later does not display stale "Collapse" while collapsed.
        notice.set_content("Summary only", "")
        assert notice.is_expanded() is False
        assert notice._toggle_btn.text() == tr("notice_btn_details")

        notice.set_content("Summary again", "New detail")
        assert notice.is_expanded() is False
        assert notice._toggle_btn.text() == tr("notice_btn_details")
    finally:
        set_language(prev)


def test_gromacs_gpu_supported_modern_backends():
    assert _gromacs_gpu_supported("CUDA") is True
    assert _gromacs_gpu_supported("CUDA (12.8)") is True
    assert _gromacs_gpu_supported("SYCL") is True
    assert _gromacs_gpu_supported("HIP") is True
    assert _gromacs_gpu_supported("OpenCL") is True
    assert _gromacs_gpu_supported("disabled") is False
    assert _gromacs_gpu_supported("none") is False
    assert _gromacs_gpu_supported("否") is False
    assert _gromacs_gpu_supported("") is False


def test_gpu_diagnose_handles_na_compute_cap_and_i18n(monkeypatch, tmp_path):
    prev = get_language()
    fake_gmx = tmp_path / "gmx.exe"
    fake_gmx.write_text("stub", encoding="utf-8")
    gui = _make_fake_gui(gmx_path=str(fake_gmx), gpu_enabled=True, nt=4)
    host = _DummyHost(gui)

    captured_kwargs = []

    def fake_run(cmd, **kwargs):
        captured_kwargs.append(kwargs)
        if "--query-gpu=index,name,driver_version,memory.total" in cmd:
            return SimpleNamespace(returncode=0, stdout="0, RTX 5060 Ti, 570.10, 16384 MiB\n", stderr="")
        if "--query-gpu=compute_cap" in cmd:
            return SimpleNamespace(returncode=0, stdout="N/A\n", stderr="")
        return SimpleNamespace(returncode=0, stdout="-nb -pme -gpu_id -update -bonded", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr(
        "gui.services.diagnostics_cleanup_mixin.get_gromacs_version_info",
        lambda _path: {"version": "2026.3", "gpu": "SYCL", "plumed": "No"},
    )

    try:
        set_language("en")
        host.on_gpu_diagnose()
        all_text = "\n".join(msg for _, msg in gui.logs)
        assert "GPU Acceleration Diagnostic Report" in all_text
        assert "GROMACS compiled with GPU support" in all_text
        assert "Could not parse CUDA compute capability: N/A" in all_text
        if hasattr(subprocess, "CREATE_NO_WINDOW"):
            assert all(kw.get("creationflags") == subprocess.CREATE_NO_WINDOW for kw in captured_kwargs)
    finally:
        set_language(prev)


def test_system_cleanup_skips_git_and_preserves_error_logs(qapp, monkeypatch, tmp_path):
    prev = get_language()
    # Set up synthetic app_root
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "app_config.json").write_text("{}", encoding="utf-8")
    (tmp_path / "source" / "__pycache__").mkdir(parents=True)
    (tmp_path / "source" / "__pycache__" / "a.pyc").write_bytes(b"1234")
    (tmp_path / ".git" / "__pycache__").mkdir(parents=True)
    (tmp_path / ".git" / "__pycache__" / "keep.pyc").write_bytes(b"5678")
    (tmp_path / "logs").mkdir()
    old_info = tmp_path / "logs" / "info_old.log"
    old_err = tmp_path / "logs" / "error_old.log"
    old_info.write_text("info", encoding="utf-8")
    old_err.write_text("err", encoding="utf-8")
    old_mtime = time.time() - 40 * 86400
    os.utime(old_info, (old_mtime, old_mtime))
    os.utime(old_err, (old_mtime, old_mtime))

    gui = _make_fake_gui()
    host = _DummyHost(gui)

    from gui.qt_compat import QDialog, QMessageBox

    info_calls = []
    monkeypatch.setattr("gui.services.diagnostics_cleanup_mixin._get_app_root", lambda: tmp_path)
    monkeypatch.setattr("gui.services.diagnostics_cleanup_mixin.exec_dialog", lambda _dlg: QDialog.Accepted)
    monkeypatch.setattr(
        QMessageBox,
        "information",
        lambda _parent, title, body: info_calls.append((title, body)),
    )

    try:
        set_language("en")
        # Pass None as QDialog parent by using a real QWidget or None
        gui_widget = None
        orig_qdialog = QDialog

        class _NoParentDialog(orig_qdialog):
            def __init__(self, _parent=None):
                super().__init__(gui_widget)

        monkeypatch.setattr("gui.services.diagnostics_cleanup_mixin.QDialog", _NoParentDialog)
        host.on_system_cleanup()

        assert not (tmp_path / "source" / "__pycache__").exists()
        assert (tmp_path / ".git" / "__pycache__" / "keep.pyc").exists()
        assert not old_info.exists()
        assert old_err.exists()
        assert (tmp_path / "config" / "app_config.json.backup").exists()
        assert info_calls and info_calls[0][0] == "Cleanup Complete"
        assert "ERROR logs are preserved permanently" in info_calls[0][1]
    finally:
        set_language(prev)


def test_show_version_and_log_system_info_i18n(qapp, monkeypatch):
    prev = get_language()
    gui = _make_fake_gui(gmx_path="/nonexistent/gmx")
    host = _DummyHost(gui)

    from gui.qt_compat import QMessageBox

    about_calls = []
    monkeypatch.setattr(
        QMessageBox,
        "about",
        lambda _parent, title, body: about_calls.append((title, body)),
    )

    try:
        set_language("en")
        host.log_system_info()
        log_text = "\n".join(msg for _, msg in gui.logs)
        assert "System Configuration Detected" in log_text
        assert "GROMACS executable not found!" in log_text

        host.show_version()
        assert about_calls and about_calls[0][0] == "About / Version Info"
        assert "Not detected" in about_calls[0][1]
        assert "gromacs-2026.1-plumed-CUDA" not in about_calls[0][1]
    finally:
        set_language(prev)

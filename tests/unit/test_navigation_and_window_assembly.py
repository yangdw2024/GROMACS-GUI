# -*- coding: utf-8 -*-
"""Headless unit tests for NavigationService and WindowAssemblyMixin."""

import os
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "source"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from gui.i18n import get_language, set_language, tr  # noqa: E402
from gui.qt_compat import QApplication, Qt  # noqa: E402
from gui.services.navigation_service import NavigationService  # noqa: E402
from gui.services.window_assembly_mixin import WindowAssemblyMixin  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


class _DummyWidget:
    def __init__(self):
        self.visible = True
        self.text = ""
        self.orientation = None
        self.sizes = None
        self.min_width = None

    def setVisible(self, flag):
        self.visible = bool(flag)

    def isHidden(self):
        return not self.visible

    def setText(self, text):
        self.text = text

    def adjustSize(self):
        pass

    def setMinimumWidth(self, w):
        self.min_width = w

    def setOrientation(self, o):
        self.orientation = o

    def setSizes(self, sizes):
        self.sizes = list(sizes)

    def height(self):
        return 600


class _DummyTabWidget:
    def __init__(self):
        self._bar = _DummyWidget()

    def tabBar(self):
        return self._bar


class _DummyStatusBar:
    def __init__(self):
        self.last_message = ""

    def showMessage(self, msg):
        self.last_message = msg


def test_format_ver_badge_detects_meta_simd_and_underscored_avx512():
    prev_lang = get_language()
    try:
        set_language("en")
        gui = SimpleNamespace(
            gmx_version_label="gromacs-2026.3-CUDA",
            gmx_version_text="2026.3",
            gmx_path="/opt/gromacs-2026.3/bin/gmx",
            sys_gmx_versions={
                "gromacs-2026.3-CUDA": SimpleNamespace(version="2026.3", simd="AVX_512"),
            },
        )
        svc = NavigationService(gui)
        assert svc.format_ver_badge_text(compact=False) == "GMX 2026.3 · AVX512"
        assert svc.format_ver_badge_text(compact=True) == "GMX 2026.3"

        gui.gmx_version_label = "gromacs-2024.4-avx2_256"
        gui.gmx_version_text = "2024.4"
        gui.sys_gmx_versions = {}
        assert svc.format_ver_badge_text(compact=False) == "GMX 2024.4 · AVX2"

        gui.gmx_version_label = ""
        gui.gmx_version_text = ""
        gui.gmx_path = "/usr/bin/gmx"
        assert svc.format_ver_badge_text(compact=True) == "GMX -"
        assert svc.format_ver_badge_text(compact=False) == tr("gmx_not_detected", lang="en")
    finally:
        set_language(prev_lang)


def test_format_gpu_badge_handles_empty_or_prefix_only_names_without_crash():
    prev_lang = get_language()
    try:
        set_language("en")
        gui = SimpleNamespace(
            sys_gpu_info={"available": True, "names": ["NVIDIA GeForce RTX 5060 Ti"]},
            sys_cpu_cores=16,
        )
        svc = NavigationService(gui)
        assert svc.format_gpu_badge_text(compact=False) == "GPU: RTX 5060 Ti"
        assert svc.format_gpu_badge_text(compact=True) == "GPU: 5060"

        # Edge case: prefix-only / blank GPU name must never raise IndexError
        gui.sys_gpu_info = {"available": True, "names": ["NVIDIA GeForce RTX "]}
        assert svc.format_gpu_badge_text(compact=True) == "GPU: RTX"
        gui.sys_gpu_info = {"available": True, "names": ["   "]}
        assert svc.format_gpu_badge_text(compact=True) == "GPU: GPU"
        assert svc.format_gpu_badge_text(compact=False) == "GPU: GPU"

        # Fallback when sys_gpu_info is None
        gui.sys_gpu_info = None
        assert svc.format_gpu_badge_text(compact=True) == "CPU"
        assert "16" in svc.format_gpu_badge_text(compact=False)
    finally:
        set_language(prev_lang)


def test_toggle_layout_mode_syncs_overflow_menu_action_immediately():
    prev_lang = get_language()
    try:
        set_language("en")
        status = _DummyStatusBar()
        gui = SimpleNamespace(
            ui_layout_mode="modern",
            _sys_drawer_expanded=False,
            console_expanded=True,
            left_nav_rail=_DummyWidget(),
            sys_config_drawer=_DummyWidget(),
            tab_widget=_DummyTabWidget(),
            center_right_splitter=_DummyWidget(),
            layout_mode_btn=_DummyWidget(),
            layout_mode_action=_DummyWidget(),
            width=lambda: 1200,
            statusBar=lambda: status,
        )
        svc = NavigationService(gui)

        svc.toggle_layout_mode()
        assert gui.ui_layout_mode == "classic"
        assert gui.layout_mode_btn.text == tr("layout_to_modern", lang="en")
        assert gui.layout_mode_action.text == tr("menu_layout_modern", lang="en")
        assert gui.center_right_splitter.orientation == Qt.Horizontal
        assert status.last_message == tr("status_layout_classic", lang="en")

        svc.toggle_layout_mode()
        assert gui.ui_layout_mode == "modern"
        assert gui.layout_mode_btn.text == tr("layout_to_classic", lang="en")
        assert gui.layout_mode_action.text == tr("menu_layout_classic", lang="en")
        assert gui.center_right_splitter.orientation == Qt.Vertical
        assert gui.sys_config_drawer.visible is False
        assert status.last_message == tr("status_layout_modern", lang="en")
    finally:
        set_language(prev_lang)


def test_export_hpc_bundle_localized_success_and_blocked(qapp, tmp_path):
    prev_lang = get_language()
    try:
        class _Host(WindowAssemblyMixin):
            def __init__(self, work_dir):
                self._wd = str(work_dir)
                self.logs = []
                self.cfg_nt = SimpleNamespace(value=lambda: 12)
                self.cfg_gpu = SimpleNamespace(isChecked=lambda: True)

            def _get_work_dir(self):
                return self._wd

            def add_log(self, msg, level="info"):
                self.logs.append((msg, level))

        host = _Host(tmp_path)
        target_zip = str(tmp_path / "bundle.zip")

        set_language("en")
        with (
            patch("gui.qt_compat.QFileDialog.getSaveFileName", return_value=(target_zip, "ZIP Archive (*.zip)")) as mock_save,
            patch("simulation.hpc_bundle.compile_reproducible_hpc_bundle", return_value={"status": "OK", "bundle_zip": target_zip, "files": ["a", "b"]}),
            patch("gui.qt_compat.QMessageBox.information") as mock_info,
        ):
            host.export_hpc_bundle()
            assert mock_save.call_args[0][1] == tr("hpc_bundle_save_title", lang="en")
            assert host.logs[-1][1] == "success"
            assert "Export succeeded (2 files)" in host.logs[-1][0]
            assert mock_info.call_args[0][1] == tr("hpc_bundle_ok_title", lang="en")

        set_language("zh")
        with (
            patch("gui.qt_compat.QFileDialog.getSaveFileName", return_value=(target_zip, "ZIP Archive (*.zip)")),
            patch("simulation.hpc_bundle.compile_reproducible_hpc_bundle", return_value={"status": "BLOCKED", "error": "missing topol.top"}),
            patch("gui.qt_compat.QMessageBox.warning") as mock_warn,
        ):
            host.export_hpc_bundle()
            assert host.logs[-1][1] == "error"
            assert "物理/安全护栏拦截" in host.logs[-1][0]
            assert mock_warn.call_args[0][1] == tr("hpc_bundle_blocked_title", lang="zh")
    finally:
        set_language(prev_lang)

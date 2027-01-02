# -*- coding: utf-8 -*-
"""Headless unit tests for MainWindow & WindowAssemblyMixin hardening (Round 34)."""

from types import SimpleNamespace
from unittest.mock import patch

import pytest

from gui.i18n import set_language
from gui.main_window import GromacsGUI, _resolve_path_gmx_label
from gui.qt_compat import QApplication, QLineEdit, QSpinBox
from gui.services.task_coordinator import TaskCoordinator
from gui.services.window_assembly_mixin import WindowAssemblyMixin
from simulation.engine_adapter import ENGINE_DYNAMOL, ENGINE_GROMACS


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def test_error_event_stores_strings_bounded_and_diagnosis_safe():
    """_on_error_event must store str messages (never dicts) and cap _recent_errors."""
    logs = []
    stub = SimpleNamespace(
        _recent_errors=[],
        _current_command="gmx mdrun",
        _last_diagnoses=[],
        _error_diagnoser=SimpleNamespace(diagnose=lambda text, cmd="": []),
        error_handler=SimpleNamespace(
            handle_error=lambda exc, ctx: {
                "severity": "high",
                "message": f"handled: {exc}",
            }
        ),
        logger=SimpleNamespace(error=lambda msg: logs.append(msg)),
        add_log=lambda msg, level="info": None,
    )
    stub._append_recent_error = lambda msg: GromacsGUI._append_recent_error(stub, msg)

    GromacsGUI._on_error_event(
        stub, "error.runtime", {"exception": RuntimeError("boom"), "context": {}}
    )
    assert stub._recent_errors == ["handled: boom"]
    assert all(isinstance(item, str) for item in stub._recent_errors)
    assert any("boom" in msg for msg in logs)

    for i in range(250):
        GromacsGUI._append_recent_error(stub, f"err-{i}")
    assert len(stub._recent_errors) == 200
    assert stub._recent_errors[0] == "err-50"
    assert stub._recent_errors[-1] == "err-249"

    # Verify TaskCoordinator.run_error_diagnosis joins _recent_errors without TypeError.
    tc = TaskCoordinator.__new__(TaskCoordinator)
    tc._gui = stub
    tc.run_error_diagnosis()


def test_engine_backend_changed_i18n_and_unknown_version_normalization():
    """Dual-engine logs must localize in zh/en, and 'unknown' normalizes to empty."""
    set_language("en")
    try:
        logs = []
        stub = SimpleNamespace(
            _backend=ENGINE_DYNAMOL,
            dynamol_info={},
            get_engine_backend=lambda: stub._backend,
            _get_work_dir=lambda: "",
            add_log=lambda msg, level="info": logs.append((level, msg)),
        )

        with patch(
            "gui.main_window.probe_dynamol_executable",
            return_value={"available": True, "path": "/opt/dynamol", "detail": "ok"},
        ):
            GromacsGUI._on_engine_backend_changed(stub, 1)
        assert logs[-1] == ("info", "[Dual-Engine] Switched to DynaMol: /opt/dynamol")

        with patch(
            "gui.main_window.probe_dynamol_executable",
            return_value={"available": False, "path": "", "detail": "not found"},
        ):
            GromacsGUI._on_engine_backend_changed(stub, 1)
        assert logs[-1] == ("warning", "[Dual-Engine] not found")

        stub._backend = ENGINE_GROMACS
        GromacsGUI._on_engine_backend_changed(stub, 0)
        assert logs[-1] == ("info", "[Dual-Engine] Switched to GROMACS (gmx)")

        assert GromacsGUI._normalize_gmx_version_text("unknown") == ""
        assert GromacsGUI._normalize_gmx_version_text("UNKNOWN") == ""
        assert GromacsGUI._normalize_gmx_version_text("未知") == ""
        assert GromacsGUI._normalize_gmx_version_text("2026.3") == "2026.3"
        assert _resolve_path_gmx_label("/usr/bin/gmx", "unknown") == "GROMACS (PATH)"
    finally:
        set_language("zh")


def test_browse_file_relativizes_subdirs_and_expand_ranges_validates(qapp, tmp_path):
    """_browse_file preserves nested relative paths across slash styles; _expand_ranges rejects bad bounds."""
    subdir = tmp_path / "nested"
    subdir.mkdir()
    target = subdir / "system.gro"
    target.write_text("title\n0\n", encoding="utf-8")

    edit = QLineEdit()
    stub = SimpleNamespace(_get_work_dir=lambda: str(tmp_path))
    fake_selected = str(target).replace("\\", "/")

    with patch("gui.main_window.QFileDialog.getOpenFileName", return_value=(fake_selected, "")):
        GromacsGUI._browse_file(stub, edit)
    assert edit.text() == "nested/system.gro"

    assert GromacsGUI._expand_ranges(stub, "1-3, 5") == [1, 2, 3, 5]
    with pytest.raises(ValueError):
        GromacsGUI._expand_ranges(stub, "5-1")
    with pytest.raises(ValueError):
        GromacsGUI._expand_ranges(stub, "0-3")
    with pytest.raises(ValueError):
        GromacsGUI._expand_ranges(stub, "1-2-3")


def test_export_hpc_bundle_exception_guard_and_viewport_sa_sync_guard(qapp, tmp_path):
    """export_hpc_bundle catches OSError cleanly; _on_viewport_sa_delete_synced ignores invalid inputs."""
    set_language("en")
    try:
        logs = []
        warnings = []
        spin = QSpinBox()
        spin.setRange(1, 50)
        spin.setValue(10)

        class _Host(WindowAssemblyMixin):
            def __init__(self):
                self.md_tab = SimpleNamespace(evap_delete_num=spin)
                self.cfg_nt = SimpleNamespace(value=lambda: 4)
                self.cfg_gpu = SimpleNamespace(isChecked=lambda: False)

            def _get_work_dir(self):
                return str(tmp_path)

            def add_log(self, msg, level="info"):
                logs.append((level, msg))

        host = _Host()
        host._on_viewport_sa_delete_synced("not-a-number")
        assert spin.value() == 10
        host._on_viewport_sa_delete_synced(999)
        assert spin.value() == 50

        with (
            patch("gui.qt_compat.QFileDialog.getSaveFileName", return_value=(str(tmp_path / "out.zip"), "")),
            patch("simulation.hpc_bundle.compile_reproducible_hpc_bundle", side_effect=OSError("disk full")),
            patch("gui.qt_compat.QMessageBox.warning", side_effect=lambda *args: warnings.append(args)),
        ):
            host.export_hpc_bundle()

        assert any(level == "error" and "disk full" in msg for level, msg in logs)
        assert len(warnings) == 1
        assert "disk full" in warnings[0][2]
    finally:
        set_language("zh")

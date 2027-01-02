# -*- coding: utf-8 -*-
"""Headless unit tests for SystemMaintenanceService."""

import subprocess
import threading
from types import SimpleNamespace

import pytest

from gui.i18n import get_language, set_language
from gui.qt_compat import QListWidget, Qt
from gui.services.system_maintenance_service import (
    SystemMaintenanceService,
    _MainThreadBridge,
    _open_path_in_file_manager,
)


@pytest.fixture(scope="module")
def qapp():
    from gui.qt_compat import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    yield app


def test_select_best_gmx_version_empty_and_sycl_ranking(monkeypatch):
    svc = SystemMaintenanceService(SimpleNamespace())
    assert svc.select_best_gmx_version({}) is None

    fake_info = {
        "/cpu/gmx": {"gpu": "disabled", "simd": "AVX_512", "plumed": "enabled"},
        "/sycl/gmx": {"gpu": "SYCL", "simd": "AVX2_256", "plumed": "no"},
        "/cuda/gmx": {"gpu": "CUDA (12.8)", "simd": "AVX_512", "plumed": "enabled"},
    }
    monkeypatch.setattr(
        "gui.services.system_maintenance_service.get_gromacs_version_info",
        lambda path: fake_info[path],
    )

    assert svc.select_best_gmx_version({"g2025-cpu": "/cpu/gmx", "g2026-sycl": "/sycl/gmx"}) == "g2026-sycl"
    assert (
        svc.select_best_gmx_version(
            {"g2025-cpu": "/cpu/gmx", "g2026-sycl": "/sycl/gmx", "g2026.3-cuda": "/cuda/gmx"}
        )
        == "g2026.3-cuda"
    )


def test_open_path_in_file_manager_cross_platform(monkeypatch):
    calls = []
    monkeypatch.setattr(subprocess, "run", lambda cmd, check=False: calls.append(cmd))

    monkeypatch.setattr("gui.services.system_maintenance_service.os.name", "nt")
    assert _open_path_in_file_manager("C:/logs", select=True) is True
    assert calls[-1] == ["explorer", "/select,", "C:/logs"]

    monkeypatch.setattr("gui.services.system_maintenance_service.os.name", "posix")
    monkeypatch.setattr("gui.services.system_maintenance_service.sys.platform", "darwin")
    assert _open_path_in_file_manager("/tmp/logs", select=True) is True
    assert calls[-1] == ["open", "-R", "/tmp/logs"]

    monkeypatch.setattr("gui.services.system_maintenance_service.sys.platform", "linux")
    assert _open_path_in_file_manager("/tmp/logs", select=False) is True
    assert calls[-1] == ["xdg-open", "/tmp/logs"]

    def raise_missing(*_a, **_k):
        raise FileNotFoundError("no file manager")

    monkeypatch.setattr(subprocess, "run", raise_missing)
    assert _open_path_in_file_manager("/tmp/logs") is False


def test_apply_version_hardware_profile_sycl_and_i18n():
    prev = get_language()
    logs = []
    state = {"enabled": False, "checked": False, "gpu_id_enabled": False, "nt": 1}

    gui = SimpleNamespace(
        sys_gpu_info={"available": True},
        sys_cpu_cores=16,
        cfg_gpu=SimpleNamespace(
            setEnabled=lambda v: state.__setitem__("enabled", v),
            setChecked=lambda v: state.__setitem__("checked", v),
        ),
        cfg_gpu_id=SimpleNamespace(setEnabled=lambda v: state.__setitem__("gpu_id_enabled", v)),
        cfg_nt=SimpleNamespace(setValue=lambda v: state.__setitem__("nt", v)),
        add_log=lambda msg, level="info": logs.append((level, msg)),
    )
    svc = SystemMaintenanceService(gui)

    try:
        set_language("en")
        svc._apply_version_hardware_profile("SYCL")
        assert state == {"enabled": True, "checked": True, "gpu_id_enabled": True, "nt": 8}
        assert any("GPU acceleration mode" in msg for _, msg in logs)

        svc._apply_version_hardware_profile("disabled")
        assert state["enabled"] is False
        assert state["checked"] is False
        assert state["nt"] == 16
        assert any("no GPU support" in msg for _, msg in logs)
    finally:
        set_language(prev)


def test_on_show_all_versions_changed_respects_filter_flag():
    prev = get_language()
    scan_calls = []
    logs = []
    items = []

    class _SignalStub:
        def disconnect(self, _fn):
            pass

        def connect(self, _fn):
            pass

    gui = SimpleNamespace(
        logger=SimpleNamespace(info=lambda msg: logs.append(("logger", msg))),
        version_manager=SimpleNamespace(
            scan_versions=lambda filter_invalid=False, deduplicate=False: (
                scan_calls.append((filter_invalid, deduplicate))
                or {"g2026": SimpleNamespace(gmx_exe="/bin/gmx")}
            )
        ),
        ver_combo=SimpleNamespace(
            currentIndexChanged=_SignalStub(),
            clear=lambda: items.clear(),
            addItem=lambda label, data: items.append((label, data)),
            findText=lambda _t: 0,
            setCurrentIndex=lambda _i: None,
        ),
        _on_version_changed=lambda _i: None,
        gmx_version_label="g2026",
        gmx_path="/bin/gmx",
        sys_gmx_versions={},
        add_log=lambda msg, level="info": logs.append((level, msg)),
    )
    svc = SystemMaintenanceService(gui)

    try:
        set_language("en")
        svc.on_show_all_versions_changed(0)
        assert scan_calls[-1] == (True, True)
        assert any("Valid only" in msg for _, msg in logs)

        svc.on_show_all_versions_changed(2)
        assert scan_calls[-1] == (False, False)
        assert any("Show all" in msg for _, msg in logs)
    finally:
        set_language(prev)


def test_populate_version_check_list_preserves_check_state_and_i18n(qapp):
    prev = get_language()
    gui = SimpleNamespace(
        sys_gmx_versions={
            "gmx-2026.3": SimpleNamespace(size_mb=120.0, valid=True),
            "gmx-broken": SimpleNamespace(size_mb=10.0, valid=False),
        }
    )
    svc = SystemMaintenanceService(gui)
    ver_list = QListWidget()
    try:
        set_language("en")
        svc._populate_version_check_list(ver_list)
        assert ver_list.count() == 2
        texts = [ver_list.item(i).text() for i in range(ver_list.count())]
        assert any("Valid" in t for t in texts)
        assert any("Invalid" in t for t in texts)
        for i in range(ver_list.count()):
            assert ver_list.item(i).checkState() == Qt.Unchecked
    finally:
        set_language(prev)


def test_main_thread_bridge_marshals_from_worker_thread(qapp):
    bridge = _MainThreadBridge()
    main_tid = threading.get_ident()
    executed_on = []

    def worker():
        bridge.invoke.emit(lambda: executed_on.append(threading.get_ident()))

    t = threading.Thread(target=worker)
    t.start()
    t.join(timeout=2.0)
    qapp.processEvents()

    assert executed_on == [main_tid]

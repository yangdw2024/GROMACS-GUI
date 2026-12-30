# -*- coding: utf-8 -*-
"""Sprint 1（P0/P1 缺陷清零与跨平台加固）回归测试。

覆盖四类历史缺陷：
1. Step 1 (pdb2gmx) 等 12 个步骤卡片的标签数与默认值数严格一致，无整列错位；
2. resource_monitor 在 Linux/macOS/Windows 均返回非零内存与真实 CPU 型号；
3. GromacsService 在本地 gromacs/ 为空时回退 PATH 探测，顶部徽标不再显示 "GMX usr"；
4. requirements.txt / pyproject.toml 的 dev/test 依赖不再默认拉入 PyQt5。
"""

import os
import sys
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

PROJECT_ROOT = Path(__file__).resolve().parents[2]


# =============================================================================
# Qt fixture（通过 qt_compat 取当前运行时绑定，PySide6/PyQt5 均可）
# =============================================================================
@pytest.fixture(scope="module")
def qapp():
    from gui.qt_compat import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    return app


@pytest.fixture
def md_tab(qapp, tmp_path):
    from gui.tabs.md_tab import MdTab

    fake_gmx = tmp_path / "gmx.exe"
    fake_gmx.write_text("dummy", encoding="utf-8")
    return MdTab(
        get_work_dir=lambda: str(tmp_path),
        get_gmx_path=lambda: str(fake_gmx),
        get_mdrun_extra=lambda is_em=False: ["-nt", "4", "-nb", "cpu"],
        get_sys_cpu_cores=lambda: 8,
        get_sys_gpu_info=lambda: {"available": False},
    )


# =============================================================================
# (a) Step 1-12 字段默认值无错位
# =============================================================================
def test_step1_pdb2gmx_defaults_are_aligned(md_tab):
    """Step 1 四个字段必须一一对应：pdb → gro → top → posre。"""
    edits = md_tab.md_step_btns["Step 1"]["edits"]
    assert [e.text() for e in edits] == ["protein.pdb", "protein.gro", "topol.top", "posre.itp"]


def test_all_step_cards_have_matching_label_and_default_counts(md_tab):
    """Step 1-12 每张卡片的标签数必须等于输入框数（默认值按同序填充）。"""
    expected_steps = [f"Step {i}" for i in range(1, 13)]
    for key in expected_steps:
        info = md_tab.md_step_btns[key]
        assert len(info["labels"]) == len(info["edits"]), f"{key} 标签与输入框数量不一致"


def test_runtime_filled_inputs_stay_empty_without_shifting_outputs(md_tab):
    """Step 3/4 的“输入”由上游步骤产出，保持空白且不得挤占输出默认值。"""
    step3 = [e.text() for e in md_tab.md_step_btns["Step 3"]["edits"]]
    assert step3 == ["", "protein_solv.gro", "topol.top"]

    step4 = [e.text() for e in md_tab.md_step_btns["Step 4"]["edits"]]
    assert step4 == ["", "protein_ions.gro", "topol.top", "ions.mdp"]


def test_step1_command_built_from_aligned_defaults(md_tab, tmp_path):
    """默认值对齐后，pdb2gmx 命令的 -f/-o/-p/-i 必须各就各位。"""
    from simulation.md_runner import build_md_step_command

    edits = [e.text().strip() for e in md_tab.md_step_btns["Step 1"]["edits"]]
    state = {
        "ff": "amber03",
        "water": "spc",
        "ion_conc": 0.15,
        "pdb": "protein.pdb",
        "use_existing_top": False,
        "se_gro": "",
        "se_top": "",
        "edits": edits,
        "box_widgets": {},
        "mdrun_widgets": {},
        "mdrun_extra": [],
        "wd": str(tmp_path),
        "maxwarn": 0,
    }
    kind, cmd, step_name = build_md_step_command("Step 1", "gmx", state)
    assert kind == "single" and step_name == "pdb2gmx"
    assert cmd[cmd.index("-f") + 1] == "protein.pdb"
    assert cmd[cmd.index("-o") + 1] == "protein.gro"
    assert cmd[cmd.index("-p") + 1] == "topol.top"
    assert cmd[cmd.index("-i") + 1] == "posre.itp"


def test_step_group_pads_mismatched_defaults_and_warns(md_tab, caplog):
    """防御：标签多于默认值时补空串并告警，不再静默错位。"""
    import logging

    with caplog.at_level(logging.WARNING, logger="gui.tabs.md_panels.step_cards_mixin"):
        group = md_tab._create_step_group(
            "Step 99: 对齐自检", "desc", ["输入A:", "输入B:", "输入C:"], ["only-a"]
        )
    assert group is not None
    assert any("标签 3 个但默认值 1 个" in rec.message for rec in caplog.records)


# =============================================================================
# (b) resource_monitor 跨平台内存 / CPU
# =============================================================================
def test_resource_monitor_reports_memory_and_cpu():
    from core.resource_monitor import ResourceMonitor

    rm = ResourceMonitor()
    status = rm.get_status()

    assert status.memory_total_gb > 0, "总内存不能为 0.0 GB"
    assert 0 < status.memory_used_gb <= status.memory_total_gb
    assert rm.get_total_memory_gb() > 0

    cpu_info = rm.get_cpu_info()
    assert cpu_info["cores"] >= 1
    assert cpu_info["threads"] >= cpu_info["cores"]
    assert cpu_info["name"] and cpu_info["name"] != "未知CPU"


def test_linux_memory_falls_back_to_proc_meminfo(monkeypatch, tmp_path):
    """无 psutil 的 Linux：从 /proc/meminfo 解析，绝不返回 0.0 GB。"""
    import core.resource_monitor as rm_mod
    from core.resource_monitor import ResourceMonitor, ResourceStatus

    meminfo = tmp_path / "meminfo"
    meminfo.write_text(
        "MemTotal:       16384000 kB\n"
        "MemFree:         2048000 kB\n"
        "MemAvailable:    8192000 kB\n"
        "Buffers:          512000 kB\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(rm_mod, "_PROC_MEMINFO", str(meminfo))
    monkeypatch.setattr(rm_mod.sys, "platform", "linux")

    import psutil

    def _no_psutil():
        raise ImportError("psutil not installed")

    monkeypatch.setattr(psutil, "virtual_memory", _no_psutil)

    status = ResourceStatus()
    ResourceMonitor()._collect_memory(status)

    assert status.memory_total_gb == pytest.approx(16384000 / 1024 ** 2, rel=1e-6)
    assert status.memory_used_gb == pytest.approx((16384000 - 8192000) / 1024 ** 2, rel=1e-6)
    assert status.memory_percent == pytest.approx(50.0, rel=1e-6)


def test_memory_prefers_psutil_when_available(monkeypatch):
    """有 psutil 时（任意平台）以其为准。"""
    import psutil
    from core.resource_monitor import ResourceMonitor, ResourceStatus

    fake = SimpleNamespace(total=8 * 1024 ** 3, available=2 * 1024 ** 3)
    monkeypatch.setattr(psutil, "virtual_memory", lambda: fake)

    status = ResourceStatus()
    ResourceMonitor()._collect_memory(status)

    assert status.memory_total_gb == pytest.approx(8.0)
    assert status.memory_used_gb == pytest.approx(6.0)
    assert status.memory_percent == pytest.approx(75.0)


def test_cpu_name_detection_parsers():
    """/proc/cpuinfo 解析与跨平台探测链的纯函数部分。"""
    from core.resource_monitor import (
        _parse_cpu_name_from_proc,
        _parse_proc_meminfo,
        detect_cpu_name,
    )

    assert _parse_cpu_name_from_proc(
        "processor\t: 0\nmodel name\t: AMD Ryzen 7 9700X 8-Core Processor\ncores\t: 1\n"
    ) == "AMD Ryzen 7 9700X 8-Core Processor"

    total_gb, avail_gb = _parse_proc_meminfo("MemTotal: 1024000 kB\nMemAvailable: 512000 kB\n")
    assert total_gb == pytest.approx(1024000 / 1024 ** 2)
    assert avail_gb == pytest.approx(512000 / 1024 ** 2)

    assert detect_cpu_name(), "当前平台应能解析出 CPU 型号"


def test_app_context_cpu_info_has_real_name():
    """主窗口性能建议使用的 detect_cpu_info 同样不能返回“未知CPU”。"""
    sys.path.insert(0, str(PROJECT_ROOT / "source"))
    try:
        from gui.app_context import detect_cpu_info
    finally:
        sys.path.remove(str(PROJECT_ROOT / "source"))

    cpu_info = detect_cpu_info()
    assert cpu_info["name"] and cpu_info["name"] != "未知CPU"


# =============================================================================
# (c) GromacsService PATH 回退 + 版本徽章
# =============================================================================
@pytest.fixture
def service_state():
    """GromacsService 是单例，测试前后恢复其版本表，避免污染其它用例。"""
    from core.gromacs_service import GromacsService

    gs = GromacsService()
    saved = (dict(gs._versions), gs._selected_version)
    gs._versions = {}
    gs._selected_version = None
    yield gs
    gs._versions, gs._selected_version = saved


def test_scan_versions_falls_back_to_path_probe(service_state, tmp_path, monkeypatch):
    """本地 gromacs/ 为空时接入 probe_gromacs_environments() 的探测结果。"""
    import core.env_diagnostics as env_diag
    from core.gromacs_service import GromacsService

    empty_dir = tmp_path / "gromacs"
    empty_dir.mkdir()
    fake_gmx = tmp_path / "gmx"
    fake_gmx.write_text("dummy", encoding="utf-8")

    report = {
        "environments": [{
            "kind": "native-linux",
            "executable": str(fake_gmx),
            "version": "2022.5",
            "precision": "mixed",
            "simd": "AVX2_256",
            "gpu": "CUDA",
            "plumed": "no",
            "available": True,
            "source": "PATH:gmx",
        }],
        "recommended": None,
        "diagnostics": [],
        "recommendations": [],
    }
    monkeypatch.setattr(env_diag, "probe_gromacs_environments", lambda **kwargs: report)

    versions = GromacsService().scan_versions(base_dir=str(empty_dir))

    assert len(versions) == 1
    info = next(iter(versions.values()))
    assert info.gmx_exe == str(fake_gmx)
    assert info.version == "2022.5"
    assert info.valid is True
    assert "2022.5" in next(iter(versions.keys()))


def test_get_gmx_exe_falls_back_to_which(service_state, tmp_path, monkeypatch):
    """探测报告为空时仍应用 shutil.which("gmx") 兜底，不误报“未找到”。"""
    import core.env_diagnostics as env_diag
    import core.gromacs_service as gs_mod
    from core.gromacs_service import GromacsService

    fake_gmx = tmp_path / "gmx.exe"
    fake_gmx.write_text("dummy", encoding="utf-8")

    monkeypatch.setattr(
        env_diag, "probe_gromacs_environments",
        lambda **kwargs: {"environments": []},
    )
    monkeypatch.setattr(
        gs_mod.shutil, "which",
        lambda name: str(fake_gmx) if name in ("gmx", "gmx_mpi") else None,
    )

    assert GromacsService().get_gmx_exe() == str(fake_gmx)


def test_get_gmx_exe_still_raises_when_no_gmx_anywhere(service_state, monkeypatch):
    """彻底没有 gmx 时保留原有错误契约。"""
    import core.env_diagnostics as env_diag
    import core.gromacs_service as gs_mod
    from core.error_handler import GromacsError
    from core.gromacs_service import GromacsService

    monkeypatch.setattr(
        env_diag, "probe_gromacs_environments",
        lambda **kwargs: {"environments": []},
    )
    monkeypatch.setattr(gs_mod.shutil, "which", lambda name: None)

    with pytest.raises(GromacsError, match="未找到可用的GROMACS版本"):
        GromacsService().get_gmx_exe()


def test_scan_versions_accepts_posix_bin_gmx_without_exe_suffix(service_state, tmp_path, monkeypatch):
    """Linux 便携包是 bin/gmx（无 .exe），扫描必须能识别。"""
    from core.gromacs_service import GromacsService, VersionInfo

    base = tmp_path / "gromacs" / "gromacs-2024.1"
    (base / "bin").mkdir(parents=True)
    (base / "bin" / "gmx").write_text("dummy", encoding="utf-8")

    monkeypatch.setattr(
        GromacsService, "_get_version_info",
        lambda self, exe: VersionInfo(version="2024.1", valid=True),
    )

    versions = GromacsService().scan_versions(base_dir=str(tmp_path / "gromacs"))
    assert "gromacs-2024.1" in versions
    assert versions["gromacs-2024.1"].version == "2024.1"


def test_version_badge_prefers_real_version_over_path_fragment():
    """gmx 来自 /usr/bin/gmx 时徽标显示真实版本号，绝不显示 "GMX usr"。"""
    from gui.services.navigation_service import NavigationService

    gui = SimpleNamespace(
        gmx_version_label="usr",
        gmx_path="/usr/bin/gmx",
        gmx_version_text="2022.5",
        sys_gmx_versions={},
    )
    svc = NavigationService(gui)
    assert svc.format_ver_badge_text(compact=True) == "GMX 2022.5"
    assert "usr" not in svc.format_ver_badge_text()


def test_version_badge_uses_version_metadata_first():
    from gui.services.navigation_service import NavigationService

    meta = SimpleNamespace(version="2026.3", simd="AVX_512")
    gui = SimpleNamespace(
        gmx_version_label="gromacs-2026.3-AVX512-CUDA-PLUMED",
        gmx_path="/opt/gromacs-2026.3/bin/gmx",
        gmx_version_text="",
        sys_gmx_versions={"gromacs-2026.3-AVX512-CUDA-PLUMED": meta},
    )
    svc = NavigationService(gui)
    assert svc.format_ver_badge_text() == "GMX 2026.3 · AVX512"


def test_version_badge_without_any_version_never_prints_path_fragment():
    from gui.services.navigation_service import NavigationService

    gui = SimpleNamespace(
        gmx_version_label="usr",
        gmx_path="/usr/bin/gmx",
        gmx_version_text="",
        sys_gmx_versions={},
    )
    svc = NavigationService(gui)
    text = svc.format_ver_badge_text()
    assert text == "GMX 未检测到"
    assert "usr" not in text
    assert svc.format_ver_badge_text(compact=True) == "GMX -"


def test_path_gmx_label_helper_never_returns_parent_dir_of_usr_bin():
    from gui.main_window import _resolve_path_gmx_label

    assert _resolve_path_gmx_label("/usr/bin/gmx", "2022.5") == "2022.5"
    assert _resolve_path_gmx_label("/usr/bin/gmx") == "GROMACS (PATH)"
    assert _resolve_path_gmx_label("/opt/gromacs/bin/gmx") == "gromacs"
    assert _resolve_path_gmx_label("") == "未检测到 GROMACS"


def test_browse_gmx_exe_keeps_badge_on_real_version(monkeypatch, tmp_path):
    """手动浏览选择 .../usr/bin/gmx.exe 时，目录名 "usr" 只能做兜底标签，
    徽章必须同步为探测出的真实版本号，且不得显示 "GMX usr"。"""
    import gui.main_window as mw_mod
    import gui.services.system_maintenance_service as svc_mod
    from gui.main_window import GromacsGUI
    from gui.services.navigation_service import NavigationService
    from gui.services.system_maintenance_service import SystemMaintenanceService

    fake_gmx = tmp_path / "usr" / "bin" / "gmx.exe"
    fake_gmx.parent.mkdir(parents=True)
    fake_gmx.write_text("dummy", encoding="utf-8")

    badge_texts = []
    gui = SimpleNamespace(
        gmx_path="",
        gmx_version_label="",
        gmx_version_text="",
        sys_gmx_versions={},
        global_config={},
        ver_combo=SimpleNamespace(
            findData=lambda data: -1,
            addItem=lambda *a, **k: None,
            setCurrentIndex=lambda idx: None,
            count=lambda: 1,
        ),
        ver_badge_btn=SimpleNamespace(setText=badge_texts.append),
        add_log=lambda *a, **k: None,
    )
    # 复用主窗口真实的版本号探测 / 规范化 / 徽标格式化逻辑，而不是在测试里另造一份
    gui._normalize_gmx_version_text = GromacsGUI._normalize_gmx_version_text
    gui._probe_gmx_version_text = GromacsGUI._probe_gmx_version_text.__get__(gui)
    gui._format_ver_badge_text = lambda: NavigationService(gui).format_ver_badge_text(compact=True)

    fake_version_info = {"version": "2022.5", "gpu": "CUDA", "plumed": "no", "simd": "AVX2_256"}
    monkeypatch.setattr(svc_mod.QFileDialog, "getOpenFileName", lambda *a, **k: (str(fake_gmx), ""))
    monkeypatch.setattr(svc_mod, "get_gromacs_version_info", lambda exe: dict(fake_version_info))
    monkeypatch.setattr(mw_mod, "get_gromacs_version_info", lambda exe: dict(fake_version_info))

    SystemMaintenanceService(gui).browse_gmx_exe()

    assert gui.gmx_version_label == "usr"  # 目录名仅作为 combo 兜底标签
    assert gui.gmx_version_text == "2022.5"
    assert badge_texts and badge_texts[-1] == "GMX 2022.5"
    assert all("usr" not in text for text in badge_texts)


# =============================================================================
# (d) 依赖声明不再默认拉入 PyQt5
# =============================================================================
def test_requirements_txt_uses_pyside6_only():
    lines = [
        line.strip() for line in
        (PROJECT_ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    assert lines, "requirements.txt 不能为空"
    assert not any("pyqt5" in line.lower() for line in lines), lines
    assert any(line.startswith("PySide6") for line in lines), lines


def test_pyproject_dev_and_test_extras_exclude_pyqt5():
    data = tomllib.loads((PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    extras = data["project"]["optional-dependencies"]

    for extra in ("test", "dev"):
        assert not any("PyQt5" in req for req in extras[extra]), f"{extra} 仍依赖 PyQt5"

    # PyQt5 仅保留为显式 opt-in extra
    assert any("PyQt5" in req for req in extras["pyqt5"])

    runtime = data["project"]["dependencies"]
    assert any(req.startswith("PySide6") for req in runtime)
    assert not any("PyQt5" in req for req in runtime)

# -*- coding: utf-8 -*-
"""
Sprint 4 回归测试：一键载入内置 Demo 02 (OPV 溶剂蒸发) + SA 蒸发循环状态横幅 + EN/ZH 零中文残留。

覆盖：
(a) MdTab.load_builtin_demo02(target_dir)：切换 opv_film、导入 system.top / merged_atomtypes.itp / sa_npt.mdp、
    回填 SA 字段 (CF / 5 / z_top / 2 / 2 / demo02_evap)、状态回显为真实计数（原子数 / 提升原子类型数 /
    GRO & MDP 校验状态）且无错误文案、定位到 prod_sa；
(b) 内置示例目录缺失 / 导入失败时优雅处理（返回 False、错误回显、error 日志、无未捕获异常）；
(c) update_sa_status_banner() 对批次 / 一次性模式、续跑勾选、每轮删除数与轮数变化的实时联动
    （合计目标 = delete × loops），且由控件信号自动刷新；
(d) EN / ZH 切换后 load_demo02_btn / demo02_status_lbl / sa_status_lbl 零中文字符（EN）且中文恢复（ZH）；
(e) 主窗口挂载：别名转发、运行态锁定、Demo 02 载入后 md_tab EN 零中文；
(f) 字典键完整（zh / en 非空，zh 含中文，en 无中文）。
"""

import os
import re
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

from gui.qt_compat import (  # noqa: E402
    QApplication, Qt, QCheckBox, QComboBox, QGroupBox, QLabel, QPushButton, QWidget,
)
from gui.i18n import TRANSLATIONS, set_language, tr  # noqa: E402
from gui.tabs.md_tab import MdTab  # noqa: E402

CJK_RE = re.compile(r"[\u4e00-\u9fff]")

DEMO02_KEYS = [
    "demo02_btn", "demo02_btn_tip", "demo02_status_ok", "demo02_status_err",
    "demo02_err_missing", "demo02_err_import", "demo02_err_exception",
    "demo02_log_ok", "demo02_log_failed",
    "sa_status_batch", "sa_status_all", "sa_status_restart",
    "sa_dir_bottom", "sa_dir_top", "sa_dir_z_top", "sa_dir_z_bottom", "sa_status_tip",
]


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    return app


@pytest.fixture(autouse=True)
def _reset_language():
    """每个用例结束后恢复中文，避免污染同进程内其它测试模块。"""
    set_language("zh")
    yield
    set_language("zh")


@pytest.fixture
def md_tab(qapp, tmp_path):
    fake_gmx = tmp_path / "gmx.exe"
    fake_gmx.write_text("dummy", encoding="utf-8")
    tab = MdTab(
        get_work_dir=lambda: str(tmp_path),
        get_gmx_path=lambda: str(fake_gmx),
        get_mdrun_extra=lambda is_em=False: ["-nt", "4", "-nb", "cpu"],
        get_sys_cpu_cores=lambda: 8,
        get_sys_gpu_info=lambda: {"available": False},
    )
    return tab


def _count_atomtypes(merged_path):
    """统计 merged_atomtypes.itp 中真实原子类型行（非注释、非节头）。"""
    return sum(
        1 for ln in merged_path.read_text(encoding="utf-8").splitlines()
        if ln.strip() and not ln.strip().startswith(";") and not ln.strip().startswith("[")
    )


# ---------------------------------------------------------------------------
# (a) 一键载入 Demo 02：真实导入 + 回填 + 真实计数回显
# ---------------------------------------------------------------------------
def test_load_builtin_demo02_populates_sa_fields_with_real_counts(md_tab, tmp_path):
    target = tmp_path / "demo02_work"
    logs = []
    md_tab.log_requested.connect(lambda m, lvl: logs.append((m, lvl)))

    # 初始状态：状态回显隐藏，示例目录可定位
    assert md_tab.demo02_status_lbl.isHidden()
    demo_dir = MdTab._builtin_demo02_dir()
    assert demo_dir.is_dir(), demo_dir
    assert (demo_dir / "blend_init.gro").is_file() and (demo_dir / "sa_npt.mdp").is_file()

    assert md_tab.load_builtin_demo02(target_dir=target) is True
    assert md_tab.current_workflow_mode == "opv_film"
    assert md_tab.current_pipeline_stage == "prod_sa"
    assert md_tab.use_existing_top.isChecked() is True

    # 导入产物真实存在
    assert (target / "blend_init.gro").is_file()
    assert (target / "system.top").is_file()
    assert (target / "itp" / "merged_atomtypes.itp").is_file()
    assert (target / "sa_npt.mdp").is_file()
    top_text = (target / "system.top").read_text(encoding="utf-8")
    assert '#include "itp/merged_atomtypes.itp"' in top_text

    # SA 蒸发表单回填
    assert md_tab.evap_mode.currentIndex() == 0
    assert md_tab.evap_gro_edit.text() == str(target / "blend_init.gro")
    assert md_tab.evap_top_edit.text() == str(target / "system.top")
    assert md_tab.evap_mdp_edit.text() == str(target / "sa_npt.mdp")
    assert md_tab.evap_resname.text() == "CF"
    assert md_tab.evap_atoms_per_mol.value() == 5
    assert md_tab.evap_source.currentData() == "z_top"
    assert md_tab.evap_delete_num.value() == 2
    assert md_tab.evap_loops.value() == 2
    assert md_tab.evap_prefix.text() == "demo02_evap"

    # 状态回显：可见、真实计数（原子数与提升原子类型数均与导入产物一致）、校验状态真实
    assert not md_tab.demo02_status_lbl.isHidden()
    state = md_tab._demo02_state
    assert state["ok"] is True
    assert state["atoms"] == 38  # examples/demos/02 共 38 个原子（DON 1 + NFA 1 + CF 6）
    assert state["gro"] == "PASS" and state["mdp"] == "PASS"
    n_atomtypes = _count_atomtypes(target / "itp" / "merged_atomtypes.itp")
    assert n_atomtypes > 0
    assert state["attypes"] == n_atomtypes
    text = md_tab.demo02_status_lbl.text()
    assert "38" in text and str(n_atomtypes) in text and "PASS" in text
    assert "❌" not in text and "失败" not in text and "fail" not in text.lower()

    # 日志：一条 info 级别的 Demo 02 摘要，包含真实分子组成
    demo_logs = [(m, lvl) for m, lvl in logs if "[Demo 02]" in m]
    assert len(demo_logs) == 1 and demo_logs[0][1] == "info"
    assert "DON:1" in demo_logs[0][0] and "CF:6" in demo_logs[0][0] and str(target) in demo_logs[0][0]

    # SA 状态横幅同步反映 Demo 02 配置（每轮 2 个 × 2 轮 = 合计 4 个分子）
    sa_text = md_tab.sa_status_lbl.text()
    assert "4" in sa_text and "CF" in sa_text


def test_load_builtin_demo02_default_target_uses_work_dir(md_tab, tmp_path):
    assert md_tab.load_builtin_demo02() is True
    expected = tmp_path / "demo02_opv_work"
    assert expected.is_dir()
    assert md_tab.evap_gro_edit.text() == str(expected / "blend_init.gro")
    assert md_tab.evap_top_edit.text() == str(expected / "system.top")


def test_load_builtin_demo02_is_idempotent_and_scroll_targets_sa_stage(md_tab, tmp_path):
    target = tmp_path / "demo02_work"
    assert md_tab.load_builtin_demo02(target_dir=target) is True
    # 二次载入：导入器覆盖同名产物，不抛异常，状态仍为成功
    assert md_tab.load_builtin_demo02(target_dir=target) is True
    assert md_tab._demo02_state["ok"] is True
    assert (target / "blend_init.gro").is_file()
    # OPV 模式下 prod_sa 阶段指向 SA 蒸发卡片
    md_tab.apply_workflow_mode("solution_md")
    assert md_tab.current_pipeline_stage == "prep"
    md_tab.load_builtin_demo02(target_dir=target)
    assert md_tab.current_workflow_mode == "opv_film" and md_tab.current_pipeline_stage == "prod_sa"


# ---------------------------------------------------------------------------
# (b) 缺失 / 导入失败：优雅处理
# ---------------------------------------------------------------------------
def test_load_builtin_demo02_missing_demo_dir_is_graceful(md_tab, tmp_path, monkeypatch):
    logs = []
    md_tab.log_requested.connect(lambda m, lvl: logs.append((m, lvl)))
    missing = tmp_path / "no_such_demo"
    monkeypatch.setattr(MdTab, "_builtin_demo02_dir", staticmethod(lambda: missing))

    before_resname = md_tab.evap_resname.text()
    assert md_tab.load_builtin_demo02(target_dir=tmp_path / "w") is False

    # 错误回显 + error 日志；未创建工作目录、未切换模式、未改 SA 字段
    assert not md_tab.demo02_status_lbl.isHidden()
    assert str(missing) in md_tab.demo02_status_lbl.text()
    assert md_tab._demo02_state["ok"] is False
    assert md_tab._demo02_state["err_key"] == "demo02_err_missing"
    assert any(lvl == "error" and str(missing) in m for m, lvl in logs)
    assert not (tmp_path / "w").exists()
    assert md_tab.current_workflow_mode == "protein_md"
    assert md_tab.evap_resname.text() == before_resname


def test_load_builtin_demo02_import_failure_is_graceful(md_tab, tmp_path, monkeypatch):
    logs = []
    md_tab.log_requested.connect(lambda m, lvl: logs.append((m, lvl)))
    empty_demo = tmp_path / "empty_demo"
    empty_demo.mkdir()
    monkeypatch.setattr(MdTab, "_builtin_demo02_dir", staticmethod(lambda: empty_demo))

    assert md_tab.load_builtin_demo02(target_dir=tmp_path / "w2") is False
    assert not md_tab.demo02_status_lbl.isHidden()
    assert md_tab._demo02_state["ok"] is False
    assert md_tab._demo02_state["err_key"] == "demo02_err_import"
    assert "gro" in md_tab._demo02_state["err_kwargs"]["err"].lower()
    assert any(lvl == "error" for _, lvl in logs)
    # 未回填 SA 字段
    assert md_tab.evap_prefix.text() == "evap"


# ---------------------------------------------------------------------------
# (c) SA 蒸发循环状态横幅联动
# ---------------------------------------------------------------------------
def test_sa_status_banner_batch_totals_and_signal_reactivity(md_tab):
    set_language("en")
    md_tab.retranslate_ui("en")
    md_tab.apply_workflow_mode("opv_film")

    md_tab.evap_resname.setText("CF")
    md_tab.evap_atoms_per_mol.setValue(5)
    md_tab.evap_source.setCurrentIndex(md_tab.evap_source.findData("z_top"))
    md_tab.evap_delete_num.setValue(2)
    md_tab.evap_loops.setValue(3)
    text = md_tab.update_sa_status_banner()
    assert text == md_tab.sa_status_lbl.text()
    assert "spatial Z-top" in text
    assert "residue CF (5 atoms/molecule)" in text
    assert "2 per loop, 3 loops" in text
    assert "6 target molecules" in text
    assert "resume" not in text

    # 信号联动：仅改控件值，不手动调用，横幅即刷新（合计目标 = delete × loops）
    md_tab.evap_loops.setValue(5)
    assert "10 target molecules" in md_tab.sa_status_lbl.text()
    md_tab.evap_delete_num.setValue(4)
    assert "20 target molecules" in md_tab.sa_status_lbl.text()
    assert "4 per loop, 5 loops" in md_tab.sa_status_lbl.text()

    # 残基名 / 原子数 / 方向联动
    md_tab.evap_resname.setText("NFA")
    assert "residue NFA" in md_tab.sa_status_lbl.text()
    md_tab.evap_atoms_per_mol.setValue(8)
    assert "8 atoms/molecule" in md_tab.sa_status_lbl.text()
    md_tab.evap_source.setCurrentIndex(md_tab.evap_source.findData("z_bottom"))
    assert "spatial Z-bottom" in md_tab.sa_status_lbl.text()
    md_tab.evap_source.setCurrentIndex(0)  # bottom
    assert "GRO file end" in md_tab.sa_status_lbl.text()
    md_tab.evap_source.setCurrentIndex(1)  # top
    assert "GRO file start" in md_tab.sa_status_lbl.text()


def test_sa_status_banner_restart_loop_and_delete_all_mode(md_tab):
    set_language("en")
    md_tab.retranslate_ui("en")

    # 续跑勾选：显示起始轮数
    assert not md_tab.evap_restart_check.isChecked()
    assert "resume" not in md_tab.update_sa_status_banner()
    md_tab.evap_restart_check.setChecked(True)
    assert "resume from loop 1" in md_tab.sa_status_lbl.text()
    md_tab.evap_start_loop.setValue(3)
    assert "resume from loop 3" in md_tab.sa_status_lbl.text()
    md_tab.evap_restart_check.setChecked(False)
    assert "resume" not in md_tab.sa_status_lbl.text()

    # 一次性删除全部模式：不显示每轮删除 / 轮数 / 合计目标
    md_tab.evap_loops.setValue(7)
    md_tab.evap_delete_num.setValue(9)
    md_tab.evap_mode.setCurrentIndex(1)
    text = md_tab.sa_status_lbl.text()
    assert "remove all CF molecules at once" in text
    assert "target molecules" not in text and "63" not in text and "loops" not in text
    md_tab.evap_resname.setText("ADD")
    assert "remove all ADD molecules at once" in md_tab.sa_status_lbl.text()

    # 切回批次模式：合计目标恢复显示
    md_tab.evap_mode.setCurrentIndex(0)
    assert "63 target molecules" in md_tab.sa_status_lbl.text()


# ---------------------------------------------------------------------------
# (d) EN / ZH 切换：三个新控件零中文（EN）且中文恢复（ZH）
# ---------------------------------------------------------------------------
def _assert_widgets_no_chinese(tab, *widgets):
    for w in widgets:
        assert not CJK_RE.search(w.text()), (w.objectName(), w.text())
        assert not CJK_RE.search(w.toolTip()), (w.objectName(), w.toolTip())


def test_demo02_and_sa_widgets_follow_language_switch(md_tab, tmp_path):
    set_language("zh")
    md_tab.retranslate_ui("zh")
    assert md_tab.load_builtin_demo02(target_dir=tmp_path / "demo02_work") is True
    assert CJK_RE.search(md_tab.load_demo02_btn.text())
    assert CJK_RE.search(md_tab.load_demo02_btn.toolTip())
    assert CJK_RE.search(md_tab.demo02_status_lbl.text())
    assert CJK_RE.search(md_tab.sa_status_lbl.text())
    assert CJK_RE.search(md_tab.sa_status_lbl.toolTip())
    zh_demo = md_tab.demo02_status_lbl.text()
    zh_sa = md_tab.sa_status_lbl.text()

    set_language("en")
    md_tab.retranslate_ui("en")
    _assert_widgets_no_chinese(md_tab, md_tab.load_demo02_btn, md_tab.demo02_status_lbl, md_tab.sa_status_lbl)
    assert md_tab.load_demo02_btn.text() == "📦 Load Built-in Demo 02 (OPV Evap)"
    assert "38 atoms" in md_tab.demo02_status_lbl.text()
    assert "PASS" in md_tab.demo02_status_lbl.text()
    assert "4 target molecules" in md_tab.sa_status_lbl.text()
    assert "residue CF" in md_tab.sa_status_lbl.text()
    # 切换语言不丢失已回填的 SA 表单值
    assert md_tab.evap_resname.text() == "CF" and md_tab.evap_loops.value() == 2
    assert md_tab.evap_source.currentData() == "z_top"

    set_language("zh")
    md_tab.retranslate_ui("zh")
    assert md_tab.load_demo02_btn.text() == tr("demo02_btn", lang="zh")
    assert md_tab.demo02_status_lbl.text() == zh_demo
    assert md_tab.sa_status_lbl.text() == zh_sa


def test_demo02_error_status_follows_language_switch(md_tab, tmp_path, monkeypatch):
    monkeypatch.setattr(MdTab, "_builtin_demo02_dir", staticmethod(lambda: tmp_path / "nope"))
    assert md_tab.load_builtin_demo02(target_dir=tmp_path / "w") is False
    assert CJK_RE.search(md_tab.demo02_status_lbl.text())

    set_language("en")
    md_tab.retranslate_ui("en")
    _assert_widgets_no_chinese(md_tab, md_tab.demo02_status_lbl, md_tab.sa_status_lbl)
    assert "load failed" in md_tab.demo02_status_lbl.text()
    assert "not found" in md_tab.demo02_status_lbl.text()
    assert str(tmp_path / "nope") in md_tab.demo02_status_lbl.text()
    set_language("zh")
    md_tab.retranslate_ui("zh")
    assert CJK_RE.search(md_tab.demo02_status_lbl.text())


# ---------------------------------------------------------------------------
# (e) 主窗口挂载：别名转发 / 运行态锁定 / 载入后 md_tab EN 零中文
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def gui(qapp):
    from gui.main_window import GromacsGUI

    set_language("zh")
    win = GromacsGUI()
    win.setAttribute(Qt.WA_DontShowOnScreen, True)
    yield win
    try:
        set_language("zh")
        win.close()
    except Exception:
        pass


def _visible_texts(widget):
    if isinstance(widget, QGroupBox):
        return [widget.title()]
    if isinstance(widget, QLabel):
        return [widget.text()]
    if isinstance(widget, (QPushButton, QCheckBox)):
        return [widget.text()]
    if isinstance(widget, QComboBox):
        return [widget.itemText(i) for i in range(widget.count())]
    return []


def test_main_window_aliases_demo02_and_running_lock(gui, tmp_path):
    for attr in ("load_demo02_btn", "demo02_status_lbl", "sa_status_lbl"):
        assert getattr(gui, attr) is getattr(gui.md_tab, attr), attr
    assert isinstance(gui.load_demo02_btn, QPushButton)
    assert isinstance(gui.demo02_status_lbl, QLabel) and isinstance(gui.sa_status_lbl, QLabel)

    gui._set_running_state(True)
    assert not gui.load_demo02_btn.isEnabled()
    gui._set_running_state(False)
    assert gui.load_demo02_btn.isEnabled()


def test_main_window_demo02_loaded_en_mode_zero_chinese_in_md_tab(gui, tmp_path):
    assert gui.md_tab.load_builtin_demo02(target_dir=tmp_path / "gui_demo02_work") is True
    gui.set_language("en")
    gui.retranslate_ui("en")
    leaks = []
    for w in [gui.md_tab] + gui.md_tab.findChildren(QWidget):
        for text in _visible_texts(w) + [w.toolTip()]:
            if text and CJK_RE.search(text):
                leaks.append((type(w).__name__, w.objectName(), text))
    assert not leaks, leaks
    assert "38 atoms" in gui.md_tab.demo02_status_lbl.text()
    gui.set_language("zh")
    gui.retranslate_ui("zh")


# ---------------------------------------------------------------------------
# (f) 字典完整性
# ---------------------------------------------------------------------------
def test_sprint4_i18n_keys_complete_and_clean():
    for key in DEMO02_KEYS:
        entry = TRANSLATIONS[key]
        assert entry["zh"].strip() and entry["en"].strip(), key
        assert CJK_RE.search(entry["zh"]), key
        assert not CJK_RE.search(entry["en"]), key
        assert tr(key, lang="zh") == entry["zh"] and tr(key, lang="en") == entry["en"]


# ---------------------------------------------------------------------------
# (g) MdWorkflowPresetsMixin 解耦契约与路径回归
# ---------------------------------------------------------------------------
def test_workflow_presets_mixin_wiring_and_reexports():
    import gui.tabs.md_tab as md_tab_mod
    import gui.tabs.md_panels.workflow_presets_mixin as wf_mod

    assert issubclass(md_tab_mod.MdTab, wf_mod.MdWorkflowPresetsMixin)
    for name in (
        "WORKFLOW_MODE_PRESETS",
        "WORKFLOW_MODE_ORDER",
        "PIPELINE_STAGES",
        "DEFAULT_FORCE_FIELD",
        "DEFAULT_WATER_MODEL",
        "DEFAULT_NSTEPS",
    ):
        assert getattr(md_tab_mod, name) is getattr(wf_mod, name), name


def test_builtin_demo02_dir_resolves_to_real_bundle_after_mixin_extraction():
    demo_dir = MdTab._builtin_demo02_dir()
    assert demo_dir.is_dir(), demo_dir
    assert (demo_dir / "blend_init.gro").is_file()
    assert (demo_dir / "sa_npt.mdp").is_file()


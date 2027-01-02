# -*- coding: utf-8 -*-
"""Round 29: TrajectoryTab & MmpbsaTab 流水线中间文件生命周期、跨语言配置恢复与容错单测。"""

from unittest.mock import MagicMock, patch

import pytest

from gui.i18n import set_language
from gui.qt_compat import QApplication
from gui.tabs.mmpbsa_tab import MmpbsaTab
from gui.tabs.trajectory_tab import TrajectoryTab


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def test_trajectory_prep_keeps_intermediate_files_until_pipeline_finishes(qapp, tmp_path):
    """验证多步预处理期间 _prep_* 中间文件不会在下一步读取前被提前删除，且最终在 finally 中清理。"""
    set_language("zh")
    (tmp_path / "md.xtc").write_bytes(b"xtc")
    (tmp_path / "md.tpr").write_bytes(b"tpr")

    tab = TrajectoryTab(
        get_work_dir=lambda: str(tmp_path),
        get_gmx_path=lambda: "gmx",
    )
    tab.prep_center.setText("Protein")
    tab.prep_fit.setCurrentIndex(1)  # rot+trans
    tab.prep_fit_ref.setText("Backbone")
    tab.prep_output.setText("md_clean.xtc")

    logs = []
    tab.log_requested.connect(lambda msg, lvl: logs.append((msg, lvl)))

    step_inputs_existed = []

    def fake_run(cmd, **kwargs):
        # 检查 -f 指向的上一步 _prep_* 中间文件在当前步执行时仍存在
        if "-f" in cmd:
            in_file = cmd[cmd.index("-f") + 1]
            if in_file.startswith("_prep_"):
                step_inputs_existed.append((in_file, (tmp_path / in_file).exists()))
        if "-o" in cmd:
            out_file = cmd[cmd.index("-o") + 1]
            (tmp_path / out_file).write_bytes(b"step-out")
        res = MagicMock()
        res.returncode = 0
        res.stderr = ""
        return res

    with patch("gui.tabs.trajectory_tab.subprocess.run", side_effect=fake_run):
        tab.run_preprocessing_pipeline()

    assert step_inputs_existed, "应至少有一步消费上一步生成的 _prep_* 中间文件"
    assert all(exists for _, exists in step_inputs_existed), (
        f"中间文件在下游步骤读取前被提前删除: {step_inputs_existed}"
    )
    # 流水线结束后，所有 _prep_* 临时文件应已被统一清理，而最终输出保留
    assert not list(tmp_path.glob("_prep_*"))
    assert (tmp_path / "md_clean.xtc").exists()
    assert any("预处理完成" in msg and lvl == "success" for msg, lvl in logs)


def test_trajectory_prep_cleans_intermediate_files_on_midway_failure(qapp, tmp_path):
    """验证第 2 步失败中止时，第 1 步产生的 _prep_* 中间文件仍会被 finally 清理，且英文模式日志本地化。"""
    set_language("en")
    try:
        (tmp_path / "md.xtc").write_bytes(b"xtc")
        (tmp_path / "md.tpr").write_bytes(b"tpr")

        tab = TrajectoryTab(
            get_work_dir=lambda: str(tmp_path),
            get_gmx_path=lambda: "gmx",
        )
        tab.retranslate_ui("en")
        tab.prep_center.setText("Protein")
        tab.prep_fit.setCurrentIndex(1)  # rot+trans

        logs = []
        tab.log_requested.connect(lambda msg, lvl: logs.append((msg, lvl)))

        call_count = {"n": 0}

        def fake_run(cmd, **kwargs):
            call_count["n"] += 1
            res = MagicMock()
            if call_count["n"] == 1:
                if "-o" in cmd:
                    (tmp_path / cmd[cmd.index("-o") + 1]).write_bytes(b"tmp1")
                res.returncode = 0
                res.stderr = ""
            else:
                res.returncode = 1
                res.stderr = "trjconv boom"
            return res

        with patch("gui.tabs.trajectory_tab.subprocess.run", side_effect=fake_run):
            tab.run_preprocessing_pipeline()

        assert call_count["n"] == 2
        assert not list(tmp_path.glob("_prep_*"))
        assert any("Starting trajectory preprocessing pipeline" in m for m, _ in logs)
        assert any("failed: trjconv boom" in m and lvl == "error" for m, lvl in logs)
    finally:
        set_language("zh")


def test_trajectory_set_config_cross_language_and_corrupt_numbers(qapp, tmp_path):
    """验证中文保存的 prep_pbc/prep_fit 可在英文界面通过首 token 恢复，且损坏数值不崩溃。"""
    set_language("en")
    try:
        tab = TrajectoryTab(
            get_work_dir=lambda: str(tmp_path),
            get_gmx_path=lambda: "gmx",
        )
        tab.retranslate_ui("en")
        tab.set_config(
            {
                "prep_pbc": "nojump (消除跨盒跳跃)",
                "prep_fit": "rot+trans (消除整体平动和转动)",
                "prep_b": "not-a-number",
                "prep_e": None,
                "prep_dt": float("nan"),
            }
        )
        assert tab.prep_pbc.currentText().startswith("nojump")
        assert tab.prep_fit.currentText().startswith("rot+trans")
    finally:
        set_language("zh")


def test_mmpbsa_english_i18n_io_guard_and_corrupt_config(qapp, tmp_path):
    """验证 MmpbsaTab 英文模式本地化日志、写文件 OSError 护栏及损坏配置容错。"""
    set_language("en")
    try:
        ndx = tmp_path / "index.ndx"
        ndx.write_text("[ System ]\n1 2\n[ Protein ]\n1\n", encoding="utf-8")

        tab = MmpbsaTab(
            get_work_dir=lambda: str(tmp_path),
            detect_runner=lambda: (["gmx_MMPBSA"], "Native gmx_MMPBSA"),
        )
        tab.retranslate_ui("en")

        logs = []
        tab.log_requested.connect(lambda msg, lvl: logs.append((msg, lvl)))

        # 1. 损坏配置容错
        tab.set_config(
            {
                "start": "bad",
                "end": None,
                "interval": float("inf"),
                "traj_dt": False,
                "nt": "abc",
                "width": "wide",
                "height": None,
            }
        )
        assert tab.mmpbsa_nt.value() >= 1

        # 2. 英文模式 NDX 扫描与缺失组报错
        groups = tab.scan_ndx_groups()
        assert len(groups) == 2
        assert any("NDX index group scan completed" in m for m, _ in logs)

        logs.clear()
        tab.mmpbsa_rec_group.setText("1")
        tab.mmpbsa_lig_group.setText("99")
        tab.run_mmpbsa()
        assert any("Ligand group '99' does not exist" in m and lvl == "error" for m, lvl in logs)

        # 3. 写出 mmpbsa.in 遇到 OSError 时捕获并输出英文错误日志而非崩溃
        logs.clear()
        tab.mmpbsa_lig_group.setText("0")
        real_open = open

        def fail_on_write(file, mode="r", *args, **kwargs):
            if "w" in mode:
                raise OSError("disk full")
            return real_open(file, mode, *args, **kwargs)

        with patch("builtins.open", side_effect=fail_on_write):
            tab.run_mmpbsa()
        assert any(
            "Failed to write MMPBSA configuration file: disk full" in m and lvl == "error"
            for m, lvl in logs
        )
    finally:
        set_language("zh")

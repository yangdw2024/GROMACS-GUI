# -*- coding: utf-8 -*-
"""Headless unit tests for GromacsWorker & DataExtractorThread hardening (Round 35)."""

import math
import sys

import pytest

from gui.i18n import set_language
from gui.qt_compat import QApplication
from gui.workers.data_extractor import DataExtractorThread
from gui.workers.gromacs_worker import GromacsWorker


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def test_gromacs_worker_empty_commands_fail_cleanly(qapp, tmp_path):
    """Empty cmd_list and empty command strings must fail explicitly instead of false success."""
    set_language("en")
    try:
        logs = []
        finished = []
        w_empty = GromacsWorker([], str(tmp_path))
        w_empty.log_signal.connect(lambda msg, lvl: logs.append((lvl, msg)))
        w_empty.finished_signal.connect(lambda ok: finished.append(ok))
        w_empty.run()
        assert w_empty.outcome_status == "failed"
        assert finished == [False]
        assert any("No executable commands" in msg for _, msg in logs)

        logs2 = []
        finished2 = []
        w_blank = GromacsWorker(["   "], str(tmp_path))
        w_blank.log_signal.connect(lambda msg, lvl: logs2.append((lvl, msg)))
        w_blank.finished_signal.connect(lambda ok: finished2.append(ok))
        w_blank.run()
        assert w_blank.outcome_status == "failed"
        assert finished2 == [False]
        assert any("Empty command" in msg for _, msg in logs2)
    finally:
        set_language("zh")


def test_gromacs_worker_english_i18n_and_process_cleanup(qapp, tmp_path):
    """Worker emits localized English lifecycle logs, clears process handle, and caps output_lines."""
    set_language("en")
    try:
        logs = []
        w_ok = GromacsWorker([[sys.executable, "-c", "print('hello')"]], str(tmp_path))
        w_ok.log_signal.connect(lambda msg, lvl: logs.append((lvl, msg)))
        w_ok.run()
        assert w_ok.outcome_status == "success"
        assert w_ok.process is None
        assert any("Command succeeded (returncode=0)" in msg for _, msg in logs)

        logs_fail = []
        w_fail = GromacsWorker([[sys.executable, "-c", "import sys; sys.exit(3)"]], str(tmp_path))
        w_fail.log_signal.connect(lambda msg, lvl: logs_fail.append((lvl, msg)))
        w_fail.run()
        assert w_fail.outcome_status == "failed"
        assert w_fail.process is None
        assert any("Command failed (returncode=3)" in msg for _, msg in logs_fail)

        for i in range(2600):
            w_ok._emit_line(f"line-{i}")
        assert len(w_ok.output_lines) <= 2500
        assert w_ok.output_lines[-1] == "line-2599"
    finally:
        set_language("zh")


def test_gromacs_worker_invalid_mem_limit_and_stop_race(qapp, tmp_path):
    """Non-positive or non-finite mem_limit_gb is rejected safely; stop() tolerates process=None."""
    for bad in (0, -2.5, math.nan, math.inf, "bad"):
        w = GromacsWorker([[sys.executable, "-c", "pass"]], str(tmp_path), mem_limit_gb=bad)
        assert w._validated_mem_limit_bytes() is None
        assert w._create_job_with_mem_limit() is None
        assert w._build_posix_mem_limit_preexec() is None

    w_stop = GromacsWorker([[sys.executable, "-c", "pass"]], str(tmp_path))
    w_stop.process = None
    w_stop.stop()
    assert w_stop.stopped_by_user is True


def test_data_extractor_filters_non_finite_xvg_rows(qapp, tmp_path):
    """DataExtractorThread._parse_xvg drops NaN/inf rows while keeping finite energy points."""
    xvg = tmp_path / "energy.xvg"
    xvg.write_text(
        '@ s0 legend "Temperature"\n'
        '@ s1 legend "Pressure"\n'
        '@ s2 legend "Potential"\n'
        '@ s3 legend "Total Energy"\n'
        "0.0 300.0 1.0 -1000.0 -800.0\n"
        "1.0 NaN 1.0 -1000.0 -800.0\n"
        "2.0 301.0 inf -1001.0 -801.0\n"
        "NaN 302.0 1.0 -1002.0 -802.0\n"
        "3.0 302.5 1.2 -1005.0 -805.0\n",
        encoding="utf-8",
    )

    ext = DataExtractorThread()
    res = ext._parse_xvg(str(xvg))
    assert res["time"] == [0.0, 3.0]
    assert res["Temperature"] == [300.0, 302.5]
    assert res["Pressure"] == [1.0, 1.2]
    assert res["Potential"] == [-1000.0, -1005.0]
    assert res["Total Energy"] == [-800.0, -805.0]
    assert ext._last_time == 3.0

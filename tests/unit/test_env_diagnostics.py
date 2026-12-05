# -*- coding: utf-8 -*-
"""
跨平台 GROMACS 环境探测与诊断测试 (Windows / 原生 Linux / WSL2)
"""

import subprocess
import sys
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "source") not in sys.path:
    sys.path.insert(0, str(ROOT / "source"))

from core.env_diagnostics import (  # noqa: E402
    format_environment_diagnostic_report,
    list_wsl_distros,
    parse_gmx_version_output,
    probe_gromacs_environments,
)


SAMPLE_GMX_VERSION_GPU = """
                         :-) GROMACS - gmx, 2026.3 (-:

GROMACS version:     2026.3
Precision:           mixed
Memory model:        64 bit
MPI library:         thread_mpi
OpenMP support:      enabled (GMX_OPENMP_MAX_THREADS = 128)
GPU support:         CUDA
SIMD instructions:   AVX_512
PLUMED support:      yes
"""

SAMPLE_GMX_VERSION_CPU = """
GROMACS version:     2025.2
Precision:           mixed
GPU support:         disabled
SIMD instructions:   AVX2_256
"""


def test_parse_gmx_version_output():
    parsed = parse_gmx_version_output(SAMPLE_GMX_VERSION_GPU)
    assert parsed["version"] == "2026.3"
    assert parsed["precision"] == "mixed"
    assert parsed["gpu"] == "CUDA"
    assert parsed["simd"] == "AVX_512"
    assert parsed["plumed"] == "yes"


def test_list_wsl_distros_parses_utf16_output():
    utf16_bytes = "Ubuntu-22.04\r\nUbuntu\r\n\r\n".encode("utf-16-le")
    fake_res = subprocess.CompletedProcess(args=["wsl", "-l", "-q"], returncode=0, stdout=utf16_bytes, stderr=b"")

    with mock.patch("core.env_diagnostics.sys.platform", "win32"), \
         mock.patch("core.env_diagnostics.shutil.which", return_value="wsl.exe"), \
         mock.patch("core.env_diagnostics.subprocess.run", return_value=fake_res):
        distros = list_wsl_distros()

    assert distros == ["Ubuntu-22.04", "Ubuntu"]


def test_probe_native_linux_prefers_cuda_avx512(tmp_path):
    cpu_bin = tmp_path / "cpu" / "bin" / "gmx"
    gpu_bin = tmp_path / "gpu" / "bin" / "gmx"
    cpu_bin.parent.mkdir(parents=True)
    gpu_bin.parent.mkdir(parents=True)
    cpu_bin.write_text("#!/bin/sh\n", encoding="utf-8")
    gpu_bin.write_text("#!/bin/sh\n", encoding="utf-8")

    def fake_run(cmd, **kwargs):
        exe = cmd[0]
        if exe == str(gpu_bin):
            return subprocess.CompletedProcess(cmd, 0, stdout=SAMPLE_GMX_VERSION_GPU, stderr="")
        return subprocess.CompletedProcess(cmd, 0, stdout=SAMPLE_GMX_VERSION_CPU, stderr="")

    with mock.patch("core.env_diagnostics.sys.platform", "linux"), \
         mock.patch("core.env_diagnostics.platform.system", return_value="Linux"), \
         mock.patch("core.env_diagnostics.os.path.isfile", side_effect=lambda p: p in {str(cpu_bin), str(gpu_bin)}), \
         mock.patch("core.env_diagnostics._candidate_native_executables", return_value=[
             (str(cpu_bin), "posix-standard"),
             (str(gpu_bin), "env:GMX_EXE"),
         ]), \
         mock.patch("core.env_diagnostics.subprocess.run", side_effect=fake_run):
        report = probe_gromacs_environments(app_root=tmp_path, include_wsl=False)

    assert report["recommended"] is not None
    assert report["recommended"]["executable"] == str(gpu_bin)
    assert report["recommended"]["gpu"] == "CUDA"
    assert len(report["environments"]) == 2
    text = format_environment_diagnostic_report(report)
    assert "Recommended:" in text
    assert "2026.3" in text


def test_probe_missing_gmx_produces_diagnostics_and_recommendations(tmp_path, monkeypatch):
    monkeypatch.setenv("GMX_EXE", str(tmp_path / "nonexistent" / "gmx"))
    with mock.patch("core.env_diagnostics._candidate_native_executables", return_value=[]), \
         mock.patch("core.env_diagnostics.sys.platform", "linux"):
        report = probe_gromacs_environments(app_root=tmp_path, include_wsl=False)

    assert report["recommended"] is None
    assert any("GMX_EXE" in d for d in report["diagnostics"])
    assert len(report["recommendations"]) >= 1
    rendered = format_environment_diagnostic_report(report)
    assert "no runnable gmx" in rendered

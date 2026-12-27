#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""兼容入口：代码已按职责拆分至 gui/ 包。

保留此文件以兼容旧启动脚本与 PyInstaller 打包配置，
新代码请使用 gromacs-gui CLI 或从 gromacs_gui / gui 包导入。
"""

import multiprocessing
import sys

from gui.app import run_main
from gui.app_context import (
    GMX_EXE,
    VERSION_CONFIG,
    _IS_FROZEN,
    _find_bundled_gmx,
    _get_app_root,
    detect_all_gpus,
    detect_cpu_cores,
    detect_cpu_info,
    detect_gpu_info,
    detect_total_memory_gb,
    get_gromacs_version_info,
    get_performance_recommendations,
    get_version_config,
    scan_gromacs_versions,
)
from gui.dialogs.custom_template import CustomTemplateDialog
from gui.dialogs.error_diagnosis import ErrorDiagnoser, ErrorDiagnosisDialog
from gui.dialogs.help_dialog import HelpDialog
from gui.dialogs.mdp_editor import MdpEditorDialog
from gui.dialogs.simulation_monitor import SimulationMonitorDialog
from gui.embedded_scripts import DELETE_ADDITIVE_SCRIPT, DELETE_SOLVENT_SCRIPT
from gui.main_window import GromacsGUI
from gui.widgets.curve_widget import CurveWidget
from gui.workers.data_extractor import DataExtractorThread
from gui.workers.gromacs_worker import GromacsWorker

__all__ = [
    "CurveWidget",
    "CustomTemplateDialog",
    "DELETE_ADDITIVE_SCRIPT",
    "DELETE_SOLVENT_SCRIPT",
    "DataExtractorThread",
    "ErrorDiagnoser",
    "ErrorDiagnosisDialog",
    "GMX_EXE",
    "GromacsGUI",
    "GromacsWorker",
    "HelpDialog",
    "MdpEditorDialog",
    "SimulationMonitorDialog",
    "VERSION_CONFIG",
    "_IS_FROZEN",
    "_find_bundled_gmx",
    "_get_app_root",
    "detect_all_gpus",
    "detect_cpu_cores",
    "detect_cpu_info",
    "detect_gpu_info",
    "detect_total_memory_gb",
    "get_gromacs_version_info",
    "get_performance_recommendations",
    "get_version_config",
    "run_main",
    "scan_gromacs_versions",
]

if __name__ == "__main__":
    multiprocessing.freeze_support()
    sys.exit(run_main() or 0)

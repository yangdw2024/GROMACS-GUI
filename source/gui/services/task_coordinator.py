# -*- coding: utf-8 -*-
"""
任务协调与安全校验服务 (TaskCoordinator)
负责运行前全局预检、GromacsWorker 异步任务调度、运行状态锁定、
完成/失败回调、grompp 编译警告提取高亮、后置物理一致性检查与错误诊断弹窗。
"""

import glob
import os
import time
from typing import List

from gui.qt_compat import exec_dialog
from gui.qt_compat import QTimer
from gui.qt_compat import QMessageBox

from gui.dialogs.error_diagnosis import ErrorDiagnosisDialog
from gui.i18n import tr
from gui.workers.gromacs_worker import GromacsWorker
from simulation.engine_adapter import (
    ENGINE_DYNAMOL,
    TelemetryStreamTailer,
    validate_dynamol_executable_path,
)
from simulation.validation import extract_grompp_warnings, validate_md_log


class TaskCoordinator:
    """协调外部 GROMACS / 脚本任务的完整生命周期。"""

    def __init__(self, gui):
        self._gui = gui
        self._task_started_at = 0.0
        self._active_step_name = ""
        self._telemetry_tailer = None
        self._heartbeat_timer = QTimer(gui)
        self._heartbeat_timer.setInterval(1000)
        self._heartbeat_timer.timeout.connect(self._update_heartbeat)

    def _update_heartbeat(self) -> None:
        gui = self._gui
        if not gui.worker or not gui.worker.isRunning():
            self._heartbeat_timer.stop()
            return
        elapsed = max(0, int(time.monotonic() - self._task_started_at))
        stage = self._active_step_name or tr("tc_stage_running")
        idx = getattr(gui.worker, "current_cmd_index", 0) + 1
        total = max(1, len(getattr(gui.worker, "cmd_list", []) or []))
        msg = tr("tc_heartbeat_msg").format(stage=stage, idx=idx, total=total, elapsed=elapsed)
        if self._telemetry_tailer is not None:
            self._telemetry_tailer.poll_new_samples()
            if self._telemetry_tailer.latest is not None:
                msg += f" · {self._telemetry_tailer.latest.format_compact()}"
        gui.statusBar().showMessage(msg)

    def global_pre_check(self, check_type: str = "run") -> bool:
        """全局前置预检：在关键操作前检查所有风险项。"""
        gui = self._gui
        issues = []

        if check_type in ("run", "startup"):
            backend = gui.get_engine_backend() if hasattr(gui, "get_engine_backend") else "gromacs"
            if backend == ENGINE_DYNAMOL and check_type == "run":
                dyn_path = gui.get_dynamol_path() if hasattr(gui, "get_dynamol_path") else ""
                ok_dyn, dyn_msg = validate_dynamol_executable_path(dyn_path, work_dir=gui._get_work_dir() or None)
                if not ok_dyn:
                    issues.append(dyn_msg)
            else:
                gmx_path = gui.gmx_path
                if not gmx_path or not os.path.isfile(gmx_path):
                    issues.append(tr("tc_pre_gmx_missing").format(path=gmx_path))
                elif os.path.getsize(gmx_path) < 1024:
                    issues.append(tr("tc_pre_gmx_small").format(path=gmx_path))

            if check_type == "run":
                work_dir = gui._get_work_dir()
                if work_dir and os.path.isdir(work_dir):
                    test_file = os.path.join(work_dir, ".gromacs_gui_write_test")
                    try:
                        with open(test_file, "w") as f:
                            f.write("test")
                        os.remove(test_file)
                    except (PermissionError, OSError):
                        issues.append(tr("tc_pre_wd_unwritable").format(wd=work_dir))
                elif work_dir:
                    issues.append(tr("tc_pre_wd_missing").format(wd=work_dir))

        if check_type == "run":
            mem_limit_enabled = (not hasattr(gui, "cfg_mem_limit")) or gui.cfg_mem_limit.isChecked()
            if mem_limit_enabled:
                mem_limit = gui.cfg_mem_value.value()
                if mem_limit < 0.5:
                    issues.append(tr("tc_pre_mem_low").format(mem=mem_limit))
                sys_mem = float(getattr(gui, "sys_memory_gb", 0) or 0)
                if sys_mem > 0 and mem_limit > sys_mem:
                    issues.append(tr("tc_pre_mem_high").format(mem=mem_limit, sys_mem=gui.sys_memory_gb))

            nt = gui.cfg_nt.value()
            if nt < 1:
                issues.append(tr("tc_pre_nt_low").format(nt=nt))

            version_name = gui.ver_combo.currentText()
            if version_name in gui.sys_gmx_versions:
                meta = gui.sys_gmx_versions[version_name]
                if not meta.valid:
                    detail = getattr(meta, "validity_detail", "") or tr("tc_pre_unknown_reason")
                    issues.append(tr("tc_pre_ver_invalid").format(ver=version_name, detail=detail))

        if check_type == "version":
            gmx_path = gui.gmx_path
            if gmx_path and os.path.isfile(gmx_path) and os.path.getsize(gmx_path) < 1024:
                issues.append(tr("tc_pre_target_gmx_small").format(path=gmx_path))

        if issues:
            if check_type == "startup":
                gui.add_log(tr("tc_startup_hint").format(count=len(issues)), "warning")
                for issue in issues:
                    gui.add_log(f"  - {issue}", "warning")
                return True
            msg = tr("tc_pre_dialog_header")
            for i, issue in enumerate(issues, 1):
                msg += f"{i}. {issue}\n"
            msg += tr("tc_pre_dialog_footer")
            gui.add_log(tr("tc_pre_blocked_log").format(check_type=check_type, count=len(issues)), "error")
            QMessageBox.warning(gui, tr("tc_pre_dialog_title"), msg)
            return False

        return True

    def get_mdrun_extra(self, is_em: bool = False) -> List[str]:
        """构建 mdrun 额外参数列表 (-nt, -nb gpu 等)。"""
        gui = self._gui
        nt = gui.cfg_nt.value()
        extra = ["-nt", str(nt), "-pin", "on"]
        # 单 rank (-ntmpi 1) 下 -dlb yes 无效，仅在显式多 rank 时启用
        if not is_em and hasattr(gui, "md_engine") and "mpi" in gui.md_engine.currentText().lower():
            extra += ["-dlb", "yes"]

        if gui.cfg_gpu.isChecked() and gui.cfg_gpu.isEnabled():
            gpu_id = gui.cfg_gpu_id.currentData()
            if gpu_id is not None:
                extra += ["-gpu_id", str(gpu_id)]
            if is_em:
                if gui.cfg_gpu_auto.isChecked():
                    extra += ["-nb", "gpu", "-pme", "cpu"]
                else:
                    extra += ["-nb", "gpu", "-pme", "cpu", "-bonded", "gpu", "-update", "cpu"]
            else:
                extra += ["-nb", "gpu", "-pme", "gpu", "-bonded", "gpu", "-update", "gpu"]
        else:
            extra += ["-nb", "cpu", "-pme", "cpu", "-bonded", "cpu", "-update", "cpu"]

        return extra

    def set_running_state(self, running: bool) -> None:
        """同步锁定或解锁全局与七大页面中的运行控件。"""
        gui = self._gui
        gui.run_all_btn.setEnabled(not running)
        gui.stop_btn.setEnabled(running)
        gui.progress_bar.setVisible(running)
        if running:
            gui.progress_bar.setValue(0)
        gui.ver_combo.setEnabled(not running)
        gui.cfg_nt.setEnabled(not running)
        gui.cfg_mem_limit.setEnabled(not running)
        gui.cfg_mem_value.setEnabled(not running and gui.cfg_mem_limit.isChecked())
        gui.cfg_gpu.setEnabled(not running and bool((gui.sys_gpu_info or {}).get("available", False)))
        gui.cfg_gpu_auto.setEnabled(not running)
        for widgets in gui.md_step_btns.values():
            widgets["run_btn"].setEnabled(not running)
        if hasattr(gui, "md_tab"):
            gui.md_tab.set_running_state(running)
        for widgets in gui.analysis_widgets.values():
            widgets["run_btn"].setEnabled(not running)
        for widgets in gui.traj_widgets.values():
            widgets["run_btn"].setEnabled(not running)
        if hasattr(gui, "prep_run_btn"):
            gui.prep_run_btn.setEnabled(not running)
        if hasattr(gui, "traj_tab"):
            gui.traj_tab.set_running_state(running)
        for widgets in gui.struc_widgets.values():
            widgets["run_btn"].setEnabled(not running)
        if hasattr(gui, "struc_tab"):
            gui.struc_tab.set_running_state(running)
        gui.mmpbsa_run_btn.setEnabled(not running)
        if hasattr(gui, "mmpbsa_tab"):
            gui.mmpbsa_tab.set_running_state(running)
        gui.umb_run_btn.setEnabled(not running)
        gui.wham_run_btn.setEnabled(not running)
        gui.meta_run_btn.setEnabled(not running)
        gui.meta_gen_btn.setEnabled(not running)
        gui.abf_gen_btn.setEnabled(not running)
        if hasattr(gui, "advanced_tab"):
            gui.advanced_tab.set_running_state(running)
        if hasattr(gui, "analysis_tab"):
            gui.analysis_tab.set_running_state(running)
        gui.statusBar().showMessage(tr("tc_status_running") if running else tr("tc_status_ready"))

    def run_command(self, cmd, work_dir, step_name="", stdin_input=None) -> None:
        """执行外部命令列表。"""
        gui = self._gui
        if not gui.global_pre_check("run"):
            return

        try:
            if gui.worker and gui.worker.isRunning():
                gui.add_log(tr("tc_warn_already_running"), "warning")
                return

            gui.add_log(f"{'='*60}", "cmd")
            if step_name:
                gui.add_log(tr("tc_log_start_step").format(step=step_name), "cmd")
            gui.add_log(tr("tc_log_workdir").format(wd=work_dir), "cmd")
            gui.add_log(f"{'='*60}", "cmd")

            gui._recent_errors.clear()
            gui._last_diagnoses = []
            gui._last_grompp_warnings = []
            if isinstance(cmd, list):
                if len(cmd) > 0 and isinstance(cmd[0], list):
                    gui._current_command = " | ".join(" ".join(c) for c in cmd)
                else:
                    gui._current_command = " ".join(str(c) for c in cmd)
            else:
                gui._current_command = str(cmd)

            mem_limit_gb = None
            if gui.cfg_mem_limit.isChecked():
                mem_limit_gb = gui.cfg_mem_value.value()

            env = None
            if not (gui.sys_gpu_info or {}).get("available", False):
                env = os.environ.copy()
                env["GMX_DISABLE_GPU_DETECTION"] = "1"
                env["CUDA_VISIBLE_DEVICES"] = ""
                gui.add_log(tr("tc_log_cpu_compat"), "info")

            gui.worker = GromacsWorker(
                cmd, work_dir, step_name=step_name, env=env,
                mem_limit_gb=mem_limit_gb, stdin_input=stdin_input,
            )
            gui.worker.log_signal.connect(gui.add_log)
            gui.worker.progress_signal.connect(gui.progress_bar.setValue)
            gui.worker.finished_signal.connect(gui.on_finished)
            gui.worker.step_finished_signal.connect(gui.on_step_finished)
            self._task_started_at = time.monotonic()
            self._active_step_name = step_name or tr("tc_default_task_name")
            self._telemetry_tailer = (
                TelemetryStreamTailer(os.path.join(work_dir, "outputs", "telemetry.jsonl"))
                if work_dir
                else None
            )
            self._heartbeat_timer.start()
            gui._set_running_state(True)
            if hasattr(gui, 'viewport_dock'):
                gui.viewport_dock.watcher.start_watching(work_dir)
            gui.worker.start()
        except Exception as e:
            self._heartbeat_timer.stop()
            self._telemetry_tailer = None
            self._active_step_name = ""
            gui.add_log(tr("tc_err_start_cmd").format(err=str(e)), "error")
            gui._set_running_state(False)

    def on_step_finished(self, step_name: str, success: bool) -> None:
        gui = self._gui
        if success:
            gui.add_log(tr("tc_step_done").format(step=step_name), "success")
            if hasattr(gui, 'viewport_dock') and gui.viewport_dock.isVisible():
                gui.viewport_dock.refresh_from_workdir()
        else:
            gui.add_log(tr("tc_step_failed").format(step=step_name), "error")

    def on_finished(self, success: bool) -> None:
        gui = self._gui
        self._heartbeat_timer.stop()
        self._telemetry_tailer = None
        self._active_step_name = ""
        if hasattr(gui, 'viewport_dock'):
            gui.viewport_dock.watcher.stop_watching()
            if gui.viewport_dock.isVisible():
                gui.viewport_dock.refresh_from_workdir()
        gui.add_log(f"{'='*60}", "cmd")
        outcome = getattr(gui.worker, "outcome_status", "success" if success else "failed")
        if success and outcome == "success":
            gui.add_log(tr("tc_task_success"), "success")
            try:
                worker_wd = getattr(gui.worker, "work_dir", "") or ""
                fallback_wd = gui.path_edit.text().strip() if hasattr(gui, "path_edit") else ""
                wd = worker_wd or fallback_wd
                if wd and os.path.isdir(wd) and "mdrun" in getattr(gui, "_current_command", ""):
                    logs = sorted(glob.glob(os.path.join(wd, "*.log")), key=os.path.getmtime, reverse=True)
                    if logs:
                        vres = validate_md_log(logs[0])
                        for issue in vres.issues:
                            lvl = "error" if issue.severity == "BLOCKED" else "warning"
                            gui.add_log(tr("tc_phys_check").format(msg=issue.message), lvl)
            except Exception:
                pass
        elif outcome == "stopped":
            gui.add_log(tr("tc_task_stopped"), "warning")
        elif outcome == "unknown":
            gui.add_log(tr("tc_task_unknown"), "error")
        else:
            gui.add_log(tr("tc_task_failed"), "error")
            try:
                cmd_text = getattr(gui, "_current_command", "") or ""
                last_cmd = getattr(gui.worker, "last_cmd", "") or ""
                if "grompp" in cmd_text or "grompp" in last_cmd:
                    output_lines = getattr(gui.worker, "output_lines", []) or []
                    captured_warnings = extract_grompp_warnings("\n".join(output_lines))
                    if captured_warnings:
                        gui._last_grompp_warnings = captured_warnings
                        gui.add_log("=" * 60, "warning")
                        gui.add_log(tr("tc_grompp_warn_banner"), "warning")
                        for w_txt in captured_warnings:
                            gui.add_log(w_txt, "warning")
                        gui.add_log(tr("tc_grompp_warn_tip"), "warning")
                        gui.add_log("=" * 60, "warning")
            except Exception:
                pass
            self.run_error_diagnosis()
        gui.add_log(f"{'='*60}", "cmd")
        gui._set_running_state(False)
        gui.worker = None

    def run_error_diagnosis(self) -> None:
        gui = self._gui
        if not gui._recent_errors:
            return

        all_error_text = "\n".join(gui._recent_errors)
        gui._last_diagnoses = gui._error_diagnoser.diagnose(all_error_text, gui._current_command)

        if gui._last_diagnoses:
            gui.add_log("", "diagnosis")
            gui.add_log("=" * 60, "diagnosis")
            gui.add_log(tr("diag_log_banner"), "diagnosis")
            gui.add_log("=" * 60, "diagnosis")

            for diag in gui._last_diagnoses:
                if diag["severity"] == "high":
                    severity_icon = "🔴"
                elif diag["severity"] == "medium":
                    severity_icon = "🟠"
                else:
                    severity_icon = "🟡"

                gui.add_log("", "diagnosis")
                gui.add_log(
                    tr("diag_log_type").format(
                        icon=severity_icon, error_type=diag["error_type"]
                    ),
                    "diagnosis",
                )
                gui.add_log(
                    tr("diag_log_desc").format(desc=diag["description"]),
                    "diagnosis",
                )
                gui.add_log(tr("diag_log_suggestions"), "diagnosis")
                for i, suggestion in enumerate(diag["suggestions"]):
                    gui.add_log(f"      {i + 1}. {suggestion}", "info")

            gui.add_log("=" * 60, "diagnosis")
            gui.add_log(tr("diag_log_hint"), "diagnosis")
            gui.add_log("=" * 60, "diagnosis")

            self.show_diagnosis_dialog()

    def show_diagnosis_dialog(self) -> None:
        gui = self._gui
        if gui._last_diagnoses:
            dlg = ErrorDiagnosisDialog(gui, gui._last_diagnoses)
            exec_dialog(dlg)

    def show_error_diagnosis(self) -> None:
        gui = self._gui
        if not gui._last_diagnoses:
            if gui._recent_errors:
                all_error_text = "\n".join(gui._recent_errors)
                gui._last_diagnoses = gui._error_diagnoser.diagnose(all_error_text, gui._current_command)
            if not gui._last_diagnoses:
                QMessageBox.information(
                    gui, tr("diag_no_errors_title"), tr("diag_no_errors_msg")
                )
                return
        self.show_diagnosis_dialog()

    def stop_run(self) -> None:
        gui = self._gui
        if gui.worker and gui.worker.isRunning():
            gui.add_log(tr("tc_stopping"), "warning")
            gui.worker.stop()
        else:
            gui.add_log(tr("tc_no_running_task"), "info")

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GROMACS 命令执行线程（GromacsWorker）
"""

import math
import shlex
import subprocess
import sys
import time

from gui.i18n import tr
from gui.qt_compat import pyqtSignal, QThread

from core.io_safety import kill_process_tree


# =============================================================================
# 工作线程：用于执行 GROMACS 命令
# =============================================================================
class GromacsWorker(QThread):
    log_signal = pyqtSignal(str, str)
    progress_signal = pyqtSignal(int)
    finished_signal = pyqtSignal(bool)
    step_finished_signal = pyqtSignal(str, bool)

    def __init__(self, cmd_list, work_dir, step_name="", env=None, mem_limit_gb=None, stdin_input=None):
        super().__init__()
        self.cmd_list = cmd_list if isinstance(cmd_list, list) else [cmd_list]
        self.work_dir = work_dir
        self.step_name = step_name
        self.env = env
        self.mem_limit_gb = mem_limit_gb
        # 修复：支持通过stdin为交互式命令（如 gmx energy/rms/rmsf/gyrate/msd/distance/angle）提供输入
        # 传入 None 时不启用 PIPE，避免部分进程因管道关闭而崩溃
        self.stdin_input = stdin_input
        self.process = None
        self._is_running = True
        self.stopped_by_user = False
        self.outcome_status = "unknown"
        self.current_cmd_index = 0
        self.last_cmd = ""
        self.output_lines = []
        self._job_handle = None
        self._started_at = 0.0

    def run(self):
        self._started_at = time.monotonic()
        if not self.cmd_list:
            self.outcome_status = "failed"
            self.log_signal.emit(tr("worker_empty_cmd_list"), "error")
            self._close_job()
            self.finished_signal.emit(False)
            return
        total = len(self.cmd_list)
        overall_success = True
        for idx, cmd in enumerate(self.cmd_list):
            if not self._is_running:
                overall_success = False
                break
            self.current_cmd_index = idx
            self.progress_signal.emit(int(round(idx * 100.0 / total)))
            success = self._run_single(cmd)
            if self.step_name:
                self.step_finished_signal.emit(self.step_name, success and self._is_running)
            if not success or not self._is_running:
                overall_success = False
                break
            self.progress_signal.emit(int(round((idx + 1) * 100.0 / total)))
        if self.stopped_by_user:
            self.outcome_status = "stopped"
            overall_success = False
        elif overall_success:
            self.outcome_status = "success"
            self.progress_signal.emit(100)
        elif self.outcome_status == "unknown":
            self.outcome_status = "failed"
        self._close_job()
        self.finished_signal.emit(overall_success)

    def _validated_mem_limit_bytes(self):
        if self.mem_limit_gb is None:
            return None
        try:
            gb = float(self.mem_limit_gb)
        except (TypeError, ValueError):
            return None
        if not math.isfinite(gb) or gb <= 0:
            return None
        limit_bytes = int(gb * (1024 ** 3))
        return limit_bytes if limit_bytes > 0 else None

    def _build_posix_mem_limit_preexec(self):
        if sys.platform.startswith("win"):
            return None
        limit_bytes = self._validated_mem_limit_bytes()
        if limit_bytes is None:
            return None
        try:
            import resource

            def _apply_rlimit():
                try:
                    _soft, hard = resource.getrlimit(resource.RLIMIT_AS)
                    cap = limit_bytes if hard in (-1, resource.RLIM_INFINITY) else min(limit_bytes, hard)
                    resource.setrlimit(resource.RLIMIT_AS, (cap, hard))
                except Exception:
                    pass

            return _apply_rlimit
        except Exception:
            return None

    def _create_job_with_mem_limit(self):
        if not sys.platform.startswith("win"):
            return None
        mem_bytes = self._validated_mem_limit_bytes()
        if mem_bytes is None:
            return None
        try:
            import ctypes

            kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)

            JobObjectExtendedLimitInformation = 9

            class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
                _fields_ = [
                    ("PerProcessUserTimeLimit", ctypes.c_int64),
                    ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", ctypes.c_uint32),
                    ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t),
                    ("ActiveProcessLimit", ctypes.c_uint32),
                    ("Affinity", ctypes.c_size_t),
                    ("PriorityClass", ctypes.c_uint32),
                    ("SchedulingClass", ctypes.c_uint32),
                ]

            class IO_COUNTERS(ctypes.Structure):
                _fields_ = [
                    ("ReadOperationCount", ctypes.c_uint64),
                    ("WriteOperationCount", ctypes.c_uint64),
                    ("OtherOperationCount", ctypes.c_uint64),
                    ("ReadTransferCount", ctypes.c_uint64),
                    ("WriteTransferCount", ctypes.c_uint64),
                    ("OtherTransferCount", ctypes.c_uint64),
                ]

            class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
                _fields_ = [
                    ("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION),
                    ("IoInfo", IO_COUNTERS),
                    ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t),
                    ("PeakJobMemoryUsed", ctypes.c_size_t),
                ]

            JOB_OBJECT_LIMIT_PROCESS_MEMORY = 0x00000100

            job_handle = kernel32.CreateJobObjectW(None, None)
            if not job_handle:
                return None

            # mem_bytes already validated above
            info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
            info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_PROCESS_MEMORY
            info.ProcessMemoryLimit = mem_bytes

            result = kernel32.SetInformationJobObject(
                job_handle,
                JobObjectExtendedLimitInformation,
                ctypes.byref(info),
                ctypes.sizeof(info)
            )
            if not result:
                kernel32.CloseHandle(job_handle)
                return None

            return job_handle
        except Exception:
            return None

    def _assign_process_to_job(self, pid):
        if self._job_handle is None or pid is None:
            return False
        try:
            import ctypes
            kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
            process_handle = kernel32.OpenProcess(0x1F0FFF, False, pid)
            if not process_handle:
                return False
            result = kernel32.AssignProcessToJobObject(self._job_handle, process_handle)
            kernel32.CloseHandle(process_handle)
            return bool(result)
        except Exception:
            return False

    def _close_job(self):
        if self._job_handle is not None:
            try:
                import ctypes
                kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
                kernel32.CloseHandle(self._job_handle)
            except Exception:
                pass
            self._job_handle = None

    def _run_single(self, cmd):
        if isinstance(cmd, list):
            cmd = [str(x) for x in cmd if str(x)]
            cmd_str = " ".join(cmd)
        else:
            cmd_str = str(cmd or "").strip()
            cmd = shlex.split(cmd_str, posix=(not sys.platform.startswith("win"))) if cmd_str else []

        if not cmd:
            self.outcome_status = "failed"
            self.log_signal.emit(tr("worker_empty_cmd"), "error")
            return False

        self.last_cmd = cmd_str
        self.log_signal.emit(f"[CMD] {cmd_str}", "info")

        if self._job_handle is None and self.mem_limit_gb is not None and sys.platform.startswith("win"):
            self._job_handle = self._create_job_with_mem_limit()
            if self._job_handle:
                self.log_signal.emit(tr("worker_mem_limit_win").format(gb=self.mem_limit_gb), "info")

        # 修复：根据是否提供stdin_input决定stdin参数
        # - 提供了stdin_input：使用PIPE并在启动后写入
        # - 未提供(stdin_input is None)：使用DEVNULL/None，避免某些命令因stdin关闭而退出
        stdin_kw = None
        if self.stdin_input is not None:
            stdin_kw = subprocess.PIPE

        try:
            if sys.platform.startswith("win"):
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                self.process = subprocess.Popen(
                    cmd,
                    cwd=self.work_dir,
                    stdin=stdin_kw,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding='utf-8',
                    errors='replace',
                    bufsize=1,
                    env=self.env,
                    startupinfo=startupinfo,
                    shell=False
                )
                if self._job_handle:
                    self._assign_process_to_job(self.process.pid)
            else:
                posix_preexec = self._build_posix_mem_limit_preexec()
                if posix_preexec is not None:
                    self.log_signal.emit(tr("worker_mem_limit_posix").format(gb=self.mem_limit_gb), "info")
                self.process = subprocess.Popen(
                    cmd,
                    cwd=self.work_dir,
                    stdin=stdin_kw,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding='utf-8',
                    errors='replace',
                    bufsize=1,
                    env=self.env,
                    preexec_fn=posix_preexec,
                    shell=False
                )

            # 修复：如果需要stdin输入，立即写入并关闭stdin
            # 必须在process启动后立即写入，避免命令在等待stdin时阻塞
            if self.stdin_input is not None and self.process.stdin is not None:
                try:
                    self.process.stdin.write(self.stdin_input)
                    self.process.stdin.flush()
                except Exception as e:
                    self.log_signal.emit(tr("worker_stdin_warn").format(err=str(e)), "warning")
                finally:
                    try:
                        self.process.stdin.close()
                    except Exception:
                        pass

            while self._is_running and self.process.poll() is None:
                line = self.process.stdout.readline()
                if line:
                    self._emit_line(line)

            if self.process.stdout:
                for line in self.process.stdout:
                    self._emit_line(line)

            try:
                return_code = self.process.wait(timeout=5)
            except Exception:
                return_code = self.process.poll()

            if not self._is_running or self.stopped_by_user:
                self.outcome_status = "stopped"
                self.log_signal.emit(tr("worker_stopped"), "warning")
                return False
            if return_code is None:
                self.outcome_status = "unknown"
                self.log_signal.emit(tr("worker_rc_unknown"), "error")
                return False
            if return_code == 0:
                self.log_signal.emit(tr("worker_ok"), "success")
                return True
            else:
                self.outcome_status = "failed"
                self.log_signal.emit(tr("worker_failed").format(rc=return_code), "error")
                return False

        except Exception as e:
            self.outcome_status = "failed"
            self.log_signal.emit(tr("worker_exception").format(err=str(e)), "error")
            return False
        finally:
            proc = self.process
            self.process = None
            if proc is not None and getattr(proc, "stdout", None) is not None:
                try:
                    proc.stdout.close()
                except Exception:
                    pass

    def _emit_line(self, line):
        line = line.rstrip("\n\r")
        if not line:
            return
        self.output_lines.append(line)
        if len(self.output_lines) > 2500:
            del self.output_lines[:-2000]
        low = line.lower()
        if any(x in low for x in ["error", "fatal", "failed", "cannot", "unable", "segmentation"]):
            level = "error"
        elif any(x in low for x in ["warning", "warn", "attention", "note:"]):
            level = "warning"
        elif any(x in low for x in ["success", "finished", "completed", "done", "congratulations"]):
            level = "success"
        else:
            level = "info"
        self.log_signal.emit(line, level)

    def stop(self):
        self._is_running = False
        self.stopped_by_user = True
        proc = self.process
        if proc is not None:
            try:
                # 优先尝试优雅终止，给GROMACS写入CPT检查点的时间
                proc.terminate()
                proc.wait(timeout=10)
            except Exception:
                kill_process_tree(proc)

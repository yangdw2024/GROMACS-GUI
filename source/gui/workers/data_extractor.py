#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据提取线程（DataExtractorThread）
"""

import math
import os
import re
import subprocess
import sys
import time

from gui.i18n import tr
from gui.qt_compat import pyqtSignal, QThread

from core.io_safety import kill_process_tree, read_text_file_safe

_XVG_LEGEND_RE = re.compile(r'^@\s*s(\d+)\s+legend\s+"([^"]+)"')


# =============================================================================
# 数据提取线程
# =============================================================================
class DataExtractorThread(QThread):
    data_signal = pyqtSignal(dict)
    error_signal = pyqtSignal(str)
    log_signal = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._edr_path = ""
        self._work_dir = ""
        self._interval = 5
        self._running = False
        self._last_time = -1.0
        self._energy_items = ["Temperature", "Pressure", "Potential", "Total-Energy"]
        self._gmx_exe = ""

    def set_gmx_exe(self, gmx_exe):
        self._gmx_exe = gmx_exe

    def set_edr_path(self, path, work_dir=""):
        self._edr_path = path
        self._work_dir = work_dir

    def set_interval(self, seconds):
        self._interval = max(1, int(seconds))

    def stop(self):
        self._running = False

    def reset(self):
        self._last_time = -1.0

    def run(self):
        self._running = True
        self._last_time = -1.0
        self.log_signal.emit(tr("mon_ext_started"))

        while self._running:
            try:
                if not self._edr_path or not os.path.isfile(self._edr_path):
                    self.error_signal.emit(tr("mon_ext_edr_missing").format(path=self._edr_path))
                    self._sleep_interval()
                    continue

                data = self._extract_data()
                if data and data.get("time"):
                    self.data_signal.emit(data)

            except Exception as e:
                self.error_signal.emit(tr("mon_ext_loop_error").format(err=str(e)))

            self._sleep_interval()

        self.log_signal.emit(tr("mon_ext_stopped"))

    def _sleep_interval(self):
        for _ in range(self._interval * 10):
            if not self._running:
                break
            self.msleep(100)

    def _extract_data(self):
        import tempfile

        work_dir = self._work_dir if self._work_dir else os.path.dirname(self._edr_path)
        if not work_dir:
            work_dir = os.getcwd()

        xvg_dir = work_dir if os.path.isdir(work_dir) else tempfile.gettempdir()
        xvg_path = os.path.join(xvg_dir, f".sim_monitor_{int(time.time() * 1000)}.xvg")
        process = None

        try:
            if not self._gmx_exe or not os.path.isfile(self._gmx_exe):
                raise Exception(tr("mon_ext_gmx_invalid").format(path=self._gmx_exe))

            input_str = "\n".join(self._energy_items) + "\n0\n"

            cmd = [self._gmx_exe, "energy", "-f", self._edr_path, "-o", xvg_path]

            env = os.environ.copy()
            gmx_bin_dir = os.path.dirname(os.path.abspath(self._gmx_exe))
            if gmx_bin_dir:
                env["PATH"] = gmx_bin_dir + os.pathsep + env.get("PATH", "")

            popen_kwargs = {
                "cwd": work_dir,
                "env": env,
                "stdin": subprocess.PIPE,
                "stdout": subprocess.PIPE,
                "stderr": subprocess.STDOUT,
                "text": True,
                "encoding": "utf-8",
                "errors": "replace",
                "shell": False,
            }
            if sys.platform.startswith("win"):
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                popen_kwargs["startupinfo"] = startupinfo

            process = subprocess.Popen(cmd, **popen_kwargs)

            stdout, _ = process.communicate(input=input_str, timeout=30)

            if process.returncode != 0:
                raise Exception(
                    tr("mon_ext_cmd_failed").format(rc=process.returncode, out=stdout[-500:])
                )

            if not os.path.isfile(xvg_path):
                raise Exception(tr("mon_ext_no_xvg"))

            result = self._parse_xvg(xvg_path)
            return result

        except subprocess.TimeoutExpired:
            if process:
                kill_process_tree(process)
            raise Exception(tr("mon_ext_timeout"))
        except Exception as e:
            raise Exception(tr("mon_ext_failed").format(err=str(e)))
        finally:
            if process is not None and process.poll() is None:
                try:
                    kill_process_tree(process)
                except Exception:
                    pass
            if os.path.isfile(xvg_path):
                try:
                    os.remove(xvg_path)
                except Exception:
                    pass

    def _parse_xvg(self, xvg_path):
        canonical_keys = [item.replace("-", " ") for item in self._energy_items]
        key_lookup = {k.lower(): k for k in canonical_keys}
        result = {"time": []}
        for key in canonical_keys:
            result[key] = []

        content = read_text_file_safe(xvg_path)
        lines = content.splitlines()

        # Map @ sN legend "..." headers so EDR term order cannot scramble columns
        legend_map = {}
        for raw_line in lines:
            line = raw_line.strip()
            if not line.startswith("@"):
                continue
            m = _XVG_LEGEND_RE.match(line)
            if m:
                col_idx = int(m.group(1))
                norm_name = m.group(2).strip().replace("-", " ").lower()
                if norm_name in key_lookup:
                    legend_map[col_idx] = key_lookup[norm_name]

        col_pairs = (
            sorted(legend_map.items())
            if legend_map
            else list(enumerate(canonical_keys))
        )
        min_cols = max((idx for idx, _ in col_pairs), default=-1) + 2

        for raw_line in lines:
            line = raw_line.strip()
            if not line or line.startswith("#") or line.startswith("@"):
                continue

            parts = line.split()
            if len(parts) < min_cols:
                continue

            try:
                t = float(parts[0])
                if not math.isfinite(t) or t <= self._last_time:
                    continue

                row_vals = [(key, float(parts[col_idx + 1])) for col_idx, key in col_pairs]
                if not all(math.isfinite(val) for _, val in row_vals):
                    continue
                result["time"].append(t)
                for key, val in row_vals:
                    result[key].append(val)

            except (ValueError, IndexError):
                continue

        if result["time"]:
            self._last_time = result["time"][-1]
            self.log_signal.emit(
                tr("mon_ext_points").format(count=len(result["time"]), last_time=self._last_time)
            )

        return result

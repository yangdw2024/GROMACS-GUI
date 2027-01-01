# -*- coding: utf-8 -*-
"""GPU diagnostics, cache cleanup, system info logging, and version dialog mixin."""

import os
import shutil
import subprocess
import time
from pathlib import Path

from gui.i18n import get_language, tr
from gui.qt_compat import exec_dialog
from gui.qt_compat import (
    QCheckBox, QDialog, QDialogButtonBox, QHBoxLayout,
    QLabel, QMessageBox,
    QSpinBox, QVBoxLayout
)

from gui.app_context import (
    VERSION_CONFIG, _get_app_root, get_gromacs_version_info,
    get_performance_recommendations
)


_CLEANUP_SKIP_DIRS = frozenset({
    "gromacs", "miniconda3", "dist", "release",
    ".git", ".venv", "venv", "node_modules",
})


def _gromacs_gpu_supported(gpu_value: str) -> bool:
    """Return True when GROMACS --version GPU support string indicates an active GPU backend."""
    val = str(gpu_value or "").strip().lower()
    if not val or val in ("no", "none", "disabled", "false", "否", "未知", "unknown"):
        return False
    return any(tok in val for tok in ("cuda", "sycl", "hip", "opencl", "yes", "enabled"))


def _subprocess_no_window_kwargs(timeout: int = 10) -> dict:
    kw = {
        "capture_output": True,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
        "timeout": timeout,
    }
    if hasattr(subprocess, "CREATE_NO_WINDOW"):
        kw["creationflags"] = subprocess.CREATE_NO_WINDOW
    return kw


class DiagnosticsCleanupMixin:
    def on_gpu_diagnose(self) -> None:
        """GPU 加速五步诊断报告。"""
        gui = self._gui
        gui.add_log("=" * 60, "cmd")
        gui.add_log(tr("gpu_diag_title"), "diagnosis")
        gui.add_log("=" * 60, "cmd")

        issues = []
        warnings = []
        success_items = []

        gui.add_log("", "info")
        gui.add_log(tr("gpu_diag_step1"), "info")
        nvidia_available = False
        try:
            result = subprocess.run(
                ["nvidia-smi", "--query-gpu=index,name,driver_version,memory.total", "--format=csv,noheader"],
                **_subprocess_no_window_kwargs(timeout=10),
            )
            if result.returncode == 0:
                nvidia_available = True
                lines = [line.strip() for line in result.stdout.strip().split("\n") if line.strip()]
                for line in lines:
                    parts = [p.strip() for p in line.split(",")]
                    if len(parts) >= 4:
                        gui.add_log(f"  ✓ GPU {parts[0]}: {parts[1]} ({parts[3]})", "success")
                        gui.add_log(tr("gpu_diag_driver").format(ver=parts[2]), "info")
                success_items.append(tr("gpu_diag_ok_gpu"))
            else:
                gui.add_log(tr("gpu_diag_nvsmi_fail"), "error")
                gui.add_log(tr("gpu_diag_err_detail").format(err=result.stderr.strip()), "error")
                issues.append(tr("gpu_diag_issue_nvsmi"))
        except FileNotFoundError:
            gui.add_log(tr("gpu_diag_nvsmi_missing"), "error")
            gui.add_log(tr("gpu_diag_nvsmi_hint"), "warning")
            issues.append(tr("gpu_diag_issue_driver"))
        except Exception as e:
            gui.add_log(tr("gpu_diag_detect_fail").format(err=str(e)), "error")
            issues.append(tr("gpu_diag_issue_exc").format(err=str(e)))

        gui.add_log("", "info")
        gui.add_log(tr("gpu_diag_step2"), "info")
        try:
            result = subprocess.run(
                ["nvidia-smi", "--query-gpu=compute_cap", "--format=csv,noheader"],
                **_subprocess_no_window_kwargs(timeout=10),
            )
            if result.returncode == 0:
                cc_lines = [line.strip() for line in result.stdout.strip().split("\n") if line.strip()]
                if cc_lines:
                    cc = cc_lines[0]
                    try:
                        cc_val = float(cc)
                    except ValueError:
                        gui.add_log(tr("gpu_diag_warn_cc_na").format(cc=cc), "warning")
                        warnings.append(tr("gpu_diag_warn_cc_fail"))
                    else:
                        gui.add_log(tr("gpu_diag_cc_ok").format(cc=cc), "success")
                        success_items.append(tr("gpu_diag_ok_cc").format(cc=cc))
                        if cc_val < 3.5:
                            warnings.append(tr("gpu_diag_warn_cc_low").format(cc=cc))
        except Exception as e:
            gui.add_log(tr("gpu_diag_cc_fail").format(err=str(e)), "warning")
            warnings.append(tr("gpu_diag_warn_cc_fail"))

        gui.add_log("", "info")
        gui.add_log(tr("gpu_diag_step3"), "info")
        gmx_path = gui.gmx_path
        if os.path.isfile(gmx_path):
            ginfo = get_gromacs_version_info(gmx_path)
            gui.add_log(tr("gpu_diag_gmx_ver").format(ver=ginfo["version"]), "info")
            gui.add_log(tr("gpu_diag_gmx_gpu").format(gpu=ginfo["gpu"]), "info")
            gui.add_log(tr("gpu_diag_gmx_plumed").format(plumed=ginfo["plumed"]), "info")
            if _gromacs_gpu_supported(ginfo["gpu"]):
                gui.add_log(tr("gpu_diag_gmx_gpu_ok"), "success")
                success_items.append(tr("gpu_diag_ok_gmx_gpu"))
            else:
                gui.add_log(tr("gpu_diag_gmx_gpu_no"), "error")
                issues.append(tr("gpu_diag_issue_gmx_gpu"))
                gui.add_log(tr("gpu_diag_gmx_gpu_tip"), "warning")
        else:
            gui.add_log(tr("gpu_diag_gmx_missing").format(path=gmx_path), "error")
            issues.append(tr("gpu_diag_issue_gmx_missing"))

        gui.add_log("", "info")
        gui.add_log(tr("gpu_diag_step4"), "info")
        if os.path.isfile(gmx_path) and nvidia_available:
            gui.add_log(tr("gpu_diag_checking_mdrun"), "info")
            try:
                result = subprocess.run([gmx_path, "mdrun", "-h"], **_subprocess_no_window_kwargs(timeout=15))
                mdrun_help = result.stdout + result.stderr
                gpu_params = [p for p in ["-nb", "-pme", "-gpu_id", "-update", "-bonded"] if p in mdrun_help]
                if gpu_params:
                    gui.add_log(
                        tr("gpu_diag_mdrun_flags_ok").format(flags=", ".join(gpu_params)),
                        "success",
                    )
                    success_items.append(tr("gpu_diag_ok_mdrun_flags"))
                else:
                    gui.add_log(tr("gpu_diag_mdrun_flags_warn"), "warning")
                    warnings.append(tr("gpu_diag_warn_mdrun_flags"))
                if result.returncode == 0:
                    gui.add_log(tr("gpu_diag_mdrun_ok"), "success")
                    success_items.append(tr("gpu_diag_ok_mdrun"))
                else:
                    gui.add_log(tr("gpu_diag_mdrun_rc"), "warning")
            except Exception as e:
                gui.add_log(tr("gpu_diag_mdrun_err").format(err=str(e)), "warning")
                warnings.append(tr("gpu_diag_warn_mdrun_err").format(err=str(e)))
        else:
            gui.add_log(tr("gpu_diag_step4_skip"), "warning")

        gui.add_log("", "info")
        gui.add_log(tr("gpu_diag_step5"), "info")
        gpu_enabled = gui.cfg_gpu.isChecked()
        yes_no = tr("gpu_diag_yes") if gpu_enabled else tr("gpu_diag_no")
        gui.add_log(tr("gpu_diag_cfg_enabled").format(val=yes_no), "info")
        if gpu_enabled:
            gpu_id = gui.cfg_gpu_id.currentData()
            gui.add_log(tr("gpu_diag_cfg_gpu_id").format(gpu_id=gpu_id), "info")
            auto_mode = gui.cfg_gpu_auto.isChecked()
            auto_str = tr("gpu_diag_yes") if auto_mode else tr("gpu_diag_no")
            gui.add_log(tr("gpu_diag_cfg_auto").format(val=auto_str), "info")
            nt = gui.cfg_nt.value()
            gui.add_log(tr("gpu_diag_cfg_nt").format(nt=nt), "info")
            if nvidia_available:
                if nt > 8:
                    warnings.append(tr("gpu_diag_warn_nt_high").format(nt=nt))
                else:
                    success_items.append(tr("gpu_diag_ok_nt").format(nt=nt))
        else:
            gui.add_log(tr("gpu_diag_cfg_disabled"), "warning")
            warnings.append(tr("gpu_diag_warn_disabled"))

        gui.add_log("", "info")
        gui.add_log("=" * 60, "cmd")
        gui.add_log(tr("gpu_diag_summary"), "diagnosis")
        gui.add_log("=" * 60, "cmd")
        if issues:
            gui.add_log(tr("gpu_diag_summary_issues").format(count=len(issues)), "error")
            for i, issue in enumerate(issues, 1):
                gui.add_log(f"    {i}. {issue}", "error")
        if warnings:
            gui.add_log(tr("gpu_diag_summary_warnings").format(count=len(warnings)), "warning")
            for i, warning in enumerate(warnings, 1):
                gui.add_log(f"    {i}. {warning}", "warning")
        if success_items:
            gui.add_log(tr("gpu_diag_summary_ok").format(count=len(success_items)), "success")
            for i, item in enumerate(success_items, 1):
                gui.add_log(f"    {i}. {item}", "success")
        if not issues and not warnings:
            gui.add_log(tr("gpu_diag_all_ok"), "success")
        gui.add_log("=" * 60, "cmd")

    def on_system_cleanup(self) -> None:
        """系统清理：分选项安全清理缓存和过期日志。"""
        gui = self._gui
        dlg = QDialog(gui)
        dlg.setWindowTitle(tr("cleanup_title"))
        dlg.setMinimumWidth(380)
        layout = QVBoxLayout(dlg)

        cb_cache = QCheckBox(tr("cleanup_cb_cache"))
        cb_cache.setChecked(True)
        layout.addWidget(cb_cache)

        cb_logs = QCheckBox(tr("cleanup_cb_logs"))
        cb_logs.setChecked(True)
        layout.addWidget(cb_logs)

        days_layout = QHBoxLayout()
        days_layout.addWidget(QLabel(tr("cleanup_label_days")))
        days_spin = QSpinBox()
        days_spin.setRange(1, 365)
        days_spin.setValue(30)
        days_layout.addWidget(days_spin)
        days_layout.addStretch()
        layout.addLayout(days_layout)

        btn_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btn_box.accepted.connect(dlg.accept)
        btn_box.rejected.connect(dlg.reject)
        layout.addWidget(btn_box)

        if exec_dialog(dlg) != QDialog.Accepted:
            return

        do_cache = cb_cache.isChecked()
        do_logs = cb_logs.isChecked()
        log_days = days_spin.value()
        if not do_cache and not do_logs:
            return

        app_root = _get_app_root()
        cleaned_files = 0
        freed_bytes = 0

        try:
            config_file = app_root / "config" / "app_config.json"
            if config_file.exists():
                backup_path = app_root / "config" / "app_config.json.backup"
                shutil.copy2(str(config_file), str(backup_path))
                gui.add_log(tr("cleanup_backup_ok"), "info")
        except Exception as e:
            msg = tr("cleanup_backup_fail_log").format(err=e)
            gui.add_log(msg, "error")
            QMessageBox.warning(gui, tr("cleanup_fail_title"), msg)
            return

        if do_cache:
            for root, dirs, files in os.walk(str(app_root)):
                dirs[:] = [d for d in dirs if d.lower() not in _CLEANUP_SKIP_DIRS]
                for d in list(dirs):
                    if d == "__pycache__":
                        p = Path(root) / d
                        try:
                            size = sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
                            shutil.rmtree(str(p))
                            cleaned_files += 1
                            freed_bytes += size
                            dirs.remove(d)
                        except Exception:
                            pass
                for f in files:
                    if f.endswith(".pyc"):
                        fp = Path(root) / f
                        try:
                            size = fp.stat().st_size
                            fp.unlink()
                            cleaned_files += 1
                            freed_bytes += size
                        except Exception:
                            pass

            temp_dir = app_root / "temp"
            if temp_dir.exists():
                for pattern in ["*.log", "*.spec", "*_test.exe"]:
                    for f in temp_dir.glob(pattern):
                        try:
                            size = f.stat().st_size
                            f.unlink()
                            cleaned_files += 1
                            freed_bytes += size
                        except Exception:
                            pass

            for residual in ["dl.def", "dl.exp", "dl.lib"]:
                rp = app_root / residual
                if rp.exists():
                    try:
                        size = rp.stat().st_size
                        rp.unlink()
                        cleaned_files += 1
                        freed_bytes += size
                    except Exception:
                        pass

        if do_logs:
            now = time.time()
            log_dir = app_root / "source" / "logs"
            if not log_dir.exists():
                log_dir = app_root / "logs"
            if log_dir.exists():
                for level_prefix in ["info_", "debug_", "warning_", "gromacs_gui_"]:
                    for log_file in log_dir.glob(f"{level_prefix}*.log"):
                        try:
                            if (now - log_file.stat().st_mtime) > log_days * 86400:
                                size = log_file.stat().st_size
                                log_file.unlink()
                                cleaned_files += 1
                                freed_bytes += size
                        except Exception:
                            pass

        freed_mb = round(freed_bytes / (1024 * 1024), 2)
        gui.add_log(tr("cleanup_done_log").format(count=cleaned_files, mb=freed_mb), "info")
        detail_parts = []
        if do_cache:
            detail_parts.append(tr("cleanup_done_cache"))
        if do_logs:
            detail_parts.append(tr("cleanup_done_logs").format(days=log_days))
        sep = "，" if get_language() == "zh" else ", "
        QMessageBox.information(
            gui,
            tr("cleanup_done_title"),
            tr("cleanup_done_body").format(
                count=cleaned_files,
                mb=freed_mb,
                details=sep.join(detail_parts),
            ),
        )

    def log_system_info(self) -> None:
        """启动时在日志中记录系统信息。"""
        gui = self._gui
        unknown = tr("sysinfo_unknown")
        gui.add_log("=" * 60, "cmd")
        gui.add_log(tr("sysinfo_done"), "success")
        gui.add_log(f"  CPU:       {gui.sys_cpu_info['name']}", "info")
        gui.add_log(tr("sysinfo_cpu_cores").format(cores=gui.sys_cpu_cores), "info")
        gui.add_log(tr("sysinfo_memory").format(mem=gui.sys_memory_gb), "info")

        simd_support = gui.sys_cpu_info.get("simd_support", [])
        if simd_support:
            gui.add_log(tr("sysinfo_simd").format(simd=", ".join(simd_support).upper()), "info")
        if gui.sys_cpu_info.get("avx512"):
            gui.add_log(tr("sysinfo_avx512"), "success")
        elif gui.sys_cpu_info.get("avx2"):
            gui.add_log(tr("sysinfo_avx2"), "success")

        all_gpus = gui.sys_gpu_info.get("all_gpus", [])
        if all_gpus:
            gui.add_log(tr("sysinfo_all_gpus"), "info")
            for i, gpu in enumerate(all_gpus):
                gui.add_log(
                    tr("sysinfo_gpu_item").format(
                        idx=i + 1,
                        name=gpu.get("name", unknown),
                        mem=gpu.get("memory", unknown),
                    ),
                    "info",
                )

        if gui.sys_gpu_info["available"]:
            gui.add_log(tr("sysinfo_nv_header"), "success")
            for i, name in enumerate(gui.sys_gpu_info["names"]):
                mem = gui.sys_gpu_info["memories"][i] if i < len(gui.sys_gpu_info["memories"]) else unknown
                gui.add_log(f"    GPU {gui.sys_gpu_info['ids'][i]}: {name} ({mem})", "success")
            gui.add_log(f"  CUDA:      {gui.sys_gpu_info['cuda_version']}", "info")
        else:
            gui.add_log(tr("sysinfo_nv_none"), "warning")

        gui.add_log(tr("sysinfo_gmx_ver").format(label=gui.gmx_version_label), "info")
        if os.path.isfile(gui.gmx_path):
            ginfo = get_gromacs_version_info(gui.gmx_path)
            gui.add_log(tr("sysinfo_gmx_num").format(val=ginfo["version"]), "info")
            gui.add_log(tr("sysinfo_gmx_gpu").format(val=ginfo["gpu"]), "info")
            gui.add_log(tr("sysinfo_gmx_plumed").format(val=ginfo["plumed"]), "info")
            gui.add_log(tr("sysinfo_gmx_simd").format(val=ginfo["simd"]), "info")
            gui.add_log(tr("sysinfo_gmx_prec").format(val=ginfo["precision"]), "info")
            gui.add_log(tr("sysinfo_gmx_omp").format(val=ginfo["openmp"]), "info")

            gui._perf_recommendations = get_performance_recommendations(
                gui.sys_cpu_info, ginfo, gui.sys_gpu_info
            )
            if gui._perf_recommendations:
                gui.add_log("", "info")
                gui.add_log(tr("sysinfo_perf_header"), "warning")
                for i, rec in enumerate(gui._perf_recommendations):
                    level_icon = "🔴" if rec["level"] == "high" else "🟡" if rec["level"] == "medium" else "🔵"
                    gui.add_log(f"    {level_icon} {i+1}. {rec['title']}", "warning")
                    gui.add_log(f"       {rec['description']}", "info")
                    for j, sug in enumerate(rec["suggestions"]):
                        gui.add_log(tr("sysinfo_perf_sug").format(idx=j + 1, sug=sug), "info")
        else:
            gui.add_log(tr("sysinfo_gmx_path").format(path=gui.gmx_path), "warning")
            gui.add_log(tr("sysinfo_gmx_not_found"), "error")
            gui.add_log(tr("sysinfo_gmx_browse_hint"), "warning")
        gui.add_log("=" * 60, "cmd")

    def show_version(self) -> None:
        """显示软件版本与硬件配置弹窗。"""
        gui = self._gui
        ginfo = get_gromacs_version_info(gui.gmx_path)
        not_detected = tr("ver_not_detected")
        gpu_text = not_detected
        if gui.sys_gpu_info["available"]:
            gpu_text = "<br>".join([f"  {n}" for n in gui.sys_gpu_info["names"]])
            gpu_text += f"<br>  CUDA: {gui.sys_gpu_info['cuda_version']}"

        versions_text = (
            "<br>".join([f"  {k}" for k in sorted(gui.sys_gmx_versions.keys())])
            if gui.sys_gmx_versions
            else f"  {not_detected}"
        )

        QMessageBox.about(
            gui,
            tr("ver_title"),
            f"<h2>{VERSION_CONFIG['display_name']} {VERSION_CONFIG['full_version']}</h2>"
            f"<p>{tr('ver_subtitle')}</p>"
            f"<p><b>{tr('ver_modules_title')}</b></p>"
            "<ul>"
            f"<li>{tr('ver_mod_1')}</li>"
            f"<li>{tr('ver_mod_2')}</li>"
            f"<li>{tr('ver_mod_3')}</li>"
            f"<li>{tr('ver_mod_4')}</li>"
            f"<li>{tr('ver_mod_5')}</li>"
            f"<li>{tr('ver_mod_6')}</li>"
            f"<li>{tr('ver_mod_7')}</li>"
            "</ul>"
            f"<p><b>{tr('ver_sys_title')}</b></p>"
            "<ul>"
            f"<li>{tr('ver_cpu_line').format(cores=gui.sys_cpu_cores)}</li>"
            f"<li>{tr('ver_mem_line').format(mem=gui.sys_memory_gb)}</li>"
            f"<li>GPU:<br>{gpu_text}</li>"
            "</ul>"
            f"<p><b>{tr('ver_cur_gmx')}</b> {gui.gmx_version_label}</p>"
            f"<p>  {tr('ver_gmx_ver').format(val=ginfo['version'])}<br>"
            f"  {tr('ver_gmx_gpu').format(val=ginfo['gpu'])}<br>"
            f"  PLUMED: {ginfo['plumed']}</p>"
            f"<p><b>{tr('ver_avail_vers')}</b><br>{versions_text}</p>"
            f"<p>{tr('ver_features')}</p>",
        )

# -*- coding: utf-8 -*-
"""GPU diagnostics, cache cleanup, system info logging, and version dialog mixin."""

import os
import shutil
import subprocess
import time
from pathlib import Path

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




class DiagnosticsCleanupMixin:
    def on_gpu_diagnose(self) -> None:
        """GPU 加速五步诊断报告。"""
        gui = self._gui
        gui.add_log("=" * 60, "cmd")
        gui.add_log("GPU加速诊断报告", "diagnosis")
        gui.add_log("=" * 60, "cmd")

        issues = []
        warnings = []
        success_items = []

        gui.add_log("", "info")
        gui.add_log("【1/5】NVIDIA GPU检测", "info")
        nvidia_available = False
        try:
            result = subprocess.run(
                ["nvidia-smi", "--query-gpu=index,name,driver_version,memory.total", "--format=csv,noheader"],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10,
            )
            if result.returncode == 0:
                nvidia_available = True
                lines = [l.strip() for l in result.stdout.strip().split("\n") if l.strip()]
                for line in lines:
                    parts = [p.strip() for p in line.split(",")]
                    if len(parts) >= 4:
                        gui.add_log(f"  ✓ GPU {parts[0]}: {parts[1]} ({parts[3]})", "success")
                        gui.add_log(f"      驱动版本: {parts[2]}", "info")
                success_items.append("检测到NVIDIA GPU")
            else:
                gui.add_log("  ✗ nvidia-smi命令执行失败", "error")
                gui.add_log(f"      错误: {result.stderr.strip()}", "error")
                issues.append("NVIDIA GPU未检测到（nvidia-smi不可用）")
        except FileNotFoundError:
            gui.add_log("  ✗ nvidia-smi未找到", "error")
            gui.add_log("      可能原因: NVIDIA显卡驱动未安装或未正确配置", "warning")
            issues.append("NVIDIA显卡驱动未安装或未配置")
        except Exception as e:
            gui.add_log(f"  ✗ 检测失败: {str(e)}", "error")
            issues.append(f"GPU检测异常: {str(e)}")

        gui.add_log("", "info")
        gui.add_log("【2/5】CUDA版本检测", "info")
        try:
            result = subprocess.run(
                ["nvidia-smi", "--query-gpu=compute_cap", "--format=csv,noheader"],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10,
            )
            if result.returncode == 0:
                cc_lines = [l.strip() for l in result.stdout.strip().split("\n") if l.strip()]
                if cc_lines:
                    cc = cc_lines[0]
                    gui.add_log(f"  ✓ CUDA计算能力: {cc}", "success")
                    success_items.append(f"CUDA计算能力 {cc}")
                    if float(cc) < 3.5:
                        warnings.append(f"CUDA计算能力 {cc} 较低，可能影响性能")
        except Exception as e:
            gui.add_log(f"  ⚠ CUDA信息检测失败: {str(e)}", "warning")
            warnings.append("CUDA信息检测失败")

        gui.add_log("", "info")
        gui.add_log("【3/5】GROMACS GPU支持检测", "info")
        gmx_path = gui.gmx_path
        if os.path.isfile(gmx_path):
            ginfo = get_gromacs_version_info(gmx_path)
            gui.add_log(f"  GROMACS版本: {ginfo['version']}", "info")
            gui.add_log(f"  GPU支持: {ginfo['gpu']}", "info")
            gui.add_log(f"  PLUMED支持: {ginfo['plumed']}", "info")
            if ginfo["gpu"].lower() in ("cuda", "opencl", "yes", "enabled"):
                gui.add_log("  ✓ GROMACS编译时包含GPU支持", "success")
                success_items.append("GROMACS支持GPU")
            else:
                gui.add_log("  ✗ GROMACS编译时未包含GPU支持", "error")
                issues.append("GROMACS编译时未包含GPU支持")
                gui.add_log("    建议: 使用支持CUDA的GROMACS版本", "warning")
        else:
            gui.add_log(f"  ✗ GROMACS可执行文件不存在: {gmx_path}", "error")
            issues.append("GROMACS可执行文件不存在")

        gui.add_log("", "info")
        gui.add_log("【4/5】GROMACS GPU运行测试", "info")
        if os.path.isfile(gmx_path) and nvidia_available:
            gui.add_log("  正在检查mdrun GPU参数支持...", "info")
            try:
                kw = {"capture_output": True, "text": True, "timeout": 15}
                if hasattr(subprocess, "CREATE_NO_WINDOW"):
                    kw["creationflags"] = subprocess.CREATE_NO_WINDOW
                result = subprocess.run([gmx_path, "mdrun", "-h"], **kw)
                mdrun_help = result.stdout + result.stderr
                gpu_params = [p for p in ["-nb", "-pme", "-gpu_id", "-update", "-bonded"] if p in mdrun_help]
                if gpu_params:
                    gui.add_log(f"  ✓ mdrun支持GPU相关参数: {', '.join(gpu_params)}", "success")
                    success_items.append("mdrun支持GPU参数")
                else:
                    gui.add_log("  ⚠ mdrun未检测到GPU相关参数", "warning")
                    warnings.append("mdrun GPU参数检测不完整")
                if result.returncode == 0:
                    gui.add_log("  ✓ mdrun可正常执行", "success")
                    success_items.append("mdrun可正常执行")
                else:
                    gui.add_log("  ⚠ mdrun执行返回非零状态", "warning")
            except Exception as e:
                gui.add_log(f"  ⚠ GPU支持检查失败: {str(e)}", "warning")
                warnings.append(f"GPU支持检查失败: {str(e)}")
        else:
            gui.add_log("  ⚠ 跳过测试（GROMACS或NVIDIA GPU不可用）", "warning")

        gui.add_log("", "info")
        gui.add_log("【5/5】当前配置检查", "info")
        gpu_enabled = gui.cfg_gpu.isChecked()
        gui.add_log(f"  GPU加速启用: {'是' if gpu_enabled else '否'}", "info")
        if gpu_enabled:
            gpu_id = gui.cfg_gpu_id.currentData()
            gui.add_log(f"  GPU ID: {gpu_id}", "info")
            auto_mode = gui.cfg_gpu_auto.isChecked()
            gui.add_log(f"  自动模式: {'是' if auto_mode else '否'}", "info")
            nt = gui.cfg_nt.value()
            gui.add_log(f"  CPU线程数: {nt}", "info")
            if nvidia_available:
                if nt > 8:
                    warnings.append(f"线程数 {nt} 较多，GPU模式下建议4-6线程")
                else:
                    success_items.append(f"线程数 {nt} 合理")
        else:
            gui.add_log("  ⚠ GPU加速未启用，所有计算将使用CPU", "warning")
            warnings.append("GPU加速未启用")

        gui.add_log("", "info")
        gui.add_log("=" * 60, "cmd")
        gui.add_log("诊断汇总", "diagnosis")
        gui.add_log("=" * 60, "cmd")
        if issues:
            gui.add_log(f"  问题 ({len(issues)}):", "error")
            for i, issue in enumerate(issues, 1):
                gui.add_log(f"    {i}. {issue}", "error")
        if warnings:
            gui.add_log(f"  警告 ({len(warnings)}):", "warning")
            for i, warning in enumerate(warnings, 1):
                gui.add_log(f"    {i}. {warning}", "warning")
        if success_items:
            gui.add_log(f"  正常 ({len(success_items)}):", "success")
            for i, item in enumerate(success_items, 1):
                gui.add_log(f"    {i}. {item}", "success")
        if not issues and not warnings:
            gui.add_log("  ✓ 所有检测通过，GPU加速配置正常！", "success")
        gui.add_log("=" * 60, "cmd")

    def on_system_cleanup(self) -> None:
        """系统清理：分选项安全清理缓存和过期日志。"""
        gui = self._gui
        dlg = QDialog(gui)
        dlg.setWindowTitle("系统清理")
        dlg.setMinimumWidth(380)
        layout = QVBoxLayout(dlg)

        cb_cache = QCheckBox("清理临时缓存（__pycache__、.pyc、spec、旧exe、残留文件）")
        cb_cache.setChecked(True)
        layout.addWidget(cb_cache)

        cb_logs = QCheckBox("清理过期日志（INFO/DEBUG/WARNING超过指定天数，ERROR永久保留）")
        cb_logs.setChecked(True)
        layout.addWidget(cb_logs)

        days_layout = QHBoxLayout()
        days_layout.addWidget(QLabel("日志保留天数:"))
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
                gui.add_log("已备份配置文件", "info")
        except Exception as e:
            gui.add_log(f"配置文件备份失败: {e}", "error")
            QMessageBox.warning(gui, "清理失败", f"配置文件备份失败: {e}")
            return

        if do_cache:
            for root, dirs, files in os.walk(str(app_root)):
                dirs[:] = [d for d in dirs if d.lower() not in ("gromacs", "miniconda3", "dist", "release")]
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
        gui.add_log(f"系统清理完成: 清理 {cleaned_files} 个文件/目录, 释放 {freed_mb} MB", "info")
        QMessageBox.information(
            gui,
            "清理完成",
            f"清理文件/目录数: {cleaned_files}\n释放磁盘空间: {freed_mb} MB\n"
            f"{'缓存已清理' if do_cache else ''}"
            f"{'，' if do_cache and do_logs else ''}"
            f"{f'过期日志已清理（>{log_days}天）' if do_logs else ''}\n\n"
            f"ERROR日志永久保留",
        )

    def log_system_info(self) -> None:
        """启动时在日志中记录系统信息。"""
        gui = self._gui
        gui.add_log("=" * 60, "cmd")
        gui.add_log("系统配置检测完成", "success")
        gui.add_log(f"  CPU:       {gui.sys_cpu_info['name']}", "info")
        gui.add_log(f"  CPU核心数: {gui.sys_cpu_cores} 核", "info")
        gui.add_log(f"  系统内存:  {gui.sys_memory_gb} GB", "info")

        simd_support = gui.sys_cpu_info.get("simd_support", [])
        if simd_support:
            gui.add_log(f"  CPU指令集: {', '.join(simd_support).upper()}", "info")
        if gui.sys_cpu_info.get("avx512"):
            gui.add_log("  AVX-512:   支持 ✅", "success")
        elif gui.sys_cpu_info.get("avx2"):
            gui.add_log("  AVX2:      支持 ✅", "success")

        all_gpus = gui.sys_gpu_info.get("all_gpus", [])
        if all_gpus:
            gui.add_log("  所有显卡:", "info")
            for i, gpu in enumerate(all_gpus):
                gui.add_log(f"    显卡 {i+1}: {gpu.get('name', '未知')} ({gpu.get('memory', '未知')})", "info")

        if gui.sys_gpu_info["available"]:
            gui.add_log("  NVIDIA GPU (可用于GROMACS加速):", "success")
            for i, name in enumerate(gui.sys_gpu_info["names"]):
                mem = gui.sys_gpu_info["memories"][i] if i < len(gui.sys_gpu_info["memories"]) else "未知"
                gui.add_log(f"    GPU {gui.sys_gpu_info['ids'][i]}: {name} ({mem})", "success")
            gui.add_log(f"  CUDA:      {gui.sys_gpu_info['cuda_version']}", "info")
        else:
            gui.add_log("  NVIDIA GPU: 未检测到（GROMACS无法使用GPU加速）", "warning")

        gui.add_log(f"  GROMACS版本: {gui.gmx_version_label}", "info")
        if os.path.isfile(gui.gmx_path):
            ginfo = get_gromacs_version_info(gui.gmx_path)
            gui.add_log(f"    版本号:   {ginfo['version']}", "info")
            gui.add_log(f"    GPU支持:  {ginfo['gpu']}", "info")
            gui.add_log(f"    PLUMED:   {ginfo['plumed']}", "info")
            gui.add_log(f"    SIMD:     {ginfo['simd']}", "info")
            gui.add_log(f"    精度:     {ginfo['precision']}", "info")
            gui.add_log(f"    OpenMP:   {ginfo['openmp']}", "info")

            gui._perf_recommendations = get_performance_recommendations(
                gui.sys_cpu_info, ginfo, gui.sys_gpu_info
            )
            if gui._perf_recommendations:
                gui.add_log("", "info")
                gui.add_log("  🚀 性能优化建议:", "warning")
                for i, rec in enumerate(gui._perf_recommendations):
                    level_icon = "🔴" if rec["level"] == "high" else "🟡" if rec["level"] == "medium" else "🔵"
                    gui.add_log(f"    {level_icon} {i+1}. {rec['title']}", "warning")
                    gui.add_log(f"       {rec['description']}", "info")
                    for j, sug in enumerate(rec["suggestions"]):
                        gui.add_log(f"       建议{j+1}: {sug}", "info")
        else:
            gui.add_log(f"    路径: {gui.gmx_path}", "warning")
            gui.add_log("    ⚠ 未找到GROMACS可执行文件！", "error")
            gui.add_log('    请点击"浏览..."按钮手动选择gmx.exe文件位置', "warning")
        gui.add_log("=" * 60, "cmd")

    def show_version(self) -> None:
        """显示软件版本与硬件配置弹窗。"""
        gui = self._gui
        ginfo = get_gromacs_version_info(gui.gmx_path)
        gpu_text = "未检测到"
        if gui.sys_gpu_info["available"]:
            gpu_text = "<br>".join([f"  {n}" for n in gui.sys_gpu_info["names"]])
            gpu_text += f"<br>  CUDA: {gui.sys_gpu_info['cuda_version']}"

        versions_text = (
            "<br>".join([f"  {k}" for k in sorted(gui.sys_gmx_versions.keys())])
            if gui.sys_gmx_versions
            else "  gromacs-2026.1-plumed-CUDA"
        )

        QMessageBox.about(
            gui,
            "版本信息",
            f"<h2>{VERSION_CONFIG['display_name']} {VERSION_CONFIG['full_version']}</h2>"
            "<p>基于 PySide6 / PyQt5 双栈架构的 GROMACS 科研工作台。</p>"
            "<p><b>功能模块:</b></p>"
            "<ul>"
            "<li>Part 1: 完整 MD 流程 (pdb2gmx → editconf → solvate → genion → grompp → mdrun)</li>"
            "<li>Part 2: 结构处理工具 (editconf/pdb2gmx/make_ndx/genrestr等)</li>"
            "<li>Part 3: 高级模拟 (伞形采样、WHAM、元动力学、ABF)</li>"
            "<li>Part 4: 轨迹处理工具 (trjconv/trjcat/trjorder等)</li>"
            "<li>Part 5: 20+ 种结果分析与可视化工具</li>"
            "<li>Part 6: MMPBSA 结合自由能计算</li>"
            "<li>Part 7: 自定义脚本 (PowerShell/Batch/Shell)</li>"
            "</ul>"
            "<p><b>系统配置:</b></p>"
            "<ul>"
            f"<li>CPU: {gui.sys_cpu_cores} 核</li>"
            f"<li>内存: {gui.sys_memory_gb} GB</li>"
            f"<li>GPU:<br>{gpu_text}</li>"
            "</ul>"
            f"<p><b>当前GROMACS:</b> {gui.gmx_version_label}</p>"
            f"<p>  版本号: {ginfo['version']}<br>"
            f"  GPU支持: {ginfo['gpu']}<br>"
            f"  PLUMED: {ginfo['plumed']}</p>"
            f"<p><b>可用版本:</b><br>{versions_text}</p>"
            "<p><b>特色:</b> 支持多版本切换、自动GPU检测、智能线程分配</p>",
        )

# -*- coding: utf-8 -*-
"""
系统与版本维护服务 (SystemMaintenanceService)
负责 GROMACS 多版本扫描/优选/切换、版本导入导出与清理弹窗、
更新包管理弹窗、GPU 五步诊断、缓存与过期日志清理、系统信息展示及崩溃报告弹窗。
"""

import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

from PyQt5.QtCore import QMetaObject, Qt
from PyQt5.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout,
    QHeaderView, QLabel, QListWidget, QListWidgetItem, QMessageBox,
    QProgressBar, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem,
    QVBoxLayout
)

from gui.app_context import (
    VERSION_CONFIG, _get_app_root, get_gromacs_version_info,
    get_performance_recommendations
)


class SystemMaintenanceService:
    """封装版本管理、更新包管理、GPU 诊断、系统清理与崩溃交互逻辑。"""

    def __init__(self, gui):
        self._gui = gui

    def on_crash_report(self, report) -> None:
        """处理崩溃报告 - 弹出前端提示框（无头测试环境自动降级为仅记录日志）。"""
        gui = self._gui
        if os.environ.get("QT_QPA_PLATFORM") == "offscreen" or gui.testAttribute(Qt.WA_DontShowOnScreen):
            gui.logger.critical(
                f"无头模式未捕获异常 [{report.crash_id}]: {report.exception_type}: {report.exception_message}"
            )
            return
        try:
            msg = QMessageBox(gui)
            msg.setWindowTitle("程序异常")
            msg.setIcon(QMessageBox.Critical)
            msg.setText(f"程序遇到未处理的异常: {report.exception_type}")
            msg.setInformativeText(
                f"异常信息: {report.exception_message}\n\n"
                f"崩溃ID: {report.crash_id}\n"
                f"时间: {report.timestamp}\n\n"
                f"崩溃日志已保存到:\n{gui.crash_handler._crash_dir / f'crash_{report.crash_id}.log'}"
            )
            msg.setDetailedText(report.traceback[:2000])

            export_btn = msg.addButton("导出崩溃日志", QMessageBox.ActionRole)
            msg.addButton("确定", QMessageBox.AcceptRole)
            msg.exec_()

            if msg.clickedButton() == export_btn:
                output_path = gui.crash_handler.export_crash_log(report.crash_id)
                if output_path:
                    gui.logger.info(f"崩溃日志已导出: {output_path}")
                    QMessageBox.information(gui, "导出成功", f"崩溃日志已导出到:\n{output_path}")
        except Exception as e:
            gui.logger.error(f"崩溃报告弹窗失败: {e}")

    def switch_gmx_version(self, version_name: str) -> bool:
        """切换 GROMACS 版本，带交互提示。"""
        gui = self._gui
        gui.logger.info(f"正在切换版本: {version_name}")

        ok, msg = gui.version_manager.select_version(version_name)
        if not ok:
            gui.logger.warning(f"版本切换失败: {msg}")
            QMessageBox.warning(gui, "版本切换失败", msg)
            return False

        meta = gui.version_manager._versions.get(version_name)
        if meta:
            gui.gmx_path = meta.gmx_exe
            gui.gmx_version_label = version_name
            gui.logger.info(
                f"版本切换成功: {version_name} | "
                f"SIMD: {meta.simd} | GPU: {meta.gpu} | PLUMED: {meta.plumed}"
            )
            gui.statusBar().showMessage(
                f"当前版本: {version_name} | SIMD: {meta.simd} | GPU: {meta.gpu} | PLUMED: {meta.plumed}",
                5000,
            )
            return True
        return False

    def show_version_manager_dialog(self) -> None:
        """显示版本管理对话框。"""
        gui = self._gui
        try:
            dialog = QDialog(gui)
            dialog.setWindowTitle("GROMACS版本管理")
            dialog.setMinimumSize(800, 500)

            layout = QVBoxLayout(dialog)
            summary = gui.version_manager.get_version_summary()
            info_label = QLabel(
                f"有效版本: {summary['valid']} | "
                f"重复版本: {summary['duplicates']} | "
                f"GPU支持: {summary['gpu_supported']} | "
                f"PLUMED支持: {summary['plumed_supported']}"
            )
            layout.addWidget(info_label)

            table = QTableWidget()
            table.setColumnCount(6)
            table.setHorizontalHeaderLabels([
                "版本名称", "SIMD", "GPU", "PLUMED", "大小(MB)", "状态"
            ])
            table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)

            versions = gui.version_manager._versions
            table.setRowCount(len(versions))

            for i, (name, meta) in enumerate(sorted(versions.items())):
                table.setItem(i, 0, QTableWidgetItem(name))
                table.setItem(i, 1, QTableWidgetItem(meta.simd))
                table.setItem(i, 2, QTableWidgetItem(meta.gpu))
                table.setItem(i, 3, QTableWidgetItem(meta.plumed))
                table.setItem(i, 4, QTableWidgetItem(str(meta.size_mb)))

                status = "有效" if meta.valid else f"无效: {meta.validity_detail}"
                if meta.is_duplicate:
                    status = f"重复 ({meta.duplicate_of})"
                table.setItem(i, 5, QTableWidgetItem(status))

            layout.addWidget(table)

            btn_layout = QHBoxLayout()
            refresh_btn = QPushButton("刷新列表")
            refresh_btn.clicked.connect(lambda: dialog.close() or self.show_version_manager_dialog())
            btn_layout.addWidget(refresh_btn)

            cleanup_btn = QPushButton("清理重复/无效版本")
            cleanup_btn.clicked.connect(lambda: self.cleanup_versions(dialog))
            btn_layout.addWidget(cleanup_btn)

            btn_layout.addStretch()

            close_btn = QPushButton("关闭")
            close_btn.clicked.connect(dialog.close)
            btn_layout.addWidget(close_btn)

            layout.addLayout(btn_layout)
            dialog.exec_()
        except Exception as e:
            gui.logger.error(f"版本管理对话框错误: {e}")

    def cleanup_versions(self, parent_dialog=None) -> None:
        """清理重复和无效版本。"""
        gui = self._gui
        try:
            duplicates = gui.version_manager.get_duplicate_versions()
            invalid = gui.version_manager.get_invalid_versions()

            if not duplicates and not invalid:
                QMessageBox.information(gui, "清理版本", "没有需要清理的重复或无效版本")
                return

            msg = []
            if duplicates:
                msg.append(f"重复版本 ({len(duplicates)}个):\n" + "\n".join(f"  - {d}" for d in duplicates))
            if invalid:
                msg.append(f"\n无效版本 ({len(invalid)}个):\n" + "\n".join(f"  - {n}: {r}" for n, r in invalid))

            reply = QMessageBox.question(
                gui,
                "清理版本",
                f"确认删除以下版本?\n\n{chr(10).join(msg)}\n\n此操作不可撤销!",
                QMessageBox.Yes | QMessageBox.No,
            )

            if reply == QMessageBox.Yes:
                deleted = 0
                for name in list(duplicates):
                    ok, _ = gui.version_manager.delete_version(name)
                    if ok:
                        deleted += 1
                for name, _ in list(invalid):
                    if name in gui.version_manager._versions:
                        ok, _ = gui.version_manager.delete_version(name)
                        if ok:
                            deleted += 1

                QMessageBox.information(gui, "清理完成", f"已删除 {deleted} 个版本")
                gui.logger.info(f"版本清理完成: 删除 {deleted} 个版本")

                gui.sys_gmx_versions = gui.version_manager.scan_versions(
                    filter_invalid=False, deduplicate=False
                )
                if parent_dialog:
                    parent_dialog.close()
                    self.show_version_manager_dialog()
        except Exception as e:
            gui.logger.error(f"清理版本失败: {e}")

    def check_for_updates(self) -> None:
        """检查软件更新。"""
        gui = self._gui
        try:
            result = gui.auto_updater.check_for_update()
            if result["update_available"]:
                gui.logger.info(f"发现新版本: {result['latest_version']}")
                gui.audit_mechanism.log_event(
                    "system", "update_available", f"新版本可用: {result['latest_version']}"
                )
        except Exception as e:
            gui.logger.warning(f"检查更新失败: {e}")

    def select_best_gmx_version(self, versions_dict: dict):
        """选择性能最优的 GROMACS 版本（优先级: GPU > SIMD > PLUMED > 版本号）。"""
        def simd_score(simd_str):
            s = simd_str.lower()
            if "avx_512" in s or "avx512" in s:
                return 100
            if "avx2" in s or "avx_256" in s:
                return 80
            if "avx" in s:
                return 60
            if "sse4" in s:
                return 40
            if "sse2" in s:
                return 20
            return 0

        def version_score(label):
            m = re.search(r"(\d{4})\.(\d+)", label)
            if m:
                return (int(m.group(1)), int(m.group(2)))
            return (0, 0)

        best_label = None
        best_score = (-1, -1, -1, -1, -1)

        for label, path in versions_dict.items():
            info = get_gromacs_version_info(path)
            gpu_score = 100 if info["gpu"].lower() in ("cuda", "opencl", "yes", "enabled") else 0
            simd = simd_score(info.get("simd", ""))
            plumed_score = 10 if info.get("plumed", "否").lower() in ("yes", "enabled", "是") else 0
            v_major, v_minor = version_score(label)
            total = (gpu_score, simd, plumed_score, v_major, v_minor)
            if total > best_score:
                best_score = total
                best_label = label

        return best_label if best_label else list(versions_dict.keys())[0]

    def on_open_log_dir(self) -> None:
        """打开日志目录，区分 ERROR 日志和全量日志。"""
        gui = self._gui
        log_dir = _get_app_root() / "source" / "logs"
        if not log_dir.exists():
            log_dir = _get_app_root() / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)

        dlg = QDialog(gui)
        dlg.setWindowTitle("打开日志目录")
        dlg.setMinimumWidth(320)
        layout = QVBoxLayout(dlg)
        layout.addWidget(QLabel("选择要打开的日志目录："))

        btn_layout = QHBoxLayout()

        def _open_error():
            subprocess.run(["explorer", "/select,", str(log_dir)], check=False)
            gui.add_log(f"已打开ERROR日志目录: {log_dir}", "info")

        def _open_all():
            subprocess.run(["explorer", str(log_dir)], check=False)
            gui.add_log(f"已打开全量日志目录: {log_dir}", "info")

        error_btn = QPushButton("ERROR日志目录")
        error_btn.setToolTip("ERROR日志永久保留\n用于定位崩溃和严重问题")
        error_btn.clicked.connect(_open_error)

        all_btn = QPushButton("全量日志目录")
        all_btn.setToolTip("包含所有级别的日志文件\nINFO/DEBUG/WARNING按天数自动清理")
        all_btn.clicked.connect(_open_all)

        btn_layout.addWidget(error_btn)
        btn_layout.addWidget(all_btn)
        layout.addLayout(btn_layout)

        close_box = QDialogButtonBox(QDialogButtonBox.Close)
        close_box.rejected.connect(dlg.reject)
        layout.addWidget(close_box)

        dlg.exec_()

    def on_open_update_packages(self) -> None:
        """打开更新包管理对话框。"""
        gui = self._gui
        pkg_dir = _get_app_root() / "config" / "update_packages"
        pkg_dir.mkdir(parents=True, exist_ok=True)

        dlg = QDialog(gui)
        dlg.setWindowTitle("更新包管理")
        dlg.setMinimumSize(550, 400)
        dlg.setAcceptDrops(True)
        layout = QVBoxLayout(dlg)
        layout.addWidget(QLabel("更新包目录: " + str(pkg_dir)))

        pkg_list = QListWidget()
        zip_files = list(pkg_dir.glob("*.zip"))
        for z in sorted(zip_files, key=lambda p: p.stat().st_mtime, reverse=True):
            size_mb = z.stat().st_size / (1024 * 1024)
            item = QListWidgetItem(f"{z.name}  ({size_mb:.1f} MB)")
            item.setData(0x100, str(z))
            pkg_list.addItem(item)
        layout.addWidget(pkg_list)

        btn_layout = QHBoxLayout()
        open_dir_btn = QPushButton("打开目录")
        apply_btn = QPushButton("应用选中更新")
        generate_btn = QPushButton("生成更新包")

        def _open_dir():
            subprocess.run(["explorer", str(pkg_dir)], check=False)

        def _apply_selected():
            selected = pkg_list.currentItem()
            if not selected:
                QMessageBox.warning(dlg, "提示", "请先选择一个更新包")
                return
            zip_path = selected.data(0x100)
            try:
                success = gui.auto_updater.download_update(zip_path)
                if success:
                    QMessageBox.information(gui, "更新成功", "更新已应用，请重启程序")
                else:
                    QMessageBox.warning(gui, "更新失败", "更新包应用失败，请检查日志")
            except Exception as e:
                QMessageBox.warning(gui, "更新失败", f"应用更新包失败: {e}")

        def _generate_package():
            backup_dir = _get_app_root() / "config" / "backup"
            manifests = sorted(backup_dir.rglob("manifest.json"), key=lambda p: p.stat().st_mtime, reverse=True)
            old_manifest_path = str(manifests[0].parent) if manifests else None

            pkg_path, pkg_size, info = gui.auto_updater.generate_update_package(
                old_manifest_path=old_manifest_path
            )
            if pkg_path:
                pkg_list.clear()
                for z in sorted(pkg_dir.glob("*.zip"), key=lambda p: p.stat().st_mtime, reverse=True):
                    size_mb = z.stat().st_size / (1024 * 1024)
                    item = QListWidgetItem(f"{z.name}  ({size_mb:.1f} MB)")
                    item.setData(0x100, str(z))
                    pkg_list.addItem(item)
                QMessageBox.information(
                    dlg,
                    "生成成功",
                    f"更新包已生成\n类型: {info['type']}\n大小: {pkg_size/1024:.1f} KB\n缩减: {info['size_reduction_pct']}%",
                )
            else:
                QMessageBox.warning(dlg, "生成失败", info.get("error", "未知错误"))

        open_dir_btn.clicked.connect(_open_dir)
        apply_btn.clicked.connect(_apply_selected)
        generate_btn.clicked.connect(_generate_package)
        btn_layout.addWidget(open_dir_btn)
        btn_layout.addWidget(apply_btn)
        btn_layout.addWidget(generate_btn)
        layout.addLayout(btn_layout)

        close_box = QDialogButtonBox(QDialogButtonBox.Close)
        close_box.rejected.connect(dlg.reject)
        layout.addWidget(close_box)

        dlg.exec_()

    def on_version_management(self) -> None:
        """版本管理对话框：批量导入/导出 GROMACS 版本。"""
        gui = self._gui
        dlg = QDialog(gui)
        dlg.setWindowTitle("版本管理 - 导入/导出")
        dlg.setMinimumSize(550, 480)
        layout = QVBoxLayout(dlg)

        header_layout = QHBoxLayout()
        header_layout.addWidget(QLabel("当前已扫描的GROMACS版本："))
        header_layout.addStretch()
        layout.addLayout(header_layout)

        ver_list = QListWidget()
        for name, meta in sorted(gui.sys_gmx_versions.items()):
            item = QListWidgetItem(f"{name}  ({meta.size_mb:.0f} MB, {'有效' if meta.valid else '无效'})")
            item.setData(0x100, name)
            item.setCheckState(Qt.Unchecked)
            ver_list.addItem(item)
        layout.addWidget(ver_list)

        select_layout = QHBoxLayout()
        select_all_btn = QPushButton("全选")
        clear_all_btn = QPushButton("清空勾选")

        def _select_all():
            for i in range(ver_list.count()):
                ver_list.item(i).setCheckState(Qt.Checked)

        def _clear_all():
            for i in range(ver_list.count()):
                ver_list.item(i).setCheckState(Qt.Unchecked)

        select_all_btn.clicked.connect(_select_all)
        clear_all_btn.clicked.connect(_clear_all)
        select_layout.addWidget(select_all_btn)
        select_layout.addWidget(clear_all_btn)
        select_layout.addStretch()
        layout.addLayout(select_layout)

        btn_layout = QHBoxLayout()
        export_btn = QPushButton("导出勾选版本")
        export_btn.setToolTip("将勾选的版本打包为ZIP压缩包导出到指定目录")
        import_btn = QPushButton("导入版本")
        import_btn.setToolTip("从外部ZIP压缩包导入GROMACS版本")
        refresh_btn = QPushButton("刷新列表")

        progress = QProgressBar()
        progress.setVisible(False)

        def _do_export():
            checked_names = []
            for i in range(ver_list.count()):
                item = ver_list.item(i)
                if item.checkState() == Qt.Checked:
                    checked_names.append(item.data(0x100))
            if not checked_names:
                QMessageBox.warning(dlg, "提示", "请至少勾选1个版本进行导出")
                return
            export_dir = QFileDialog.getExistingDirectory(dlg, "选择导出目录")
            if not export_dir:
                return
            progress.setVisible(True)
            progress.setRange(0, len(checked_names))
            progress.setValue(0)
            export_btn.setEnabled(False)
            import_btn.setEnabled(False)

            def _export_thread():
                exported, errors = gui.version_manager.export_versions(checked_names, export_dir)
                QMetaObject.invokeMethod(dlg, "accept", Qt.QueuedConnection)
                result_msg = f"导出完成: 成功 {exported}/{len(checked_names)} 个"
                if errors:
                    result_msg += "\n\n问题:\n" + "\n".join(errors)
                QMessageBox.information(gui, "导出结果", result_msg)

            threading.Thread(target=_export_thread, daemon=True).start()

        def _do_import():
            zip_files, _ = QFileDialog.getOpenFileNames(
                dlg, "选择GROMACS版本压缩包", "", "ZIP文件 (*.zip)"
            )
            if not zip_files:
                return
            progress.setVisible(True)
            progress.setRange(0, len(zip_files))
            progress.setValue(0)
            export_btn.setEnabled(False)
            import_btn.setEnabled(False)

            def _import_thread():
                imported, conflicts = gui.version_manager.import_versions(zip_files)
                QMetaObject.invokeMethod(dlg, "accept", Qt.QueuedConnection)
                result_msg = f"导入完成: 成功 {imported}/{len(zip_files)} 个"
                if conflicts:
                    result_msg += "\n\n提示:\n" + "\n".join(conflicts)
                QMessageBox.information(gui, "导入结果", result_msg)
                self.refresh_version_list()

            threading.Thread(target=_import_thread, daemon=True).start()

        def _do_refresh():
            gui.sys_gmx_versions = gui.version_manager.scan_versions(
                filter_invalid=False, deduplicate=False
            )
            ver_list.clear()
            for name, meta in sorted(gui.sys_gmx_versions.items()):
                item = QListWidgetItem(f"{name}  ({meta.size_mb:.0f} MB, {'有效' if meta.valid else '无效'})")
                item.setData(0x100, name)
                ver_list.addItem(item)
            gui.add_log(f"版本列表已刷新: {len(gui.sys_gmx_versions)} 个版本", "info")

        export_btn.clicked.connect(_do_export)
        import_btn.clicked.connect(_do_import)
        refresh_btn.clicked.connect(_do_refresh)
        btn_layout.addWidget(export_btn)
        btn_layout.addWidget(import_btn)
        btn_layout.addWidget(refresh_btn)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)
        layout.addWidget(progress)

        close_box = QDialogButtonBox(QDialogButtonBox.Close)
        close_box.rejected.connect(dlg.reject)
        layout.addWidget(close_box)

        dlg.exec_()

    def refresh_version_list(self) -> None:
        """刷新版本下拉列表。"""
        gui = self._gui
        gui.sys_gmx_versions = gui.version_manager.scan_versions(
            filter_invalid=False, deduplicate=False
        )
        gui.ver_combo.currentIndexChanged.disconnect(gui._on_version_changed)
        try:
            gui.ver_combo.clear()
            if gui.sys_gmx_versions:
                for label in sorted(gui.sys_gmx_versions.keys()):
                    meta = gui.sys_gmx_versions[label]
                    gui.ver_combo.addItem(label, meta.gmx_exe)
                idx = gui.ver_combo.findText(gui.gmx_version_label)
                if idx >= 0:
                    gui.ver_combo.setCurrentIndex(idx)
        finally:
            gui.ver_combo.currentIndexChanged.connect(gui._on_version_changed)
        gui.add_log(f"版本下拉列表已刷新: {len(gui.sys_gmx_versions)} 个版本", "info")

    def on_show_all_versions_changed(self, state: int) -> None:
        """显示所有版本开关切换回调。"""
        gui = self._gui
        show_all = (state == 2)
        gui.logger.info(f"版本显示模式切换: {'全部' if show_all else '仅有效'}")
        gui.sys_gmx_versions = gui.version_manager.scan_versions(
            filter_invalid=False, deduplicate=False
        )
        gui.ver_combo.currentIndexChanged.disconnect(gui._on_version_changed)
        try:
            gui.ver_combo.clear()
            if gui.sys_gmx_versions:
                for label in sorted(gui.sys_gmx_versions.keys()):
                    meta = gui.sys_gmx_versions[label]
                    gui.ver_combo.addItem(label, meta.gmx_exe)
                idx = gui.ver_combo.findText(gui.gmx_version_label)
                if idx >= 0:
                    gui.ver_combo.setCurrentIndex(idx)
            else:
                gui.ver_combo.addItem(gui.gmx_version_label, gui.gmx_path)
        finally:
            gui.ver_combo.currentIndexChanged.connect(gui._on_version_changed)
        gui.add_log(
            f"版本列表已刷新: {'显示全部' if show_all else '仅有效版本'} ({len(gui.sys_gmx_versions)}个)",
            "info",
        )

    def _apply_version_hardware_profile(self, gpu_str: str) -> None:
        """根据选中版本 GPU 支持情况及宿主机硬件自动配置 GPU 开关与线程数。"""
        gui = self._gui
        gpu_supported = bool(gpu_str) and gpu_str.lower() in ("cuda", "opencl", "yes", "enabled")
        gpu_available = gui.sys_gpu_info["available"]

        if gpu_supported and gpu_available:
            gui.cfg_gpu.setEnabled(True)
            gui.cfg_gpu.setChecked(True)
            gui.cfg_gpu_id.setEnabled(True)
            recommended_nt = min(8, max(4, gui.sys_cpu_cores // 2))
            gui.cfg_nt.setValue(recommended_nt)
            gui.add_log(f"  自动调整CPU线程数为: {recommended_nt} (GPU加速模式)", "info")
        elif gpu_supported and not gpu_available:
            gui.cfg_gpu.setEnabled(False)
            gui.cfg_gpu.setChecked(False)
            gui.cfg_gpu_id.setEnabled(False)
            recommended_nt = min(gui.sys_cpu_cores, 16)
            gui.cfg_nt.setValue(recommended_nt)
            gui.add_log(f"  GPU不可用，自动调整CPU线程数为: {recommended_nt}", "info")
        else:
            gui.cfg_gpu.setEnabled(False)
            gui.cfg_gpu.setChecked(False)
            gui.cfg_gpu_id.setEnabled(False)
            recommended_nt = min(gui.sys_cpu_cores, 24)
            gui.cfg_nt.setValue(recommended_nt)
            gui.add_log(f"  当前版本不支持GPU加速，自动调整CPU线程数为: {recommended_nt}", "warning")

    def on_version_changed(self, index: int) -> None:
        """GROMACS 版本切换回调。"""
        gui = self._gui
        if not gui.global_pre_check("version"):
            return

        version_name = gui.ver_combo.currentText()
        new_path = gui.ver_combo.itemData(index)
        gui.add_log(f"正在切换版本: {version_name}...", "info")

        if hasattr(gui, "version_manager") and gui.version_manager:
            ok = self.switch_gmx_version(version_name)
            if not ok:
                gui.add_log(f"版本切换失败: {version_name}", "error")
                return
            meta = gui.version_manager._versions.get(version_name)
            if meta:
                gui.add_log(f"GROMACS版本已切换为: {version_name}", "success")
                if hasattr(gui, "ver_badge_btn"):
                    gui.ver_badge_btn.setText(gui._format_ver_badge_text())
                gui.add_log(
                    f"  版本号: {meta.version or '未知'}, GPU: {meta.gpu or '未知'}, "
                    f"PLUMED: {meta.plumed or '未知'}, SIMD: {meta.simd or '未知'}",
                    "info",
                )
                if meta.plumed_status in ("broken_library", "missing_files"):
                    gui.add_log(f"  ⚠ PLUMED状态异常: {meta.plumed_detail}", "warning")
                self._apply_version_hardware_profile(meta.gpu)
        elif new_path and os.path.isfile(new_path):
            gui.gmx_path = new_path
            gui.gmx_version_label = version_name
            gui.add_log(f"GROMACS版本已切换为: {gui.gmx_version_label}", "success")
            ginfo = get_gromacs_version_info(gui.gmx_path)
            gui.add_log(
                f"  版本号: {ginfo['version']}, GPU: {ginfo['gpu']}, PLUMED: {ginfo['plumed']}, SIMD: {ginfo['simd']}",
                "info",
            )
            self._apply_version_hardware_profile(ginfo["gpu"])

            if "avx_512" in ginfo["simd"].lower() or "avx512" in ginfo["simd"].lower():
                gui.add_log("  ✅ 当前版本使用AVX-512指令集，性能最优", "success")
            elif "avx2" in ginfo["simd"].lower():
                gui.add_log("  当前版本使用AVX2指令集", "info")

            perf_recs = get_performance_recommendations(gui.sys_cpu_info, ginfo, gui.sys_gpu_info)
            high_recs = [r for r in perf_recs if r["level"] == "high"]
            if high_recs:
                gui.add_log(f"  ⚠ 发现 {len(high_recs)} 个性能优化机会，详见系统信息", "warning")

    def browse_gmx_exe(self) -> None:
        """手动浏览选择 gmx.exe 文件。"""
        gui = self._gui
        file_path, _ = QFileDialog.getOpenFileName(
            gui, "选择GROMACS的gmx.exe文件", "", "可执行文件 (gmx.exe);;所有文件 (*.*)"
        )
        if not file_path:
            return
        if os.path.isfile(file_path) and file_path.lower().endswith("gmx.exe"):
            gui.gmx_path = file_path
            parent_dir = os.path.basename(os.path.dirname(os.path.dirname(file_path)))
            gui.gmx_version_label = parent_dir if parent_dir else "自定义GROMACS"
            existing_idx = gui.ver_combo.findData(file_path)
            if existing_idx >= 0:
                gui.ver_combo.setCurrentIndex(existing_idx)
            else:
                gui.ver_combo.addItem(gui.gmx_version_label, file_path)
                gui.ver_combo.setCurrentIndex(gui.ver_combo.count() - 1)
            gui.add_log(f"已手动选择GROMACS: {gui.gmx_version_label}", "success")
            gui.add_log(f"  路径: {file_path}", "info")
            ginfo = get_gromacs_version_info(gui.gmx_path)
            gui.add_log(
                f"  版本号: {ginfo['version']}, GPU支持: {ginfo['gpu']}, PLUMED: {ginfo['plumed']}",
                "info",
            )
            if hasattr(gui, "global_config"):
                gui.global_config["gmx_path"] = file_path
        else:
            QMessageBox.warning(gui, "提示", "请选择有效的gmx.exe文件")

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
                capture_output=True, text=True, timeout=10,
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
                capture_output=True, text=True, timeout=10,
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

        if dlg.exec_() != QDialog.Accepted:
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
            "<p>基于 PyQt5 开发的全面升级版 GROMACS 图形化界面。</p>"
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

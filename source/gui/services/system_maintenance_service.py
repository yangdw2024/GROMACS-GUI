# -*- coding: utf-8 -*-
"""
系统与版本维护服务 (SystemMaintenanceService)
负责 GROMACS 多版本扫描/优选/切换、版本导入导出与清理弹窗、
更新包管理弹窗、GPU 五步诊断、缓存与过期日志清理、系统信息展示及崩溃报告弹窗。
"""

import os
import re
import subprocess
import sys
import threading

from gui.i18n import tr
from gui.qt_compat import Qt, QtCore, Signal, exec_dialog
from gui.qt_compat import (
    QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout,
    QHeaderView, QLabel, QListWidget, QListWidgetItem, QMessageBox,
    QProgressBar, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout
)

from gui.app_context import (
    _get_app_root, get_gromacs_version_info,
    get_performance_recommendations
)
from gui.services.diagnostics_cleanup_mixin import (
    DiagnosticsCleanupMixin,
    _gromacs_gpu_supported,
)


class _MainThreadBridge(QtCore.QObject):
    """Marshal worker-thread completion callbacks safely onto the Qt UI thread."""

    invoke = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.invoke.connect(self._run, Qt.QueuedConnection)

    @staticmethod
    def _run(callback) -> None:
        callback()


def _open_path_in_file_manager(path, select: bool = False) -> bool:
    """Open a directory or highlight a path in the OS file manager without crashing cross-platform."""
    target = str(path)
    try:
        if os.name == "nt":
            cmd = ["explorer", "/select,", target] if select else ["explorer", target]
        elif sys.platform == "darwin":
            cmd = ["open", "-R", target] if select else ["open", target]
        else:
            cmd = ["xdg-open", target]
        subprocess.run(cmd, check=False)
        return True
    except OSError:
        return False


class SystemMaintenanceService(DiagnosticsCleanupMixin):
    """封装版本管理、更新包管理、GPU 诊断、系统清理与崩溃交互逻辑。"""

    def __init__(self, gui):
        self._gui = gui

    def on_crash_report(self, report) -> None:
        """处理崩溃报告 - 弹出前端提示框（无头测试环境自动降级为仅记录日志）。"""
        gui = self._gui
        if os.environ.get("QT_QPA_PLATFORM") == "offscreen" or gui.testAttribute(Qt.WA_DontShowOnScreen):
            gui.logger.critical(
                tr("sysmaint_headless_crash").format(
                    crash_id=report.crash_id,
                    exc_type=report.exception_type,
                    exc_msg=report.exception_message,
                )
            )
            return
        try:
            msg = QMessageBox(gui)
            msg.setWindowTitle(tr("sysmaint_crash_title"))
            msg.setIcon(QMessageBox.Critical)
            msg.setText(tr("sysmaint_crash_text").format(exc_type=report.exception_type))
            msg.setInformativeText(
                tr("sysmaint_crash_info").format(
                    exc_msg=report.exception_message,
                    crash_id=report.crash_id,
                    ts=report.timestamp,
                    path=gui.crash_handler._crash_dir / f"crash_{report.crash_id}.log",
                )
            )
            msg.setDetailedText(report.traceback[:2000])

            export_btn = msg.addButton(tr("sysmaint_crash_export_btn"), QMessageBox.ActionRole)
            msg.addButton(tr("sysmaint_btn_ok"), QMessageBox.AcceptRole)
            exec_dialog(msg)

            if msg.clickedButton() == export_btn:
                output_path = gui.crash_handler.export_crash_log(report.crash_id)
                if output_path:
                    gui.logger.info(tr("sysmaint_crash_export_log").format(path=output_path))
                    QMessageBox.information(
                        gui,
                        tr("sysmaint_crash_export_ok_title"),
                        tr("sysmaint_crash_export_ok_msg").format(path=output_path),
                    )
        except Exception as e:
            gui.logger.error(tr("sysmaint_crash_dlg_err").format(err=e))

    def switch_gmx_version(self, version_name: str) -> bool:
        """切换 GROMACS 版本，带交互提示。"""
        gui = self._gui
        gui.logger.info(tr("sysmaint_switch_start").format(name=version_name))

        ok, msg = gui.version_manager.select_version(version_name)
        if not ok:
            gui.logger.warning(tr("sysmaint_switch_fail_log").format(msg=msg))
            QMessageBox.warning(gui, tr("sysmaint_switch_fail_title"), msg)
            return False

        meta = gui.version_manager._versions.get(version_name)
        if meta:
            gui.gmx_path = meta.gmx_exe
            gui.gmx_version_label = version_name
            gui.logger.info(
                tr("sysmaint_switch_ok_log").format(
                    name=version_name, simd=meta.simd, gpu=meta.gpu, plumed=meta.plumed
                )
            )
            gui.statusBar().showMessage(
                tr("sysmaint_switch_status").format(
                    name=version_name, simd=meta.simd, gpu=meta.gpu, plumed=meta.plumed
                ),
                5000,
            )
            return True
        return False

    def show_version_manager_dialog(self) -> None:
        """显示版本管理对话框。"""
        gui = self._gui
        try:
            dialog = QDialog(gui)
            dialog.setWindowTitle(tr("sysmaint_vm_title"))
            dialog.setMinimumSize(800, 500)

            layout = QVBoxLayout(dialog)
            summary = gui.version_manager.get_version_summary()
            info_label = QLabel(
                tr("sysmaint_vm_summary").format(
                    valid=summary["valid"],
                    dup=summary["duplicates"],
                    gpu=summary["gpu_supported"],
                    plumed=summary["plumed_supported"],
                )
            )
            layout.addWidget(info_label)

            table = QTableWidget()
            table.setColumnCount(6)
            table.setHorizontalHeaderLabels([
                tr("sysmaint_vm_col_name"),
                "SIMD",
                "GPU",
                "PLUMED",
                tr("sysmaint_vm_col_size"),
                tr("sysmaint_vm_col_status"),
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

                status = (
                    tr("sysmaint_vm_status_valid")
                    if meta.valid
                    else tr("sysmaint_vm_status_invalid").format(detail=meta.validity_detail)
                )
                if meta.is_duplicate:
                    status = tr("sysmaint_vm_status_dup").format(target=meta.duplicate_of)
                table.setItem(i, 5, QTableWidgetItem(status))

            layout.addWidget(table)

            btn_layout = QHBoxLayout()
            refresh_btn = QPushButton(tr("sysmaint_vm_btn_refresh"))
            refresh_btn.clicked.connect(lambda: dialog.close() or self.show_version_manager_dialog())
            btn_layout.addWidget(refresh_btn)

            cleanup_btn = QPushButton(tr("sysmaint_vm_btn_cleanup"))
            cleanup_btn.clicked.connect(lambda: self.cleanup_versions(dialog))
            btn_layout.addWidget(cleanup_btn)

            btn_layout.addStretch()

            close_btn = QPushButton(tr("sysmaint_btn_close"))
            close_btn.clicked.connect(dialog.close)
            btn_layout.addWidget(close_btn)

            layout.addLayout(btn_layout)
            exec_dialog(dialog)
        except Exception as e:
            gui.logger.error(tr("sysmaint_vm_err").format(err=e))

    def cleanup_versions(self, parent_dialog=None) -> None:
        """清理重复和无效版本。"""
        gui = self._gui
        try:
            duplicates = gui.version_manager.get_duplicate_versions()
            invalid = gui.version_manager.get_invalid_versions()

            if not duplicates and not invalid:
                QMessageBox.information(gui, tr("sysmaint_vclean_title"), tr("sysmaint_vclean_none"))
                return

            msg = []
            if duplicates:
                msg.append(
                    tr("sysmaint_vclean_dups").format(count=len(duplicates))
                    + "\n"
                    + "\n".join(f"  - {d}" for d in duplicates)
                )
            if invalid:
                msg.append(
                    "\n"
                    + tr("sysmaint_vclean_invalids").format(count=len(invalid))
                    + "\n"
                    + "\n".join(f"  - {n}: {r}" for n, r in invalid)
                )

            reply = QMessageBox.question(
                gui,
                tr("sysmaint_vclean_title"),
                tr("sysmaint_vclean_confirm").format(items="\n".join(msg)),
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

                QMessageBox.information(
                    gui,
                    tr("sysmaint_vclean_done_title"),
                    tr("sysmaint_vclean_done_msg").format(count=deleted),
                )
                gui.logger.info(tr("sysmaint_vclean_done_log").format(count=deleted))

                gui.sys_gmx_versions = gui.version_manager.scan_versions(
                    filter_invalid=False, deduplicate=False
                )
                if parent_dialog:
                    parent_dialog.close()
                    self.show_version_manager_dialog()
        except Exception as e:
            gui.logger.error(tr("sysmaint_vclean_err").format(err=e))

    def check_for_updates(self) -> None:
        """检查软件更新。"""
        gui = self._gui
        try:
            result = gui.auto_updater.check_for_update()
            if result["update_available"]:
                gui.logger.info(tr("sysmaint_upd_found").format(ver=result["latest_version"]))
                gui.audit_mechanism.log_event(
                    "system",
                    "update_available",
                    tr("sysmaint_upd_audit").format(ver=result["latest_version"]),
                )
        except Exception as e:
            gui.logger.warning(tr("sysmaint_upd_err").format(err=e))

    def select_best_gmx_version(self, versions_dict: dict):
        """选择性能最优的 GROMACS 版本（优先级: GPU > SIMD > PLUMED > 版本号）。"""
        if not versions_dict:
            return None

        def simd_score(simd_str):
            s = str(simd_str or "").lower()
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
            m = re.search(r"(\d{4})\.(\d+)", str(label))
            if m:
                return (int(m.group(1)), int(m.group(2)))
            return (0, 0)

        best_label = None
        best_score = (-1, -1, -1, -1, -1)

        for label, path in versions_dict.items():
            info = get_gromacs_version_info(path)
            gpu_score = 100 if _gromacs_gpu_supported(info.get("gpu", "")) else 0
            simd = simd_score(info.get("simd", ""))
            plumed_score = 10 if str(info.get("plumed", "否")).lower() in ("yes", "enabled", "是") else 0
            v_major, v_minor = version_score(label)
            total = (gpu_score, simd, plumed_score, v_major, v_minor)
            if total > best_score:
                best_score = total
                best_label = label

        return best_label if best_label else next(iter(versions_dict.keys()))

    def on_open_log_dir(self) -> None:
        """打开日志目录，区分 ERROR 日志和全量日志。"""
        gui = self._gui
        log_dir = _get_app_root() / "source" / "logs"
        if not log_dir.exists():
            log_dir = _get_app_root() / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)

        dlg = QDialog(gui)
        dlg.setWindowTitle(tr("sysmaint_logdir_title"))
        dlg.setMinimumWidth(320)
        layout = QVBoxLayout(dlg)
        layout.addWidget(QLabel(tr("sysmaint_logdir_prompt")))

        btn_layout = QHBoxLayout()

        def _open_error():
            _open_path_in_file_manager(log_dir, select=True)
            gui.add_log(tr("sysmaint_logdir_opened_err").format(path=log_dir), "info")

        def _open_all():
            _open_path_in_file_manager(log_dir, select=False)
            gui.add_log(tr("sysmaint_logdir_opened_all").format(path=log_dir), "info")

        error_btn = QPushButton(tr("sysmaint_logdir_err_btn"))
        error_btn.setToolTip(tr("sysmaint_logdir_err_tip"))
        error_btn.clicked.connect(_open_error)

        all_btn = QPushButton(tr("sysmaint_logdir_all_btn"))
        all_btn.setToolTip(tr("sysmaint_logdir_all_tip"))
        all_btn.clicked.connect(_open_all)

        btn_layout.addWidget(error_btn)
        btn_layout.addWidget(all_btn)
        layout.addLayout(btn_layout)

        close_box = QDialogButtonBox(QDialogButtonBox.Close)
        close_box.rejected.connect(dlg.reject)
        layout.addWidget(close_box)

        exec_dialog(dlg)

    def on_open_update_packages(self) -> None:
        """打开更新包管理对话框。"""
        gui = self._gui
        pkg_dir = _get_app_root() / "config" / "update_packages"
        pkg_dir.mkdir(parents=True, exist_ok=True)

        dlg = QDialog(gui)
        dlg.setWindowTitle(tr("sysmaint_pkg_title"))
        dlg.setMinimumSize(550, 400)
        dlg.setAcceptDrops(True)
        layout = QVBoxLayout(dlg)
        layout.addWidget(QLabel(tr("sysmaint_pkg_dir_label").format(path=pkg_dir)))

        pkg_list = QListWidget()
        zip_files = list(pkg_dir.glob("*.zip"))
        for z in sorted(zip_files, key=lambda p: p.stat().st_mtime, reverse=True):
            size_mb = z.stat().st_size / (1024 * 1024)
            item = QListWidgetItem(f"{z.name}  ({size_mb:.1f} MB)")
            item.setData(0x100, str(z))
            pkg_list.addItem(item)
        layout.addWidget(pkg_list)

        btn_layout = QHBoxLayout()
        open_dir_btn = QPushButton(tr("sysmaint_pkg_btn_open"))
        apply_btn = QPushButton(tr("sysmaint_pkg_btn_apply"))
        generate_btn = QPushButton(tr("sysmaint_pkg_btn_gen"))

        def _open_dir():
            _open_path_in_file_manager(pkg_dir, select=False)

        def _apply_selected():
            selected = pkg_list.currentItem()
            if not selected:
                QMessageBox.warning(dlg, tr("sysmaint_notice_title"), tr("sysmaint_pkg_select_first"))
                return
            zip_path = selected.data(0x100)
            try:
                success = gui.auto_updater.download_update(zip_path)
                if success:
                    QMessageBox.information(gui, tr("sysmaint_pkg_ok_title"), tr("sysmaint_pkg_ok_msg"))
                else:
                    QMessageBox.warning(gui, tr("sysmaint_pkg_fail_title"), tr("sysmaint_pkg_fail_msg"))
            except Exception as e:
                QMessageBox.warning(
                    gui,
                    tr("sysmaint_pkg_fail_title"),
                    tr("sysmaint_pkg_fail_exc").format(err=e),
                )

        def _generate_package():
            backup_dir = _get_app_root() / "config" / "backup"
            manifests = (
                sorted(backup_dir.rglob("manifest.json"), key=lambda p: p.stat().st_mtime, reverse=True)
                if backup_dir.exists()
                else []
            )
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
                    tr("sysmaint_pkg_gen_ok_title"),
                    tr("sysmaint_pkg_gen_ok_msg").format(
                        kind=info["type"],
                        kb=pkg_size / 1024,
                        pct=info["size_reduction_pct"],
                    ),
                )
            else:
                QMessageBox.warning(
                    dlg,
                    tr("sysmaint_pkg_gen_fail_title"),
                    info.get("error", tr("sysmaint_unknown_err")),
                )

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

        exec_dialog(dlg)

    def _populate_version_check_list(self, ver_list: QListWidget) -> None:
        gui = self._gui
        ver_list.clear()
        valid_txt = tr("sysmaint_vm_status_valid")
        invalid_txt = tr("sysmaint_vm_status_invalid_short")
        for name, meta in sorted(gui.sys_gmx_versions.items()):
            item = QListWidgetItem(f"{name}  ({meta.size_mb:.0f} MB, {valid_txt if meta.valid else invalid_txt})")
            item.setData(0x100, name)
            item.setCheckState(Qt.Unchecked)
            ver_list.addItem(item)

    def on_version_management(self) -> None:
        """版本管理对话框：批量导入/导出 GROMACS 版本。"""
        gui = self._gui
        dlg = QDialog(gui)
        dlg.setWindowTitle(tr("sysmaint_io_title"))
        dlg.setMinimumSize(550, 480)
        layout = QVBoxLayout(dlg)

        bridge = _MainThreadBridge(dlg)

        header_layout = QHBoxLayout()
        header_layout.addWidget(QLabel(tr("sysmaint_io_header")))
        header_layout.addStretch()
        layout.addLayout(header_layout)

        ver_list = QListWidget()
        self._populate_version_check_list(ver_list)
        layout.addWidget(ver_list)

        select_layout = QHBoxLayout()
        select_all_btn = QPushButton(tr("sysmaint_io_select_all"))
        clear_all_btn = QPushButton(tr("sysmaint_io_clear_all"))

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
        export_btn = QPushButton(tr("sysmaint_io_btn_export"))
        export_btn.setToolTip(tr("sysmaint_io_tip_export"))
        import_btn = QPushButton(tr("sysmaint_io_btn_import"))
        import_btn.setToolTip(tr("sysmaint_io_tip_import"))
        refresh_btn = QPushButton(tr("sysmaint_vm_btn_refresh"))

        progress = QProgressBar()
        progress.setVisible(False)

        def _do_export():
            checked_names = []
            for i in range(ver_list.count()):
                item = ver_list.item(i)
                if item.checkState() == Qt.Checked:
                    checked_names.append(item.data(0x100))
            if not checked_names:
                QMessageBox.warning(dlg, tr("sysmaint_notice_title"), tr("sysmaint_io_select_one"))
                return
            export_dir = QFileDialog.getExistingDirectory(dlg, tr("sysmaint_io_pick_dir"))
            if not export_dir:
                return
            progress.setVisible(True)
            progress.setRange(0, len(checked_names))
            progress.setValue(0)
            export_btn.setEnabled(False)
            import_btn.setEnabled(False)

            def _export_thread():
                exported, errors = gui.version_manager.export_versions(checked_names, export_dir)
                result_msg = tr("sysmaint_io_export_done").format(ok=exported, total=len(checked_names))
                if errors:
                    result_msg += f"\n\n{tr('sysmaint_io_issues')}\n" + "\n".join(errors)

                def _finish():
                    dlg.accept()
                    QMessageBox.information(gui, tr("sysmaint_io_export_title"), result_msg)

                bridge.invoke.emit(_finish)

            threading.Thread(target=_export_thread, daemon=True).start()

        def _do_import():
            zip_files, _ = QFileDialog.getOpenFileNames(
                dlg, tr("sysmaint_io_pick_zip"), "", tr("sysmaint_io_zip_filter")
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
                result_msg = tr("sysmaint_io_import_done").format(ok=imported, total=len(zip_files))
                if conflicts:
                    result_msg += f"\n\n{tr('sysmaint_notice_title')}:\n" + "\n".join(conflicts)

                def _finish():
                    dlg.accept()
                    QMessageBox.information(gui, tr("sysmaint_io_import_title"), result_msg)
                    self.refresh_version_list()

                bridge.invoke.emit(_finish)

            threading.Thread(target=_import_thread, daemon=True).start()

        def _do_refresh():
            gui.sys_gmx_versions = gui.version_manager.scan_versions(
                filter_invalid=False, deduplicate=False
            )
            self._populate_version_check_list(ver_list)
            gui.add_log(
                tr("sysmaint_io_refreshed").format(count=len(gui.sys_gmx_versions)),
                "info",
            )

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

        exec_dialog(dlg)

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
        gui.add_log(
            tr("sysmaint_combo_refreshed").format(count=len(gui.sys_gmx_versions)),
            "info",
        )

    def on_show_all_versions_changed(self, state: int) -> None:
        """显示所有版本开关切换回调。"""
        gui = self._gui
        show_all = state == Qt.Checked or (isinstance(state, int) and state == 2)
        mode_text = tr("sysmaint_mode_all") if show_all else tr("sysmaint_mode_valid")
        gui.logger.info(tr("sysmaint_mode_changed_log").format(mode=mode_text))
        gui.sys_gmx_versions = gui.version_manager.scan_versions(
            filter_invalid=not show_all, deduplicate=not show_all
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
            tr("sysmaint_mode_refreshed").format(mode=mode_text, count=len(gui.sys_gmx_versions)),
            "info",
        )

    def _apply_version_hardware_profile(self, gpu_str: str) -> None:
        """根据选中版本 GPU 支持情况及宿主机硬件自动配置 GPU 开关与线程数。"""
        gui = self._gui
        gpu_supported = _gromacs_gpu_supported(gpu_str)
        gpu_available = gui.sys_gpu_info["available"]

        if gpu_supported and gpu_available:
            gui.cfg_gpu.setEnabled(True)
            gui.cfg_gpu.setChecked(True)
            gui.cfg_gpu_id.setEnabled(True)
            recommended_nt = min(8, max(4, gui.sys_cpu_cores // 2))
            gui.cfg_nt.setValue(recommended_nt)
            gui.add_log(tr("sysmaint_hw_gpu_nt").format(nt=recommended_nt), "info")
        elif gpu_supported and not gpu_available:
            gui.cfg_gpu.setEnabled(False)
            gui.cfg_gpu.setChecked(False)
            gui.cfg_gpu_id.setEnabled(False)
            recommended_nt = min(gui.sys_cpu_cores, 16)
            gui.cfg_nt.setValue(recommended_nt)
            gui.add_log(tr("sysmaint_hw_nogpu_nt").format(nt=recommended_nt), "info")
        else:
            gui.cfg_gpu.setEnabled(False)
            gui.cfg_gpu.setChecked(False)
            gui.cfg_gpu_id.setEnabled(False)
            recommended_nt = min(gui.sys_cpu_cores, 24)
            gui.cfg_nt.setValue(recommended_nt)
            gui.add_log(tr("sysmaint_hw_cpuonly_nt").format(nt=recommended_nt), "warning")

    def on_version_changed(self, index: int) -> None:
        """GROMACS 版本切换回调。"""
        gui = self._gui
        if not gui.global_pre_check("version"):
            return

        version_name = gui.ver_combo.currentText()
        new_path = gui.ver_combo.itemData(index)
        gui.add_log(tr("sysmaint_switch_start").format(name=version_name) + "...", "info")
        unknown = tr("sysinfo_unknown")

        if hasattr(gui, "version_manager") and gui.version_manager:
            ok = self.switch_gmx_version(version_name)
            if not ok:
                gui.add_log(tr("sysmaint_switch_fail_log").format(msg=version_name), "error")
                return
            meta = gui.version_manager._versions.get(version_name)
            if meta:
                gui.add_log(tr("sysmaint_switched_ok").format(name=version_name), "success")
                if hasattr(gui, "ver_badge_btn"):
                    gui.ver_badge_btn.setText(gui._format_ver_badge_text())
                gui.add_log(
                    tr("sysmaint_ver_meta_line").format(
                        ver=meta.version or unknown,
                        gpu=meta.gpu or unknown,
                        plumed=meta.plumed or unknown,
                        simd=meta.simd or unknown,
                    ),
                    "info",
                )
                if meta.plumed_status in ("broken_library", "missing_files"):
                    gui.add_log(tr("sysmaint_plumed_warn").format(detail=meta.plumed_detail), "warning")
                self._apply_version_hardware_profile(meta.gpu)
        elif new_path and os.path.isfile(new_path):
            gui.gmx_path = new_path
            gui.gmx_version_label = version_name
            gui.add_log(tr("sysmaint_switched_ok").format(name=gui.gmx_version_label), "success")
            ginfo = get_gromacs_version_info(gui.gmx_path)
            # 徽章优先显示真实版本号：复用同一次 gmx --version 结果，避免重复子进程
            gui.gmx_version_text = gui._normalize_gmx_version_text(ginfo.get("version"))
            if hasattr(gui, "ver_badge_btn"):
                gui.ver_badge_btn.setText(gui._format_ver_badge_text())
            gui.add_log(
                tr("sysmaint_ver_meta_line").format(
                    ver=ginfo["version"],
                    gpu=ginfo["gpu"],
                    plumed=ginfo["plumed"],
                    simd=ginfo["simd"],
                ),
                "info",
            )
            self._apply_version_hardware_profile(ginfo["gpu"])

            if "avx_512" in ginfo["simd"].lower() or "avx512" in ginfo["simd"].lower():
                gui.add_log(tr("sysmaint_simd_avx512"), "success")
            elif "avx2" in ginfo["simd"].lower():
                gui.add_log(tr("sysmaint_simd_avx2"), "info")

            perf_recs = get_performance_recommendations(gui.sys_cpu_info, ginfo, gui.sys_gpu_info)
            high_recs = [r for r in perf_recs if r["level"] == "high"]
            if high_recs:
                gui.add_log(tr("sysmaint_perf_opp").format(count=len(high_recs)), "warning")

    def browse_gmx_exe(self) -> None:
        """手动浏览选择 gmx / gmx.exe 可执行文件。"""
        gui = self._gui
        file_path, _ = QFileDialog.getOpenFileName(
            gui,
            tr("sysmaint_browse_title"),
            "",
            tr("sysmaint_browse_filter"),
        )
        if not file_path:
            return
        base_name = os.path.basename(file_path).lower()
        if os.path.isfile(file_path) and base_name in (
            "gmx.exe",
            "gmx",
            "gmx_mpi",
            "gmx_mpi.exe",
        ):
            gui.gmx_path = file_path
            ginfo = get_gromacs_version_info(gui.gmx_path)
            # 目录名只能作为兜底标签；徽章实际显示以探测到的真实版本号为准
            parent_dir = os.path.basename(os.path.dirname(os.path.dirname(file_path)))
            gui.gmx_version_label = parent_dir if parent_dir else tr("sysmaint_browse_custom")
            gui.gmx_version_text = gui._normalize_gmx_version_text(ginfo.get("version"))
            existing_idx = gui.ver_combo.findData(file_path)
            if existing_idx >= 0:
                gui.ver_combo.setCurrentIndex(existing_idx)
            else:
                gui.ver_combo.addItem(gui.gmx_version_label, file_path)
                gui.ver_combo.setCurrentIndex(gui.ver_combo.count() - 1)
            gui.add_log(tr("sysmaint_browse_ok").format(label=gui.gmx_version_label), "success")
            gui.add_log(tr("sysinfo_gmx_path").format(path=file_path), "info")
            if hasattr(gui, "ver_badge_btn"):
                gui.ver_badge_btn.setText(gui._format_ver_badge_text())
            gui.add_log(
                f"  {tr('ver_gmx_ver').format(val=ginfo['version'])}, "
                f"{tr('ver_gmx_gpu').format(val=ginfo['gpu'])}, "
                f"PLUMED: {ginfo['plumed']}",
                "info",
            )
            if hasattr(gui, "global_config"):
                gui.global_config["gmx_path"] = file_path
        else:
            QMessageBox.warning(gui, tr("sysmaint_notice_title"), tr("sysmaint_browse_invalid"))

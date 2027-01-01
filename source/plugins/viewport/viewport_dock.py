# -*- coding: utf-8 -*-
"""Collapsible Real-Time 3D Viewport Plugin Dock (`ViewportDockPanel`)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from gui.i18n import tr
from gui.qt_compat import Qt, QtCore, QtGui, QtWidgets, Signal
from plugins.viewport.ipc_bridge import ViewportIpcBridge
from plugins.viewport.molnova_plugin import MolNovaSidecarPlugin, validate_molnova_executable_path
from plugins.viewport.native_canvas import (
    LiveTrajectoryWatcher,
    NativeQt3DCanvas,
    _MolNovaRenderWorker,
)
from plugins.viewport.protocol import (
    GroFrame,
    SaSlicePreview,
    ViewportSceneState,
    compute_delete_count_from_z_cut,
    compute_sa_deletion_preview,
    export_molnova_scene_bundle,
    parse_gro_frame,
    parse_ndx_atom_map,
)
from plugins.viewport.trajectory_stream import (
    TrajectoryStreamReader,
    infer_covalent_bonds_fast,
    parse_topology_bonds,
)

__all__ = [
    "LiveTrajectoryWatcher",
    "NativeQt3DCanvas",
    "ViewportDockPanel",
    "_MolNovaRenderWorker",
]


class _IpcUiBridge(QtCore.QObject):
    sa_delete_requested = Signal(int)
    ndx_group_requested = Signal(str)
    frame_requested = Signal(int)


class ViewportDockPanel(QtWidgets.QFrame):
    sa_delete_count_synced = Signal(int)
    log_requested = Signal(str, str)

    def __init__(
        self,
        get_work_dir: Callable[[], Optional[str]],
        gui_version: str = "4.4.8",
        configured_molnova_exe: str = "",
        parent: Optional[QtWidgets.QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("viewportDockPanel")
        self._get_work_dir = get_work_dir
        self._gui_version = gui_version
        self._frame: Optional[GroFrame] = None
        self._bonds: List[Tuple[int, int]] = []
        self._traj_reader: Optional[TrajectoryStreamReader] = None
        self._current_frame_idx: int = 0
        self._ndx_groups: Dict[str, List[int]] = {}
        self._sa_context = {"resname": "CF", "atoms_per_mol": 5, "delete_num": 0, "mode": "z_top"}
        self._syncing_slider = False
        self._syncing_traj_slider = False
        self._render_worker: Optional[_MolNovaRenderWorker] = None

        self.molnova = MolNovaSidecarPlugin(configured_exe=configured_molnova_exe, gui_version=gui_version)
        self.ipc = ViewportIpcBridge(on_command=self._on_ipc_command)
        self.watcher = LiveTrajectoryWatcher(parent=self)
        self.watcher.structure_updated.connect(self._on_watched_file_updated)

        self._ipc_cmd_signal_proxy = _IpcUiBridge(self)
        self._ipc_cmd_signal_proxy.sa_delete_requested.connect(self._apply_external_delete_count)
        self._ipc_cmd_signal_proxy.ndx_group_requested.connect(self.select_ndx_group)
        self._ipc_cmd_signal_proxy.frame_requested.connect(self.seek_trajectory_frame)

        self._build_ui()

    def _build_ui(self) -> None:
        self.setMinimumWidth(320)
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(8, 6, 8, 6)
        root.setSpacing(6)

        hdr = QtWidgets.QHBoxLayout()
        hdr.setSpacing(5)
        self.title_lbl = QtWidgets.QLabel(tr("vp_title"))
        self.title_lbl.setStyleSheet("font-weight: bold;")
        hdr.addWidget(self.title_lbl)
        hdr.addStretch(1)

        self.backend_combo = QtWidgets.QComboBox()
        self.backend_combo.addItem(tr("vp_backend_native"), "native")
        self.backend_combo.addItem(tr("vp_backend_molnova"), "molnova_preview")
        self.backend_combo.currentIndexChanged.connect(self._on_backend_changed)
        hdr.addWidget(self.backend_combo)

        self.molnova_win_btn = QtWidgets.QPushButton(tr("vp_open_molnova"))
        self.molnova_win_btn.setProperty("role", "secondaryTool")
        self.molnova_win_btn.clicked.connect(self.open_in_molnova_window)
        hdr.addWidget(self.molnova_win_btn)

        self.pub_render_btn = QtWidgets.QPushButton(tr("vp_pub_render"))
        self.pub_render_btn.setProperty("role", "secondaryTool")
        self.pub_render_btn.clicked.connect(self.export_publication_3d_figure)
        hdr.addWidget(self.pub_render_btn)
        root.addLayout(hdr)

        bar = QtWidgets.QHBoxLayout()
        bar.setSpacing(5)
        self.gro_combo = QtWidgets.QComboBox()
        self.gro_combo.setMinimumWidth(110)
        self.gro_combo.setToolTip(tr("vp_gro_combo_tip"))
        self.gro_combo.currentIndexChanged.connect(self._on_gro_combo_changed)
        bar.addWidget(self.gro_combo, stretch=1)

        self.refresh_btn = QtWidgets.QPushButton(tr("vp_refresh"))
        self.refresh_btn.setProperty("role", "secondaryTool")
        self.refresh_btn.clicked.connect(self.refresh_from_workdir)
        bar.addWidget(self.refresh_btn)

        self.ndx_combo = QtWidgets.QComboBox()
        self.ndx_combo.setToolTip(tr("vp_ndx_combo_tip"))
        self.ndx_combo.addItem(tr("vp_ndx_all_atoms"), "")
        self.ndx_combo.currentIndexChanged.connect(self._on_ndx_combo_changed)
        bar.addWidget(self.ndx_combo, stretch=1)
        root.addLayout(bar)

        self.canvas = NativeQt3DCanvas(self)
        root.addWidget(self.canvas, stretch=1)

        # Trajectory timeline scrubber (auto-enabled for .xtc and multi-frame .gro)
        traj_frame = QtWidgets.QFrame()
        traj_layout = QtWidgets.QHBoxLayout(traj_frame)
        traj_layout.setContentsMargins(0, 1, 0, 1)
        traj_layout.setSpacing(5)

        self.prev_frame_btn = QtWidgets.QPushButton("◀")
        self.prev_frame_btn.setFixedWidth(26)
        self.prev_frame_btn.setEnabled(False)
        self.prev_frame_btn.setToolTip(tr("vp_prev_frame_tip"))
        self.prev_frame_btn.clicked.connect(lambda: self.seek_trajectory_frame(self._current_frame_idx - 1))
        traj_layout.addWidget(self.prev_frame_btn)

        self.traj_slider = QtWidgets.QSlider(Qt.Horizontal)
        self.traj_slider.setRange(0, 0)
        self.traj_slider.setEnabled(False)
        self.traj_slider.valueChanged.connect(self._on_traj_slider_changed)
        traj_layout.addWidget(self.traj_slider, stretch=1)

        self.next_frame_btn = QtWidgets.QPushButton("▶")
        self.next_frame_btn.setFixedWidth(26)
        self.next_frame_btn.setEnabled(False)
        self.next_frame_btn.setToolTip(tr("vp_next_frame_tip"))
        self.next_frame_btn.clicked.connect(lambda: self.seek_trajectory_frame(self._current_frame_idx + 1))
        traj_layout.addWidget(self.next_frame_btn)

        self.traj_info_lbl = QtWidgets.QLabel(tr("vp_single_frame"))
        self.traj_info_lbl.setStyleSheet("font-size: 11px;")
        traj_layout.addWidget(self.traj_info_lbl)
        root.addWidget(traj_frame)

        sa_frame = QtWidgets.QFrame()
        sa_layout = QtWidgets.QHBoxLayout(sa_frame)
        sa_layout.setContentsMargins(0, 2, 0, 2)
        sa_layout.setSpacing(6)

        self.sa_toggle_cb = QtWidgets.QCheckBox(tr("vp_sa_toggle"))
        self.sa_toggle_cb.toggled.connect(self._on_sa_toggle_changed)
        sa_layout.addWidget(self.sa_toggle_cb)

        self.sa_z_slider = QtWidgets.QSlider(Qt.Horizontal)
        self.sa_z_slider.setRange(0, 1000)
        self.sa_z_slider.setValue(850)
        self.sa_z_slider.setEnabled(False)
        self.sa_z_slider.setToolTip(tr("vp_sa_slider_tip"))
        self.sa_z_slider.valueChanged.connect(self._on_z_slider_dragged)
        sa_layout.addWidget(self.sa_z_slider, stretch=1)

        self.sa_info_lbl = QtWidgets.QLabel("Z=-- nm")
        sa_layout.addWidget(self.sa_info_lbl)
        root.addWidget(sa_frame)

        foot = QtWidgets.QHBoxLayout()
        foot.setSpacing(6)
        self.status_lbl = QtWidgets.QLabel(tr("vp_ipc_standby"))
        self.status_lbl.setStyleSheet("font-size: 11px; color: #94A3B8;")
        foot.addWidget(self.status_lbl, stretch=1)

        self.cfg_molnova_btn = QtWidgets.QPushButton(tr("vp_set_molnova"))
        self.cfg_molnova_btn.setProperty("role", "secondaryTool")
        self.cfg_molnova_btn.clicked.connect(self._browse_molnova_exe)
        foot.addWidget(self.cfg_molnova_btn)
        root.addLayout(foot)

    def retranslate_ui(self, lang: str) -> None:
        """动态切换中英文：刷新视口插件全部可见文案（含底部 IPC 状态栏），不改变任何运行状态。"""
        self.title_lbl.setText(tr("vp_title", lang=lang))
        self.backend_combo.setItemText(0, tr("vp_backend_native", lang=lang))
        self.backend_combo.setItemText(1, tr("vp_backend_molnova", lang=lang))
        self.molnova_win_btn.setText(tr("vp_open_molnova", lang=lang))
        self.pub_render_btn.setText(tr("vp_pub_render", lang=lang))
        self.refresh_btn.setText(tr("vp_refresh", lang=lang))
        self.gro_combo.setToolTip(tr("vp_gro_combo_tip", lang=lang))
        self.ndx_combo.setToolTip(tr("vp_ndx_combo_tip", lang=lang))
        if self.ndx_combo.count() > 0:
            self.ndx_combo.setItemText(0, tr("vp_ndx_all_atoms", lang=lang))
        self.prev_frame_btn.setToolTip(tr("vp_prev_frame_tip", lang=lang))
        self.next_frame_btn.setToolTip(tr("vp_next_frame_tip", lang=lang))
        self.sa_toggle_cb.setText(tr("vp_sa_toggle", lang=lang))
        self.sa_z_slider.setToolTip(tr("vp_sa_slider_tip", lang=lang))
        self.cfg_molnova_btn.setText(tr("vp_set_molnova", lang=lang))
        self._update_trajectory_controls()
        self._update_status_footer()
        self.canvas.update()

    def ensure_ipc_started(self) -> None:
        if not self.ipc.is_running:
            self.ipc.start()
        self._update_status_footer()

    def shutdown(self) -> None:
        self.watcher.stop_watching()
        self.molnova.stop_companion_window()
        self.ipc.stop()

    def _update_status_footer(self) -> None:
        wd = self._get_work_dir() or ""
        mn_ok = self.molnova.is_available(work_dir=wd)
        if self.ipc.is_running:
            ipc_txt = tr("vp_ipc_listening").format(port=self.ipc.port)
        else:
            ipc_txt = tr("vp_ipc_footer_standby")
        mn_txt = tr("vp_molnova_ready") if mn_ok else tr("vp_molnova_missing")
        self.status_lbl.setText(f"{ipc_txt} · {mn_txt}")

    def _browse_molnova_exe(self) -> None:
        wd = self._get_work_dir() or os.getcwd()
        fname, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, tr("vp_dlg_select_exe"), "", "Executable (molnova molnova.exe);;All (*)"
        )
        if not fname:
            return
        ok, err = validate_molnova_executable_path(fname, work_dir=wd)
        if not ok:
            QtWidgets.QMessageBox.warning(self, tr("vp_dlg_exe_invalid"), err)
            return
        self.molnova.set_executable(fname)
        self._update_status_footer()
        self.log_requested.emit(tr("vp_log_bound").format(path=fname), "success")

    def refresh_from_workdir(self) -> None:
        self.ensure_ipc_started()
        wd = self._get_work_dir()
        if not wd or not os.path.isdir(wd):
            return
        p_wd = Path(wd)
        candidates = sorted(
            [
                p
                for p in (*p_wd.glob("*.gro"), *p_wd.glob("*.xtc"))
                if not p.name.startswith("preview_tagged")
            ],
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        current_path = self.gro_combo.currentData()
        self.gro_combo.blockSignals(True)
        self.gro_combo.clear()
        for cp in candidates:
            self.gro_combo.addItem(cp.name, str(cp))
        if current_path:
            idx = self.gro_combo.findData(current_path)
            if idx >= 0:
                self.gro_combo.setCurrentIndex(idx)
        self.gro_combo.blockSignals(False)

        ndxs = sorted(p_wd.glob("*.ndx"), key=lambda p: p.stat().st_mtime, reverse=True)
        if ndxs:
            self.load_ndx_file(str(ndxs[0]))

        if self.gro_combo.count() > 0:
            self.load_structure_file(str(self.gro_combo.currentData()))
        self._update_status_footer()

    def _resolve_template_and_bonds(self, file_path: Path, atom_count: int) -> Tuple[Optional[GroFrame], List[Tuple[int, int]]]:
        wd = Path(self._get_work_dir() or str(file_path.parent))
        tpl: Optional[GroFrame] = None
        if file_path.suffix.lower() == ".xtc":
            for gp in sorted(wd.glob("*.gro"), key=lambda p: p.stat().st_mtime, reverse=True):
                if gp.name.startswith("preview_tagged"):
                    continue
                try:
                    cand = parse_gro_frame(gp)
                    if atom_count <= 0 or cand.atom_count == atom_count:
                        tpl = cand
                        break
                except Exception:
                    continue
        bonds: List[Tuple[int, int]] = []
        tops = sorted(wd.glob("*.top"), key=lambda p: p.stat().st_mtime, reverse=True)
        if tops and atom_count > 0:
            bonds = parse_topology_bonds(tops[0], atom_count)
        return tpl, bonds

    def _on_watched_file_updated(self, path: str) -> None:
        # On live MD growth, jump automatically to the latest frame
        if self.load_structure_file(path) and self._traj_reader and self._traj_reader.frame_count > 1:
            self.seek_trajectory_frame(self._traj_reader.frame_count - 1)

    def load_structure_file(self, struct_or_traj_path: str) -> bool:
        if not struct_or_traj_path or not os.path.isfile(struct_or_traj_path):
            return False
        fp = Path(struct_or_traj_path)
        ext = fp.suffix.lower()
        try:
            if ext == ".xtc":
                tpl, bonds = self._resolve_template_and_bonds(fp, 0)
                reader = TrajectoryStreamReader(fp, template_frame=tpl)
                if reader.frame_count == 0:
                    raise ValueError(tr("vp_err_no_xtc_frames"))
                if tpl is None and reader.frames[0].natoms > 0:
                    tpl, bonds = self._resolve_template_and_bonds(fp, reader.frames[0].natoms)
                    reader.template_frame = tpl
                elif not bonds and reader.frames[0].natoms > 0:
                    _, bonds = self._resolve_template_and_bonds(fp, reader.frames[0].natoms)
                self._traj_reader = reader
                self._current_frame_idx = 0
                self._frame = reader.read_frame(0)
                self._bonds = bonds or infer_covalent_bonds_fast(self._frame.atoms)
            else:
                reader = TrajectoryStreamReader(fp)
                if reader.frame_count > 1:
                    self._traj_reader = reader
                    self._current_frame_idx = 0
                    self._frame = reader.read_frame(0)
                else:
                    self._traj_reader = None
                    self._current_frame_idx = 0
                    self._frame = parse_gro_frame(fp)
                _, bonds = self._resolve_template_and_bonds(fp, self._frame.atom_count)
                self._bonds = bonds or infer_covalent_bonds_fast(self._frame.atoms)
        except Exception as exc:
            self.log_requested.emit(tr("vp_log_parse_failed").format(name=fp.name, err=exc), "warning")
            return False

        idx = self.gro_combo.findData(struct_or_traj_path)
        if idx < 0:
            self.gro_combo.blockSignals(True)
            self.gro_combo.insertItem(0, fp.name, struct_or_traj_path)
            self.gro_combo.setCurrentIndex(0)
            self.gro_combo.blockSignals(False)

        self._update_trajectory_controls()
        self._refresh_scene_presentation()
        return True

    def load_trajectory_file(self, xtc_path: str) -> bool:
        """Convenience alias for loading binary `.xtc` or multi-frame `.gro` trajectories."""
        return self.load_structure_file(xtc_path)

    def _update_trajectory_controls(self) -> None:
        n_frames = self._traj_reader.frame_count if self._traj_reader is not None else 1
        has_multi = n_frames > 1
        self._syncing_traj_slider = True
        self.traj_slider.setRange(0, max(0, n_frames - 1))
        self.traj_slider.setValue(self._current_frame_idx if has_multi else 0)
        self._syncing_traj_slider = False
        self.traj_slider.setEnabled(has_multi)
        self.prev_frame_btn.setEnabled(has_multi and self._current_frame_idx > 0)
        self.next_frame_btn.setEnabled(has_multi and self._current_frame_idx < n_frames - 1)
        if has_multi and self._traj_reader is not None:
            meta = self._traj_reader.frames[self._current_frame_idx]
            backend_tag = {
                "chemfiles": "chemfiles",
                "mdtraj": "mdtraj",
                "pure_python": "py-xtc",
                "gro_text": "gro",
            }.get(self._traj_reader.active_backend, self._traj_reader.active_backend)
            self.traj_info_lbl.setText(
                f"{tr('vp_frame_prefix')} {self._current_frame_idx + 1}/{n_frames} · {meta.time_ps:.2f} ps [{backend_tag}]"
            )
        else:
            self.traj_info_lbl.setText(tr("vp_single_frame"))

    def seek_trajectory_frame(self, frame_index: int) -> bool:
        if self._traj_reader is None or self._traj_reader.frame_count == 0:
            return False
        clamped = max(0, min(self._traj_reader.frame_count - 1, int(frame_index)))
        try:
            self._frame = self._traj_reader.read_frame(clamped)
            self._current_frame_idx = clamped
        except Exception as exc:
            self.log_requested.emit(tr("vp_log_read_frame_failed").format(idx=clamped, err=exc), "warning")
            return False
        self._update_trajectory_controls()
        self._refresh_scene_presentation()
        return True

    def _on_traj_slider_changed(self, value: int) -> None:
        if not self._syncing_traj_slider:
            self.seek_trajectory_frame(value)

    def load_ndx_file(self, ndx_path: str) -> None:
        self._ndx_groups = parse_ndx_atom_map(ndx_path)
        prev_grp = self.ndx_combo.currentData() or ""
        self.ndx_combo.blockSignals(True)
        self.ndx_combo.clear()
        self.ndx_combo.addItem(tr("vp_ndx_all_atoms"), "")
        for name, atoms in self._ndx_groups.items():
            self.ndx_combo.addItem(f"{name} ({len(atoms)})", name)
        if prev_grp:
            idx = self.ndx_combo.findData(prev_grp)
            if idx >= 0:
                self.ndx_combo.setCurrentIndex(idx)
        self.ndx_combo.blockSignals(False)

    def select_ndx_group(self, group_name: str) -> None:
        idx = self.ndx_combo.findData(group_name)
        if idx >= 0:
            self.ndx_combo.setCurrentIndex(idx)
        else:
            self._refresh_scene_presentation()

    def sync_sa_parameters(self, resname: str, atoms_per_mol: int, delete_num: int, mode: str) -> None:
        self._sa_context.update(
            {
                "resname": resname.strip() or "CF",
                "atoms_per_mol": max(1, int(atoms_per_mol)),
                "delete_num": max(0, int(delete_num)),
                "mode": mode,
            }
        )
        if self.sa_toggle_cb.isChecked():
            self._refresh_scene_presentation()

    def build_current_scene_state(self, dpi: int = 300, background: str = "white") -> ViewportSceneState:
        sel_path = str(self.gro_combo.currentData() or (self._frame.source_path if self._frame else ""))
        wd = self._get_work_dir() or (str(Path(sel_path).parent) if sel_path else "")
        xtc_cand = sel_path if sel_path.lower().endswith(".xtc") else ""
        gro_path = sel_path if not sel_path.lower().endswith(".xtc") else ""
        top_cand = ""
        if wd and os.path.isdir(wd):
            if not gro_path:
                gros = sorted(
                    [p for p in Path(wd).glob("*.gro") if not p.name.startswith("preview_tagged")],
                    key=lambda p: p.stat().st_mtime,
                    reverse=True,
                )
                if gros:
                    gro_path = str(gros[0])
            if not xtc_cand:
                xtcs = sorted(Path(wd).glob("*.xtc"), key=lambda p: p.stat().st_mtime, reverse=True)
                if xtcs:
                    xtc_cand = str(xtcs[0])
            tops = sorted(Path(wd).glob("*.top"), key=lambda p: p.stat().st_mtime, reverse=True)
            if tops:
                top_cand = str(tops[0])

        grp = str(self.ndx_combo.currentData() or "")
        hl_atoms = set(self._ndx_groups.get(grp, [])) if grp else set()

        sa_prev: Optional[SaSlicePreview] = None
        if self._frame is not None and self.sa_toggle_cb.isChecked():
            sa_prev = compute_sa_deletion_preview(
                frame=self._frame,
                solvent_resname=str(self._sa_context["resname"]),
                atoms_per_mol=int(self._sa_context["atoms_per_mol"]),
                delete_molecules=int(self._sa_context["delete_num"]),
                mode=str(self._sa_context["mode"]),
            )

        return ViewportSceneState(
            structure_path=gro_path or sel_path,
            trajectory_path=xtc_cand,
            topology_path=top_cand,
            frame_index=self._current_frame_idx,
            highlighted_ndx_group=grp,
            highlighted_atoms_1based=hl_atoms,
            sa_preview=sa_prev,
            background=background,
            dpi=dpi,
            title=self._frame.title if self._frame else "GROMACS-GUI 3D Scene",
        )

    def _refresh_scene_presentation(self) -> None:
        state = self.build_current_scene_state(dpi=150, background="dark")
        sa = state.sa_preview
        if sa is not None and self._frame is not None:
            self.sa_info_lbl.setText(
                f"Z={sa.z_cut_nm:.2f} nm ({sa.delete_molecules}/{sa.total_solvent_molecules} {sa.solvent_resname})"
            )
            span = max(1e-6, sa.z_max_nm - sa.z_min_nm)
            ratio = max(0.0, min(1.0, (sa.z_cut_nm - sa.z_min_nm) / span))
            self._syncing_slider = True
            self.sa_z_slider.setValue(int(round(ratio * 1000)))
            self._syncing_slider = False
        else:
            self.sa_info_lbl.setText("Z=-- nm")

        self.canvas.set_scene_data(
            frame=self._frame,
            highlighted_atoms=state.highlighted_atoms_1based,
            sa_preview=sa,
            bonds=self._bonds,
        )

        if self.ipc.is_running and state.structure_path:
            self.ipc.broadcast_event(
                "scene.sync",
                {
                    "structure": state.structure_path,
                    "trajectory": state.trajectory_path,
                    "frame_index": state.frame_index,
                    "ndx_group": state.highlighted_ndx_group,
                    "highlighted_count": len(state.highlighted_atoms_1based),
                    "sa_preview": (
                        {
                            "mode": sa.mode,
                            "solvent": sa.solvent_resname,
                            "delete_molecules": sa.delete_molecules,
                            "z_cut_nm": sa.z_cut_nm,
                        }
                        if sa
                        else None
                    ),
                },
            )

        if self.backend_combo.currentData() == "molnova_preview" and state.structure_path:
            self._trigger_async_molnova_preview(state)

    def _trigger_async_molnova_preview(self, state: ViewportSceneState) -> None:
        wd = self._get_work_dir() or str(Path(state.structure_path).parent)
        if not self.molnova.is_available(work_dir=wd):
            self.canvas.set_gpu_pixmap(None, active=False)
            return
        if self._render_worker is not None and self._render_worker.isRunning():
            return
        out_png = str(Path(wd) / ".gmx_gui_viewport" / "live_preview.png")
        self._render_worker = _MolNovaRenderWorker(
            plugin=self.molnova,
            work_dir=wd,
            state=state,
            frame=self._frame,
            out_path=out_png,
            width=max(480, self.canvas.width() * 2),
            height=max(360, self.canvas.height() * 2),
            dpi=150,
            transparent=False,
            is_publication=False,
        )
        self._render_worker.finished_render.connect(self._on_async_render_done)
        self._render_worker.start()

    def _on_async_render_done(self, ok: bool, detail: str, is_pub: bool) -> None:
        if is_pub:
            if ok:
                self.log_requested.emit(tr("vp_log_pub_ok").format(path=detail), "success")
            else:
                self.log_requested.emit(tr("vp_log_pub_fail").format(err=detail), "error")
            return
        if ok and os.path.isfile(detail):
            pix = QtGui.QPixmap(detail)
            self.canvas.set_gpu_pixmap(pix, active=(self.backend_combo.currentData() == "molnova_preview"))
        else:
            self.canvas.set_gpu_pixmap(None, active=False)

    def open_in_molnova_window(self) -> None:
        state = self.build_current_scene_state(dpi=300, background="white")
        if not state.structure_path:
            self.log_requested.emit(tr("vp_warn_no_structure"), "warning")
            return
        wd = self._get_work_dir() or str(Path(state.structure_path).parent)
        if not self.molnova.is_available(work_dir=wd):
            scene_path, _ = export_molnova_scene_bundle(wd, state, frame=self._frame, gui_version=self._gui_version)
            self.log_requested.emit(tr("vp_log_scene_bundle").format(path=scene_path), "info")
            return
        ok, msg = self.molnova.launch_companion_window(wd, state, frame=self._frame)
        self.log_requested.emit(
            tr("vp_log_companion_ok").format(msg=msg) if ok else tr("vp_log_companion_fail").format(msg=msg),
            "success" if ok else "error",
        )

    def export_publication_3d_figure(self) -> None:
        state = self.build_current_scene_state(dpi=600, background="transparent")
        if not state.structure_path:
            self.log_requested.emit(tr("vp_warn_no_structure_render"), "warning")
            return
        wd = self._get_work_dir() or str(Path(state.structure_path).parent)
        out_dir = Path(wd) / "figures_3d"
        out_dir.mkdir(parents=True, exist_ok=True)
        stem = Path(state.structure_path).stem
        out_png = out_dir / f"{stem}_molnova_600dpi.png"

        if not self.molnova.is_available(work_dir=wd):
            img = self.canvas.render_to_image(1920, 1440)
            img.save(str(out_png), "PNG")
            export_molnova_scene_bundle(wd, state, frame=self._frame, gui_version=self._gui_version)
            self.log_requested.emit(tr("vp_log_fallback_export").format(path=out_png), "info")
            return

        self._render_worker = _MolNovaRenderWorker(
            plugin=self.molnova,
            work_dir=wd,
            state=state,
            frame=self._frame,
            out_path=str(out_png),
            width=2400,
            height=1800,
            dpi=600,
            transparent=True,
            is_publication=True,
        )
        self._render_worker.finished_render.connect(self._on_async_render_done)
        self._render_worker.start()

    def _on_gro_combo_changed(self, _index: int) -> None:
        path = self.gro_combo.currentData()
        if path:
            self.load_structure_file(str(path))

    def _on_ndx_combo_changed(self, _index: int) -> None:
        self._refresh_scene_presentation()

    def _on_backend_changed(self, _index: int) -> None:
        if self.backend_combo.currentData() == "native":
            self.canvas.set_gpu_pixmap(None, active=False)
        else:
            self._refresh_scene_presentation()

    def _on_sa_toggle_changed(self, checked: bool) -> None:
        self.sa_z_slider.setEnabled(checked)
        self._refresh_scene_presentation()

    def _on_z_slider_dragged(self, value: int) -> None:
        if self._syncing_slider or self._frame is None or not self.sa_toggle_cb.isChecked():
            return
        z_min, z_max = self._frame.z_bounds_nm
        if self._frame.box_nm[2] > 0:
            z_min = min(z_min, 0.0)
            z_max = max(z_max, self._frame.box_nm[2])
        z_cut = z_min + (z_max - z_min) * (float(value) / 1000.0)
        new_del = compute_delete_count_from_z_cut(
            frame=self._frame,
            solvent_resname=str(self._sa_context["resname"]),
            atoms_per_mol=int(self._sa_context["atoms_per_mol"]),
            z_cut_nm=z_cut,
            mode=str(self._sa_context["mode"]),
        )
        self._sa_context["delete_num"] = new_del
        self.sa_delete_count_synced.emit(new_del)
        self._refresh_scene_presentation()

    def _on_ipc_command(self, cmd: str, payload: Dict[str, object]) -> Dict[str, object]:
        if cmd == "sa.set_delete_count":
            cnt = max(0, int(payload.get("delete_molecules", 0)))  # type: ignore[arg-type]
            self._ipc_cmd_signal_proxy.sa_delete_requested.emit(cnt)
            return {"accepted": True, "delete_molecules": cnt}
        if cmd == "ndx.select_group":
            grp = str(payload.get("group", ""))
            self._ipc_cmd_signal_proxy.ndx_group_requested.emit(grp)
            return {"accepted": True, "group": grp}
        if cmd == "trajectory.seek_frame":
            f_idx = max(0, int(payload.get("frame_index", 0)))  # type: ignore[arg-type]
            self._ipc_cmd_signal_proxy.frame_requested.emit(f_idx)
            return {"accepted": True, "frame_index": f_idx}
        return {"accepted": False, "reason": f"unknown_cmd:{cmd}"}

    def _apply_external_delete_count(self, count: int) -> None:
        self._sa_context["delete_num"] = count
        if not self.sa_toggle_cb.isChecked():
            self.sa_toggle_cb.setChecked(True)
        self.sa_delete_count_synced.emit(count)
        self._refresh_scene_presentation()

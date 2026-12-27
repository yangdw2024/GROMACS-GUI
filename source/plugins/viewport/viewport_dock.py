# -*- coding: utf-8 -*-
"""Collapsible Real-Time 3D Viewport Plugin Dock (`ViewportDockPanel`) & Built-In Interactive 3D Canvas."""

from __future__ import annotations

import math
import os
from pathlib import Path
from typing import Callable, Dict, List, Optional, Set, Tuple

from gui.qt_compat import Qt, QtCore, QtGui, QtWidgets, Signal
from plugins.viewport.ipc_bridge import ViewportIpcBridge
from plugins.viewport.molnova_plugin import MolNovaSidecarPlugin, validate_molnova_executable_path
from plugins.viewport.protocol import (
    ELEMENT_COLORS_HEX,
    GroFrame,
    SaSlicePreview,
    ViewportSceneState,
    compute_delete_count_from_z_cut,
    compute_sa_deletion_preview,
    export_molnova_scene_bundle,
    parse_gro_frame,
    parse_ndx_atom_map,
)


class _MolNovaRenderWorker(QtCore.QThread):
    finished_render = Signal(bool, str, bool)

    def __init__(
        self,
        plugin: MolNovaSidecarPlugin,
        work_dir: str,
        state: ViewportSceneState,
        frame: Optional[GroFrame],
        out_path: str,
        width: int,
        height: int,
        dpi: int,
        transparent: bool,
        is_publication: bool = False,
    ) -> None:
        super().__init__()
        self._plugin = plugin
        self._work_dir = work_dir
        self._state = state
        self._frame = frame
        self._out_path = out_path
        self._width = width
        self._height = height
        self._dpi = dpi
        self._transparent = transparent
        self._is_pub = is_publication

    def run(self) -> None:
        ok, detail = self._plugin.render_offscreen_image(
            work_dir=self._work_dir,
            state=self._state,
            out_image=self._out_path,
            frame=self._frame,
            width=self._width,
            height=self._height,
            dpi=self._dpi,
            transparent=self._transparent,
        )
        self.finished_render.emit(ok, detail, self._is_pub)


class NativeQt3DCanvas(QtWidgets.QWidget):
    """Zero-dependency interactive 3D molecular & SA Z-cutting-plane canvas (`QPainter`)."""

    def __init__(self, parent: Optional[QtWidgets.QWidget] = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(260, 220)
        self._frame: Optional[GroFrame] = None
        self._highlighted_atoms: Set[int] = set()
        self._sa_preview: Optional[SaSlicePreview] = None
        self._gpu_pixmap: Optional[QtGui.QPixmap] = None
        self._use_gpu_pixmap: bool = False

        self.yaw_deg: float = -32.0
        self.pitch_deg: float = 18.0
        self.zoom: float = 1.0
        self.pan_px: Tuple[float, float] = (0.0, 0.0)
        self._last_mouse_pos: Optional[QtCore.QPoint] = None
        self._drag_button: int = 0

    def set_scene_data(
        self,
        frame: Optional[GroFrame],
        highlighted_atoms: Optional[Set[int]] = None,
        sa_preview: Optional[SaSlicePreview] = None,
    ) -> None:
        self._frame = frame
        self._highlighted_atoms = set(highlighted_atoms or set())
        self._sa_preview = sa_preview
        self.update()

    def set_gpu_pixmap(self, pixmap: Optional[QtGui.QPixmap], active: bool = True) -> None:
        self._gpu_pixmap = pixmap
        self._use_gpu_pixmap = bool(active and pixmap is not None and not pixmap.isNull())
        self.update()

    def reset_camera(self) -> None:
        self.yaw_deg = -32.0
        self.pitch_deg = 18.0
        self.zoom = 1.0
        self.pan_px = (0.0, 0.0)
        self.update()

    def render_to_image(self, width: int = 640, height: int = 480) -> QtGui.QImage:
        img = QtGui.QImage(width, height, QtGui.QImage.Format_ARGB32)
        img.fill(QtGui.QColor("#0F172A"))
        painter = QtGui.QPainter(img)
        painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
        self._paint_scene(painter, width, height)
        painter.end()
        return img

    def mousePressEvent(self, event: QtGui.QMouseEvent) -> None:
        self._last_mouse_pos = event.pos()
        self._drag_button = int(event.button())

    def mouseMoveEvent(self, event: QtGui.QMouseEvent) -> None:
        if self._last_mouse_pos is None:
            return
        dx = event.pos().x() - self._last_mouse_pos.x()
        dy = event.pos().y() - self._last_mouse_pos.y()
        self._last_mouse_pos = event.pos()
        if self._drag_button == int(Qt.LeftButton):
            self.yaw_deg += dx * 0.6
            self.pitch_deg = max(-89.0, min(89.0, self.pitch_deg + dy * 0.6))
            self._use_gpu_pixmap = False
            self.update()
        elif self._drag_button in (int(Qt.RightButton), int(Qt.MiddleButton)):
            self.pan_px = (self.pan_px[0] + dx, self.pan_px[1] + dy)
            self._use_gpu_pixmap = False
            self.update()

    def mouseReleaseEvent(self, _event: QtGui.QMouseEvent) -> None:
        self._last_mouse_pos = None
        self._drag_button = 0

    def wheelEvent(self, event: QtGui.QWheelEvent) -> None:
        delta = event.angleDelta().y()
        factor = 1.12 if delta > 0 else (1.0 / 1.12)
        self.zoom = max(0.25, min(6.0, self.zoom * factor))
        self._use_gpu_pixmap = False
        self.update()

    def paintEvent(self, _event: QtGui.QPaintEvent) -> None:
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
        self._paint_scene(painter, max(1, self.width()), max(1, self.height()))
        painter.end()

    def _project_factory(self, w: int, h: int, cx: float, cy: float, cz: float, span: float):
        yaw = math.radians(self.yaw_deg)
        pitch = math.radians(self.pitch_deg)
        cy_cos, cy_sin = math.cos(yaw), math.sin(yaw)
        cp_cos, cp_sin = math.cos(pitch), math.sin(pitch)
        scale = (min(w, h) * 0.38 * self.zoom) / max(0.25, span)
        ox = w * 0.5 + self.pan_px[0]
        oy = h * 0.5 + self.pan_px[1]

        def proj(x: float, y: float, z: float) -> Tuple[float, float, float]:
            dx, dy, dz = x - cx, y - cy, z - cz
            rx = dx * cy_cos + dy * cy_sin
            ry = -dx * cy_sin + dy * cy_cos
            ry2 = ry * cp_cos - dz * cp_sin
            rz2 = ry * cp_sin + dz * cp_cos
            return (ox + rx * scale, oy - rz2 * scale, ry2)

        return proj, scale

    def _paint_scene(self, painter: QtGui.QPainter, w: int, h: int) -> None:
        painter.fillRect(0, 0, w, h, QtGui.QColor("#0F172A"))
        if self._use_gpu_pixmap and self._gpu_pixmap is not None and not self._gpu_pixmap.isNull():
            scaled = self._gpu_pixmap.scaled(w, h, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            painter.drawPixmap((w - scaled.width()) // 2, (h - scaled.height()) // 2, scaled)
            painter.setPen(QtGui.QColor("#38BDF8"))
            painter.drawText(10, 20, "MolNova GPU SSAO Preview (Drag to switch to interactive 3D)")
            return

        frame = self._frame
        if frame is None or not frame.atoms:
            painter.setPen(QtGui.QColor("#94A3B8"))
            painter.drawText(
                QtCore.QRect(12, 12, w - 24, h - 24),
                int(Qt.AlignCenter | Qt.TextWordWrap),
                "尚未加载 3D 结构\n选择工作目录中的 .gro 文件即可实时预览结构、.ndx 分组高亮与 SA 溶剂蒸发 Z 切割面",
            )
            return

        atoms = frame.atoms
        stride = max(1, len(atoms) // 12000)
        sampled = atoms[::stride]

        bx, by, bz = frame.box_nm
        if bx > 0 and by > 0 and bz > 0:
            cx, cy, cz = bx * 0.5, by * 0.5, bz * 0.5
            span = max(bx, by, bz) * 0.65
        else:
            xs = [a.x_nm for a in sampled]
            ys = [a.y_nm for a in sampled]
            zs = [a.z_nm for a in sampled]
            cx = (min(xs) + max(xs)) * 0.5
            cy = (min(ys) + max(ys)) * 0.5
            cz = (min(zs) + max(zs)) * 0.5
            span = max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs), 0.5) * 0.65

        proj, scale = self._project_factory(w, h, cx, cy, cz, span)

        if bx > 0 and by > 0 and bz > 0:
            corners = [
                (0.0, 0.0, 0.0), (bx, 0.0, 0.0), (bx, by, 0.0), (0.0, by, 0.0),
                (0.0, 0.0, bz), (bx, 0.0, bz), (bx, by, bz), (0.0, by, bz),
            ]
            pc = [proj(*c) for c in corners]
            edges = [(0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7)]
            painter.setPen(QtGui.QPen(QtGui.QColor(148, 163, 184, 110), 1.1))
            for i, j in edges:
                painter.drawLine(QtCore.QPointF(pc[i][0], pc[i][1]), QtCore.QPointF(pc[j][0], pc[j][1]))

        hl = self._highlighted_atoms
        sa = self._sa_preview
        del_set = sa.deleted_atom_indices_1based if sa else set()
        sol_set = sa.solvent_atom_indices_1based if sa else set()
        has_focus = bool(hl or del_set)

        draw_items = []
        for a in sampled:
            sx, sy, depth = proj(a.x_nm, a.y_nm, a.z_nm)
            draw_items.append((depth, sx, sy, a))
        draw_items.sort(key=lambda item: item[0], reverse=True)

        base_r = max(2.2, min(7.5, scale * 0.065))
        painter.setPen(Qt.NoPen)
        for _depth, sx, sy, a in draw_items:
            if sx < -20 or sx > w + 20 or sy < -20 or sy > h + 20:
                continue
            r = base_r * (0.65 if a.element == "H" else 1.0)
            if a.serial_1based in del_set:
                col = QtGui.QColor("#F97316")
                r *= 1.32
            elif a.serial_1based in hl:
                col = QtGui.QColor("#38BDF8")
                r *= 1.30
            elif has_focus:
                col = QtGui.QColor(ELEMENT_COLORS_HEX.get(a.element, "#64748B"))
                col.setAlpha(55 if a.serial_1based in sol_set else 115)
            else:
                col = QtGui.QColor(ELEMENT_COLORS_HEX.get(a.element, "#94A3B8"))
            painter.setBrush(col)
            painter.drawEllipse(QtCore.QPointF(sx, sy), r, r)

        if sa is not None and bx > 0 and by > 0:
            zc = sa.z_cut_nm
            quad = [proj(0.0, 0.0, zc), proj(bx, 0.0, zc), proj(bx, by, zc), proj(0.0, by, zc)]
            poly = QtGui.QPolygonF([QtCore.QPointF(p[0], p[1]) for p in quad])
            plane_fill = QtGui.QColor(249, 115, 22, 62) if "top" in sa.mode else QtGui.QColor(56, 189, 248, 62)
            plane_edge = QtGui.QColor("#FB923C") if "top" in sa.mode else QtGui.QColor("#38BDF8")
            painter.setBrush(plane_fill)
            painter.setPen(QtGui.QPen(plane_edge, 1.8, Qt.DashLine))
            painter.drawPolygon(poly)

        painter.setPen(QtGui.QColor("#E2E8F0"))
        hud = f"Atoms: {frame.atom_count:,}"
        if stride > 1:
            hud += f" (1:{stride} LOD)"
        if bx > 0:
            hud += f" | Box: {bx:.2f}×{by:.2f}×{bz:.2f} nm"
        if sa is not None:
            hud += f" | SA {sa.mode}: {sa.delete_molecules}/{sa.total_solvent_molecules} {sa.solvent_resname} @ Z={sa.z_cut_nm:.2f} nm"
        painter.drawText(10, h - 10, hud)


class LiveTrajectoryWatcher(QtCore.QObject):
    structure_updated = Signal(str)

    def __init__(self, interval_ms: int = 1500, parent: Optional[QtCore.QObject] = None) -> None:
        super().__init__(parent)
        self._work_dir: str = ""
        self._timer = QtCore.QTimer(self)
        self._timer.setInterval(max(300, int(interval_ms)))
        self._timer.timeout.connect(self._poll_once)
        self._seen_mtimes: Dict[str, Tuple[int, int]] = {}

    def start_watching(self, work_dir: str) -> None:
        if not work_dir or not os.path.isdir(work_dir):
            return
        self._work_dir = work_dir
        self._seen_mtimes = self._snapshot_files(work_dir)
        self._timer.start()

    def stop_watching(self) -> None:
        self._timer.stop()

    def _snapshot_files(self, work_dir: str) -> Dict[str, Tuple[int, int]]:
        snap: Dict[str, Tuple[int, int]] = {}
        try:
            for entry in os.scandir(work_dir):
                if not entry.is_file():
                    continue
                low = entry.name.lower()
                if low.endswith(".gro") and not low.startswith("preview_tagged"):
                    st = entry.stat()
                    snap[entry.path] = (int(st.st_mtime_ns), int(st.st_size))
        except OSError:
            pass
        return snap

    def _poll_once(self) -> None:
        if not self._work_dir or not os.path.isdir(self._work_dir):
            return
        current = self._snapshot_files(self._work_dir)
        changed: List[Tuple[int, str]] = []
        for path, sig in current.items():
            if sig[1] > 32 and self._seen_mtimes.get(path) != sig:
                changed.append((sig[0], path))
        self._seen_mtimes = current
        if changed:
            changed.sort(reverse=True)
            self.structure_updated.emit(changed[0][1])


class _IpcUiBridge(QtCore.QObject):
    sa_delete_requested = Signal(int)
    ndx_group_requested = Signal(str)


class ViewportDockPanel(QtWidgets.QFrame):
    sa_delete_count_synced = Signal(int)
    log_requested = Signal(str, str)

    def __init__(
        self,
        get_work_dir: Callable[[], Optional[str]],
        gui_version: str = "4.4.4",
        configured_molnova_exe: str = "",
        parent: Optional[QtWidgets.QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("viewportDockPanel")
        self._get_work_dir = get_work_dir
        self._gui_version = gui_version
        self._frame: Optional[GroFrame] = None
        self._ndx_groups: Dict[str, List[int]] = {}
        self._sa_context = {"resname": "CF", "atoms_per_mol": 5, "delete_num": 0, "mode": "z_top"}
        self._syncing_slider = False
        self._render_worker: Optional[_MolNovaRenderWorker] = None

        self.molnova = MolNovaSidecarPlugin(configured_exe=configured_molnova_exe, gui_version=gui_version)
        self.ipc = ViewportIpcBridge(on_command=self._on_ipc_command)
        self.watcher = LiveTrajectoryWatcher(parent=self)
        self.watcher.structure_updated.connect(self.load_structure_file)

        self._ipc_cmd_signal_proxy = _IpcUiBridge(self)
        self._ipc_cmd_signal_proxy.sa_delete_requested.connect(self._apply_external_delete_count)
        self._ipc_cmd_signal_proxy.ndx_group_requested.connect(self.select_ndx_group)

        self._build_ui()

    def _build_ui(self) -> None:
        self.setMinimumWidth(320)
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(8, 6, 8, 6)
        root.setSpacing(6)

        hdr = QtWidgets.QHBoxLayout()
        hdr.setSpacing(5)
        title = QtWidgets.QLabel("🧊 实时 3D 视口插件")
        title.setStyleSheet("font-weight: bold;")
        hdr.addWidget(title)
        hdr.addStretch(1)

        self.backend_combo = QtWidgets.QComboBox()
        self.backend_combo.addItem("内置交互 3D", "native")
        self.backend_combo.addItem("MolNova GPU 预览", "molnova_preview")
        self.backend_combo.currentIndexChanged.connect(self._on_backend_changed)
        hdr.addWidget(self.backend_combo)

        self.molnova_win_btn = QtWidgets.QPushButton("唤起 MolNova")
        self.molnova_win_btn.setProperty("role", "secondaryTool")
        self.molnova_win_btn.clicked.connect(self.open_in_molnova_window)
        hdr.addWidget(self.molnova_win_btn)

        self.pub_render_btn = QtWidgets.QPushButton("600 DPI 3D出图")
        self.pub_render_btn.setProperty("role", "secondaryTool")
        self.pub_render_btn.clicked.connect(self.export_publication_3d_figure)
        hdr.addWidget(self.pub_render_btn)
        root.addLayout(hdr)

        bar = QtWidgets.QHBoxLayout()
        bar.setSpacing(5)
        self.gro_combo = QtWidgets.QComboBox()
        self.gro_combo.setMinimumWidth(110)
        self.gro_combo.currentIndexChanged.connect(self._on_gro_combo_changed)
        bar.addWidget(self.gro_combo, stretch=1)

        self.refresh_btn = QtWidgets.QPushButton("刷新")
        self.refresh_btn.setProperty("role", "secondaryTool")
        self.refresh_btn.clicked.connect(self.refresh_from_workdir)
        bar.addWidget(self.refresh_btn)

        self.ndx_combo = QtWidgets.QComboBox()
        self.ndx_combo.addItem("NDX: 全部原子", "")
        self.ndx_combo.currentIndexChanged.connect(self._on_ndx_combo_changed)
        bar.addWidget(self.ndx_combo, stretch=1)
        root.addLayout(bar)

        self.canvas = NativeQt3DCanvas(self)
        root.addWidget(self.canvas, stretch=1)

        sa_frame = QtWidgets.QFrame()
        sa_layout = QtWidgets.QHBoxLayout(sa_frame)
        sa_layout.setContentsMargins(0, 2, 0, 2)
        sa_layout.setSpacing(6)

        self.sa_toggle_cb = QtWidgets.QCheckBox("SA Z轴切割面")
        self.sa_toggle_cb.toggled.connect(self._on_sa_toggle_changed)
        sa_layout.addWidget(self.sa_toggle_cb)

        self.sa_z_slider = QtWidgets.QSlider(Qt.Horizontal)
        self.sa_z_slider.setRange(0, 1000)
        self.sa_z_slider.setValue(850)
        self.sa_z_slider.setEnabled(False)
        self.sa_z_slider.valueChanged.connect(self._on_z_slider_dragged)
        sa_layout.addWidget(self.sa_z_slider, stretch=1)

        self.sa_info_lbl = QtWidgets.QLabel("Z=-- nm")
        sa_layout.addWidget(self.sa_info_lbl)
        root.addWidget(sa_frame)

        foot = QtWidgets.QHBoxLayout()
        foot.setSpacing(6)
        self.status_lbl = QtWidgets.QLabel("IPC 待机")
        self.status_lbl.setStyleSheet("font-size: 11px; color: #94A3B8;")
        foot.addWidget(self.status_lbl, stretch=1)

        self.cfg_molnova_btn = QtWidgets.QPushButton("指定 MolNova...")
        self.cfg_molnova_btn.setProperty("role", "secondaryTool")
        self.cfg_molnova_btn.clicked.connect(self._browse_molnova_exe)
        foot.addWidget(self.cfg_molnova_btn)
        root.addLayout(foot)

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
        ipc_txt = f"IPC: 127.0.0.1:{self.ipc.port}" if self.ipc.is_running else "IPC: 待机"
        mn_txt = "MolNova: 已就绪" if mn_ok else "MolNova: 未配置 (内置3D可用)"
        self.status_lbl.setText(f"{ipc_txt} · {mn_txt}")

    def _browse_molnova_exe(self) -> None:
        wd = self._get_work_dir() or os.getcwd()
        fname, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "选择 MolNova 可执行文件 (molnova / molnova.exe)", "", "Executable (molnova molnova.exe);;All (*)"
        )
        if not fname:
            return
        ok, err = validate_molnova_executable_path(fname, work_dir=wd)
        if not ok:
            QtWidgets.QMessageBox.warning(self, "可执行文件校验未通过", err)
            return
        self.molnova.set_executable(fname)
        self._update_status_footer()
        self.log_requested.emit(f"[3D视口] 已绑定 MolNova 引擎: {fname}", "success")

    def refresh_from_workdir(self) -> None:
        self.ensure_ipc_started()
        wd = self._get_work_dir()
        if not wd or not os.path.isdir(wd):
            return
        p_wd = Path(wd)
        gros = sorted(
            [p for p in p_wd.glob("*.gro") if not p.name.startswith("preview_tagged")],
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        current_path = self.gro_combo.currentData()
        self.gro_combo.blockSignals(True)
        self.gro_combo.clear()
        for gp in gros:
            self.gro_combo.addItem(gp.name, str(gp))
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

    def load_structure_file(self, gro_path: str) -> bool:
        if not gro_path or not os.path.isfile(gro_path):
            return False
        try:
            self._frame = parse_gro_frame(gro_path)
        except Exception as exc:
            self.log_requested.emit(f"[3D视口] 解析结构失败 ({os.path.basename(gro_path)}): {exc}", "warning")
            return False

        idx = self.gro_combo.findData(gro_path)
        if idx < 0:
            self.gro_combo.blockSignals(True)
            self.gro_combo.insertItem(0, os.path.basename(gro_path), gro_path)
            self.gro_combo.setCurrentIndex(0)
            self.gro_combo.blockSignals(False)
        self._refresh_scene_presentation()
        return True

    def load_ndx_file(self, ndx_path: str) -> None:
        self._ndx_groups = parse_ndx_atom_map(ndx_path)
        prev_grp = self.ndx_combo.currentData() or ""
        self.ndx_combo.blockSignals(True)
        self.ndx_combo.clear()
        self.ndx_combo.addItem("NDX: 全部原子", "")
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
        gro_path = str(self.gro_combo.currentData() or (self._frame.source_path if self._frame else ""))
        wd = self._get_work_dir() or (str(Path(gro_path).parent) if gro_path else "")
        xtc_cand = ""
        top_cand = ""
        if wd and os.path.isdir(wd):
            xtcs = sorted(Path(wd).glob("*.xtc"), key=lambda p: p.stat().st_mtime, reverse=True)
            tops = sorted(Path(wd).glob("*.top"), key=lambda p: p.stat().st_mtime, reverse=True)
            if xtcs:
                xtc_cand = str(xtcs[0])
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
            structure_path=gro_path,
            trajectory_path=xtc_cand,
            topology_path=top_cand,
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
        )

        if self.ipc.is_running and state.structure_path:
            self.ipc.broadcast_event(
                "scene.sync",
                {
                    "structure": state.structure_path,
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
                self.log_requested.emit(f"[3D出版渲染] 已导出 600 DPI MolNova SSAO 图像: {detail}", "success")
            else:
                self.log_requested.emit(f"[3D出版渲染] 渲染失败: {detail}", "error")
            return
        if ok and os.path.isfile(detail):
            pix = QtGui.QPixmap(detail)
            self.canvas.set_gpu_pixmap(pix, active=(self.backend_combo.currentData() == "molnova_preview"))
        else:
            self.canvas.set_gpu_pixmap(None, active=False)

    def open_in_molnova_window(self) -> None:
        state = self.build_current_scene_state(dpi=300, background="white")
        if not state.structure_path:
            self.log_requested.emit("[3D视口] 请先选择工作目录中的 .gro 结构文件", "warning")
            return
        wd = self._get_work_dir() or str(Path(state.structure_path).parent)
        if not self.molnova.is_available(work_dir=wd):
            scene_path, _ = export_molnova_scene_bundle(wd, state, frame=self._frame, gui_version=self._gui_version)
            self.log_requested.emit(
                f"[3D视口] 已生成标准场景包 {scene_path}（指定 MolNova 可执行文件后可一键拉起窗口）",
                "info",
            )
            return
        ok, msg = self.molnova.launch_companion_window(wd, state, frame=self._frame)
        self.log_requested.emit(
            f"[3D视口] MolNova 伴生视口已同步启动: {msg}" if ok else f"[3D视口] 启动失败: {msg}",
            "success" if ok else "error",
        )

    def export_publication_3d_figure(self) -> None:
        state = self.build_current_scene_state(dpi=600, background="transparent")
        if not state.structure_path:
            self.log_requested.emit("[3D出版渲染] 请先加载结构文件", "warning")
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
            self.log_requested.emit(
                f"[3D出图] 未配置外部 MolNova，已导出内置高清预览与 molnova.scene.v1 清单至: {out_png}",
                "info",
            )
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
        return {"accepted": False, "reason": f"unknown_cmd:{cmd}"}

    def _apply_external_delete_count(self, count: int) -> None:
        self._sa_context["delete_num"] = count
        if not self.sa_toggle_cb.isChecked():
            self.sa_toggle_cb.setChecked(True)
        self.sa_delete_count_synced.emit(count)
        self._refresh_scene_presentation()

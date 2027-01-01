# -*- coding: utf-8 -*-
"""Vectorized native Qt 3D molecular canvas, live trajectory watcher & async MolNova worker."""

from __future__ import annotations

import math
import os
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

import numpy as np

from gui.i18n import tr
from gui.qt_compat import Qt, QtCore, QtGui, QtWidgets, Signal, qt_enum_value
from plugins.viewport.molnova_plugin import MolNovaSidecarPlugin
from plugins.viewport.protocol import (
    ELEMENT_COLORS_HEX,
    GroFrame,
    SaSlicePreview,
    ViewportSceneState,
)
from plugins.viewport.trajectory_stream import infer_covalent_bonds_fast

__all__ = [
    "LiveTrajectoryWatcher",
    "NativeQt3DCanvas",
    "_MolNovaRenderWorker",
]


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
    """NumPy-vectorized interactive 3D molecular, covalent-bond & SA Z-cutting-plane canvas."""

    LARGE_SYSTEM_ATOM_THRESHOLD: int = 30_000
    VERY_LARGE_SYSTEM_ATOM_THRESHOLD: int = 80_000

    def __init__(self, parent: Optional[QtWidgets.QWidget] = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(260, 220)
        self._frame: Optional[GroFrame] = None
        self._coords_nm: Optional[np.ndarray] = None
        self._bonds: List[Tuple[int, int]] = []
        self._highlighted_atoms: Set[int] = set()
        self._sa_preview: Optional[SaSlicePreview] = None
        self._gpu_pixmap: Optional[QtGui.QPixmap] = None
        self._use_gpu_pixmap: bool = False
        self.last_lod_stride: int = 1
        self.is_large_system: bool = False

        self.yaw_deg: float = -32.0
        self.pitch_deg: float = 18.0
        self.zoom: float = 1.0
        self.pan_px: Tuple[float, float] = (0.0, 0.0)
        self._last_mouse_pos: Optional[QtCore.QPoint] = None
        self._drag_button: Any = 0
        self._is_dragging: bool = False

    def set_scene_data(
        self,
        frame: Optional[GroFrame],
        highlighted_atoms: Optional[Set[int]] = None,
        sa_preview: Optional[SaSlicePreview] = None,
        bonds: Optional[Sequence[Tuple[int, int]]] = None,
    ) -> None:
        self._frame = frame
        if frame is not None and frame.atoms:
            self._coords_nm = np.asarray(
                [(a.x_nm, a.y_nm, a.z_nm) for a in frame.atoms],
                dtype=np.float32,
            )
            self._bonds = list(bonds) if bonds is not None else infer_covalent_bonds_fast(frame.atoms)
        else:
            self._coords_nm = None
            self._bonds = []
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
        self._drag_button = qt_enum_value(event.button())
        self._is_dragging = True

    def mouseMoveEvent(self, event: QtGui.QMouseEvent) -> None:
        if self._last_mouse_pos is None:
            return
        dx = event.pos().x() - self._last_mouse_pos.x()
        dy = event.pos().y() - self._last_mouse_pos.y()
        self._last_mouse_pos = event.pos()
        if self._drag_button == qt_enum_value(Qt.LeftButton):
            self.yaw_deg += dx * 0.6
            self.pitch_deg = max(-89.0, min(89.0, self.pitch_deg + dy * 0.6))
            self._use_gpu_pixmap = False
            self.update()
        elif self._drag_button in (qt_enum_value(Qt.RightButton), qt_enum_value(Qt.MiddleButton)):
            self.pan_px = (self.pan_px[0] + dx, self.pan_px[1] + dy)
            self._use_gpu_pixmap = False
            self.update()

    def mouseReleaseEvent(self, _event: QtGui.QMouseEvent) -> None:
        self._last_mouse_pos = None
        self._drag_button = 0
        if self._is_dragging:
            self._is_dragging = False
            self.update()

    def wheelEvent(self, event: QtGui.QWheelEvent) -> None:
        delta = event.angleDelta().y()
        factor = 1.12 if delta > 0 else (1.0 / 1.12)
        self.zoom = max(0.25, min(6.0, self.zoom * factor))
        self._use_gpu_pixmap = False
        self.update()

    def paintEvent(self, _event: QtGui.QPaintEvent) -> None:
        painter = QtGui.QPainter(self)
        use_aa = not (
            self._is_dragging
            and self._frame is not None
            and len(self._frame.atoms) >= self.LARGE_SYSTEM_ATOM_THRESHOLD
        )
        painter.setRenderHint(QtGui.QPainter.Antialiasing, use_aa)
        self._paint_scene(painter, max(1, self.width()), max(1, self.height()))
        painter.end()

    def _rotation_matrix_and_transform(
        self, w: int, h: int, cx: float, cy: float, cz: float, span: float
    ) -> Tuple[np.ndarray, float, float, float]:
        yaw = math.radians(self.yaw_deg)
        pitch = math.radians(self.pitch_deg)
        cy_cos, cy_sin = math.cos(yaw), math.sin(yaw)
        cp_cos, cp_sin = math.cos(pitch), math.sin(pitch)
        # Rows produce (rx, ry2=depth, rz2=screen_up)
        rot = np.array(
            [
                [cy_cos, cy_sin, 0.0],
                [-cy_sin * cp_cos, cy_cos * cp_cos, -cp_sin],
                [-cy_sin * cp_sin, cy_cos * cp_sin, cp_cos],
            ],
            dtype=np.float32,
        )
        scale = (min(w, h) * 0.38 * self.zoom) / max(0.25, span)
        ox = w * 0.5 + self.pan_px[0]
        oy = h * 0.5 + self.pan_px[1]
        return rot, float(scale), float(ox), float(oy)

    def _paint_scene(self, painter: QtGui.QPainter, w: int, h: int) -> None:
        painter.fillRect(0, 0, w, h, QtGui.QColor("#0F172A"))
        if self._use_gpu_pixmap and self._gpu_pixmap is not None and not self._gpu_pixmap.isNull():
            scaled = self._gpu_pixmap.scaled(w, h, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            painter.drawPixmap((w - scaled.width()) // 2, (h - scaled.height()) // 2, scaled)
            painter.setPen(QtGui.QColor("#38BDF8"))
            painter.drawText(10, 20, "MolNova GPU SSAO Preview (Drag to switch to interactive 3D)")
            return

        frame = self._frame
        coords = self._coords_nm
        if frame is None or coords is None or len(frame.atoms) == 0:
            painter.setPen(QtGui.QColor("#94A3B8"))
            painter.drawText(
                QtCore.QRect(12, 12, w - 24, h - 24),
                Qt.AlignCenter | Qt.TextWordWrap,
                tr("vp_canvas_empty"),
            )
            return

        atoms = frame.atoms
        n_total = len(atoms)
        if self._is_dragging:
            max_budget = 4000 if n_total >= self.VERY_LARGE_SYSTEM_ATOM_THRESHOLD else 6000
        else:
            max_budget = 18000
        stride = max(1, n_total // max_budget)
        self.last_lod_stride = stride
        self.is_large_system = n_total >= self.LARGE_SYSTEM_ATOM_THRESHOLD

        bx, by, bz = frame.box_nm
        if bx > 0 and by > 0 and bz > 0:
            cx, cy, cz = bx * 0.5, by * 0.5, bz * 0.5
            span = max(bx, by, bz) * 0.65
        else:
            mins = coords.min(axis=0)
            maxs = coords.max(axis=0)
            cx, cy, cz = float((mins[0] + maxs[0]) * 0.5), float((mins[1] + maxs[1]) * 0.5), float((mins[2] + maxs[2]) * 0.5)
            span = float(max(maxs[0] - mins[0], maxs[1] - mins[1], maxs[2] - mins[2], 0.5)) * 0.65

        rot, scale, ox, oy = self._rotation_matrix_and_transform(w, h, cx, cy, cz, span)
        center_vec = np.array([cx, cy, cz], dtype=np.float32)

        def _proj_point(px: float, py: float, pz: float) -> Tuple[float, float]:
            v = (np.array([px, py, pz], dtype=np.float32) - center_vec) @ rot.T
            return (ox + float(v[0]) * scale, oy - float(v[2]) * scale)

        if bx > 0 and by > 0 and bz > 0:
            corners = [
                (0.0, 0.0, 0.0), (bx, 0.0, 0.0), (bx, by, 0.0), (0.0, by, 0.0),
                (0.0, 0.0, bz), (bx, 0.0, bz), (bx, by, bz), (0.0, by, bz),
            ]
            pc = [_proj_point(*c) for c in corners]
            edges = [(0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7)]
            painter.setPen(QtGui.QPen(QtGui.QColor(148, 163, 184, 110), 1.1))
            for i, j in edges:
                painter.drawLine(QtCore.QPointF(pc[i][0], pc[i][1]), QtCore.QPointF(pc[j][0], pc[j][1]))

        # Vectorized projection for all (or LOD-sampled) atoms
        sub_coords = coords[::stride] - center_vec
        transformed = sub_coords @ rot.T
        sx_arr = ox + transformed[:, 0] * scale
        sy_arr = oy - transformed[:, 2] * scale
        depth_arr = transformed[:, 1]

        # Draw covalent bonds when stride == 1 and bond count is within interactive budget
        if stride == 1 and self._bonds and len(self._bonds) <= 25000 and not self._is_dragging:
            painter.setPen(QtGui.QPen(QtGui.QColor(148, 163, 184, 95), max(1.0, min(2.2, scale * 0.018))))
            for u, v in self._bonds:
                if u < n_total and v < n_total:
                    ux, uy = float(sx_arr[u]), float(sy_arr[u])
                    vx, vy = float(sx_arr[v]), float(sy_arr[v])
                    # Skip periodic wrap-around long lines across box boundaries
                    if (ux - vx) ** 2 + (uy - vy) ** 2 <= (scale * 0.45) ** 2:
                        painter.drawLine(QtCore.QPointF(ux, uy), QtCore.QPointF(vx, vy))

        hl = self._highlighted_atoms
        sa = self._sa_preview
        del_set = sa.deleted_atom_indices_1based if sa else set()
        sol_set = sa.solvent_atom_indices_1based if sa else set()
        has_focus = bool(hl or del_set)

        order = np.argsort(-depth_arr)
        sampled_atoms = atoms[::stride]
        base_r = max(2.2, min(7.5, scale * 0.065))
        color_cache: Dict[Tuple[str, int], QtGui.QColor] = {}

        painter.setPen(Qt.NoPen)
        for idx_ord in order:
            sx = float(sx_arr[idx_ord])
            sy = float(sy_arr[idx_ord])
            if sx < -20.0 or sx > w + 20.0 or sy < -20.0 or sy > h + 20.0:
                continue
            a = sampled_atoms[int(idx_ord)]
            r = base_r * (0.65 if a.element == "H" else (1.35 if a.element.startswith("CG_") else 1.0))
            if a.serial_1based in del_set:
                col = QtGui.QColor("#F97316")
                r *= 1.32
            elif a.serial_1based in hl:
                col = QtGui.QColor("#38BDF8")
                r *= 1.30
            else:
                alpha = (55 if a.serial_1based in sol_set else 115) if has_focus else 255
                ck = (a.element, alpha)
                col = color_cache.get(ck)
                if col is None:
                    col = QtGui.QColor(ELEMENT_COLORS_HEX.get(a.element, "#94A3B8"))
                    if alpha < 255:
                        col.setAlpha(alpha)
                    color_cache[ck] = col
            painter.setBrush(col)
            painter.drawEllipse(QtCore.QPointF(sx, sy), r, r)

        if sa is not None and bx > 0 and by > 0:
            zc = sa.z_cut_nm
            quad = [_proj_point(0.0, 0.0, zc), _proj_point(bx, 0.0, zc), _proj_point(bx, by, zc), _proj_point(0.0, by, zc)]
            poly = QtGui.QPolygonF([QtCore.QPointF(p[0], p[1]) for p in quad])
            plane_fill = QtGui.QColor(249, 115, 22, 62) if "top" in sa.mode else QtGui.QColor(56, 189, 248, 62)
            plane_edge = QtGui.QColor("#FB923C") if "top" in sa.mode else QtGui.QColor("#38BDF8")
            painter.setBrush(plane_fill)
            painter.setPen(QtGui.QPen(plane_edge, 1.8, Qt.DashLine))
            painter.drawPolygon(poly)

        painter.setPen(QtGui.QColor("#E2E8F0"))
        hud = f"Atoms: {frame.atom_count:,}"
        if self._bonds and stride == 1:
            hud += f" | Bonds: {len(self._bonds):,}"
        if stride > 1:
            hud += f" (1:{stride} LOD)"
        if bx > 0:
            hud += f" | Box: {bx:.2f}×{by:.2f}×{bz:.2f} nm"
        if sa is not None:
            hud += f" | SA {sa.mode}: {sa.delete_molecules}/{sa.total_solvent_molecules} {sa.solvent_resname} @ Z={sa.z_cut_nm:.2f} nm"
        painter.drawText(10, h - 10, hud)

        if self.is_large_system:
            badge_text = f"Large system ({n_total:,} atoms · 1:{stride} LOD) — Launch MolNova GPU"
            fm = painter.fontMetrics()
            tw = fm.horizontalAdvance(badge_text) + 16
            rect = QtCore.QRectF(max(8.0, w - tw - 10.0), 8.0, min(float(w - 16), float(tw)), 22.0)
            painter.setBrush(QtGui.QColor(217, 119, 6, 190))
            painter.setPen(QtGui.QPen(QtGui.QColor("#FBBF24"), 1.0))
            painter.drawRoundedRect(rect, 5.0, 5.0)
            painter.setPen(QtGui.QColor("#FFFBEB"))
            painter.drawText(rect, Qt.AlignCenter, badge_text)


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
                if (low.endswith(".gro") or low.endswith(".xtc")) and not low.startswith("preview_tagged"):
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

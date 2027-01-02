#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
自绘实时曲线控件（CurveWidget）
"""

import math

from gui.i18n import tr
from gui.qt_compat import (
    QColor, QFont, QPainter, QPen, QPointF, QRect, QSizePolicy, Qt, QWidget,
)

DEFAULT_MAX_POINTS = 5000


def _parse_finite_point(time_val, value):
    """Parse (time, value) into finite floats, rejecting bool/NaN/inf/non-numeric."""
    if isinstance(time_val, bool) or isinstance(value, bool):
        return None
    try:
        t = float(time_val)
        v = float(value)
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(t) and math.isfinite(v)):
        return None
    return (t, v)


# =============================================================================
# 自绘曲线控件
# =============================================================================
class CurveWidget(QWidget):
    def __init__(self, parent=None, y_label="", color=QColor(255, 0, 0), max_points=DEFAULT_MAX_POINTS):
        super().__init__(parent)
        self._data = []
        self._y_label = y_label
        self._color = color
        self._max_points = max(2, int(max_points))
        self._min_y = None
        self._max_y = None
        self.setMinimumHeight(180)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def set_y_label(self, y_label: str):
        self._y_label = str(y_label or "")
        self.update()

    def _trim_to_capacity(self) -> None:
        excess = len(self._data) - self._max_points
        if excess > 0:
            del self._data[:excess]

    def add_point(self, time_val, value) -> bool:
        parsed = _parse_finite_point(time_val, value)
        if parsed is None:
            return False
        self._data.append(parsed)
        self._trim_to_capacity()
        self._update_y_range()
        self.update()
        return True

    def add_points(self, points) -> int:
        """Batch-append (time, value) pairs with a single range scan and repaint."""
        added = 0
        for item in points:
            if not isinstance(item, (tuple, list)) or len(item) != 2:
                continue
            parsed = _parse_finite_point(item[0], item[1])
            if parsed is not None:
                self._data.append(parsed)
                added += 1
        if added > 0:
            self._trim_to_capacity()
            self._update_y_range()
            self.update()
        return added

    def clear(self):
        self._data = []
        self._min_y = None
        self._max_y = None
        self.update()

    def _update_y_range(self):
        if not self._data:
            return
        values = [v for _, v in self._data]
        self._min_y = min(values)
        self._max_y = max(values)
        if self._max_y <= self._min_y:
            pad = max(1.0, abs(self._min_y) * 1e-6)
            self._min_y -= pad
            self._max_y += pad
        margin = (self._max_y - self._min_y) * 0.1
        self._min_y -= margin
        self._max_y += margin

    def get_last_value(self):
        if self._data:
            return self._data[-1][1]
        return None

    def paintEvent(self, event):
        if self.width() <= 0 or self.height() <= 0:
            return

        painter = QPainter(self)
        if not painter.isActive():
            return

        try:
            painter.setRenderHint(QPainter.Antialiasing, True)
            rect = self.rect()
            margin_left = 70
            margin_right = 20
            margin_top = 25
            margin_bottom = 35
            plot_rect = QRect(
                margin_left,
                margin_top,
                max(1, rect.width() - margin_left - margin_right),
                max(1, rect.height() - margin_top - margin_bottom),
            )

            painter.fillRect(rect, QColor(255, 255, 255))

            painter.setPen(QColor(200, 200, 200))
            painter.drawRect(plot_rect)

            font_axis = QFont("Arial", 8)
            font_title = QFont("Arial", 9, QFont.Bold)

            if self._data and self._min_y is not None and self._max_y is not None:
                n_grid = 5
                grid_pen = QColor(230, 230, 230)
                tick_pen = QColor(80, 80, 80)
                for i in range(n_grid + 1):
                    y = plot_rect.top() + plot_rect.height() * i / n_grid
                    painter.setPen(grid_pen)
                    painter.drawLine(plot_rect.left(), int(y), plot_rect.right(), int(y))
                    val = self._max_y - (self._max_y - self._min_y) * i / n_grid
                    painter.setPen(tick_pen)
                    painter.setFont(font_axis)
                    painter.drawText(
                        QRect(5, int(y) - 10, margin_left - 10, 20),
                        Qt.AlignRight | Qt.AlignVCenter,
                        f"{val:.2f}",
                    )

                times = [t for t, _ in self._data]
                min_t = min(times)
                max_t = max(times)
                if max_t <= min_t:
                    max_t = min_t + max(1.0, abs(min_t) * 1e-6)
                t_span = max_t - min_t
                y_span = self._max_y - self._min_y
                if y_span <= 0.0 or not math.isfinite(y_span):
                    y_span = 1.0
                if t_span <= 0.0 or not math.isfinite(t_span):
                    t_span = 1.0
                for i in range(n_grid + 1):
                    x = plot_rect.left() + plot_rect.width() * i / n_grid
                    painter.setPen(grid_pen)
                    painter.drawLine(int(x), plot_rect.top(), int(x), plot_rect.bottom())
                    t_val = min_t + (max_t - min_t) * i / n_grid
                    painter.setPen(tick_pen)
                    painter.setFont(font_axis)
                    painter.drawText(
                        QRect(int(x) - 30, plot_rect.bottom() + 5, 60, 20),
                        Qt.AlignCenter,
                        f"{t_val:.1f}",
                    )

                painter.setPen(QColor(50, 50, 50))
                painter.setFont(font_title)
                painter.drawText(
                    QRect(plot_rect.left(), 2, plot_rect.width(), 20),
                    Qt.AlignCenter,
                    self._y_label,
                )

                painter.setPen(QColor(60, 60, 60))
                painter.setFont(font_axis)
                painter.drawText(
                    QRect(plot_rect.left(), plot_rect.bottom() + 20, plot_rect.width(), 15),
                    Qt.AlignCenter,
                    tr("mon_curve_x_axis"),
                )

                pen = QPen(self._color)
                pen.setWidth(2)
                painter.setPen(pen)
                plot_left = plot_rect.left()
                plot_bottom = plot_rect.bottom()
                plot_w = plot_rect.width()
                plot_h = plot_rect.height()
                points = [
                    QPointF(
                        plot_left + (t - min_t) / t_span * plot_w,
                        plot_bottom - (v - self._min_y) / y_span * plot_h,
                    )
                    for t, v in self._data
                ]

                if len(points) >= 2:
                    painter.drawPolyline(points)
                elif len(points) == 1:
                    painter.setBrush(self._color)
                    painter.drawEllipse(points[0], 3, 3)

                if self._data:
                    last_t, last_v = self._data[-1]
                    painter.setPen(QColor(40, 40, 40))
                    painter.setFont(font_title)
                    text = tr("mon_curve_current_fmt").format(val=last_v)
                    painter.drawText(
                        QRect(plot_rect.right() - 120, 2, 115, 20),
                        Qt.AlignRight | Qt.AlignVCenter,
                        text,
                    )
            else:
                painter.setPen(QColor(150, 150, 150))
                painter.setFont(QFont("Arial", 10))
                painter.drawText(plot_rect, Qt.AlignCenter, tr("mon_curve_no_data"))
                painter.setPen(QColor(50, 50, 50))
                painter.setFont(font_title)
                painter.drawText(
                    QRect(plot_rect.left(), 2, plot_rect.width(), 20),
                    Qt.AlignCenter,
                    self._y_label,
                )
        finally:
            painter.end()

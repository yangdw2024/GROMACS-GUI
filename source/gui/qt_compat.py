# -*- coding: utf-8 -*-
"""Unified Qt6 (`PySide6`, LGPL-3.0) and Qt5 (`PyQt5`, GPL-3.0) runtime bridge.

Selection priority:
1. Explicit `GROMACS_GUI_QT_API` environment variable (`"pyside6"` or `"pyqt5"`).
2. If `PyQt5` is already imported in `sys.modules` (e.g. existing test suites using
   `from PyQt5.QtWidgets import QApplication` and `mock.patch("PyQt5...")`), bind
   to `PyQt5` so mock targets remain 100% unified in the same process.
3. Prefer `PySide6` (Qt6, LGPL-3.0) when installed.
4. Fall back to `PyQt5` (Qt5).
"""

from __future__ import annotations

import importlib.util
import os
import sys
from typing import Any, Optional

_ENV_PREF = os.environ.get("GROMACS_GUI_QT_API", "").strip().lower()


def _select_qt_api() -> str:
    has_pyside6 = importlib.util.find_spec("PySide6") is not None
    has_pyqt5 = importlib.util.find_spec("PyQt5") is not None

    if _ENV_PREF == "pyside6":
        if not has_pyside6:
            raise ImportError("GROMACS_GUI_QT_API=pyside6 requested, but PySide6 is not installed.")
        return "PySide6"
    if _ENV_PREF == "pyqt5":
        if not has_pyqt5:
            raise ImportError("GROMACS_GUI_QT_API=pyqt5 requested, but PyQt5 is not installed.")
        return "PyQt5"

    if "PyQt5" in sys.modules and has_pyqt5:
        return "PyQt5"
    if "PySide6" in sys.modules and has_pyside6:
        return "PySide6"
    if has_pyside6:
        return "PySide6"
    if has_pyqt5:
        return "PyQt5"
    raise ImportError("Neither PySide6 nor PyQt5 is installed. Run `pip install gromacs-gui[pyside6]` or `pip install PyQt5`.")


QT_API: str = _select_qt_api()
IS_QT6: bool = QT_API == "PySide6"

if IS_QT6:
    from PySide6 import QtCore, QtGui, QtWidgets  # type: ignore[no-redef]
    from PySide6.QtCore import Qt, Signal, Slot  # type: ignore[no-redef]
    from PySide6.QtGui import QAction, QActionGroup  # type: ignore[no-redef]

    QT_LICENSE_SUMMARY = (
        "本软件当前桌面图形运行时采用 PySide6（Qt for Python, GNU LGPL v3.0），"
        "与 GROMACS-GUI 自身 MIT 开源授权完全兼容。"
    )
else:
    from PyQt5 import QtCore, QtGui, QtWidgets  # type: ignore[no-redef]
    from PyQt5.QtCore import Qt, pyqtSignal as Signal, pyqtSlot as Slot  # type: ignore[no-redef]
    from PyQt5.QtWidgets import QAction, QActionGroup  # type: ignore[no-redef]

    QT_LICENSE_SUMMARY = (
        "本软件当前桌面图形运行时采用 PyQt5（Riverbank Computing, GNU GPL v3.0；"
        "安装 PySide6 后可自动切换至 LGPL v3.0 运行时）。GROMACS-GUI 自身源码遵循 MIT 协议。"
    )


def exec_dialog(dialog: Any) -> int:
    """Execute a `QDialog` across Qt5 (`exec_`) and Qt6 (`exec`)."""
    fn = getattr(dialog, "exec", None) or getattr(dialog, "exec_", None)
    return int(fn())


def exec_app(app: Any) -> int:
    """Run `QApplication` event loop across Qt5 (`exec_`) and Qt6 (`exec`)."""
    fn = getattr(app, "exec", None) or getattr(app, "exec_", None)
    return int(fn())


def embed_foreign_hwnd(hwnd: int, parent: Optional[Any] = None) -> Optional[Any]:
    """Wrap an external native window handle (e.g. MolNova Win32 HWND) as an embeddable QWidget."""
    if not hwnd or hwnd <= 0:
        return None
    foreign_win = QtGui.QWindow.fromWinId(int(hwnd))
    if foreign_win is None:
        return None
    container = QtWidgets.QWidget.createWindowContainer(foreign_win, parent)
    return container


__all__ = [
    "IS_QT6",
    "QAction",
    "QActionGroup",
    "QT_API",
    "QT_LICENSE_SUMMARY",
    "Qt",
    "QtCore",
    "QtGui",
    "QtWidgets",
    "Signal",
    "Slot",
    "embed_foreign_hwnd",
    "exec_app",
    "exec_dialog",
]

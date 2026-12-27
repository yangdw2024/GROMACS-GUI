# -*- coding: utf-8 -*-
"""Unified Qt6 (`PySide6`, LGPL-3.0) and Qt5 (`PyQt5`, GPL-3.0) runtime bridge.

Selection priority:
1. Explicit `GROMACS_GUI_QT_API` environment variable (`"pyside6"` or `"pyqt5"`).
2. If `PyQt5` is already imported in `sys.modules` (e.g. legacy test suites using
   `from PyQt5.QtWidgets import QApplication` and `mock.patch("PyQt5...")`), bind
   to `PyQt5` so mock targets and `QApplication` singletons stay 100% unified.
3. Prefer `PySide6` (Qt6, LGPL-3.0) when installed and its native `QtCore` DLL loads cleanly.
4. Fall back seamlessly to `PyQt5` (Qt5).
"""

from __future__ import annotations

import importlib
import importlib.util
import os
import sys
from typing import Any, Optional

_ENV_PREF = os.environ.get("GROMACS_GUI_QT_API", "").strip().lower()


def _module_usable(mod_name: str, verify_dll: bool = False) -> bool:
    if mod_name in sys.modules and sys.modules[mod_name] is None:
        return False
    try:
        if importlib.util.find_spec(mod_name) is None:
            return False
        if verify_dll:
            importlib.import_module(f"{mod_name}.QtCore")
        return True
    except Exception:
        return False


def _select_qt_api() -> str:
    if _ENV_PREF == "pyside6":
        if not _module_usable("PySide6", verify_dll=True):
            raise ImportError("GROMACS_GUI_QT_API=pyside6 requested, but PySide6 is unavailable or failed DLL load.")
        return "PySide6"
    if _ENV_PREF == "pyqt5":
        if not _module_usable("PyQt5", verify_dll=True):
            raise ImportError("GROMACS_GUI_QT_API=pyqt5 requested, but PyQt5 is unavailable or failed DLL load.")
        return "PyQt5"

    if sys.modules.get("PyQt5") is not None and _module_usable("PyQt5", verify_dll=False):
        return "PyQt5"
    if sys.modules.get("PySide6") is not None and _module_usable("PySide6", verify_dll=False):
        return "PySide6"
    if _module_usable("PySide6", verify_dll=True):
        return "PySide6"
    if _module_usable("PyQt5", verify_dll=True):
        return "PyQt5"
    raise ImportError(
        "Neither PySide6 nor PyQt5 could be loaded. Run `pip install \"PySide6>=6.8.0,<6.11.0\"` or `pip install gromacs-gui[pyqt5]`."
    )


QT_API: str = _select_qt_api()
IS_QT6: bool = QT_API == "PySide6"

if IS_QT6:
    from PySide6 import QtCore, QtGui, QtWidgets  # type: ignore[no-redef]
    from PySide6.QtCore import Qt, Signal, Slot  # type: ignore[no-redef]
    from PySide6.QtGui import QAction, QActionGroup  # type: ignore[no-redef]

    if not hasattr(QtWidgets, "QAction"):
        setattr(QtWidgets, "QAction", QAction)
    if not hasattr(QtWidgets, "QActionGroup"):
        setattr(QtWidgets, "QActionGroup", QActionGroup)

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

pyqtSignal = Signal
pyqtSlot = Slot


def exec_dialog(obj: Any, *args: Any, **kwargs: Any) -> Any:
    """Execute a `QDialog`, `QMessageBox`, or `QMenu` across Qt5 (`exec_`) and Qt6 (`exec`)."""
    fn = getattr(obj, "exec", None) or getattr(obj, "exec_", None)
    res = fn(*args, **kwargs)
    return int(res) if isinstance(res, int) else res


def exec_app(app: Any) -> int:
    """Run `QApplication` event loop across Qt5 (`exec_`) and Qt6 (`exec`)."""
    fn = getattr(app, "exec", None) or getattr(app, "exec_", None)
    return int(fn())


def qt_enum_value(val: Any) -> Any:
    """Extract comparable integer/enum value safely across PySide6 Shiboken enums and PyQt5 ints."""
    v = getattr(val, "value", None)
    if isinstance(v, int):
        return v
    try:
        return int(val)
    except (TypeError, ValueError):
        return val


def embed_foreign_hwnd(hwnd: int, parent: Optional[Any] = None) -> Optional[Any]:
    """Wrap an external native window handle (e.g. MolNova Win32 HWND) as an embeddable QWidget."""
    if not hwnd or hwnd <= 0:
        return None
    foreign_win = QtGui.QWindow.fromWinId(int(hwnd))
    if foreign_win is None:
        return None
    return QtWidgets.QWidget.createWindowContainer(foreign_win, parent)


def __getattr__(name: str) -> Any:
    """Dynamically re-export any `Q*` symbol from `QtWidgets`, `QtCore`, or `QtGui`."""
    for mod in (QtWidgets, QtCore, QtGui):
        if hasattr(mod, name):
            return getattr(mod, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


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
    "pyqtSignal",
    "pyqtSlot",
    "qt_enum_value",
]

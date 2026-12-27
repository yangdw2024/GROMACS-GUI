# -*- coding: utf-8 -*-
"""GROMACS-GUI canonical Python package namespace (`gromacs_gui`).

Provides clean PyPI/wheel packaging under the `gromacs_gui` namespace without
polluting `site-packages` with top-level `core`, `gui`, `simulation`, or `utils`
directories, while keeping legacy intra-package imports (`from core...`,
`from gui...`, `from simulation...`) working seamlessly in both editable
repository checkouts and clean-room wheel installations.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

_PKG_DIR = Path(__file__).resolve().parent
_SOURCE_ROOT = _PKG_DIR.parent


def _bootstrap_internal_paths() -> None:
    """Append internal package root so intra-package imports resolve cleanly."""
    # Wheel install layout: gromacs_gui/{core,gui,simulation,utils,plugins}
    if (_PKG_DIR / "simulation").is_dir():
        target = str(_PKG_DIR)
    else:
        # Editable / repo layout: source/{gromacs_gui,core,gui,simulation,utils,plugins}
        target = str(_SOURCE_ROOT)
    if target not in sys.path:
        sys.path.append(target)


_bootstrap_internal_paths()


def _detect_version() -> str:
    candidates = [
        _PKG_DIR / "version.config",
        _SOURCE_ROOT.parent / "version.config",
    ]
    for candidate in candidates:
        if candidate.is_file():
            try:
                data = json.loads(candidate.read_text(encoding="utf-8"))
                ver = str(data.get("version_string", "")).strip()
                if ver:
                    return ver
            except Exception:
                pass
    return "4.4.2"


__version__ = _detect_version()
__all__ = ["__version__"]

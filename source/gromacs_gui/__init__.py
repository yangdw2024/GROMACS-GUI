# -*- coding: utf-8 -*-
"""GROMACS-GUI canonical Python package namespace (`gromacs_gui`).

Provides clean PyPI/wheel packaging under the `gromacs_gui` namespace without
polluting `site-packages` or `sys.path` with top-level `core`, `gui`,
`simulation`, `plugins`, `utils`, or `config` entries. Uses a tail-positioned
`importlib.abc.MetaPathFinder` fallback so user/third-party packages on
`sys.path` are never shadowed while legacy intra-package imports (`from core...`,
`from gui...`, `from simulation...`, `from plugins...`) continue to resolve.
"""

from __future__ import annotations

import importlib.abc
import importlib.machinery
import importlib.metadata
import json
from pathlib import Path
import sys
from typing import Optional, Sequence

_PKG_DIR = Path(__file__).resolve().parent
_SOURCE_ROOT = _PKG_DIR.parent
_INTERNAL_SUBPKGS = frozenset({"core", "gui", "simulation", "plugins"})
_FALLBACK_VERSION = "4.4.8"


def _resolve_internal_root() -> str:
    if (_PKG_DIR / "simulation").is_dir():
        return str(_PKG_DIR)
    return str(_SOURCE_ROOT)


class _GromacsGuiFallbackFinder(importlib.abc.MetaPathFinder):
    """Tail meta-path finder resolving internal subpackages only if absent on `sys.path`."""

    def __init__(self, internal_root: str) -> None:
        self._internal_root = internal_root

    def find_spec(
        self,
        fullname: str,
        path: Optional[Sequence[str]] = None,
        target: Optional[object] = None,
    ) -> Optional[importlib.machinery.ModuleSpec]:
        if path is not None:
            return None
        top = fullname.partition(".")[0]
        if top not in _INTERNAL_SUBPKGS or fullname != top:
            return None
        return importlib.machinery.PathFinder.find_spec(fullname, [self._internal_root], target)


def _install_fallback_finder() -> None:
    if any(isinstance(f, _GromacsGuiFallbackFinder) for f in sys.meta_path):
        return
    sys.meta_path.append(_GromacsGuiFallbackFinder(_resolve_internal_root()))


_install_fallback_finder()


def _detect_version() -> str:
    # 1. Bundled or repo-local version.config (only trust parent directory inside actual repo checkout)
    candidates = [_PKG_DIR / "version.config"]
    repo_root = _SOURCE_ROOT.parent
    if (repo_root / "pyproject.toml").is_file() and (repo_root / "source" / "gromacs_gui").is_dir():
        candidates.append(repo_root / "version.config")
    for candidate in candidates:
        if candidate.is_file():
            try:
                data = json.loads(candidate.read_text(encoding="utf-8"))
                ver = str(data.get("version_string", "")).strip()
                if ver:
                    return ver
            except Exception:
                pass

    # 2. Installed package dist-info metadata (works in clean-room wheel installs)
    try:
        dist_ver = importlib.metadata.version("gromacs-gui").strip()
        if dist_ver:
            return dist_ver
    except Exception:
        pass

    # 3. Bundled gromacs_gui/config/latest_version.json inside wheel
    for cfg_cand in (_PKG_DIR / "config" / "latest_version.json", _SOURCE_ROOT / "config" / "latest_version.json"):
        if cfg_cand.is_file():
            try:
                data = json.loads(cfg_cand.read_text(encoding="utf-8"))
                ver = str(data.get("version", "")).strip()
                if ver:
                    return ver
            except Exception:
                pass

    return _FALLBACK_VERSION


__version__ = _detect_version()
__all__ = ["__version__"]

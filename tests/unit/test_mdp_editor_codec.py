# -*- coding: utf-8 -*-
"""Unit tests for MdpEditorDialog templates and MdpCodecMixin modern GROMACS serialization."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "source") not in sys.path:
    sys.path.insert(0, str(ROOT / "source"))

from gui.dialogs.mdp_editor import MdpEditorDialog  # noqa: E402
from gui.dialogs.mdp_templates_data import MDP_TEMPLATES  # noqa: E402
from gui.qt_compat import QApplication  # noqa: E402
from simulation.validation import validate_mdp_parameters  # noqa: E402


def _ensure_qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication(["pytest"])
    return app


def test_mdp_editor_templates_have_no_obsolete_gromacs_2026_keys():
    """Built-in MDP editor presets must not contain obsolete nstcheckpoint or ns-type keys."""
    assert len(MDP_TEMPLATES) >= 5
    for name, params in MDP_TEMPLATES.items():
        assert "nstcheckpoint" not in params, f"{name} contains obsolete nstcheckpoint"
        assert "ns-type" not in params, f"{name} contains obsolete ns-type"
        assert "ns_type" not in params, f"{name} contains obsolete ns_type"
        assert "nstxtcout" not in params, f"{name} contains deprecated nstxtcout"
        assert "xtc-precision" not in params, f"{name} contains deprecated xtc-precision"


def test_mdp_editor_generate_mdp_emits_modern_keys_and_passes_validation():
    """Generated MDP omits obsolete keys, uses nstxout-compressed, and passes physical validation."""
    _ensure_qapp()
    dlg = MdpEditorDialog()
    try:
        mdp_text = dlg.generate_mdp()
        assert "nstcheckpoint" not in mdp_text
        assert "ns-type" not in mdp_text
        assert "ns_type" not in mdp_text
        assert "nstxout-compressed = " in mdp_text
        assert "compressed-x-precision = " in mdp_text
        assert "xtc-precision" not in mdp_text
        res = validate_mdp_parameters(mdp_text)
        assert res.status in ("PASS", "WARNING"), f"Unexpected MDP validation failure: {res.issues}"
    finally:
        dlg.close()
        dlg.deleteLater()


def test_mdp_editor_reads_legacy_mdp_and_reserializes_cleanly():
    """Legacy .mdp files with obsolete keys load without error and re-serialize cleanly."""
    _ensure_qapp()
    legacy_mdp = (
        "integrator = md\n"
        "dt = 0.002\n"
        "nsteps = 5000\n"
        "nstcheckpoint = 2500\n"
        "nstxout-compressed = 2000\n"
        "xtc-precision = 2500\n"
        "cutoff-scheme = Verlet\n"
        "nstlist = 20\n"
        "ns-type = simple\n"
        "rlist = 1.2\n"
        "pbc = xyz\n"
    )
    dlg = MdpEditorDialog(mdp_content=legacy_mdp)
    try:
        assert dlg.nstcheckpoint_spin.value() == 2500
        assert dlg.nstxtcout_spin.value() == 2000
        assert dlg.xtc_precision_spin.value() == 2500
        assert dlg.ns_type_combo.currentText() == "simple"

        regenerated = dlg.generate_mdp()
        assert "nstcheckpoint" not in regenerated
        assert "ns-type" not in regenerated
        assert "nstxout-compressed = 2000" in regenerated
        assert "compressed-x-precision = 2500" in regenerated
        assert "xtc-precision" not in regenerated
    finally:
        dlg.close()
        dlg.deleteLater()

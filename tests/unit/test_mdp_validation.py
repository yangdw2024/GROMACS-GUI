# -*- coding: utf-8 -*-
"""
前置 MDP 参数物理合理性校验、SA 蒸发循环校验与可复现模拟清单单测
"""

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "source") not in sys.path:
    sys.path.insert(0, str(ROOT / "source"))

from simulation.mdp_builder import (  # noqa: E402
    build_annealing_mdp,
    build_full_mdp,
    build_simple_mdp,
)
from simulation.validation import (  # noqa: E402
    build_simulation_protocol_manifest,
    parse_mdp_text,
    record_maxwarn_override_manifest,
    validate_mdp_parameters,
    validate_sa_cycle_params,
    write_simulation_protocol_manifest,
)


def test_builtin_mdp_templates_pass_physical_validation():
    """所有内置 MDP 模板均不得触发 BLOCKED 物理错误"""
    for kind in ("ions", "em", "nvt", "npt", "md"):
        res_simple = validate_mdp_parameters(build_simple_mdp(kind))
        assert res_simple.status != "BLOCKED", f"simple {kind} blocked: {res_simple.issues}"

    for kind in ("ions", "em", "nvt", "npt", "md", "sa", "annealing"):
        res_full = validate_mdp_parameters(build_full_mdp(kind))
        assert res_full.status != "BLOCKED", f"full {kind} blocked: {res_full.issues}"

    anneal_txt = build_annealing_mdp("anneal", [0, 100, 300], [300, 380, 300])
    res_anneal = validate_mdp_parameters(anneal_txt)
    assert res_anneal.status == "PASS", f"annealing unexpected issues: {res_anneal.issues}"


def test_parse_mdp_text_normalizes_keys_and_strips_comments():
    raw = """
    ; comment line
    cutoff_scheme = Verlet ; inline comment
    tcoupl = V-rescale
    tau_t  = 0.1   0.1
    """
    parsed = parse_mdp_text(raw)
    assert parsed["cutoff-scheme"] == "Verlet"
    assert parsed["tcoupl"] == "V-rescale"
    assert parsed["tau-t"] == "0.1 0.1"


def test_mdp_cutoff_and_verlet_rlist_validation():
    bad_zero_cut = """
    integrator = md
    dt = 0.002
    constraints = h-bonds
    cutoff-scheme = Verlet
    rlist = 1.2
    rcoulomb = 0.0
    rvdw = 1.2
    """
    res_zero = validate_mdp_parameters(bad_zero_cut)
    assert res_zero.status == "BLOCKED"
    assert any(i.code == "MDP_INVALID_CUTOFF" for i in res_zero.issues)

    bad_rlist = """
    integrator = md
    dt = 0.002
    constraints = h-bonds
    cutoff-scheme = Verlet
    rlist = 1.0
    rcoulomb = 1.5
    rvdw = 1.5
    """
    res_rlist = validate_mdp_parameters(bad_rlist)
    assert res_rlist.status == "BLOCKED"
    assert any(i.code == "MDP_RLIST_TOO_SMALL" for i in res_rlist.issues)

    warn_extreme = """
    integrator = md
    dt = 0.002
    constraints = h-bonds
    cutoff-scheme = Verlet
    rlist = 3.5
    rcoulomb = 3.5
    rvdw = 3.5
    tcoupl = V-rescale
    tc-grps = System
    tau-t = 0.1
    ref-t = 300
    """
    res_ext = validate_mdp_parameters(warn_extreme)
    assert res_ext.status == "WARNING"
    assert any(i.code == "MDP_EXTREME_CUTOFF" for i in res_ext.issues)


def test_mdp_timestep_and_constraints_conflict():
    no_constraints_2fs = """
    integrator = md
    dt = 0.002
    constraints = none
    tcoupl = V-rescale
    tc-grps = System
    tau-t = 0.1
    ref-t = 300
    """
    res = validate_mdp_parameters(no_constraints_2fs)
    assert res.status == "BLOCKED"
    assert any(i.code == "MDP_DT_WITHOUT_CONSTRAINTS" for i in res.issues)

    huge_dt = """
    integrator = md
    dt = 0.01
    constraints = all-bonds
    """
    res_huge = validate_mdp_parameters(huge_dt)
    assert res_huge.status == "BLOCKED"
    assert any(i.code == "MDP_DT_TOO_LARGE" for i in res_huge.issues)


def test_mdp_thermostat_barostat_combinations():
    barostat_only = """
    integrator = md
    dt = 0.002
    constraints = h-bonds
    tcoupl = no
    pcoupl = C-rescale
    tau-p = 2.0
    """
    res = validate_mdp_parameters(barostat_only)
    assert res.status == "BLOCKED"
    assert any(i.code == "MDP_BAROSTAT_WITHOUT_THERMOSTAT" for i in res.issues)

    mismatch_grps = """
    integrator = md
    dt = 0.002
    constraints = h-bonds
    tcoupl = V-rescale
    tc-grps = Donor Acceptor Solvent
    tau-t = 0.1 0.1
    ref-t = 300 300
    """
    res_mm = validate_mdp_parameters(mismatch_grps)
    assert res_mm.status == "BLOCKED"
    assert any(i.code == "MDP_TC_GRPS_MISMATCH" for i in res_mm.issues)

    berendsen_pr = """
    integrator = md
    dt = 0.002
    constraints = h-bonds
    tcoupl = Berendsen
    tc-grps = System
    tau-t = 0.1
    ref-t = 300
    pcoupl = Parrinello-Rahman
    tau-p = 0.2
    continuation = no
    gen-vel = yes
    """
    res_warn = validate_mdp_parameters(berendsen_pr)
    assert res_warn.status == "WARNING"
    codes = {i.code for i in res_warn.issues}
    assert {"MDP_BERENDSEN_THERMOSTAT", "MDP_PR_WITH_GENVEL", "MDP_SMALL_TAU_P"} <= codes


def test_mdp_annealing_curve_validation():
    nonmonotonic = """
    integrator = md
    dt = 0.002
    constraints = h-bonds
    tcoupl = V-rescale
    tc-grps = System
    tau-t = 0.1
    ref-t = 300
    annealing = single
    annealing_npoints = 3
    annealing_time = 0 300 200
    annealing_temp = 300 380 300
    """
    res = validate_mdp_parameters(nonmonotonic)
    assert res.status == "BLOCKED"
    assert any(i.code == "MDP_NONMONOTONIC_ANNEAL_TIME" for i in res.issues)


def test_sa_cycle_params_validation():
    # Over-deletion blocked
    res_over = validate_sa_cycle_params(100, 15, 10, strategy="z_top")
    assert res_over.status == "BLOCKED"
    assert any(i.code == "SA_OVER_DELETION" for i in res_over.issues)

    # Abrupt per-round removal + legacy order strategy warning
    res_warn = validate_sa_cycle_params(100, 40, 2, strategy="bottom", mdp_text=build_full_mdp("sa"))
    assert res_warn.status == "WARNING"
    codes = {i.code for i in res_warn.issues}
    assert "SA_ABRUPT_REMOVAL" in codes
    assert "SA_LEGACY_ORDER_STRATEGY" in codes

    # Healthy OPV Z-top protocol passes cleanly
    res_ok = validate_sa_cycle_params(1000, 100, 8, strategy="z_top", mdp_text=build_full_mdp("sa"), maxwarn=0)
    assert res_ok.status == "PASS"


def test_protocol_manifest_builds_hashes_and_preserves_maxwarn_overrides(tmp_path):
    mdp = tmp_path / "sa.mdp"
    top = tmp_path / "topol.top"
    gro = tmp_path / "blend.gro"
    mdp.write_text(build_full_mdp("sa"), encoding="utf-8")
    top.write_text("[ system ]\nOPV blend\n", encoding="utf-8")
    gro.write_text("OPV\n1\n    1L8B     C1    1   1.000   1.000   1.000\n   5.0   5.0   5.0\n", encoding="utf-8")

    # Existing maxwarn audit record must be preserved
    record_maxwarn_override_manifest(str(tmp_path), "SA Loop #1", 1, "Minor net charge rounding")

    val_res = validate_mdp_parameters(mdp.read_text(encoding="utf-8"), stage="sa")
    protocol = build_simulation_protocol_manifest(
        work_dir=str(tmp_path),
        stage="solvent_evaporation",
        mdp_files=["sa.mdp"],
        topology_files=["topol.top"],
        structure_files=["blend.gro"],
        gromacs_metadata={"version": "2026.3", "simd": "AVX512", "gpu": "CUDA"},
        workflow_params={"strategy": "z_top", "delete_per_loop": 100, "loops": 10},
        mdp_validation=val_res,
    )
    manifest_path = write_simulation_protocol_manifest(str(tmp_path), protocol)
    assert os.path.isfile(manifest_path)

    saved = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    assert saved["schema_version"] == "1.1"
    assert len(saved["maxwarn_overrides"]) == 1
    assert len(saved["protocols"]) == 1
    assert saved["latest_protocol"]["gromacs"]["version"] == "2026.3"
    mdp_entry = saved["latest_protocol"]["inputs"]["mdp_files"][0]
    assert mdp_entry["exists"] is True
    assert len(mdp_entry["sha256"]) == 64
    assert saved["latest_protocol"]["mdp_validation"]["status"] == "PASS"

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Command-line entrypoints for `gromacs-gui`, `gromacs-gui-validate`, and `gromacs-gui-hpc-bundle`."""

from __future__ import annotations

import argparse
import json
import multiprocessing
from pathlib import Path
import sys
from typing import List, Optional

from gromacs_gui import __version__


def main(argv: Optional[List[str]] = None) -> int:
    """Launch the GROMACS-GUI desktop workbench (supports `--version` and `--smoke-test`)."""
    args = list(sys.argv[1:] if argv is None else argv)
    if "--version" in args or "-V" in args:
        print(f"gromacs-gui {__version__}")
        return 0
    if "--help" in args or "-h" in args:
        print(
            f"GROMACS-GUI v{__version__} — Reproducible Workbench for GROMACS & OPV Molecular Dynamics\n\n"
            "Usage:\n"
            "  gromacs-gui [--smoke-test | --version | --help]\n"
            "  gromacs-gui-validate [--mdp FILE] [--stage STAGE] [--gro FILE] [--log FILE] [--json]\n"
            "  gromacs-gui-hpc-bundle --work-dir DIR [--out ZIP] [--scheduler slurm|pbs|local]\n"
        )
        return 0

    multiprocessing.freeze_support()
    if argv is not None:
        sys.argv = [sys.argv[0], *args]
    from gui.app import run_main

    return int(run_main() or 0)


def validate_main(argv: Optional[List[str]] = None) -> int:
    """Headless physical guardrail CLI for `.mdp`, `.gro`, `md.log`, and OPV SA parameters."""
    parser = argparse.ArgumentParser(
        prog="gromacs-gui-validate",
        description="Headless physical & reproducibility validator for GROMACS workflows.",
    )
    parser.add_argument("--version", "-V", action="version", version=f"gromacs-gui-validate {__version__}")
    parser.add_argument("--mdp", help="Path to GROMACS .mdp file to validate")
    parser.add_argument(
        "--stage",
        default="auto",
        choices=["auto", "em", "nvt", "npt", "md", "production", "sa", "anneal"],
        help="Simulation stage context for .mdp validation (default: auto)",
    )
    parser.add_argument("--gro", help="Path to .gro coordinate structure to validate")
    parser.add_argument("--log", help="Path to GROMACS md.log file to validate")
    parser.add_argument("--strict", action="store_true", help="Return non-zero exit code on WARN as well as ERROR")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit machine-readable JSON report")
    parsed = parser.parse_args(argv)

    if not any([parsed.mdp, parsed.gro, parsed.log]):
        parser.error("At least one of --mdp, --gro, or --log must be provided.")

    from simulation.validation import (
        validate_gro_structure,
        validate_md_log,
        validate_mdp_parameters,
    )

    checks = {}
    overall_error = False
    overall_warn = False

    if parsed.mdp:
        mdp_path = Path(parsed.mdp)
        if not mdp_path.is_file():
            checks["mdp"] = {"status": "ERROR", "summary": f"File not found: {mdp_path}", "issues": []}
            overall_error = True
        else:
            res = validate_mdp_parameters(mdp_path.read_text(encoding="utf-8", errors="replace"), stage=parsed.stage)
            checks["mdp"] = res.to_dict()
            overall_error = overall_error or res.has_errors
            overall_warn = overall_warn or (res.status in {"WARN", "WARNING"})

    if parsed.gro:
        res = validate_gro_structure(str(parsed.gro))
        checks["gro"] = res.to_dict()
        overall_error = overall_error or res.has_errors
        overall_warn = overall_warn or (res.status in {"WARN", "WARNING"})

    if parsed.log:
        res = validate_md_log(str(parsed.log))
        checks["log"] = res.to_dict()
        overall_error = overall_error or res.has_errors
        overall_warn = overall_warn or (res.status in {"WARN", "WARNING"})

    overall_status = "ERROR" if overall_error else ("WARN" if overall_warn else "PASS")
    payload = {
        "tool": "gromacs-gui-validate",
        "version": __version__,
        "overall_status": overall_status,
        "checks": checks,
    }

    if parsed.as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"[gromacs-gui-validate v{__version__}] overall={overall_status}")
        for kind, report in checks.items():
            print(f"  - {kind}: {report['status']} | {report['summary']}")
            for issue in report.get("issues", []):
                print(f"      [{issue['severity']}] ({issue['code']}) {issue['message']}")

    if overall_error:
        return 1
    if parsed.strict and overall_warn:
        return 2
    return 0


def hpc_bundle_main(argv: Optional[List[str]] = None) -> int:
    """Headless reproducible HPC job bundle exporter CLI."""
    parser = argparse.ArgumentParser(
        prog="gromacs-gui-hpc-bundle",
        description="Compile a physically validated, reproducible GROMACS HPC job bundle (Slurm/PBS/Local).",
    )
    parser.add_argument("--version", "-V", action="version", version=f"gromacs-gui-hpc-bundle {__version__}")
    parser.add_argument("--work-dir", required=True, help="Simulation working directory containing .gro/.top/.mdp")
    parser.add_argument("--out", default="", help="Output .zip path (defaults to <work-dir>/<name>_hpc_bundle.zip)")
    parser.add_argument(
        "--scheduler",
        default="all",
        choices=["all", "slurm", "pbs", "local"],
        help="Target scheduler scripts to generate (default: all)",
    )
    parser.add_argument("--job-name", default="gmx_opv_job", help="Cluster job name")
    parser.add_argument("--partition", default="gpu", help="Slurm partition / PBS queue name")
    parser.add_argument("--cpus", type=int, default=8, help="CPUs per task (-ntomp)")
    parser.add_argument("--gpus", type=int, default=1, help="GPUs per node")
    parser.add_argument("--walltime", default="48:00:00", help="Job walltime limit (HH:MM:SS)")
    parser.add_argument("--allow-warn", action="store_true", help="Proceed when MDP validation reports warnings")
    parsed = parser.parse_args(argv)

    try:
        from simulation.hpc_bundle import HpcJobConfig, compile_reproducible_hpc_bundle
    except ImportError as exc:
        print(f"HPC bundle compiler unavailable: {exc}", file=sys.stderr)
        return 1

    cfg = HpcJobConfig(
        job_name=parsed.job_name,
        partition=parsed.partition,
        cpus_per_task=parsed.cpus,
        gpus_per_node=parsed.gpus,
        walltime=parsed.walltime,
        schedulers=[parsed.scheduler] if parsed.scheduler != "all" else ["slurm", "pbs", "local"],
    )
    result = compile_reproducible_hpc_bundle(
        work_dir=parsed.work_dir,
        output_zip=parsed.out or None,
        job_config=cfg,
        strict_warnings=not parsed.allow_warn,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("status") == "OK" else 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Command-line entrypoints for `gromacs-gui`, `gromacs-gui-validate`, `gromacs-gui-hpc-bundle`, and `gromacs-gui-import-bundle`."""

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
            "  gromacs-gui-hpc-bundle --work-dir DIR [--out ZIP] [--remote-action push|status|pull]\n"
            "  gromacs-gui-import-bundle --source DIR_OR_ZIP --work-dir DIR [--json]\n"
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
    """Headless reproducible HPC job bundle exporter & OpenSSH sync CLI."""
    parser = argparse.ArgumentParser(
        prog="gromacs-gui-hpc-bundle",
        description="Compile or sync a physically validated, reproducible GROMACS HPC job bundle (Slurm/PBS/Local + OpenSSH).",
    )
    parser.add_argument("--version", "-V", action="version", version=f"gromacs-gui-hpc-bundle {__version__}")
    parser.add_argument("--work-dir", required=True, help="Simulation working directory")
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
    parser.add_argument("--remote-action", choices=["", "push", "status", "pull"], default="", help="Optional OpenSSH cluster sync action")
    parser.add_argument("--remote-host", default="", help="SSH target user@cluster")
    parser.add_argument("--remote-dir", default="", help="Remote cluster directory path")
    parser.add_argument("--ssh-port", type=int, default=22, help="SSH port (default: 22)")
    parser.add_argument("--dry-run", action="store_true", help="Print SSH/SCP commands without executing")
    parsed = parser.parse_args(argv)

    from simulation.hpc_bundle import HpcJobConfig, compile_reproducible_hpc_bundle, sync_hpc_cluster_ssh

    if parsed.remote_action in {"status", "pull"}:
        if not parsed.remote_host or not parsed.remote_dir:
            parser.error("--remote-host and --remote-dir are required for --remote-action status|pull")
        sync_res = sync_hpc_cluster_ssh(
            action=parsed.remote_action,
            remote_host=parsed.remote_host,
            remote_dir=parsed.remote_dir,
            local_work_dir=parsed.work_dir,
            ssh_port=parsed.ssh_port,
            dry_run=parsed.dry_run,
        )
        print(json.dumps(sync_res, ensure_ascii=False, indent=2))
        return 0 if sync_res.get("status") in {"OK", "DRY_RUN"} else 1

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
        gui_version=__version__,
    )
    if result.get("status") == "OK" and parsed.remote_action == "push":
        if not parsed.remote_host or not parsed.remote_dir:
            parser.error("--remote-host and --remote-dir are required for --remote-action push")
        sched = parsed.scheduler if parsed.scheduler in {"slurm", "pbs"} else "slurm"
        result["remote_sync"] = sync_hpc_cluster_ssh(
            action="push",
            remote_host=parsed.remote_host,
            remote_dir=parsed.remote_dir,
            local_work_dir=parsed.work_dir,
            bundle_zip=result["bundle_zip"],
            scheduler=sched,
            ssh_port=parsed.ssh_port,
            dry_run=parsed.dry_run,
        )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("status") == "OK" else 1


def import_bundle_main(argv: Optional[List[str]] = None) -> int:
    """Headless first-mile organic `.itp`/`.gro` & `MolForge` bundle importer CLI."""
    parser = argparse.ArgumentParser(
        prog="gromacs-gui-import-bundle",
        description="Import a MolForge run_bundle or Sobtop/ACPYPE/LigParGen organic (.gro + .itp) system with auto-hoisted [ atomtypes ].",
    )
    parser.add_argument("--version", "-V", action="version", version=f"gromacs-gui-import-bundle {__version__}")
    parser.add_argument("--source", required=True, help="Source directory or .zip bundle")
    parser.add_argument("--work-dir", required=True, help="Target GROMACS working directory")
    parser.add_argument("--defaults", default="1 2 yes 0.5 0.833333", help="GROMACS [ defaults ] rule line")
    parsed = parser.parse_args(argv)

    from simulation.system_importer import import_organic_or_molforge_system

    res = import_organic_or_molforge_system(parsed.source, parsed.work_dir, defaults_rule=parsed.defaults)
    print(json.dumps(res.to_dict(), ensure_ascii=False, indent=2))
    return 0 if res.status == "OK" else 1


if __name__ == "__main__":
    sys.exit(main())

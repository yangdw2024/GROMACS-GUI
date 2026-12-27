# -*- coding: utf-8 -*-
"""Unit, security, and CLI integration tests for v4.4.5 Reproducible HPC Job Bundle Compiler."""

from __future__ import annotations

import json
from pathlib import Path
import zipfile

from gromacs_gui.cli import hpc_bundle_main, validate_main
from simulation.hpc_bundle import HpcJobConfig, compile_reproducible_hpc_bundle


def _populate_valid_sim_dir(wd: Path) -> None:
    (wd / "conf.gro").write_text(
        "OPV Test Box\n"
        "5\n"
        "    1CF      C1    1   1.000   1.000   1.000\n"
        "    1CF      H1    2   1.050   1.000   1.000\n"
        "    1CF     CL1    3   0.950   1.000   1.000\n"
        "    1CF     CL2    4   1.000   1.050   1.000\n"
        "    1CF     CL3    5   1.000   0.950   1.000\n"
        "   3.00000   3.00000   3.00000\n",
        encoding="utf-8",
    )
    (wd / "cf.itp").write_text("[ moleculetype ]\nCF 3\n", encoding="utf-8")
    (wd / "topol.top").write_text(
        '#include "amber99sb-ildn.ff/forcefield.itp"\n'
        '#include "cf.itp"\n\n'
        "[ system ]\nOPV\n\n[ molecules ]\nCF 1\n",
        encoding="utf-8",
    )
    (wd / "npt.mdp").write_text(
        "integrator = md\n"
        "dt = 0.002\n"
        "nsteps = 5000\n"
        "cutoff-scheme = Verlet\n"
        "rlist = 1.2\n"
        "coulombtype = PME\n"
        "rcoulomb = 1.2\n"
        "rvdw = 1.2\n"
        "tcoupl = V-rescale\n"
        "tc-grps = System\n"
        "tau_t = 0.5\n"
        "ref_t = 300\n"
        "pcoupl = C-rescale\n"
        "tau_p = 2.0\n"
        "ref_p = 1.0\n"
        "compressibility = 4.5e-5\n"
        "constraints = h-bonds\n",
        encoding="utf-8",
    )


def test_compile_hpc_bundle_posix_scripts_and_manifests(tmp_path):
    _populate_valid_sim_dir(tmp_path)
    cfg = HpcJobConfig(
        job_name="opv_pm6_sa",
        partition="gpu-a100",
        cpus_per_task=8,
        gpus_per_node=1,
        sa_enabled=True,
        sa_solvent_resname="CF",
        sa_atoms_per_mol=5,
        sa_delete_per_loop=1,
        sa_total_loops=1,
        sa_mode="z_top",
    )
    res = compile_reproducible_hpc_bundle(tmp_path, job_config=cfg)
    assert res["status"] == "OK", res
    zpath = Path(res["bundle_zip"])
    assert zpath.is_file()

    with zipfile.ZipFile(zpath, "r") as zf:
        names = set(zf.namelist())
        for expected in {
            "conf.gro",
            "topol.top",
            "cf.itp",
            "npt.mdp",
            "delete_solvent.py",
            "SHA256SUMS.txt",
            "simulation_manifest.json",
            "molnova_scene.v1.json",
            "run_local.sh",
            "submit.slurm",
            "submit.pbs",
        }:
            assert expected in names

        # Enforce strict POSIX LF (\n) with zero CRLF (\r\n) on cluster scripts
        for script_name in ("run_local.sh", "submit.slurm", "submit.pbs"):
            raw = zf.read(script_name)
            assert b"\r\n" not in raw
            txt = raw.decode("utf-8")
            assert "-maxwarn 0" in txt or "run_local.sh" in txt

        slurm_txt = zf.read("submit.slurm").decode("utf-8")
        assert "#SBATCH --partition=gpu-a100" in slurm_txt
        assert "#SBATCH --gres=gpu:1" in slurm_txt

        scene = json.loads(zf.read("molnova_scene.v1.json").decode("utf-8"))
        assert scene["schema"] == "molnova.scene.v1"


def test_hpc_bundle_blocks_unphysical_mdp(tmp_path):
    _populate_valid_sim_dir(tmp_path)
    # Unconstrained 4 fs timestep -> physical blow-up must be blocked before bundle export!
    (tmp_path / "bad.mdp").write_text(
        "integrator = md\ndt = 0.004\nnsteps = 1000\nconstraints = none\n"
        "cutoff-scheme = Verlet\nrcoulomb = 1.0\nrvdw = 1.0\nrlist = 1.0\n",
        encoding="utf-8",
    )
    res = compile_reproducible_hpc_bundle(tmp_path)
    assert res["status"] == "BLOCKED"
    assert "bad.mdp" in res["error"]


def test_hpc_bundle_blocks_topology_include_traversal(tmp_path):
    sim_dir = tmp_path / "job"
    sim_dir.mkdir()
    _populate_valid_sim_dir(sim_dir)
    secret = tmp_path / "secret.itp"
    secret.write_text("; secret outside work_dir\n", encoding="utf-8")
    (sim_dir / "topol.top").write_text('#include "../secret.itp"\n', encoding="utf-8")

    res = compile_reproducible_hpc_bundle(sim_dir)
    assert res["status"] == "BLOCKED"
    assert "security check failed" in res["error"].lower()


def test_headless_cli_validate_and_hpc_bundle_entrypoints(tmp_path, capsys):
    _populate_valid_sim_dir(tmp_path)
    rc_val = validate_main(["--mdp", str(tmp_path / "npt.mdp"), "--gro", str(tmp_path / "conf.gro"), "--json"])
    assert rc_val == 0
    val_out = json.loads(capsys.readouterr().out)
    assert val_out["overall_status"] in {"PASS", "WARN", "WARNING"}

    out_zip = tmp_path / "cli_export.zip"
    rc_hpc = hpc_bundle_main(
        ["--work-dir", str(tmp_path), "--out", str(out_zip), "--job-name", "cli_job", "--allow-warn"]
    )
    assert rc_hpc == 0
    assert out_zip.is_file()

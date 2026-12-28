# Demo 01 · 5-Minute Standard Solution MD Walkthrough

A minimal, physically valid condensed-phase SPC water workspace (`water_box.gro`, `topol.top`, `em.mdp`, `npt.mdp`, `rmsd_sample.xvg`) for verifying pre-run physical validation, 3D inspection, publication plotting, and Slurm/PBS HPC bundle export.

## Quick CLI Verification (No GROMACS Required)
```bash
# 1. Pre-run physical validation on GRO + EM/NPT MDP files
gromacs-gui-validate --gro examples/demos/01_quick_solution_md/water_box.gro --mdp examples/demos/01_quick_solution_md/em.mdp --stage em
gromacs-gui-validate --gro examples/demos/01_quick_solution_md/water_box.gro --mdp examples/demos/01_quick_solution_md/npt.mdp --stage npt

# 2. Compile a reproducible Slurm/PBS/local HPC job bundle (.zip + SHA256SUMS.txt + simulation_manifest.json)
gromacs-gui-hpc-bundle --work-dir examples/demos/01_quick_solution_md --output demo01_hpc_bundle.zip --job-name demo01_sol
```

## GUI Walkthrough
1. Launch `gromacs-gui` and set the Working Directory to `examples/demos/01_quick_solution_md`.
2. Open the right-hand **3D Viewport** dock to inspect `water_box.gro` and its simulation box.
3. Open **Part 5 · Analysis**, select `rmsd_sample.xvg`, and export a 600 DPI PNG + vector SVG figure using the **Nature (NPG)** or **JACS/ACS** preset.
4. If GROMACS (`gmx`) is installed locally, run EM + NPT directly from **Part 1 · MD Simulation** (checking **Use Existing Topology**).

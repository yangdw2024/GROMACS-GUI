# 5-Minute End-to-End Demos (`examples/demos/`)

Two self-contained, zero-download demo workspaces designed so any new user can verify the full **GROMACS-GUI v4.4.7** workflow in under 5 minutes (via GUI or CLI), even before installing a local GROMACS binary:

1. **[`01_quick_solution_md/`](01_quick_solution_md/README.md)** — Standard condensed-phase solution setup (`water_box.gro`, `topol.top`, `em.mdp`, `npt.mdp`, `rmsd_sample.xvg`):
   - Pre-run MDP & GRO physical validation (`gromacs-gui-validate`)
   - 3D viewport inspection + publication-grade XVG plotting
   - Reproducible Slurm/PBS/local HPC bundle compilation (`gromacs-gui-hpc-bundle`)
2. **[`02_opv_solvent_evap/`](02_opv_solvent_evap/README.md)** — Multi-component organic photovoltaic (OPV) donor–acceptor–solvent slab (`DON` + `NFA` + `CF`):
   - First-mile multi-`.itp` import with automatic `[ atomtypes ]` hoisting & deduplication (`gromacs-gui-import-bundle`)
   - Spatial `z_top` solvent-evaporation annealing (SA) validation & 3D cutting-plane preview
   - Reproducible SA HPC bundle compilation (`--sa-enabled`) & OPV fragment-RDF publication plot

# Demo 02 · 5-Minute OPV Multi-Component Organic Blend & Solvent Evaporation (SA)

A minimal, anonymized 3-component organic photovoltaic (OPV) slab (`DON` donor + `NFA` non-fullerene acceptor + `CF` chloroform solvent) designed to demonstrate GROMACS-GUI's signature organic soft-matter workflow:

1. **Multi-`.itp` `[ atomtypes ]` hoisting & deduplication**: `donor_don.itp`, `acceptor_nfa.itp`, and `solvent_cf.itp` each carry their own `[ atomtypes ]` block (with overlapping aromatic carbon `ca` between `DON` and `NFA`). Importing them automatically hoists and deduplicates `[ atomtypes ]` into `merged_atomtypes.itp` and builds a valid `system.top`—eliminating GROMACS's `Invalid order for directive atomtypes` error.
2. **Spatial `z_top` Solvent-Evaporation Annealing (SA)**: `blend_init.gro` distributes 6 `CF` molecules from `z = 1.6 nm` to `z = 4.6 nm` above the `DON`/`NFA` active layer (`z = 0.5–1.0 nm`) so you can interactively drag the Z-cutting plane in the 3D Viewport.
3. **Reproducible SA HPC Bundle & OPV Publication Plotting**: Compile a cluster-ready Slurm/PBS archive with `--sa-enabled` and plot `rdf_don_nfa.xvg` with the OPV Binary palette.

## Quick CLI Verification (No GROMACS Required)
```bash
# 1. Import multi-.itp organic folder into a clean working directory (auto-hoists [ atomtypes ])
gromacs-gui-import-bundle --source examples/demos/02_opv_solvent_evap --target ./demo02_work

# 2. Validate SA MDP + GRO structure
gromacs-gui-validate --gro ./demo02_work/blend_init.gro --mdp examples/demos/02_opv_solvent_evap/sa_npt.mdp --stage sa

# 3. Compile reproducible Slurm/PBS/local SA HPC job bundle
gromacs-gui-hpc-bundle --work-dir ./demo02_work --output demo02_opv_sa_hpc.zip --job-name demo02_opv_sa --sa-enabled --sa-solvent CF --sa-atoms-per-mol 5 --sa-delete-per-loop 2 --sa-total-loops 2
```

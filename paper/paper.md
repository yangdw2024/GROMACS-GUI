---
title: 'GROMACS-GUI: A Reproducible PySide6/Qt6 Workbench for GROMACS and Organic Semiconductor Molecular Dynamics'
tags:
  - Python
  - GROMACS
  - molecular dynamics
  - organic photovoltaics
  - solvent evaporation
  - HPC
  - PySide6
authors:
  - name: Dewu Yang
    orcid: 0009-0006-6247-4924
    affiliation: 1
affiliations:
  - name: Independent Researcher / Organic Optoelectronics & Computational Chemistry
    index: 1
date: 28 December 2026
bibliography: paper.bib
---

# Summary

`GROMACS-GUI` is an open-source, cross-platform Python and `PySide6` (Qt 6, LGPL-3.0) desktop workbench and command-line toolkit for orchestrating, validating, visualizing, and archiving reproducible GROMACS [@Abraham2015] molecular dynamics (MD) workflows. While classical GROMACS pipelines excel in raw computational throughput, routine academic simulations—particularly multi-component organic semiconductor and organic photovoltaic (OPV) thin-film systems—remain error-prone due to manual `.itp` `[ atomtypes ]` ordering conflicts, fragile solvent-evaporation annealing (SA) scripts, permissive `-maxwarn` overrides, and fragmented local-to-HPC handoffs.

`GROMACS-GUI` addresses these barriers without modifying or bundling the GROMACS engine itself. It provides: (1) a first-mile organic system importer that hoists, deduplicates, and checks Lennard-Jones conflicts across multi-component `.itp` topologies; (2) pre-run and post-run physical guardrails with SHA-256 protocol manifests (`simulation_manifest.json`); (3) an iterative spatial Z-axis solvent-evaporation annealing workflow with strict cross-round checkpoint isolation; (4) a zero-dependency native `.xtc` binary trajectory streamer (with optional `chemfiles`/`mdtraj` acceleration) and interactive 3D viewport dock with automatic large-system LOD protection; (5) a reproducible Slurm/PBS/local HPC job bundle compiler with OpenSSH synchronization; and (6) publication-grade XVG/Matplotlib plotting and vector export.

# Statement of Need

Graphical interfaces and web portals have substantially lowered entry barriers in biomolecular MD: `CHARMM-GUI` [@Jo2008] standardizes membrane and protein system construction, while `VMD`/`QwikMD` [@Humphrey1996; @Ribeiro2016] and `UCSF ChimeraX` [@Pettersen2021] dominate trajectory visualization. Commercial suites such as Schrödinger Maestro and BIOVIA Materials Studio offer end-to-end modeling environments, but are proprietary and decoupled from GROMACS.

However, a persistent gap exists for researchers simulating **non-biological organic soft matter** (such as OPV donor–acceptor bulk heterojunctions, polymer–small-molecule blends, and solution-processed thin films) on GROMACS:

1. **Multi-component topology assembly**: Force-field builders (`Sobtop`, `ACPYPE` [@SousaDaSilva2012], `LigParGen`) emit standalone `.itp` files each carrying an `[ atomtypes ]` block, triggering fatal GROMACS `Invalid order for directive atomtypes` errors unless manually merged and audited for parameter conflicts.
2. **Solvent-evaporation annealing (SA)**: Modeling film drying requires dozens of alternating solvent-deletion and NPT equilibration rounds where silent molecule-count drift, stale checkpoint reuse, or non-spatial GRO-order deletion can corrupt morphology statistics.
3. **Local-to-HPC reproducibility**: Ad-hoc shell scripts rarely validate `.mdp` physics before cluster submission or record input cryptographic digests alongside scheduler scripts (`submit.slurm` / `submit.pbs`).

`GROMACS-GUI` fills this niche as a lightweight, MIT-licensed workbench installable via `pip install gromacs-gui` or standalone Windows portable archives, uniting organic soft-matter workflows, classical biomolecular MD, enhanced sampling (`PLUMED` [@Tribello2014], umbrella sampling, WHAM), and `gmx_MMPBSA` [@ValdesTresanco2021] under one auditable interface.

# Software Architecture and Key Capabilities

The package is structured under a non-shadowing `gromacs_gui` namespace exposing four CLI entrypoints (`gromacs-gui`, `gromacs-gui-validate`, `gromacs-gui-import-bundle`, `gromacs-gui-hpc-bundle`) alongside a modular 7-tab `PySide6` desktop shell (`source/gui/tabs/`):

- **First-Mile Organic Bundle Importer (`simulation/system_importer.py`)**: Imports `MolForge` (`dynamol.run_bundle.v1`) bundles or multi-`.itp` + `.gro` directories, hoisting `[ atomtypes ]` into `merged_atomtypes.itp`, detecting conflicting $\sigma/\varepsilon$ definitions, reconciling `[ molecules ]` blocks against `.gro` atom counts, and reporting total net charge.
- **Physical Guardrails & Protocol Provenance (`simulation/validation.py`)**: Enforces `DEFAULT_MAXWARN = 0` (explicitly logging any user override with justification), validates `.mdp` cutoffs, Verlet `rlist`, timestep/constraint consistency, thermostat–barostat pairing, and GPU-hostile synchronization intervals (`tau_p <= 0.5`, `nstcomm <= 10`), and writes `simulation_manifest.json` with SHA-256 input digests.
- **Native `.xtc` Streamer & 3D Viewport Plugin (`plugins/viewport/`)**: Implements $O(N_{\text{frames}})$ sparse byte-offset indexing and bit-exact pure-Python GROMACS `3dfcoord` decoding (with optional `chemfiles`/`mdtraj` C-backend probing), topology/cell-list covalent bond rendering, `.ndx` group highlighting, bidirectional SA `z_top`/`z_bottom` cutting-plane previews, automatic large-system LOD decimation ($\ge 30{,}000$ atoms), and `molnova.scene.v1` handoff for GPU ray-traced rendering.
- **Reproducible HPC Bundle Compiler & OpenSSH Sync (`simulation/hpc_bundle.py`)**: Recursively discovers local `#include` `.itp` files with fail-closed path-traversal protection, compiles POSIX-LF `submit.slurm`, `submit.pbs`, and `run_local.sh` scripts with `SHA256SUMS.txt`, and supports `push`, `status`, and `pull` synchronization over OpenSSH.
- **Publication-Grade Analysis & Plotting (`simulation/scientific_plotting.py`)**: Parses `.xvg` outputs into 600 DPI PNG and vector SVG/PDF figures with journal palettes (`OPV Binary/Ternary`, `Nature`, `Adv. Mater.`, `JACS/ACS`, `Science`), paired axis inversion, and CSV/LaTeX/JSON table export.

# Reproducibility, Testing, and Limitations

`GROMACS-GUI` is continuously tested on Ubuntu, Windows, and macOS (Python 3.11–3.12) via GitHub Actions with 321 automated unit tests covering command generation, topology hoisting, `.xtc` decoding, security/path-traversal guards, full 7-tab EN/ZH i18n parity, workflow presets, pure `PySide6` compatibility, and headless GUI rendering, supplemented by live GROMACS 2026.3 parity checks (`tests/scientific_validation/test_real_gromacs_parity.py`) and two self-contained 5-minute demo workspaces (`examples/demos/`, including a one-click built-in Demo 02 OPV loader and reactive SA annealing status banner inside the desktop UI).

Two scope boundaries are explicitly disclosed: (1) `GROMACS-GUI` orchestrates and validates mechanical inputs but does not replace researcher judgment regarding force-field accuracy or thermodynamic convergence; (2) the built-in CPU `QPainter` 3D canvas targets small-to-medium systems for zero-dependency portability, whereas multi-hundred-thousand-atom trajectories should be handed off to dedicated GPU viewers (`MolNova`, `VMD`, or `ChimeraX`).

# Acknowledgements

The author thanks the GROMACS, PLUMED, `gmx_MMPBSA`, and Qt/PySide6 open-source communities for maintaining the foundational scientific and graphical ecosystems upon which this workbench builds.

# References

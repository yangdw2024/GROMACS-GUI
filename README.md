# GROMACS-GUI · Reproducible Workbench for GROMACS & Organic Semiconductor MD

<div align="center">

![Version](https://img.shields.io/badge/version-v4.4.8-blue)
[![PyPI](https://img.shields.io/pypi/v/gromacs-gui?style=flat-square&color=0ea5e9&label=PyPI)](https://pypi.org/project/gromacs-gui/)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-green)
![Qt](https://img.shields.io/badge/PySide6-Qt6%20LGPL-41cd52)
![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Linux%20%7C%20macOS%20%7C%20WSL2-lightgrey)
[![CI](https://github.com/yangdw2024/GROMACS-GUI/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/yangdw2024/GROMACS-GUI/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24931958.svg)](https://doi.org/10.5281/zenodo.24931958)
[![Release](https://img.shields.io/github/v/release/yangdw2024/GROMACS-GUI?style=flat-square&color=2563eb&label=Release)](https://github.com/yangdw2024/GROMACS-GUI/releases) [![Website](https://img.shields.io/badge/Website-Live_Portal-2563eb?style=flat-square&logo=githubpages&logoColor=white)](https://yangdw2024.github.io/GROMACS-GUI/)

[简体中文文档 (Chinese)](README_ZH.md) | [User Guide](docs/USER_GUIDE.md) | [Validation](docs/VALIDATION.md) | [Changelog](CHANGELOG.md) | [Final Engineering Report](docs/engineering/FINAL_ENGINEERING_REPORT.md)

</div>

---

## 1. Overview & Scientific Positioning

**GROMACS-GUI** is a Python + **PySide6 (Qt 6 · LGPL-3.0)** desktop workbench designed to make **reproducible GROMACS molecular dynamics (MD) workflows** easier to orchestrate, validate, visualize, submit to HPC clusters, and analyze—with specialized support for **organic photovoltaic (OPV) donor–acceptor blend film formation**, first-mile **organic `.itp` `[ atomtypes ]` hoisting**, iterative **solvent-evaporation annealing (SA)**, a **zero-dependency native `.xtc` 3D viewport** + `MolNova` sidecar, **Slurm/PBS OpenSSH HPC sync**, **PLUMED / Umbrella / WHAM** enhanced sampling, **MM/PBSA** free-energy estimation, and **publication-grade morphology & fragment-RDF plotting**.

> **Scientific Responsibility Notice**: A graphical interface lowers command-line friction and enforces mechanical safeguards, **not** scientific judgment. Researchers remain responsible for validating force-field parameters, box dimensions, thermodynamic ensembles, equilibration criteria, and convergence before drawing physical conclusions.

### Workbench & Reproducible Analysis Preview

<div align="center">
  <img src="docs/images/ui_workbench_en.png" alt="GROMACS-GUI v4.4.8 Modern Dark Workbench (English)" width="32%" />
  <img src="docs/images/ui_analysis_light.png" alt="GROMACS-GUI v4.4.8 Analysis Workbench (Light Theme)" width="32%" />
  <img src="docs/images/ui_theme_ivory.png" alt="GROMACS-GUI v4.4.8 Ivory Paper Theme (Arial + Microsoft YaHei)" width="32%" />
</div>

<div align="center">
  <img src="docs/images/workflow_analysis_real.png" alt="Publication-Grade Multi-Panel Output (OPV Binary Palette, 4-Spine Inward Ticks, Arial Typography)" width="96%" />
</div>

---

## 2. Core Reproducibility & Domain Capabilities

### Seven Modular Scientific Modules (`source/gui/tabs/`)
1. **Part 1 · MD Pipeline, Solvent Evaporation (SA) & Annealing (`md_tab.py`)**
   - Full 12-step classical MD pipeline (`pdb2gmx` -> `editconf` -> `solvate` -> `genion` -> EM -> NVT -> NPT -> Production MD) plus topology reuse for custom OPV / small-molecule complexes.
   - **Solvent-Evaporation Annealing (SA)** loop for OPV active-layer morphology modeling: spatial Z-coordinate top/bottom removal (`z_top` / `z_bottom`) alongside legacy GRO order (`bottom` / `top`), strict cross-round checkpoint (`.cpt`) isolation, pending-topology conservation checks, and round-by-round NPT coordinate/velocity inheritance.
   - Custom piecewise temperature-annealing schedule generator (`annealing_time` / `annealing_temp`), 3 one-click Workflow Mode presets (`opv_film`, `solution_md`, `protein_md`), an interactive 4-stage Pipeline Stepper, a **one-click built-in Demo 02 (OPV solvent evaporation) loader** with live validation echo, and a **reactive SA annealing cycle status banner** (full EN/ZH i18n across all 7 tabs, zero English-mode Chinese leaks).
2. **Part 2 · Structure Prep, Organic Bundle Importer & Index Tools (`structure_tab.py` + `system_importer.py`)**: `pdb2gmx`, `editconf`, `solvate`, `genion`, `insert-molecules`, `genconf`, `genrestr`, `make_ndx`, GRO validation, plus first-mile import of `MolForge` (`dynamol.run_bundle.v1`) and Sobtop/ACPYPE/LigParGen `.itp`+`.gro` systems with automatic `[ atomtypes ]` hoisting, LJ conflict detection, and `[ molecules ]` reconciliation.
3. **Part 3 · Enhanced Sampling (`advanced_tab.py`)**: Umbrella sampling window batch generation, `gmx wham`, PLUMED Metadynamics (`metad`), and ABF templates.
4. **Part 4 · Trajectory Preprocessing (`trajectory_tab.py`)**: Multi-stage PBC unwrapping (`-pbc whole` / `nojump` / `mol`), centering, fitting (`rot+trans`), trajectory concatenation (`trjcat`), and frame extraction.
5. **Part 5 · Trajectory Analysis & Publication Plotting (`analysis_tab.py` + `scientific_plotting.py`)**: Energy (`edr`), RMSD, RMSF, radius of gyration (`gyrate`), hydrogen bonds, SASA, PCA (`covar`/`anaeig`), clustering, density profiles, diffusion (`msd`), **donor–acceptor fragment RDF**, and **publication-grade XVG/Matplotlib plotting** with 6 literature palettes (OPV Binary, OPV Ternary, Nature/NPG, Adv. Mater., JACS/ACS, Science/AAAS), Origin 4-spine inward-tick framing, transparent/dark-slide presets, paired axis inversion, Arial + Microsoft YaHei typography, and 600 DPI PNG + vector PDF/SVG + CSV/LaTeX/JSON export.
6. **Part 6 · MM/PBSA Binding Free Energy (`mmpbsa_tab.py`)**: Experimental interface for `gmx_MMPBSA` with rigorous physical-time (ps) to 1-based frame index conversion, dynamic `.ndx` group parsing (eliminating hardcoded index groups), `mmpbsa.in` generation, and pre-run binary detection.
7. **Part 7 · Custom Scripts & Batch Automation (`script_tab.py`)**: Execute custom PowerShell, Windows Batch, or POSIX Shell workflows inside any simulation working directory.
8. **Real-Time 3D Viewport Plugin & Reproducible HPC Sync (`plugins/viewport/` + `simulation/hpc_bundle.py`)**:
   - **Native `.xtc` / `.gro` 3D Viewport (`ViewportDockPanel`)**: Pure-Python sparse-indexed GROMACS `3dfcoord` `.xtc` streaming, NumPy-vectorized 3D projection, topology & cell-list covalent bonds, Martini CG bead colors, `.ndx` group highlighting, bidirectional OPV SA `z_top`/`z_bottom` cutting-plane sync, plus `MolNovaSidecarPlugin` (`molnova.scene.v1`) and authenticated `127.0.0.1` IPC.
   - **HPC Bundle Compiler & OpenSSH Sync (`gromacs-gui-hpc-bundle`)**: Validates `.mdp`/`.gro`/SA inputs, blocks `..` traversal in `#include`, builds self-contained `.zip` archives with POSIX-LF `submit.slurm`, `submit.pbs`, `run_local.sh`, `simulation_manifest.json`, and `SHA256SUMS.txt`, and supports `push` / `status` / `pull` cluster sync over OpenSSH.

### Built-in Scientific Guardrails (`source/simulation/validation.py` & `source/core/env_diagnostics.py`)
- **Zero-Skip `grompp -maxwarn` Policy**: Defaults strictly to `-maxwarn 0` (`DEFAULT_MAXWARN = 0`, hard cap `10`). Any override > 0 displays the extracted warnings, requires a written justification, and appends an audit entry to `simulation_manifest.json`.
- **Pre-run MDP & SA Cycle Physical Validation**:
  - `validate_mdp_parameters()` checks cutoff positivity/bounds, Verlet `rlist >= max(rcoulomb, rvdw)`, timestep vs. bond constraint conflicts (blocking `dt > 1 fs` with `constraints = none`), thermostat/barostat consistency (blocking barostat without thermostat, flagging Berendsen production/NPT ensembles), `tc-grps` column parity, and monotonic annealing schedules.
  - `validate_sa_cycle_params()` guards against over-deletion (`delete_per_loop * total_loops > initial_solvent_count`), warns on abrupt (>30% per round) solvent removal, and checks SA MDP barostat configuration.
- **Reproducible Protocol Manifest (`simulation_manifest.json`)**: `build_simulation_protocol_manifest()` & `write_simulation_protocol_manifest()` record GUI version, platform, GROMACS capabilities, validation status, workflow parameters, and SHA-256 digests of `.mdp`, `.top`/`.itp`, and `.gro`/`.pdb` inputs while preserving `maxwarn_overrides`.
- **Post-run Structural & Log Sanity Checks**: `validate_gro_structure()` and `validate_md_log()` detect atom-count mismatches, `NaN`/`Inf`, collapsed box vectors, LINCS/SETTLE blow-ups, and premature termination without false-flagging normal condensed-phase NPT pressure fluctuations.
- **Cross-Platform Auto-Probe (Windows / Linux / WSL2)**: `probe_gromacs_environments()` discovers native Windows, native Linux (`/usr/local/gromacs/bin/gmx`, `PATH`, `GMX_EXE`, `GMX_ROOT_DIR`), and WSL2 GROMACS installations automatically and produces actionable diagnostics.

---

## 3. Repository Architecture & Ecosystem Boundary

`GROMACS-GUI` covers **reproducible classical MD & OPV thin-film simulation orchestration** (PySide6/Qt 6 LGPL desktop workbench + decoupled simulation/validation/HPC core + real-time 3D viewport plugin). Quantum-chemistry / wavefunction / GPU ray-tracing workflows remain separated in dedicated sibling tools (`MolForge`, `CalChem`, `WaveCraft`, `MolNova`).

```text
GROMACS-GUI/
├── pyproject.toml                       # PEP 621 packaging & dependency specification ([project.optional-dependencies])
├── launch_gromacs_gui.bat               # English Windows launcher (relative paths, zero machine hardcoding)
├── 启动GROMACS_GUI_v4.bat               # Backward-compatible launcher wrapper
├── version.config                       # Canonical version & GROMACS compatibility metadata (v4.4.8)
├── source/
│   ├── main.py / gromacs_gui_v4.py      # Application entrypoints (--smoke-test supported)
│   ├── core/
│   │   ├── env_diagnostics.py           # Cross-platform Windows / Linux / WSL2 GROMACS probe & diagnostics
│   │   ├── version_manager.py           # Multi-version GROMACS scanner & capability scorer
│   │   └── wsl_gromacs_service.py       # Parameterized WSL2 runner with shlex.quote escaping
│   ├── simulation/
│   │   ├── md_runner.py                 # Pure command builders, SA inheritance state machine & CPT checks
│   │   ├── mdp_builder.py               # EM / NVT / NPT / MD / SA / Annealing / Umbrella / PLUMED templates
│   │   ├── analysis.py                  # Trajectory, fragment RDF, MMPBSA command builders
│   │   ├── scientific_plotting.py       # Publication OPV/journal palettes, 4-spine framing & vector export
│   │   ├── system_importer.py           # MolForge & Sobtop/ACPYPE .itp [ atomtypes ] hoisting importer
│   │   ├── hpc_bundle.py                # Reproducible Slurm/PBS/local compiler & OpenSSH cluster sync
│   │   └── validation.py                # Pre-run MDP/SA validation, post-run checks & protocol manifest
│   ├── plugins/viewport/                # Native pure-Python .xtc streamer, 3D dock, MolNova sidecar & IPC
│   └── gui/
│       ├── qt_compat.py                 # PySide6 (Qt 6 LGPL) primary / PyQt5 optional compatibility layer
│       ├── main_window.py               # Lean application shell (9 UI themes, 12-26px font scale, EN/ZH i18n)
│       ├── services/                    # Navigation, TaskCoordinator, ConfigState, SystemMaintenance
│       └── tabs/                        # Seven independent functional tabs (Part 1–7)
├── build_scripts/
│   └── build_windows_portable.py        # Reproducible PySide6 PyInstaller portable build + SHA256SUMS + --smoke-test
└── tests/unit/                          # 3-OS automated unit suite (Ubuntu, Windows & macOS CI)
```

---

## 4. Quick Start

### Requirements
- **OS**: Windows 10/11 (64-bit, native or WSL2), Linux (X11 / Wayland / `QT_QPA_PLATFORM=offscreen`), or macOS (including Apple Silicon `arm64`)
- **Python**: 3.11 / 3.12 / 3.13
- **GROMACS**: Separately installed GROMACS 2025.x / 2026.x binary (third-party GROMACS binaries are **not** bundled). Configure via `PATH`, `GMX_EXE`, `GMX_ROOT_DIR`, or `GMX_WSL_DISTRO` / `GMX_WSL_ROOT`.

### Quick Install via PyPI (Recommended)
```bash
pip install gromacs-gui

# Launch desktop workbench
gromacs-gui

# Included CLI tools
gromacs-gui-validate --help        # Pre/post-run MDP, GRO & log physical validation
gromacs-gui-import-bundle --help   # Import MolForge / multi-.itp organic bundles (auto atomtypes hoisting)
gromacs-gui-hpc-bundle --help      # Compile Slurm/PBS/local HPC zip bundles & sync via OpenSSH
```

### Install & Launch from Source
```bash
git clone https://github.com/yangdw2024/GROMACS-GUI.git
cd GROMACS-GUI

# Standard editable install with test & lint tools
pip install -e ".[dev]"

# Launch GUI (Windows shortcut: double-click launch_gromacs_gui.bat)
gromacs-gui
# Or directly: python source/gromacs_gui_v4.py

# Headless smoke verification
python source/gromacs_gui_v4.py --smoke-test

# Environment auto-probe report
PYTHONPATH=source python -c "from core import probe_gromacs_environments, format_environment_diagnostic_report; print(format_environment_diagnostic_report(probe_gromacs_environments()))"

# Run full unit test suite & linter
ruff check source tests
QT_QPA_PLATFORM=offscreen python -m pytest tests/unit -v
```

### Reproducible Protocol Manifest Example (`simulation_manifest.json`)
```json
{
  "schema_version": "1.1",
  "gui_version": "4.4.8",
  "latest_protocol": {
    "stage": "solvent_evaporation",
    "gromacs": { "version": "2026.3", "simd": "AVX512", "gpu": "CUDA" },
    "mdp_validation": { "status": "PASS", "issues": [] },
    "inputs": {
      "mdp_files": [{ "path": "sa.mdp", "exists": true, "sha256": "..." }],
      "topology_files": [{ "path": "topol.top", "exists": true, "sha256": "..." }]
    }
  },
  "maxwarn_overrides": []
}
```

### Reproducible Windows Portable Build
```bash
pip install -e ".[build]"
python build_scripts/build_windows_portable.py --smoke-test
```
Outputs `GROMACS-GUI-v4.4.8-win64-portable.zip` and `SHA256SUMS.txt` under `release/`. Runtime logs/settings automatically fall back to `%LOCALAPPDATA%\GROMACS-GUI` if run from a read-only directory.

---

## 5. Known Limitations & License

1. **MM/PBSA Scope (Experimental)**: Free-energy binding calculations on non-standard organic donor–acceptor or ligand–receptor complexes via `gmx_MMPBSA` remain experimental and require explicit validation of dielectric constants, radii, and topology conversions.
2. **Built-in 3D Viewport Scale**: `NativeQt3DCanvas` uses CPU `QPainter` projection + pure-Python `.xtc` decoding for zero-dependency portability on small-to-medium systems; for large (>50k–300k atom) OPV films or ray-traced 600 DPI figures, hand off via the built-in `molnova.scene.v1` sidecar to `MolNova` (or VMD/ChimeraX).
3. **External Force-Field Parameterization**: Raw force-field parameterization for conjugated polymers or small-molecule acceptors (e.g., via MolForge/Sobtop/ACPYPE/LigParGen) is performed externally, then cleanly merged into `system.top` via the built-in **Organic Bundle Importer** (`gromacs-gui-import-bundle`).
4. **MIT License & Third-Party Notices**: GROMACS-GUI's own source code is released under the **MIT License** ([`LICENSE`](LICENSE), aligned with [`CITATION.cff`](CITATION.cff)). External GROMACS engines remain under **GNU LGPL v2.1+** (invoked as a user-installed CLI binary and never bundled). Starting in `v4.4.6`, the primary runtime and Windows portable release link against **PySide6 / Qt 6 (GNU LGPL v3.0)**; opting into the legacy `[pyqt5]` extra subjects combined binary distributions to **GPL-3.0**.

---

## 6. Author & Contributing

- **Author**: YangDewu (阳德武, [@yangdw2024](https://github.com/yangdw2024)) — Licensed under the [MIT License](LICENSE).
- **Contributing**: Please open Issues or Pull Requests targeting `dev`. Every PR must pass `ruff check`, `pytest tests/unit` on both Ubuntu and Windows CI matrices, and clean red-lines hygiene checks.

---

## Governance & Resources

- **Interactive Website**: [https://yangdw2024.github.io/GROMACS-GUI/](https://yangdw2024.github.io/GROMACS-GUI/)
- **Trust & Policies**: [Security Policy](SECURITY.md) · [Contributing](CONTRIBUTING.md) · [Code of Conduct](CODE_OF_CONDUCT.md) · [Changelog](CHANGELOG.md)

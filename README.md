<div align="center">

<img src="./docs/assets/icon-256.png" width="84" height="84" alt="GROMACS-GUI Icon" />

# GROMACS-GUI

**A reproducible `PySide6 / Qt 6 (LGPL-3.0)` desktop workbench and CLI suite for GROMACS &amp; DynaMol OPV molecular dynamics — zero bundled GPL binaries, ready in 30 seconds.**

[![CI](https://github.com/yangdw2024/GROMACS-GUI/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/yangdw2024/GROMACS-GUI/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/yangdw2024/GROMACS-GUI?color=0ea5e9&label=Release)](https://github.com/yangdw2024/GROMACS-GUI/releases)
[![PyPI](https://img.shields.io/pypi/v/gromacs-gui?color=2563eb&label=PyPI)](https://pypi.org/project/gromacs-gui/)
[![npm](https://img.shields.io/npm/v/@yangdw2024/gromacs-gui?color=dc2626&label=npm)](https://www.npmjs.com/package/@yangdw2024/gromacs-gui)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24931958.svg)](https://doi.org/10.5281/zenodo.24931958)
[![License: MIT](https://img.shields.io/badge/License-MIT-10b981.svg)](./LICENSE)

<p>
  <a href="https://yangdw2024.github.io/GROMACS-GUI/">Website</a> ·
  <a href="./docs/USER_GUIDE.md">User Guide</a> ·
  <a href="./examples/demos/README.md">5-Min Demos</a> ·
  <a href="./docs/VALIDATION.md">Validation &amp; Boundaries</a> ·
  <a href="./paper/paper.md">JOSS Draft</a> ·
  <a href="./CHANGELOG.md">Changelog</a>
</p>

<p><strong>English</strong> · <a href="./README_ZH.md">简体中文</a></p>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/hero-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="./docs/assets/hero-light.svg" />
  <img src="./docs/assets/hero-light.svg" width="900" alt="GROMACS-GUI v4.4.9 Architecture: Multi-.itp Guardrails to Dual-Engine Core, Native .xtc 3D Viewport, HPC Sync, and ecofig.style.v1 Plotting" />
</picture>

</div>

> **Scientific honesty notice (`v4.4.9`)**: `gmx_MMPBSA` workflows on non-standard organic donor–acceptor blends are **Experimental**, and the built-in CPU `QPainter` 3D viewport targets small-to-medium systems (auto-LOD activates at `>= 30,000` atoms; hand off larger films to `MolNova` / VMD / ChimeraX). Exit code `0` means the process completed cleanly — it does not replace force-field validation, ensemble selection, or equilibration convergence checks. See [`docs/VALIDATION.md`](./docs/VALIDATION.md).

---

## Install in 30 Seconds

### Python (`pip`) · Node.js (`npx`) · Source

```bash
# Recommended: installs GUI + all 4 CLI tools (PySide6 LGPL-3.0 runtime)
pip install -U gromacs-gui

# Launcher wrapper via Node.js
npx @yangdw2024/gromacs-gui --version

# Editable source install with test & lint tools
git clone https://github.com/yangdw2024/GROMACS-GUI.git
cd GROMACS-GUI
pip install -e ".[dev]"
```

> **Ask your AI Agent to verify it for you**:
> ```text
> Install GROMACS-GUI (pip install -U gromacs-gui), run `gromacs-gui-validate --help` and `gromacs-gui-import-bundle --source examples/demos/02_opv_solvent_evap --target ./demo02_work`, then validate `sa_npt.mdp` and report the atom count, net charge, and validation status.
> ```

### Direct GitHub Release (`v4.4.9`)

| Platform / Channel | Artifact | Size | Runtime & Notes |
| --- | --- | ---: | --- |
| **Windows x64** | [`GROMACS-GUI-v4.4.9-win64-portable.zip`](https://github.com/yangdw2024/GROMACS-GUI/releases/latest/download/GROMACS-GUI-v4.4.9-win64-portable.zip) | **75.06 MB** | Portable `PySide6 / Qt 6 (LGPL-3.0)` bundle (no bundled `gmx`) |
| **PyPI (Win / Linux / macOS)** | [`gromacs-gui`](https://pypi.org/project/gromacs-gui/) | wheel | Python 3.11–3.13, native Apple Silicon (`arm64`) supported |
| **npm CLI Wrapper** | [`@yangdw2024/gromacs-gui`](https://www.npmjs.com/package/@yangdw2024/gromacs-gui) | **2.0 kB** | Pure-JS launcher verifying local installation |
| **Checksums** | [`SHA256SUMS.txt`](https://github.com/yangdw2024/GROMACS-GUI/releases/latest/download/SHA256SUMS.txt) | — | Release SHA-256 verification manifest |

> **External engine note**: Third-party GROMACS binaries (`gmx`) and optional `dynamol` binaries are **not** bundled. Configure via `PATH`, `GMX_EXE`, `GMX_ROOT_DIR`, `GMX_WSL_DISTRO`, or `DYNAMOL_BIN`.

### First 4 Commands

```bash
gromacs-gui                                                # Launch desktop workbench (7 tabs + 3D dock)
gromacs-gui-validate --gro examples/demos/01_quick_solution_md/water_box.gro --mdp examples/demos/01_quick_solution_md/npt.mdp --stage npt
gromacs-gui-import-bundle --source examples/demos/02_opv_solvent_evap --target ./demo02_work
gromacs-gui-hpc-bundle --work-dir ./demo02_work --output demo02_opv_sa.zip --job-name opv_sa --sa-enabled
```

---

## Workbench Demo & Feature Gallery

<p align="center">
  <img src="./docs/assets/demo_walkthrough.gif" width="900" alt="GROMACS-GUI v4.4.9 Live Walkthrough: Workflow Modes, Rotating 3D SA Z-Cutting Plane, Multi-.itp Importer, PLUMED, Themes, and ecofig.style.v1 Plotting" />
  <br/>
  <sub>18-second live walkthrough (Windows native PySide6 v4.4.9) · <a href="./docs/assets/demo_walkthrough.mp4">Watch crisp HD MP4 (591 KB)</a></sub>
</p>

<table align="center">
  <tr>
    <td align="center" width="33%"><img src="./docs/images/ui_workbench_en.png" alt="Part 1 MD Simulation & Workflow Modes" /><br/><sub><b>Part 1 · MD &amp; Workflow Presets</b><br/>OPV Film · Solution · Protein · Demo 02</sub></td>
    <td align="center" width="33%"><img src="./docs/images/ui_viewport_3d.png" alt="Live 3D Viewport with SA Z-Cutting Plane" /><br/><sub><b>Live 3D Viewport · SA Z-Plane</b><br/>Zero-dep .xtc · Auto-LOD ≥ 30k · MolNova</sub></td>
    <td align="center" width="33%"><img src="./docs/images/ui_structure_itp.png" alt="Part 2 Structure Prep & Organic Multi-ITP Importer" /><br/><sub><b>Part 2 · Multi-.itp Importer</b><br/>Auto-hoist [ atomtypes ] · MolForge bundle</sub></td>
  </tr>
  <tr>
    <td align="center" width="33%"><img src="./docs/images/ui_advanced_plumed.png" alt="Part 3 Enhanced Sampling Umbrella WHAM PLUMED" /><br/><sub><b>Part 3 · Enhanced Sampling</b><br/>Umbrella · WHAM · PLUMED METAD · ABF</sub></td>
    <td align="center" width="33%"><img src="./docs/images/ui_analysis_light.png" alt="Part 5 Analysis Scientific Light Theme" /><br/><sub><b>Part 5 · Analysis (Light Theme)</b><br/>RMSD · RDF · Energy · 100% EN/ZH i18n</sub></td>
    <td align="center" width="33%"><img src="./docs/images/ui_mmpbsa_emerald.png" alt="Part 6 MM/PBSA Emerald Theme" /><br/><sub><b>Part 6 · MM/PBSA (Emerald)</b><br/>Dynamic .ndx · Experimental safety banner</sub></td>
  </tr>
</table>

<p align="center">
  <img src="./docs/images/ui_theme_ivory.png" width="49%" alt="Ivory Paper Theme (Chinese UI)" />
  <img src="./docs/assets/demo_ecofig_preview.svg" width="49%" alt="Real ecofig.style.v1 Two-Panel Figure Generated from Demo 01 and Demo 02" />
</p>

---

## Out-of-the-Box Scientific Ecosystem

`GROMACS-GUI` works standalone out of the box **and** plugs cleanly into the open-source OPV / computational chemistry toolchain through lightweight JSON contracts (no monorepo lock-in, no bundled GPL engines):

| Stage | Companion Tool | Zero-Friction Contract | What Happens Automatically |
| :--- | :--- | :--- | :--- |
| **1. Build & Parameterize** | [`MolForge`](https://github.com/yangdw2024/MolForge) · Sobtop · ACPYPE | `dynamol.run_bundle.v1` / `.itp + .gro` | One-click import with `[ atomtypes ]` hoisting, LJ conflict detection & charge audit |
| **2. Quantum Couplings** | [`CalChem`](https://github.com/yangdw2024/CalChem) | `opv.qc_couplings.v1` / RESP `.itp` | Feed verified charges & dimer couplings into downstream MD & transport workflows |
| **3. MD Orchestration** | **`GROMACS-GUI v4.4.9`** | `MdEngineAdapter` + `telemetry.jsonl` | Switch cleanly between `GROMACS (gmx)` & `DynaMol (CUDA)` with `-maxwarn 0` + SHA-256 manifests |
| **4. GPU 3D Ray-Tracing** | [`MolNova`](https://github.com/yangdw2024/MolNova) | `molnova.scene.v1` | Hand off large (50k–300k+ atom) films directly from the Live 3D Viewport dock |
| **5. Publication Figures** | [`WaveCraft`](https://github.com/yangdw2024/WaveCraft) | `ecofig.style.v1` | Export zero-warning 600 DPI PNG + vector SVG/PDF + Origin CSV / LaTeX tables |

---

## Capability Overview & Method Status

| Capability | Status | Key Modules / CLI / Notes |
| --- | :---: | --- |
| **Classical 12-Step MD & Topology Reuse** | `Production` | `MdTab` (`pdb2gmx` → `mdrun`), workflow presets (`opv_film`, `solution_md`, `protein_md`), GROMACS 2026+ modern MDP keys |
| **Multi-`.itp` Organic Bundle Importer** | `Production` | `system_importer.py` / `gromacs-gui-import-bundle`: auto-hoists & deduplicates `[ atomtypes ]`, checks LJ conflicts, imports `MolForge` `dynamol.run_bundle.v1` |
| **OPV Solvent-Evaporation Annealing (SA)** | `Production` | Spatial `z_top` / `z_bottom` & legacy order deletion, strict `.cpt` isolation, reactive cycle status banner, one-click Demo 02 loader |
| **Dual-Engine `MdEngineAdapter`** | `Production` | `engine_adapter.py`: switch between `GROMACS (gmx)` and `DynaMol (CUDA)` with in-situ `--evap-z` & incremental `telemetry.jsonl` heartbeat |
| **Pre-/Post-Run Physical Guardrails** | `Production` | `validation.py` / `gromacs-gui-validate`: `DEFAULT_MAXWARN = 0`, GPU sync traps (`tau_p`, `nstcomm`), `NaN`/`Inf` & box collapse checks, SHA-256 `simulation_manifest.json` |
| **Native `.xtc` 3D Viewport & LOD** | `Production` | `plugins/viewport/`: sparse-indexed `3dfcoord` `.xtc` (optional `chemfiles`/`mdtraj` C-accel), covalent bonds, Martini CG, SA Z-plane, auto-LOD (`>= 30k` atoms), `MolNova` sidecar |
| **HPC Bundle Compiler & OpenSSH Sync** | `Production` | `hpc_bundle.py` / `gromacs-gui-hpc-bundle`: POSIX-LF `submit.slurm`, `submit.pbs`, `run_local.sh`, path-traversal guards, `push` / `status` / `pull` |
| **Enhanced Sampling (PLUMED / Umbrella)** | `Production` | `AdvancedTab`: umbrella window MDP generator, `gmx wham`, PLUMED `METAD` & ABF templates |
| **Publication Plotting (`ecofig.style.v1`)** | `Production` | `scientific_plotting.py`: `okabe_ito`, `acs_bold`, `nature_clean`, `transparent_pub`, `cn_thesis`, zero-warning Unicode mathtext, 600 DPI PNG + SVG/PDF + CSV/LaTeX |
| **Binding Free Energy (`gmx_MMPBSA`)** | `Experimental` | `MmpbsaTab`: ps → 1-based frame conversion, dynamic `.ndx` parsing, `mmpbsa.in` builder (verify dielectric/radii for organic blends) |

---

## Verification & Reproducibility Summary (`v4.4.9`)

| Layer | Command / Suite | Verified Result |
| --- | --- | --- |
| **Cross-Platform Unit Suite** | `QT_QPA_PLATFORM=offscreen MPLBACKEND=Agg pytest tests/unit -v` | **`399 passed, 0 failed, 0 warnings`** (local) · **5/5 CI matrix** (Ubuntu 3.11/3.12, Windows 3.11/3.12, macOS 3.12) |
| **Real GROMACS 2026 Parity** | `pytest tests/scientific_validation -v` | **`7 passed in 8.74s`** (all 7 full `mdp_builder` templates, 9 editor presets, SA annealing, multi-series extractor & zero-warning plotting) |
| **Static Lint & Hygiene** | `ruff check source tests` · `repo_redlines_audit.py .` | `All checks passed!` · **`TrackedFiles=272 \| ERRORS=0 \| WARNS=0`** |
| **Security Baseline** | `io_safety.py` & `engine_adapter.py` | Zero `shell=True` in GUI runners, fail-closed Zip Slip / SSRF / executable allowlisting, `127.0.0.1` + Bearer IPC |

---

## Two 5-Minute End-to-End Demos (`examples/demos/`)

| Demo | System | What You Can Verify Without Installing GROMACS |
| --- | --- | --- |
| [`01_quick_solution_md`](./examples/demos/01_quick_solution_md/README.md) | SPC water box (`water_box.gro`, `topol.top`, `em.mdp`, `npt.mdp`, `rmsd_sample.xvg`) | GRO/MDP validation, 3D inspection, Slurm/PBS bundle compilation, `ecofig.style.v1` plotting |
| [`02_opv_solvent_evap`](./examples/demos/02_opv_solvent_evap/README.md) | Anonymized OPV blend (`DON` + `NFA` + `CF` with overlapping `ca` atomtype) | Multi-`.itp` `[ atomtypes ]` hoisting, `z_top` SA cutting-plane preview, SA HPC bundle, fragment RDF plot |

---

## Repository Layout

```text
GROMACS-GUI/
├── pyproject.toml                   # PEP 621/639 metadata, PySide6 LGPL primary runtime, 4 CLI entrypoints
├── version.config                   # Canonical version & GROMACS compatibility metadata (v4.4.9)
├── source/
│   ├── gromacs_gui/                 # Non-shadowing wheel namespace & CLI entrypoints
│   ├── core/                        # Env diagnostics, multi-version scanner, WSL2, io_safety
│   ├── simulation/                  # md_runner, mdp_builder, validation, system_importer, engine_adapter, hpc_bundle, scientific_plotting
│   ├── plugins/viewport/            # Pure-Python .xtc streamer (optional C-accel), native 3D canvas, MolNova sidecar, IPC
│   └── gui/                         # qt_compat (Qt 6/5), main_window, 9 themes, 100% EN/ZH i18n, 7 modular tabs
├── examples/demos/                  # Two self-contained 5-minute end-to-end demo workspaces
├── paper/                           # JOSS-ready paper.md & paper.bib draft
├── docs/                            # USER_GUIDE.md, VALIDATION.md, GitHub Pages portal & vector assets
└── tests/                           # 48 unit test files (399 tests) + real GROMACS 2026 scientific parity
```

---

## Citation & License

```bibtex
@software{yang2026gromacsgui,
  author    = {Yang, Dewu},
  title     = {GROMACS-GUI: Reproducible PySide6/Qt6 Workbench for GROMACS and Organic Semiconductor Molecular Dynamics},
  version   = {4.4.9},
  year      = {2027},
  publisher = {Zenodo},
  doi       = {10.5281/zenodo.24931958},
  url       = {https://doi.org/10.5281/zenodo.24931958}
}
```

- **Source Code License**: **MIT License** ([`LICENSE`](./LICENSE), aligned with [`CITATION.cff`](./CITATION.cff)).
- **Third-Party Compliance**: GROMACS remains under **GNU LGPL v2.1+** (invoked as an external CLI binary, never bundled). Primary runtime and Windows portable release link against **PySide6 / Qt 6 (GNU LGPL v3.0)**; opting into the legacy `[pyqt5]` extra subjects combined binary distributions to **GPL-3.0**.
- **Governance**: [Security Policy](SECURITY.md) · [Contributing](CONTRIBUTING.md) · [Code of Conduct](CODE_OF_CONDUCT.md) · [Live Portal](https://yangdw2024.github.io/GROMACS-GUI/)

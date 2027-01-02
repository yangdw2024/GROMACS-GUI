# Validation & Scientific Accuracy Boundaries (`GROMACS-GUI`)

> **Core Principle**: `unit tests pass != scientific correctness`.

## 1. Automated Verification Matrix

| Layer | Command / Suite | Scope | What It Proves |
| :--- | :--- | :--- | :--- |
| Static Lint | `ruff check source tests` | Python 3.11+ syntax & undefined names | Zero syntax/name errors across `source/` and `tests/` |
| Launcher Syntax | `node --check npm/bin/gromacs-gui.js` | Pure-JS npm CLI wrapper | Zero JS syntax errors |
| Unit Tests | `QT_QPA_PLATFORM=offscreen pytest tests/unit -v` | Pure builders, MDP/SA validators, plotting, security helpers, headless Qt tabs (`ubuntu-latest`, `windows-latest`, `macos-latest`) | Internal contract consistency & regression protection |
| Real GROMACS Parity | `pytest tests/scientific_validation/test_real_gromacs_parity.py -v` | Real `gmx --version`, `grompp -maxwarn 0`, `mdrun` EM, `validate_gro_structure()`, `validate_md_log()`, `gmx energy` -> `parse_xvg_dataset()` -> CSV export (auto-skips on CI without `gmx`) | Verified real end-to-end GROMACS 2026.3 interoperability |
| Redlines Gate | `repo_redlines_audit.py .` | Hardcoded paths, credentials, junk files, CI coverage, version hygiene | Repository hygiene (`ERRORS=0 | WARNS=0`) |
| Web Landing Smoke | Headless Chromium on `docs/index.html` | `1920x1080` and `1280x720` viewports | `docOverflow=0`, `0` console/page/HTTP>=400 errors |

## 2. Real GROMACS Parity Verification Log

- **Environment verified locally**: Windows AMD64, **GROMACS 2026.3** (`SIMD=AVX_512`, `GPU=CUDA`, `PLUMED=enabled`, plus side-by-side `2025.1`, `2026.1`, `2026.3-sm120-final2`).
- **Real bugs caught & fixed by parity suite**:
  1. `validate_md_log()` previously matched benign `epsilon-rf = inf` inside GROMACS `Input Parameters:` blocks as a `LOG_NON_FINITE_VALUE` (`BLOCKED`) false positive. Fixed in `source/simulation/validation.py` by excluding exact `epsilon[-_]rf = inf` parameter lines while preserving full `NaN`/`Inf` blocking on energy/force outputs.
  2. On Windows, Low Integrity `gmx.exe` cannot write `mdout.mdp` to `%LOCALAPPDATA%\Temp`; the parity harness now stages runs under repo-local `scratch/_parity_*` and deletes the staging folder in `finally`.
- **Active build script hygiene**: `build_scripts/build_sm120_final.bat`, `build_avx512_plumed.bat`, and `build_avx512_plumed_sm120.bat` are parameterized via `VS_VCVARS`, `CUDA_PATH`, `GMX_ROOT_DIR`, `CMAKE_EXE`, and `NINJA_EXE` with fail-closed validation and pure ASCII + CRLF encoding.

## 3. Security Hardening Baseline (WaveCraft Playbook Alignment)

- **Zero `shell=True` in GUI runners**: `analysis_tab.py` (`run_energy_decomposition`) and `trajectory_tab.py` (`run_preprocessing`) pass arguments as lists with `stdin` piped directly.
- **Zip Slip & Update Integrity**: `safe_extract_zip()` rejects absolute paths, `..` traversal, and symlinks; `AutoUpdater` enforces `https://` with SSRF/redirect IP blocking (fail-closed on DNS errors) and requires `update_manifest.json` SHA-256 verification.
- **Executable & Output Isolation**: `validate_gmx_executable_path()` enforces executable basename allowlisting and blocks `work_dir`/upload directories; output file generation checks `resolve_within_dir()`.
- **WSL2 Hygiene**: Double-quoted `"$PATH"`, `bash -s` stdin script execution (`_run_wsl_script`), and cross-platform `kill_process_tree()` on timeouts.
- **Cross-Platform Text Decoding**: `decode_text_bytes()` detects `UTF-16LE/BE BOM -> UTF-8 BOM -> UTF-8 -> GBK`.

## 4. Honest Limitations & Remaining Scope Boundaries

1. **Architecture Scope**: `GROMACS-GUI` is a **PySide6 / Qt 6 (LGPL-3.0) desktop workbench** (with a pure-Python `.xtc` streamer, CPU `QPainter` interactive 3D viewport dock, `MolNova` sidecar, pure-JS npm CLI wrapper, and static GitHub Pages site). It does **not** embed a Three.js/WebGL viewer or a general-purpose HTTP API server; its local IPC bridge binds strictly to `127.0.0.1` with random port and Bearer token authentication.
2. **Production MD Convergence & GPU Throughput**: The real parity suite runs a fast argon-dimer EM check (CPU-safe flags) to verify parser/engine contracts. Full multi-nanosecond production MD convergence, equilibration criteria, and RTX `sm_120` CUDA throughput (`ns/day`) still depend on user systems and hardware.
3. **MM/PBSA Experimental Status**: `gmx_MMPBSA` workflows remain experimental and require explicit validation of dielectric constants, radii, and topology compatibility.
4. **Archival Scripts**: Historical scripts under `build_scripts/archive/` are preserved solely as records and are not executed by the runtime GUI or active build scripts.

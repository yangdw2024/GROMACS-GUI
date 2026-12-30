# GROMACS-GUI Self-Evolution Playbook

Append-only log of autonomous evolution rounds.

## Round 1 — 2026-12-30 (Sprint 1 + Sprint 2 Closure)
- **Scope**: Closed Sprint 1 P0/P1 defects (Step 1 default filename off-by-one, Linux/macOS CPU/memory detection, GromacsService PATH fallback & version badge normalization, PyQt5 removal from default/dev/test deps) and Sprint 2 (100% EN/ZH i18n for shell, Part 1, and native 3D viewport dock; 3 Workflow Mode presets with `amber99sb-ildn` + `tip3p` + `dodecahedron` defaults; 4-stage interactive Pipeline Stepper).
- **Fixes in this round**: Removed unused `QMenu` import (`F401`) in `tests/unit/test_sprint2_i18n_and_workflow.py`; relaxed MolNova footer assertion for locally configured environments; retranslated remaining `role=browseBtn` buttons in `MdTab.retranslate_ui()`; aligned `tests/unit/test_md_tab.py::test_box_type_visibility_and_params` with the new `protein_md` dodecahedron default.
- **Gate Results (`D:\\YDW\\Trae_Gromacs\\miniconda3\\python.exe`)**:
  - `ruff check source tests`: PASS (`All checks passed!`)
  - `pytest tests/unit/test_sprint1_fixes.py tests/unit/test_sprint2_i18n_and_workflow.py -q`: PASS (`34 passed in 15.20s`)
  - `pytest tests/unit/test_md_tab.py -q`: PASS (`8 passed in 3.67s`)
  - `source/gromacs_gui_v4.py --smoke-test`: PASS (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`)
  - Note: Full monolithic `pytest tests/unit` exceeded single 120s MCP command timeout; targeted changed-file & adjacent suites all passed (including `test_i18n.py`, `test_viewport_plugin_v444.py`, `test_v446_hardening.py`: 15/15 passed).
- **Pattern Learned**: In Windows `cmd.exe`, always quote `set "QT_QPA_PLATFORM=offscreen"&&` without a trailing space before `&&`, otherwise Qt attempts to load plugin `"offscreen "` and pops a GUI error dialog.
- **Next Candidate (Round 2)**: Migrate remaining 15 legacy `tests/unit` files from bare `PyQt5` to `gui.qt_compat`, fix Step 5 `protein_ions.gro` default, fix `AlertLevel.Critical -> CRITICAL`, and allow POSIX `gmx` selection in `browse_gmx_exe`.

## Round 2 — 2026-12-30 (Priority 2: Sprint 1 Leftovers & Pure PySide6 Unit Tests)
- **Scope**: Cleared all Priority 2 / Sprint 1 leftover engineering defects: migrated all 14 legacy `tests/unit/*.py` files from bare `PyQt5` imports and `mock.patch("PyQt5.QtWidgets.QMessageBox.*")` to `gui.qt_compat`; fixed Step 5 default input `ions.gro -> protein_ions.gro` in `source/gui/tabs/md_tab.py`; fixed 3 `AlertLevel.Critical -> AlertLevel.CRITICAL` typos in `source/core/resource_monitor.py`; updated `browse_gmx_exe` in `source/gui/services/system_maintenance_service.py` to accept POSIX/Linux `gmx` / `gmx_mpi` executables as well as `.exe`.
- **Execution Note**: Applied targeted Python patch preserving CRLF line endings (avoiding `local_edit_file` CRLF mismatches), deleted temp script immediately. No `doubao.cmd` call needed for mechanical migration.
- **Gate Results (`D:\\YDW\\Trae_Gromacs\\miniconda3\\python.exe`)**:
  - `ruff check source tests`: PASS (`All checks passed!`, 213 ms)
  - `source/gromacs_gui_v4.py --smoke-test`: PASS (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`, 10990 ms)
  - Bare `PyQt5` import scan across `tests/unit/*.py`: PASS (**0 remaining**, only constraint/comment references in `test_sprint1_fixes.py` and `test_v446_hardening.py`)
  - Migrated 14 unit test files (run sequentially in small batches to avoid gateway timeouts): **94 passed, 0 failed**
    - `test_advanced_tab.py` + `test_analysis_tab.py`: `14 passed in 9.10s`
    - `test_i18n.py`: `5 passed in 18.46s`
    - `test_gui_modern.py` (split via `-k`): `6 passed in 35.39s` + `3 passed in 12.70s`
    - `test_md_tab.py` + `test_mmpbsa_tab.py`: `15 passed in 8.55s`
    - `test_packaging_and_paths.py` + `test_playbook_upgrades.py` + `test_scientific_plotting.py`: `22 passed, 2 warnings in 15.27s`
    - `test_script_tab.py` + `test_structure_tab.py` + `test_trajectory_tab.py` + `test_validation.py`: `24 passed in 13.61s`
    - `test_viewport_plugin_v444.py`: `5 passed in 6.25s`
  - `test_sprint1_fixes.py` + `test_sprint2_i18n_and_workflow.py`: **34 passed in 10.02s**
- **Pattern Learned**: Running multiple heavy Qt `local_run_command` pytest calls in parallel can trigger transient `502 Bad Gateway` on the Local Agent Bridge tunnel, and `test_gui_modern.py` uses a function-scoped `GromacsGUI()` fixture (~8s per test × 9). Always run Qt test batches sequentially in small 1–3 file groups (or split via `-k`).
- **Next Candidate (Round 3 / Priority 3)**: Migrate remaining hardcoded Chinese strings in Part 2–Part 7 (Structure, Advanced, Trajectory, Analysis, MM/PBSA, Custom Script tabs) into `gui.i18n`, and add an automated EN zero-Chinese-leak test across all 7 tabs.

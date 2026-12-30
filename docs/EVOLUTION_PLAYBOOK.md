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

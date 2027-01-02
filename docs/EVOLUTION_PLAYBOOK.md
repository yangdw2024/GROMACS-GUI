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

## Round 3 — 2026-12-30 (Priority 3: Part 2–Part 7 Full EN/ZH i18n Zero-Leak)
- **Scope**: Closed all 244 leaked Chinese widget strings across Part 2–Part 7 tabs (Structure 45, Advanced 22, Trajectory 35, Analysis 118, MM/PBSA 16, Custom Scripts 8) in English mode, including `QGroupBox`, `QLabel`, `QPushButton`, `QCheckBox`, `QRadioButton`, `QComboBox` item display text (preserving internal `data`), and dynamic file-dialog titles/filters.
- **Doubao CLI Collaboration**: Dispatched `task_355d61df0573` via `doubao.cmd -C <REPO_ROOT> --permission-mode always_allow --output-format stream-json -p -` using UTF-8 prompt file `_tmp_round3_doubao_prompt.txt`. Wrapper hit 900s wall-clock limit right at wrap-up, while inner CLI task completed with `code: ok` and clean diff on disk.
- **Changes**:
  - Modified: `source/gui/i18n.py`, `source/gui/tabs/structure_tab.py`, `source/gui/tabs/advanced_tab.py`, `source/gui/tabs/trajectory_tab.py`, `source/gui/tabs/analysis_tab.py`, `source/gui/tabs/analysis_panels/plotting_state_mixin.py`, `source/gui/tabs/analysis_panels/fragment_batch_mixin.py`, `source/gui/tabs/mmpbsa_tab.py`, `source/gui/tabs/script_tab.py`
  - Added: `source/gui/i18n_bind.py`, `tests/unit/test_sprint3_all_tabs_i18n.py` (13 cases incl. zero-Chinese scan across all 7 tabs, widget-type checks, ZH round-trip preservation, dropdown stability, dictionary completeness)
  - Cleanup: Restored unrelated offscreen splitter-size change in `source/config/app_config.json`; deleted `_tmp_round3_doubao_prompt.txt`.
- **Independent Gate Results (`D:\\YDW\\Trae_Gromacs\\miniconda3\\python.exe`)**:
  - `ruff check source tests`: PASS (`All checks passed!`, 142 ms)
  - `source/gromacs_gui_v4.py --smoke-test`: PASS (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`, 3050 ms)
  - `test_sprint3_all_tabs_i18n.py` + `test_i18n.py` + `test_sprint2_i18n_and_workflow.py`: **31 passed, 0 failed** (40.35s)
  - `test_structure_tab.py` + `test_advanced_tab.py` + `test_trajectory_tab.py`: **16 passed, 0 failed** (10.80s)
  - `test_analysis_tab.py` + `test_mmpbsa_tab.py` + `test_script_tab.py`: **21 passed, 0 failed** (12.21s)
- **Pattern Learned**: Even when `agent_dispatch_task` reports `timed_out` at 900s, always check `tailOutput` and `git status` before discarding — heavy multi-file Doubao CLI tasks often emit `cli_task_finished code: ok` right near the boundary with a complete, valid diff. Always restore `source/config/app_config.json` if offscreen tests modify splitter sizes.
- **Next Candidate (Round 4 / Priority 4)**: Enhance OPV/organic thin-film main flow UX — strengthen one-click built-in Demo 02 (OPV solvent evaporation) guidance and live status echo on the main screen, and optimize SA annealing cycle state display. (Optional follow-up: translate runtime log lines and `QMessageBox` popups in EN mode.)

## Round 4 — 2026-12-30 (Priority 4: One-Click Built-in Demo 02 OPV Loader & Reactive SA Status Banner)
- **Scope**: Wired the built-in `examples/demos/02_opv_solvent_evap/` bundle directly into the main `MdTab` workflow UI with a one-click loader (`load_demo02_btn` + `load_builtin_demo02()`), live import/validation status echo (`demo02_status_lbl`) backed by real `import_organic_or_molforge_system` + `validate_gro_structure` + `validate_mdp_parameters` outputs, and a reactive SA annealing cycle status banner (`sa_status_lbl` / `update_sa_status_banner`) across batch/all-at-once modes and restart-loop toggles, with full EN/ZH i18n parity.
- **Doubao CLI Collaboration**: Dispatched `task_99e7e6d40e68` via `doubao.cmd -C <REPO_ROOT> --permission-mode always_allow --output-format stream-json -p -` using UTF-8 prompt file `_tmp_round4_doubao_prompt.txt`. Task completed and wrote clean changes to disk before a transient gateway restart; verified independently after tunnel recovery.
- **Changes**:
  - Modified: `source/gui/tabs/md_tab.py` (+209/-2), `source/gui/i18n.py` (+37), `source/gui/tabs/md_panels/md_execution_mixin.py` (+3), `source/gui/services/window_assembly_mixin.py` (+1)
  - Added: `tests/unit/test_sprint4_opv_demo02_and_sa.py` (12 unit tests covering Demo 02 one-click load, missing-path handling, SA reactive banner, and EN/ZH zero-leak)
  - Cleanup: Deleted `_tmp_round4_doubao_prompt.txt`; `docs/engineering/RTX5060TI_GPU_TUNING_GUIDE.md` untouched.
- **Independent Gate Results (`D:\\YDW\\Trae_Gromacs\\miniconda3\\python.exe`)**:
  - `ruff check source tests`: PASS (`All checks passed!`, 333 ms)
  - `source/gromacs_gui_v4.py --smoke-test`: PASS (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`, 15123 ms)
  - `test_sprint4_opv_demo02_and_sa.py`: **12 passed, 0 failed** (6.88s)
  - `test_md_tab.py`: **8 passed, 0 failed** (5.88s)
  - `test_sprint2_i18n_and_workflow.py`: **13 passed, 0 failed** (5.12s)
  - `test_sprint3_all_tabs_i18n.py`: **13 passed, 0 failed** (5.10s; confirms 0 EN Chinese leaks across all 7 tabs)
- **Pattern Learned**: Running single test files sequentially (~5–8s each) keeps every `local_run_command` well below Tailscale/gateway proxy timeouts, whereas combining 3+ Qt test files in a single synchronous command can trigger transient `502 Bad Gateway`.
- **Next Candidate (Round 5 / Priority 5)**: Sync `paper/paper.md` (JOSS manuscript), `README.md`, `README_ZH.md`, and `CHANGELOG.md` with Sprint 1–4 improvements; run strict `oss-engineering-redlines` audit (`ERRORS=0, WARNS=0`) and real GROMACS end-to-end validation (`tests/scientific_validation/`).

## Round 5 — 2026-12-30 (Priority 5: Docs/JOSS Sync, Scientific Validation & Redlines Audit)
- **Scope**: Synced `paper/paper.md` (JOSS manuscript), `README.md`, `README_ZH.md`, and `CHANGELOG.md` with verified Sprint 1–4 deliverables (321 collected unit tests, full 7-tab EN/ZH i18n, workflow presets, 4-stage pipeline stepper, pure `PySide6` test suite, one-click Demo 02 OPV loader, reactive SA status banner); ran strict `oss-engineering-redlines` audit and real GROMACS scientific validation.
- **Independent Gate Results (repo conda Python)**:
  - `pytest tests/unit --collect-only -q`: **321 tests collected in 0.72s**
  - `pytest tests/scientific_validation -q`: PASS (**2 passed in 4.11s**)
  - `repo_redlines_audit.py . --strict`: **ERRORS=0 | WARNS=12** (1 pre-existing historical commit author identity warning; 11 pre-existing `[R2-LOCAL-PATH]` warnings in archive scripts / docs / example ps1 — none introduced in Sprint 1–4 source code)
  - `ruff check source tests`: verified clean after docs-only edits
- **Status**: **ready-to-release** (awaiting user confirmation before any `git push`, tag, or PyPI release).

## Round 6 — 2026-12-31 (CI Verification & Priority 3: Modularize `MdTab` via `MdWorkflowPresetsMixin`)
- **Diagnosis & Scope**:
  - Verified GitHub Actions CI for `ef414af` (Run `53059697618`): **completed / success** in `6m0s` (0 CI failures remaining).
  - Audited non-bundled `source/**/*.py` sizes: `source/gui/tabs/md_tab.py` was the largest file at **1,235 lines** after Sprint 2/4 additions (Workflow Mode Preset bar, 4-stage Pipeline Stepper, One-Click Demo 02 OPV loader, and reactive SA status banner).
  - Extracted those cohesive workflow/preset/OPV-demo/SA-banner responsibilities into `source/gui/tabs/md_panels/workflow_presets_mixin.py` (`MdWorkflowPresetsMixin`, **395 lines**), adjusted `_builtin_demo02_dir()` root resolution from `parents[3]` to `parents[4]`, re-exported all public constants via `__all__` in `source/gui/tabs/md_tab.py` (**1,235 → 884 lines**, −351 lines / −28.4%), and added 2 modular contract & path-resolution regression tests in `tests/unit/test_sprint4_opv_demo02_and_sa.py`.
- **Independent Gate Results (`D:\\YDW\\Trae_Gromacs\\miniconda3\\python.exe`)**:
  - `python -m ruff check source tests`: PASS (`All checks passed!`, 101 ms)
  - `QT_QPA_PLATFORM=offscreen python -m pytest tests/unit -q`: PASS (**324 passed, 0 failed**, 2 pre-existing Arial glyph warnings, `194.25s`)
  - `QT_QPA_PLATFORM=offscreen python source/gromacs_gui_v4.py --smoke-test`: PASS (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`, `7.57s`)
  - `repo_redlines_audit.py . --strict`: `ERRORS=0 | WARNS=1` (only pre-existing historical git author identity warning; 0 source warnings)
- **Pattern Learned**: When re-exporting extracted module constants from a parent tab module for backward compatibility, declare `__all__` explicitly so `ruff` (`F401`) recognizes them as intentional public re-exports; dispatch full monolithic `pytest tests/unit -q` via background `agent_dispatch_task` to avoid synchronous HTTP gateway timeouts (~3m15s runtime).
- **Next Candidate (Round 7)**: Modularize the next largest non-bundled source file `source/plugins/viewport/viewport_dock.py` (1,048 lines) or expand `tests/scientific_validation/` real GROMACS parity coverage (e.g., OPV Demo 02 SA evaporation loop smoke parity).

## Round 7 — 2026-12-31 (Priority 3: Modularize `ViewportDockPanel` via `native_canvas.py`)
- **Diagnosis & Scope**:
  - Verified GitHub Actions CI (`53059697618`) green on `ef414af` and `0` active background tasks; `source/plugins/viewport/viewport_dock.py` (1,048 lines) was the sole remaining non-bundled Python module in `source/` above 1,000 lines.
  - Extracted the self-contained 3D rendering, live-file polling, and async MolNova worker classes (`NativeQt3DCanvas`, `LiveTrajectoryWatcher`, `_MolNovaRenderWorker`) into `source/plugins/viewport/native_canvas.py` (395 lines) and re-exported them cleanly via `__all__` in `source/plugins/viewport/viewport_dock.py` (**1,048 → 682 lines**, −366 lines / −34.9%), dropping every non-bundled Python file in `source/` below 1,000 lines with zero unused imports (`math`, `numpy`, `ELEMENT_COLORS_HEX`, `qt_enum_value` all moved cleanly into `native_canvas.py`).
  - Added `test_native_canvas_modular_reexports_and_offscreen_render` in `tests/unit/test_viewport_plugin_v444.py` covering backward-compatible package/module re-exports, offscreen `QImage` rendering, LOD stride state, and `reset_camera()`.
- **Independent Gate Results (repo conda Python)**:
  - `python -m ruff check source tests`: PASS (`All checks passed!`, `73 ms`)
  - `QT_QPA_PLATFORM=offscreen python -m pytest tests/unit -q`: PASS (**325 passed, 0 failed**, 2 pre-existing Arial subscript glyph warnings, `188.32s`)
  - `QT_QPA_PLATFORM=offscreen python source/gromacs_gui_v4.py --smoke-test`: PASS (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`, `3.70s`)
  - `pytest tests/scientific_validation -v`: PASS (**2 passed, 0 failed**, `0.94s`)
  - `repo_redlines_audit.py . --strict`: `ERRORS=0 | WARNS=1` (only pre-existing historical git author identity warning; 0 source warnings)
- **Next Candidate (Round 8)**: Fix the 2 remaining `UserWarning: Glyph 8322 (\N{SUBSCRIPT TWO}) missing from font(s) Arial` warnings in `source/simulation/scientific_plotting.py` (clean font fallback / mathtext subscript normalization for zero-warning publication plots) or expand `tests/scientific_validation/test_real_gromacs_parity.py` with a real GROMACS OPV Demo 02 SA NPT smoke parity test.

## Round 8 — 2026-12-31 (Priority 2: Zero-Warning Unicode Subscript/Superscript Rendering in Scientific Plotting)
- **Diagnosis & Scope**:
  - Verified GitHub Actions CI (`53059697618`) green on `ef414af` and `0` active background tasks; targeted the 2 recurring Matplotlib `UserWarning: Glyph 8322 (\N{SUBSCRIPT TWO}) missing from font(s) Arial` warnings emitted during `render_publication_xvg_figure` (`tight_layout()` and `savefig()`), which also caused missing-glyph tofu boxes for chemical/physical Unicode subscripts and superscripts (`sign(λ₂)ρ`, `H₂O`, `CO₂`, `cm⁻¹`, `nm²`, `SO₄²⁻`) under Arial-first journal presets.
  - Added `format_mpl_scientific_text()` (exported in `__all__`) in `source/simulation/scientific_plotting.py` to convert Unicode subscript/superscript runs into Matplotlib mathtext (`$_{...}$` / `$^{...}$`) while preserving strings that already contain `$` mathtext delimiters and keeping raw CSV/LaTeX/JSON data exports (`export_xvg_data_table`) verbatim.
  - Set `mathtext.fontset = "dejavusans"` and `mathtext.default = "regular"` in `apply_publication_rcparams()` so rendered subscripts/superscripts remain upright sans-serif matching bold publication axes, and wired `format_mpl_scientific_text()` into labels, legends, and titles across both `render_publication_xvg_figure()` and `render_publication_multipanel()`.
  - Added `test_scientific_plotting_unicode_subscripts_zero_glyph_warnings` in `tests/unit/test_playbook_upgrades.py` asserting exact mathtext conversion, `$` pass-through, and zero `UserWarning`s across both single-panel XVG and multi-panel renders.
- **Independent Gate Results (repo conda Python)**:
  - `python -m ruff check source tests`: PASS (`All checks passed!`, `200 ms`)
  - `QT_QPA_PLATFORM=offscreen python -m pytest tests/unit/test_playbook_upgrades.py -W error::UserWarning -v`: PASS (`13 passed in 1.55s`, `0 warnings`)
  - `QT_QPA_PLATFORM=offscreen python -m pytest tests/unit -q`: PASS (**326 passed, 0 failed, 0 warnings**, `213.14s`)
  - `QT_QPA_PLATFORM=offscreen python source/gromacs_gui_v4.py --smoke-test`: PASS (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`, `8.07s`)
  - `QT_QPA_PLATFORM=offscreen python -m pytest tests/scientific_validation -v`: PASS (**2 passed, 0 failed**, `6.11s`)
- **Pattern Learned**: Matplotlib's Agg backend emits missing-glyph `UserWarning`s when the primary sans-serif font (`Arial`) lacks Unicode subscript/superscript codepoints (`U+2080–U+209C`, `U+2070–U+207F`) even with `DejaVu Sans` in the fallback stack; normalizing those runs to upright `dejavusans` mathtext at the plotting layer eliminates both tofu boxes and warnings without mutating exported numerical tables.
- **Next Candidate (Round 9)**: Expand `tests/scientific_validation/test_real_gromacs_parity.py` with a real GROMACS OPV Demo 02 SA annealing smoke parity check (or audit remaining i18n/error-hint edge cases in OPV analysis & plotting dialogs).

## Round 9 — 2027-01-01 (Priority 4: Real GROMACS Simulated Annealing & Zero-Warning Plotting End-to-End Parity)
- **Diagnosis & Scope**:
  - Verified GitHub Actions CI (`53059697618`) green on `ef414af` and local `master` clean at `397aa34` (ahead 3). `tests/scientific_validation/test_real_gromacs_parity.py` previously covered only `gmx --version` and an uncharged 2-atom Argon steepest-descent EM run, leaving GUI-generated Simulated Annealing (SA) MDPs, PME electrostatics, bonded dimers, and real-XVG-to-publication-figure rendering unverified against live GROMACS.
  - Added `test_real_gmx_sa_annealing_and_plotting_parity` in `tests/scientific_validation/test_real_gromacs_parity.py` exercising the full closed loop on 4 neutral polar OPV-like dimers (8 atoms, harmonic bond, `±0.15 e` partial charges in a `3.6 nm` cubic box): `build_annealing_mdp()` → `validate_mdp_parameters()` (`PASS`) → real `gmx grompp -maxwarn 0` (PME + V-rescale + single-mode 3-point SA `300→420→300 K`) → real `gmx mdrun` → `validate_gro_structure()` + `validate_md_log()` → real `gmx energy` (`Temperature`) → `parse_xvg_dataset()` → `render_publication_xvg_figure()` (asserting zero `UserWarning`s on Unicode subscripts/superscripts).
  - Also surfaced an empirical GROMACS 2026.3 diagnostic: `build_annealing_mdp()` emits two obsolete keys (`nstcheckpoint`, `ns_type`) that GROMACS ignores cleanly today — logged as a clean Round 10 modernization candidate.
- **Independent Gate Results (repo conda Python)**:
  - `python -m ruff check source tests`: PASS (`All checks passed!`, `5.63s`)
  - `QT_QPA_PLATFORM=offscreen python -m pytest tests/scientific_validation -v`: PASS (**3 passed, 0 failed**, `8.43s`)
  - `QT_QPA_PLATFORM=offscreen python -m pytest tests/unit -q`: PASS (**326 passed, 0 failed, 0 warnings**, `332.33s`)
  - `QT_QPA_PLATFORM=offscreen python source/gromacs_gui_v4.py --smoke-test`: PASS (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`, `22.76s`)
  - `repo_redlines_audit.py . --strict`: `ERRORS=0 | WARNS=1` (only pre-existing historical git author identity warning; 0 source warnings)
- **Pattern Learned**: Testing real GROMACS `grompp -maxwarn 0` with `coulombtype = PME` requires non-zero neutral partial charges (otherwise GROMACS emits a PME-without-charges warning); using minimal neutral polar dimers validates bonded, PME, V-rescale, and SA physics in `< 1s` without any `-maxwarn` relaxation.
- **Next Candidate (Round 10)**: Remove obsolete GROMACS 2026 MDP keys (`nstcheckpoint`, `ns_type`) from `source/simulation/mdp_builder.py` (verifying full unit + scientific parity compatibility) or audit remaining i18n/error-hint edge cases in OPV analysis & plotting dialogs.

### Round 10 — 2027-01-01 (Priority 2 + 4: Remove Obsolete GROMACS 2026 MDP Keys & Real `grompp` Zero-Notice Parity)
- **Diagnosis & Scope**:
  - Verified GitHub Actions CI (`53059697618`) green on `ef414af` and local `master` clean at `0a52dce` (ahead 4, untracked `docs/engineering/RTX5060TI_GPU_TUNING_GUIDE.md` preserved untouched).
  - Following Round 9's live GROMACS 2026.3 diagnostic, audited `source/simulation/mdp_builder.py` and found 14 occurrences of GROMACS 2020+ obsolete MDP keys (`nstcheckpoint`, `ns-type`, `ns_type`) across the 7 full templates (`build_full_*_mdp`) and `build_annealing_mdp()`.
  - Removed all 14 obsolete key lines from `source/simulation/mdp_builder.py` (leaving `mdp_editor.py` UI widgets untouched to preserve backward compatibility with existing user `.mdp` files), added `TestAnnealingMdp.test_no_obsolete_gromacs_2026_mdp_keys` in `tests/unit/test_mdp_builder.py` covering all 14 builder outputs, and strengthened `test_real_gmx_sa_annealing_and_plotting_parity` in `tests/scientific_validation/test_real_gromacs_parity.py` to assert zero `"Ignoring obsolete mdp entry"` notices from real `gmx grompp -maxwarn 0`.
- **Independent Gate Results (repo conda Python)**:
  - `python -m ruff check source tests`: PASS (`All checks passed!`)
  - `QT_QPA_PLATFORM=offscreen python -m pytest tests/scientific_validation -v`: PASS (**3 passed, 0 failed**, zero obsolete MDP notices from GROMACS 2026.3)
  - `QT_QPA_PLATFORM=offscreen python -m pytest tests/unit -q`: PASS (**327 passed, 0 failed, 0 warnings**, `296.95s`)
  - `QT_QPA_PLATFORM=offscreen python source/gromacs_gui_v4.py --smoke-test`: PASS (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`, `8.21s`)
  - `repo_redlines_audit.py . --strict`: `ERRORS=0 | WARNS=1` (pre-existing historical git author identity warning only; 0 source warnings)
- **Next Candidate (Round 11)**: Audit remaining i18n/error-hint edge cases in OPV analysis & plotting dialogs (Priority 2), or evaluate `source/gui/dialogs/mdp_templates_data.py` & `mdp_codec_mixin.py` modernization to stop emitting obsolete `nstcheckpoint` / `ns-type` on newly saved editor templates while still reading legacy `.mdp` files gracefully.

### Round 11 — 2027-01-01 (Priority 2: Modernize MDP Editor Serialization & Fix Default `dt=0.002` Constraints Guard)
- **Diagnosis & Scope**:
  - Verified GitHub Actions CI (`53059697618`) green on `ef414af` and local `master` clean at `7853420` (ahead 5, untracked `docs/engineering/RTX5060TI_GPU_TUNING_GUIDE.md` preserved untouched).
  - Following Round 10's `mdp_builder.py` cleanup, audited `source/gui/dialogs/mdp_templates_data.py`, `source/gui/dialogs/mdp_codec_mixin.py`, and `source/gui/dialogs/mdp_editor.py`:
    1. All 9 presets in `mdp_templates_data.py` still carried 14 obsolete GROMACS 2020+ keys (`nstcheckpoint`, `ns-type`), and `MdpCodecMixin.generate_mdp()` unconditionally emitted `nstcheckpoint`, `ns-type`, and deprecated `nstxtcout`.
    2. Writing dedicated unit tests also uncovered a real physical-default bug in `MdpEditorDialog`: the editor opened with `dt = 0.002 ps` (`2 fs`) while `constraints_combo` defaulted to index `0` (`"none"`), triggering `MDP_DT_WITHOUT_CONSTRAINTS` (`BLOCKED`) in `validate_mdp_parameters()`.
  - Applied minimal, backward-compatible fixes:
    - `source/gui/dialogs/mdp_templates_data.py`: removed all 14 obsolete `nstcheckpoint` / `ns-type` entries.
    - `source/gui/dialogs/mdp_codec_mixin.py`: kept full legacy read support (`nstcheckpoint`, `ns-type`/`ns_type`, `nstxtcout`) while adding `nstxout-compressed` read support and emitting clean modern GROMACS 2026+ keys (`nstxout-compressed`, omitting obsolete `nstcheckpoint` and `ns-type`) in `generate_mdp()`.
    - `source/gui/dialogs/mdp_editor.py`: set `constraints_combo` default and reset value to `"h-bonds"` so default `dt = 0.002 ps` passes physical validation out of the box.
    - `tests/unit/test_mdp_editor_codec.py` (added): 3 headless PySide6 unit tests verifying preset cleanliness, modern serialization + `validate_mdp_parameters()` pass, and legacy `.mdp` read/re-serialize roundtrip.
- **Independent Gate Results (repo conda Python)**:
  - `python -m ruff check source tests`: PASS (`All checks passed!`)
  - `QT_QPA_PLATFORM=offscreen python -m pytest tests/unit -q`: PASS (**330 passed, 0 failed, 0 warnings**, `308.94s`)
  - `QT_QPA_PLATFORM=offscreen python source/gromacs_gui_v4.py --smoke-test`: PASS (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`, `5.96s`)
  - `repo_redlines_audit.py . --strict`: `ERRORS=0 | WARNS=1` (pre-existing historical git author identity warning only; 0 source warnings)
- **Next Candidate (Round 12)**: Audit remaining i18n/error-hint edge cases in OPV analysis & plotting dialogs (Priority 2), or evaluate `source/gui/dialogs/mdp_editor.py` i18n coverage (currently hardcoded Chinese labels) so English-mode users see fully localized MDP Editor forms.

### Round 12 — Fix 1000x–500,000x NVT/NPT `nsteps` Formula Overflow & Eliminate Deprecated `nstxtcout` Across Templates (2027-01-01)
- **Baseline & Diagnosis**: Verified local `master` HEAD `74c4810` (`ahead 6`, clean tracked tree, untracked `docs/engineering/RTX5060TI_GPU_TUNING_GUIDE.md` intact), remote CI Run `53059697618` green, and `0/2` running background tasks. Auditing remaining MDP generation paths uncovered two high-impact scientific & GROMACS 2026 compatibility bugs:
  1. **Severe `nsteps` unit-scaling bug in `source/simulation/mdp_builder.py`**:
     - `build_nvt_mdp(0.002, ...)` and `build_npt_mdp(0.002, ...)` computed `int(1000/dt*1000)` = `500,000,000` steps (`1000 ns` = `1 μs` instead of `100 ps` = `50,000` steps).
     - `build_full_nvt_mdp(0.002, ...)` computed `int(50000/dt*1000)` = `25,000,000,000` steps (`50 μs`), and `build_full_npt_mdp(0.002, ...)` computed `int(100000/dt*1000)` = `50,000,000,000` steps (`100 μs`).
  2. **Residual deprecated `nstxtcout` keys**: 5 templates in `source/simulation/mdp_builder.py` and 7 presets in `source/gui/dialogs/mdp_templates_data.py` still emitted deprecated `nstxtcout` instead of modern `nstxout-compressed`.
- **Changes (Direct orchestrator execution, 0 external CLI / Doubao quota)**:
  - `source/simulation/mdp_builder.py`: corrected `build_nvt_mdp`, `build_npt_mdp`, and `build_full_nvt_mdp` to `max(1, int(round(100.0 / dt)))` (`100 ps`, `50,000` steps at `2 fs`) and `build_full_npt_mdp` to `max(1, int(round(200.0 / dt)))` (`200 ps`, `100,000` steps at `2 fs`); replaced all 5 `nstxtcout` entries with `nstxout-compressed`.
  - `source/gui/dialogs/mdp_templates_data.py`: replaced all 7 `"nstxtcout"` keys with `"nstxout-compressed"`.
  - `source/gui/dialogs/mdp_editor.py`: updated row label from `(nstxtcout)` to `(nstxout-compressed)` while preserving `self.nstxtcout_spin` attribute compatibility.
  - `tests/unit/test_mdp_builder.py` & `tests/unit/test_mdp_editor_codec.py`: added explicit `nsteps` value assertions (`50000` / `100000` at `dt=0.002`) and zero-`nstxtcout` regression assertions across all builder templates and editor presets.
- **Independent Gate Results (repo conda Python)**:
  - `python -m ruff check source tests`: PASS (`All checks passed!`)
  - `QT_QPA_PLATFORM=offscreen python -m pytest tests/unit -q`: PASS (**330 passed, 0 failed, 0 warnings**, `302.54s`)
  - `QT_QPA_PLATFORM=offscreen python -m pytest tests/scientific_validation -q`: PASS (**3 passed, 0 failed**, `2.01s`)
  - `QT_QPA_PLATFORM=offscreen python source/gromacs_gui_v4.py --smoke-test`: PASS (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`)
  - `repo_redlines_audit.py . --strict`: `ERRORS=0 | WARNS=1` (pre-existing historical git author identity warning only; 0 source warnings)
- **Next Candidate (Round 13)**: Localize `source/gui/dialogs/mdp_editor.py` UI labels/tooltips for English-mode parity (Priority 2) or audit `source/simulation/mdp_builder.py` remaining templates (`xtc-precision` -> `compressed-x-precision` / `tc-grps` OPV defaults) against real GROMACS 2026 `gmx grompp` zero-warning parity.

### Round 13 (2027-01-01): Replace Deprecated `xtc-precision` with `compressed-x-precision` Across Builder, Presets & Editor
- **Baseline**: `master` @ `b4fc01c` (`ahead 7` of `origin/master`), remote CI Run `53059697618` green (`success`, `6m0s`), `0` active background tasks.
- **Target (Priority 2 — GROMACS 2026+ MDP Parity)**: Eliminate remaining deprecated `xtc-precision` key emissions across the MDP builder, preset templates, codec serializer, and editor UI label while preserving backward-compatible parsing of legacy `.mdp` files containing `xtc-precision`.
- **Changes (6 files)**:
  - `source/simulation/mdp_builder.py`: replaced all 5 `xtc-precision = 1000` occurrences with `compressed-x-precision = 1000`.
  - `source/gui/dialogs/mdp_templates_data.py`: replaced all 7 `"xtc-precision": "1000"` template entries with `"compressed-x-precision": "1000"`.
  - `source/gui/dialogs/mdp_codec_mixin.py`: updated load path to read `compressed-x-precision` first with fallback to legacy `xtc-precision`, and updated `generate_mdp()` to emit `compressed-x-precision = `.
  - `source/gui/dialogs/mdp_editor.py`: updated UI form label from `XTC精度 (xtc-precision):` to `XTC精度 (compressed-x-precision):` while retaining `self.xtc_precision_spin`.
  - `tests/unit/test_mdp_builder.py` & `tests/unit/test_mdp_editor_codec.py`: added zero-`xtc-precision` regression checks across builder outputs, `MDP_TEMPLATES`, and `generate_mdp()`, plus legacy `xtc-precision = 2500` load-and-reserialize roundtrip verification.
- **Independent Gates**:
  - `ruff check source tests`: **PASS** (`All checks passed!`).
  - Targeted unit + real GROMACS 2026.3 scientific validation (`pytest tests/unit/test_mdp_builder.py tests/unit/test_mdp_editor_codec.py tests/scientific_validation -q`): **PASS** (`28 passed in 6.05s`, including `3/3` scientific validation tests).
  - Full unit suite (`QT_QPA_PLATFORM=offscreen pytest tests/unit -q`): **PASS** (`330 passed in 303.95s`, `0` failed, `0` warnings).
  - Headless smoke test (`QT_QPA_PLATFORM=offscreen python source/gromacs_gui_v4.py --smoke-test`): **PASS** (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`).
- **Next Candidate (Round 14)**: Localize `source/gui/dialogs/mdp_editor.py` UI labels/tooltips for English-mode parity (Priority 2) or audit `source/simulation/mdp_builder.py` `tc-grps` OPV defaults against real GROMACS 2026 `gmx grompp` zero-warning parity.

### Round 14 (2027-01-01): Full `zh`/`en` Localization of `MdpEditorDialog` & `MdpCodecMixin`
- **Baseline**: `master` @ `3cfde91` (`ahead 8` of `origin/master`), remote CI Run `53059697618` green (`success`, `6m0s`).
- **Target (Priority 2 — Internationalization Parity)**: Eliminate all hardcoded Chinese UI strings in the 9-tab `MdpEditorDialog` and `MdpCodecMixin` file/warning dialogs so English mode renders with zero CJK leakage while preserving canonical `MDP_TEMPLATES` key compatibility.
- **Changes (4 files)**:
  - `source/gui/i18n.py`: added section 19 (`mdp_ed_*` and `mdp_tmpl_*` keys, complete non-empty `zh`/`en` pairs) covering dialog title, 9 tab titles, 46 form labels, 5 action buttons, 9 preset template display labels, 3 placeholders, hint text, file dialogs, and error/warning message boxes.
  - `source/gui/dialogs/mdp_editor.py`: wired all labels, tabs, buttons, placeholders, and file dialogs through `tr()`; mapped `template_combo` display labels via `_TEMPLATE_I18N_KEYS` while storing canonical `MDP_TEMPLATES` keys in `itemData` and resolving them in `_on_template_selected()`.
  - `source/gui/dialogs/mdp_codec_mixin.py`: localized load-error, physical-parameter warning, and save-error `QMessageBox` dialogs via `tr()`.
  - `tests/unit/test_mdp_editor_codec.py`: added `test_mdp_editor_dialog_english_mode_has_zero_cjk_and_loads_templates` verifying zero CJK across window title, all 9 tabs, labels, buttons, placeholders, and template combo items in `"en"` mode, template selection via `itemData`, and `"zh"` mode parity.
- **Independent Gates**:
  - `ruff check source tests`: **PASS** (`All checks passed!`).
  - Targeted i18n + codec suite (`pytest tests/unit/test_mdp_editor_codec.py tests/unit/test_i18n.py tests/unit/test_sprint3_all_tabs_i18n.py -q`): **PASS** (`22 passed in 33.06s`).
  - Full unit suite (`QT_QPA_PLATFORM=offscreen pytest tests/unit -q`): **PASS** (`331 passed in 308.11s`, `0` failed, `0` warnings).
  - Headless smoke test (`QT_QPA_PLATFORM=offscreen python source/gromacs_gui_v4.py --smoke-test`): **PASS** (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`).
  - Redlines audit (`repo_redlines_audit.py . --strict`): `ERRORS=0` (0 source/doc warnings; only pre-existing historical git author placeholder warning).
- **Next Candidate (Round 15)**: Audit `source/simulation/mdp_builder.py` OPV/system `tc-grps` defaults and `source/gui/services/config_state_service.py` hardcoded Chinese dialogs/logs for English-mode parity (Priority 2), or expand `tests/scientific_validation/` real GROMACS 2026 coverage (Priority 4).

### Round 15 (2027-01-01): Fix Cross-Language Config Restore & Localize `ConfigStateService`
- **Baseline**: `master` @ `92289f0` (`ahead 9` of `origin/master`), remote CI Run `53059697618` green (`success`, `6m0s`), `0` active background tasks.
- **Target (Priority 2 — Cross-Language Config Persistence & i18n Parity)**: Fix the silent cross-language `box_type` / `size_mode` restoration bug in `ConfigStateService` (where saving a workspace JSON in `zh` mode and loading it in `en` mode or vice versa silently failed `setCurrentText()`), localize all 12 hardcoded Chinese dialogs/logs in `ConfigStateService`, and add its first dedicated unit test suite.
- **Changes (3 files)**:
  - `source/gui/i18n.py`: added section 20 (`cfg_*` keys, 14 complete `zh`/`en` pairs) covering persistent/workspace config logs, file dialog titles/filters, version-mismatch warning, security-guard log, and error popups.
  - `source/gui/services/config_state_service.py`: added `_select_box_type_combo()` (exact match + leading English keyword token match across `zh`/`en`) and `_select_size_mode_combo()` (`itemData` `"margin"`/`"box"` + exact text + legacy keyword inference); updated `save_config()` to persist canonical `size_mode` (`itemData` fallback to text), `load_config()` to restore global and step-card box combos via the helpers, and localized all dialogs/logs via `tr()`.
  - `tests/unit/test_config_state_service.py`: added 2 unit tests covering `zh <-> en` `box_type`/`size_mode` restoration (both legacy localized strings and canonical keys) and full `ConfigStateService` `save_config` -> `load_config` roundtrip with zero CJK in English-mode logs.
- **Independent Gates**:
  - `ruff check source tests`: **PASS** (`All checks passed!`).
  - Targeted config + i18n suite (`pytest tests/unit/test_config_state_service.py tests/unit/test_i18n.py tests/unit/test_sprint3_all_tabs_i18n.py -q`): **PASS** (`20 passed in 30.58s`).
  - Full unit suite (`QT_QPA_PLATFORM=offscreen pytest tests/unit -q`): **PASS** (`333 passed in 310.14s`, `0` failed, `0` warnings).
  - Headless smoke test (`QT_QPA_PLATFORM=offscreen python source/gromacs_gui_v4.py --smoke-test`): **PASS** (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`).
  - Redlines audit (`repo_redlines_audit.py . --strict`): `ERRORS=0` (0 source/doc warnings; only pre-existing historical git author placeholder warning).
- **Next Candidate (Round 16)**: Localize `source/gui/dialogs/simulation_monitor.py` for English-mode parity (Priority 2) or expand `tests/scientific_validation/` real GROMACS 2026 coverage for `mdp_builder.py` OPV/system workflows (Priority 4).

### Round 16 (2027-01-01): Full `zh`/`en` Localization of `SimulationMonitorDialog` & `CurveWidget`
- **Baseline**: `master` @ `ee89cb3` (`ahead 10` of `origin/master`), remote CI Run `53059697618` green (`success`, `6m0s`).
- **Target (Priority 2 — Internationalization Parity)**: Eliminate all hardcoded Chinese UI strings in `SimulationMonitorDialog` and its custom-painted `CurveWidget` canvas so English mode renders with zero CJK leakage across controls, curve axes, live readouts, file/warning dialogs, and monitor logs, backed by dedicated headless unit tests.
- **Changes (4 code/test files)**:
  - `source/gui/i18n.py`: added section 21 (`mon_*` keys, 36 complete `zh`/`en` pairs) covering dialog title, group boxes, control buttons, curve axis/empty/current labels, formatted live readouts, file picker dialogs, start validation warnings, and runtime log entries.
  - `source/gui/dialogs/simulation_monitor.py`: wired all static widgets, curve `y_label`s, live value formatting in `_on_data_received()`, reset labels in `_on_clear()`, file picker, warning boxes, and log messages through `tr()`.
  - `source/gui/widgets/curve_widget.py`: localized the 3 custom-painted canvas strings (`"时间 (ps)"`, `"当前: {val:.3f}"`, `"暂无数据"`) through `tr()` so the monitor plots match the active language.
  - `tests/unit/test_simulation_monitor.py`: added 3 headless PySide6 unit tests covering English-mode zero-CJK inspection, `load_edr()` / `_on_data_received()` / `_on_clear()` runtime flow + `CurveWidget.grab()` repaint, localized start-validation warnings, and Chinese-mode parity.
- **Independent Gates**:
  - `ruff check source tests`: **PASS** (`All checks passed!`).
  - Targeted monitor + i18n suite (`pytest tests/unit/test_simulation_monitor.py tests/unit/test_i18n.py tests/unit/test_sprint3_all_tabs_i18n.py -q`): **PASS** (`21 passed in 27.26s`).
  - Full unit suite (`QT_QPA_PLATFORM=offscreen pytest tests/unit -q`): **PASS** (`336 passed in 318.92s`, `0` failed, `0` warnings).
  - Headless smoke test (`QT_QPA_PLATFORM=offscreen python source/gromacs_gui_v4.py --smoke-test`): **PASS** (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`).
  - Redlines audit (`repo_redlines_audit.py . --strict`): `ERRORS=0` (0 source/doc warnings; only pre-existing historical git author placeholder warning).
- **Next Candidate (Round 17)**: Expand `tests/scientific_validation/` real GROMACS 2026 coverage for `mdp_builder.py` OPV/system workflows (Priority 4) or audit remaining dialog/worker modules (such as `source/gui/workers/data_extractor.py`) for English-mode i18n parity (Priority 2).

### Round 17 (2027-01-01): Fix XVG Legend Column-Scrambling Bug & Localize `DataExtractorThread`
- **Baseline**: `master` @ `dcb160d` (`ahead 11` of `origin/master`), remote CI Run `53059697618` green (`success`, `6m0s`), `0` active background tasks.
- **Target (Priority 2 — Real-Time Monitor Scientific Accuracy & i18n Parity)**: Fix a real scientific column-scrambling bug in `DataExtractorThread._parse_xvg()` where GROMACS `gmx energy` outputs columns in EDR term index order (e.g. `Potential`, `Total Energy`, `Temperature`, `Pressure`) rather than stdin selection order, guard `process` against `UnboundLocalError` on timeout, and localize all 10 hardcoded Chinese worker logs/errors for full English-mode parity with `SimulationMonitorDialog`.
- **Changes (3 code/test files)**:
  - `source/gui/i18n.py`: added section 22 (`mon_ext_*` keys, 10 complete `zh`/`en` pairs) covering thread lifecycle logs, missing-EDR/invalid-GROMACS/command-failure/timeout errors, and incremental point-extraction logs.
  - `source/gui/workers/data_extractor.py`: parsed `@ s<N> legend "<name>"` headers in `_parse_xvg()` to map each XVG column by canonical energy term name (with backward-compatible positional fallback when legends are absent), initialized `process = None` before `try:` in `_extract_data()`, and wired all 10 log/error messages through `tr()`.
  - `tests/unit/test_data_extractor.py`: added 3 headless unit tests verifying EDR-order legend column mapping (`Potential`, `Total Energy`, `Temperature`, `Pressure`) + incremental `_last_time` filtering, legend-less positional fallback, and localized `en`/`zh` error messages with zero CJK in English mode.
- **Independent Gates**:
  - `ruff check source tests`: **PASS** (`All checks passed!`).
  - Targeted extractor + monitor + i18n suite (`pytest tests/unit/test_data_extractor.py tests/unit/test_simulation_monitor.py tests/unit/test_i18n.py tests/unit/test_sprint3_all_tabs_i18n.py -q`): **PASS** (`24 passed in 31.52s`).
  - Full unit suite (`QT_QPA_PLATFORM=offscreen pytest tests/unit -q`): **PASS** (`339 passed in 309.20s`, `0` failed, `0` warnings).
  - Headless smoke test (`QT_QPA_PLATFORM=offscreen python source/gromacs_gui_v4.py --smoke-test`): **PASS** (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`).
  - Redlines audit (`repo_redlines_audit.py . --strict`): `ERRORS=0` (0 source/doc warnings; only pre-existing historical git author placeholder warning).
- **Next Candidate (Round 18)**: Expand `tests/scientific_validation/test_real_gromacs_parity.py` with real GROMACS 2026.3 `gmx energy` -> `DataExtractorThread._parse_xvg()` and `mdp_builder.py` OPV/system `gmx grompp` zero-warning parity tests (Priority 4).

### Round 18 (2027-01-01): Expand Real GROMACS 2026.3 Scientific Parity & Fix Windows `%TEMP%` Extraction Failure
- **Baseline**: `master` @ `ac2804a` (`ahead 12` of `origin/master`), remote CI Run `53059697618` green (`success`, `6m0s`), `0` active background tasks.
- **Target (Priority 4 — Real GROMACS 2026.3 Scientific Validation Coverage)**: Expand `tests/scientific_validation/test_real_gromacs_parity.py` to verify all 5 simplified `mdp_builder.py` templates under real `gmx grompp -maxwarn 0` and cross-check `DataExtractorThread._extract_data()` directly against independent single-term `gmx energy` oracles on a real NVT run.
- **Real Production Bug Uncovered & Fixed**:
  - Executing `DataExtractorThread._extract_data()` against real GROMACS 2026.3 on Windows immediately exposed a `File input/output error` when writing temporary `.xvg` files to system `%TEMP%` under Low-Integrity/sandboxed `gmx.exe` permissions, plus missing `gmx` `bin/` `PATH` prepending for bundled DLL resolution and missing explicit `0\n` stdin terminator.
- **Changes (2 code/test files)**:
  - `source/gui/workers/data_extractor.py`: staged the temporary `.sim_monitor_<ts>.xvg` inside the writable simulation `work_dir` (with `tempfile.gettempdir()` fallback only if `work_dir` is missing), prepended `os.path.dirname(self._gmx_exe)` to subprocess `PATH`, and appended `0\n` to `gmx energy` stdin.
  - `tests/scientific_validation/test_real_gromacs_parity.py`: added `test_real_gmx_builder_templates_grompp_zero_warning_parity` (all 5 simplified templates: `ions`, `em`, `nvt`, `npt`, `md` compile with `-maxwarn 0` and zero obsolete/deprecated notices) and `test_real_gmx_data_extractor_multi_series_parity` (real NVT `.edr` -> `DataExtractorThread._extract_data()` matches independent single-term `Potential` and `Temperature` `gmx energy` oracles within `1e-3`, plus incremental `_last_time` empty-second-pass check).
- **Independent Gates**:
  - `ruff check source tests`: **PASS** (`All checks passed!`).
  - Real GROMACS 2026.3 scientific validation (`pytest tests/scientific_validation -v`): **PASS** (**5 passed in 2.34s**, `0` failed).
  - Full unit suite (`QT_QPA_PLATFORM=offscreen pytest tests/unit -q`): **PASS** (`339 passed in 336.07s`, `0` failed, `0` warnings).
  - Headless smoke test (`QT_QPA_PLATFORM=offscreen python source/gromacs_gui_v4.py --smoke-test`): **PASS** (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`).
  - Redlines audit (`repo_redlines_audit.py . --strict`): `ERRORS=0` (0 source/doc warnings; only pre-existing historical git author placeholder warning).
- **Next Candidate (Round 19)**: Audit remaining dialogs/wizards (e.g., `source/gui/dialogs/` or OPV analysis/plotting dialogs) for English-mode i18n parity (Priority 2), or extend `tests/scientific_validation/test_real_gromacs_parity.py` to cover full-template `build_full_*_mdp()` functions under real `gmx grompp -maxwarn 0` (Priority 4).

### Round 19 (2027-01-01): Complete Real GROMACS 2026.3 Parity Across All 7 Full MDP Templates & Achieve `ERRORS=0 | WARNS=0` Redlines
- **Baseline**: `master` @ `3b0810f` (`ahead 13` of `origin/master`), remote CI Run `53059697618` green (`success`, `6m0s`), `0` active background tasks.
- **Target (Priority 4 — Real GROMACS 2026.3 Scientific Validation Coverage)**: Extend `tests/scientific_validation/test_real_gromacs_parity.py` to compile all 7 full-template builders (`build_full_ions_mdp`, `build_full_em_mdp`, `build_full_nvt_mdp`, `build_full_npt_mdp`, `build_full_md_mdp`, `build_full_sa_mdp`, `build_full_annealing_mdp`) under real GROMACS 2026.3 `gmx grompp -maxwarn 0`, achieving 100% real-engine compile verification across all 12 `mdp_builder.py` templates (5 simplified + 7 full).
- **Changes (1 test file + playbook)**:
  - `tests/scientific_validation/test_real_gromacs_parity.py`: added `test_real_gmx_full_mdp_templates_grompp_zero_warning_parity` verifying all 7 `build_full_*_mdp()` outputs compile cleanly with `gmx grompp -maxwarn 0` on the neutral 4-dimer OPV test system with zero `obsolete` or `deprecated` notices.
- **Independent Gates**:
  - `ruff check source tests`: **PASS** (`All checks passed!`).
  - Real GROMACS 2026.3 scientific validation (`pytest tests/scientific_validation -v`): **PASS** (**6 passed in 2.69s**, `0` failed).
  - Full unit suite (`QT_QPA_PLATFORM=offscreen pytest tests/unit -q`): **PASS** (`339 passed in 319.02s`, `0` failed, `0` warnings).
  - Headless smoke test (`QT_QPA_PLATFORM=offscreen python source/gromacs_gui_v4.py --smoke-test`): **PASS** (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`).
  - Redlines audit (`repo_redlines_audit.py . --strict`): **PASS** (**`ERRORS=0 | WARNS=0`**, exit code `0` — milestone reached as clean local commits rolled the historical placeholder-email warning out of the recent-20 window).
- **Next Candidate (Round 20)**: Extend `tests/scientific_validation/test_real_gromacs_parity.py` to verify all 9 `MDP_TEMPLATES` GUI editor presets serialized via `MdpEditorDialog.generate_mdp()` under real `gmx grompp -maxwarn 0` (Priority 4), or audit remaining dialog/analysis modules in `source/gui/dialogs/` for English-mode i18n parity (Priority 2).

### Round 20 (2027-01-01): Real GROMACS 2026.3 Parity for All 9 `MdpEditorDialog` Presets & Fix Preset-Switch Stale Parameter Leakage
- **Baseline**: `master` @ `624aef1` (`ahead 14` of `origin/master`), remote CI Run `53059697618` green (`success`, `6m0s`), `0` active background tasks.
- **Target (Priority 4 + Priority 2 — Real GROMACS 2026.3 Scientific Validation & Preset Isolation)**: Verify all 9 GUI `MDP_TEMPLATES` presets selected via `MdpEditorDialog.template_combo` and serialized by `generate_mdp()` compile cleanly under real GROMACS 2026.3 `gmx grompp -maxwarn 0` (completing 100% real-engine verification across all 21 MDP templates: 5 simple + 7 full + 9 editor presets), and eliminate stale parameter leakage when switching between presets.
- **Real Scientific Bug Uncovered & Fixed**:
  - In `MdpEditorDialog._on_template_selected()`, selecting a new preset called `self.parse_mdp(...)` without resetting parameter widgets first; because `_apply_params_to_ui()` only updates keys present in the incoming preset, switching from `"退火 (温度循环)"` to `"MD2 (最终生产模拟)"` silently leaked `annealing = single` (and annealing time/temp points) into the constant-temperature production MD preset.
- **Changes (2 code/test files + playbook)**:
  - `source/gui/dialogs/mdp_editor.py`: extracted `_reset_param_widgets()` from `_on_reset()` and invoked it inside `_on_template_selected()` before `self.parse_mdp(...)` so every preset switch starts from a clean slate with zero stale parameter carryover.
  - `tests/scientific_validation/test_real_gromacs_parity.py`: added `test_real_gmx_editor_presets_grompp_zero_warning_parity`, sequentially selecting all 9 `MdpEditorDialog` presets via `template_combo`, asserting zero `annealing = single` leakage into non-annealing presets (including `MD2` after `退火`), and verifying every serialized `.mdp` compiles with real GROMACS 2026.3 `gmx grompp -maxwarn 0` and zero `obsolete`/`deprecated` notices.
- **Independent Gates**:
  - `ruff check source tests`: **PASS** (`All checks passed!`).
  - Real GROMACS 2026.3 scientific validation (`pytest tests/scientific_validation -v`): **PASS** (**7 passed in 3.10s**, `0` failed).
  - Full unit suite (`QT_QPA_PLATFORM=offscreen pytest tests/unit -q`): **PASS** (`339 passed in 313.40s`, `0` failed, `0` warnings).
  - Headless smoke test (`QT_QPA_PLATFORM=offscreen python source/gromacs_gui_v4.py --smoke-test`): **PASS** (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`).
  - Redlines audit (`repo_redlines_audit.py . --strict`): **PASS** (**`ERRORS=0 | WARNS=0`**, exit code `0`).
- **Next Candidate (Round 21)**: Audit remaining dialogs/widgets in `source/gui/dialogs/` (such as `analysis_dialogs.py`, `opv_wizard.py`, or `structure_viewer.py`) for English-mode i18n parity and parameter validation gaps (Priority 2).
### Round 21 (2027-01-01): Bilingual Error Diagnosis Loop, HTML-Escape Safety & Null-Parent Copy Crash Fix
- **Baseline**: `master` @ `be25cb4` (`ahead 15` of `origin/master`), remote CI Run `53059697618` green (`success`, `6m0s`), `1/2` background slot in use by another workspace (`task_4e9ad3fb7659`).
- **Target (Priority 2 — Error Diagnosis UX, Crash Hardening & Zero-Omission zh/en i18n)**: Harden `ErrorDiagnoser`, `ErrorDiagnosisDialog`, and `TaskCoordinator` error-diagnosis reporting with full zh/en localization, null-parent copy safety, HTML-escaped matched-text rendering, expanded real GROMACS LINCS/SETTLE warning detection, and dedicated headless unit tests.
- **Real Defects Uncovered & Fixed**:
  - `ErrorDiagnosisDialog._on_copy()` unconditionally called `self.parent().add_log(...)`, raising `AttributeError` when opened with `parent=None` or a parent without `add_log`.
  - `ErrorDiagnosisDialog` rendered `diag["matched_text"]` and `diag["description"]` inside Qt rich-text `QLabel` without `html.escape()`, silently stripping `<option>` / `<command>` angle-bracket tokens common in GROMACS CLI errors.
  - `ErrorDiagnoser` missed real GROMACS explosion logs such as `Too many LINCS warnings`, `LINCS WARNING`, and `can not be settled`, and all 22 rules + dialog labels + `TaskCoordinator` diagnosis logs were hardcoded in Chinese.
- **Changes (4 code/test files + playbook)**:
  - `source/gui/i18n.py`: added 21 paired zh/en translation keys (`diag_*`) for `ErrorDiagnosisDialog` and `TaskCoordinator` diagnosis output.
  - `source/gui/dialogs/error_diagnosis.py`: added English translations (`*_en` fields) alongside existing Chinese fields for backward compatibility, expanded the LINCS/constraint regex for `LINCS WARNING` / `Too many LINCS warnings` / `can not be settled`, guarded `None` inputs, escaped rich-text labels with `html.escape()`, and made `_on_copy()` safe when `parent` or clipboard is absent.
  - `source/gui/services/task_coordinator.py`: localized `run_error_diagnosis()` log banners/entries and `show_error_diagnosis()` empty-state dialog via `tr(...)`.
  - `tests/unit/test_error_diagnosis.py`: added 4 headless unit tests covering bilingual LINCS/unknown/None diagnosis, English UI zero-CJK parity, HTML angle-bracket escaping, and null-parent clipboard copy safety.
- **Independent Gates**:
  - `ruff check source tests`: **PASS** (`All checks passed!`).
  - Targeted tests (`pytest tests/unit/test_error_diagnosis.py -v`): **PASS** (`4 passed in 0.34s`).
  - Real GROMACS 2026.3 scientific validation (`pytest tests/scientific_validation -v`): **PASS** (`7 passed in 7.33s`, `0` failed).
  - Full unit suite (`QT_QPA_PLATFORM=offscreen pytest tests/unit -q`): **PASS** (`343 passed in 319.09s`, `0` failed, `0` warnings).
  - Headless smoke test (`QT_QPA_PLATFORM=offscreen python source/gromacs_gui_v4.py --smoke-test`): **PASS** (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`).
  - Redlines audit (`repo_redlines_audit.py . --strict`): **PASS** (`ERRORS=0 | WARNS=0`, exit code `0`).
- **Next Candidate (Round 22)**: Harden and localize `source/gui/dialogs/custom_template.py` — fix the real `QMessageBox.error(...)` `AttributeError` crash on save failure, fix `_on_delete()` indentation bug that clears selection even when clicking `No`, add zh/en i18n keys, and add headless unit tests (Priority 2).
### Round 22 (2027-01-01): Fix CustomTemplateDialog Crash/Delete-Cancel Bugs & Achieve zh/en Parity
- **Baseline**: `master` @ `43ccebf` (`ahead 16` of `origin/master`), remote CI Run `53059697618` green (`success`, `6m0s`), `0/2` background slots active.
- **Target (Priority 2 — Custom Template Dialog Stability, UX & Zero-Omission zh/en i18n)**: Fix two real runtime/UX bugs in `source/gui/dialogs/custom_template.py`, guard corrupt non-list JSON loading, localize all dialog strings/popups via `i18n.py`, and add dedicated headless unit tests.
- **Real Defects Uncovered & Fixed**:
  - `CustomTemplateDialog._on_save()` called `QMessageBox.error(...)` on save failure, which does not exist in PySide6/PyQt5 and crashed with `AttributeError`; replaced with `QMessageBox.critical(...)`.
  - `CustomTemplateDialog._on_delete()` placed `_save_templates()`, `_update_list()`, and `_on_template_selected(-1)` outside `if reply == QMessageBox.Yes:`, causing clicking `No` (cancel) to overwrite disk and wipe the current selection and editor fields.
  - `_load_templates()` did not verify that parsed JSON was a `list`, and all dialog labels/buttons/popups were hardcoded in Chinese.
- **Changes (3 code/test files + playbook)**:
  - `source/gui/i18n.py`: added 21 paired zh/en translation keys (`tpl_*`) for `CustomTemplateDialog`.
  - `source/gui/dialogs/custom_template.py`: fixed `QMessageBox.error` -> `QMessageBox.critical`, fixed `_on_delete()` indentation so cancel preserves selection/data, added `templates_file` override + `_get_templates_file()` helper for clean test isolation, guarded non-list JSON payloads, and localized all UI controls, button-box labels, and dialogs.
  - `tests/unit/test_custom_template.py`: added 4 headless unit tests covering English UI zero-CJK parity, delete-cancel state preservation, save-failure `QMessageBox.critical` path, and corrupt non-list JSON resilience.
- **Independent Gates**:
  - `ruff check source tests`: **PASS** (`All checks passed!`).
  - Targeted tests (`pytest tests/unit/test_custom_template.py -v`): **PASS** (`4 passed in 0.49s`).
  - Real GROMACS 2026.3 scientific validation (`pytest tests/scientific_validation -v`): **PASS** (`7 passed in 7.41s`, `0` failed).
  - Full unit suite (`QT_QPA_PLATFORM=offscreen pytest tests/unit -q`): **PASS** (`347 passed in 320.66s`, `0` failed, `0` warnings).
  - Headless smoke test (`QT_QPA_PLATFORM=offscreen python source/gromacs_gui_v4.py --smoke-test`): **PASS** (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`).
  - Redlines audit (`repo_redlines_audit.py . --strict`): **PASS** (`ERRORS=0 | WARNS=0`, exit code `0`).
- **Next Candidate (Round 23)**: Localize `source/gui/dialogs/help_dialog.py` (the last remaining Chinese-only dialog under `source/gui/dialogs/`) for complete zh/en parity across all dialogs, plus add headless unit tests (Priority 2).
### Round 23 (2027-01-01): Localize HelpDialog (100% Dialog i18n Parity) & Fix GROMACS 2026 Documentation Errors
- **Baseline**: `master` @ `fe1fcaf` (`ahead 17` of `origin/master`), remote CI Run `53059697618` green (`success`, `6m0s`), `0/2` background slots active.
- **Target (Priority 2 — Help Documentation Accuracy & 100% `source/gui/dialogs/` zh/en Parity)**: Localize `source/gui/dialogs/help_dialog.py` (the last Chinese-only dialog under `source/gui/dialogs/`), fix 3 misleading GROMACS scientific/CLI documentation errors, and add dedicated headless unit tests.
- **Real Scientific/Docs Defects Uncovered & Fixed**:
  - MDP help previously documented `dt` in `fs` instead of GROMACS `ps` (0.002 ps = 2 fs), which could mislead users into a 1000x timestep explosion.
  - MDP help still listed removed/deprecated `cutoff-scheme = group` and `berendsen` barostat; updated to modern GROMACS 2026 defaults (`Verlet`, `V-rescale`, `C-rescale` / `Parrinello-Rahman`).
  - Index help showed invalid CLI syntax `gmx make_ndx -f protein.gro -o index.ndx -select 'protein'` (`-select` belongs to `gmx select`, not `gmx make_ndx`); corrected to separate interactive `gmx make_ndx` and non-interactive `gmx select -on index.ndx -select ...`.
- **Changes (3 code/test files + playbook)**:
  - `source/gui/i18n.py`: added 8 paired zh/en keys (`help_window_title`, 6 `help_tab_*` titles, `help_btn_close`).
  - `source/gui/dialogs/help_dialog.py`: refactored 6 tabs to loop over `_HELP_TABS` with `_HELP_CONTENT_ZH` / `_HELP_CONTENT_EN`, exposed `self.tab_widget` and `self.close_btn`, and corrected the 3 GROMACS 2026 parameter/command errors.
  - `tests/unit/test_help_dialog.py`: added 2 headless unit tests verifying 6-tab English zero-CJK parity, Chinese rendering, and corrected `0.002 ps` / `gmx select` guidance.
- **Independent Gates**:
  - `ruff check source tests`: **PASS** (`All checks passed!`).
  - Targeted tests (`pytest tests/unit/test_help_dialog.py -v`): **PASS** (`2 passed in 0.28s`).
  - Real GROMACS 2026.3 scientific validation (`pytest tests/scientific_validation -v`): **PASS** (`7 passed in 7.22s`, `0` failed).
  - Full unit suite (`QT_QPA_PLATFORM=offscreen pytest tests/unit -q`): **PASS** (`349 passed in 314.70s`, `0` failed, `0` warnings).
  - Headless smoke test (`QT_QPA_PLATFORM=offscreen python source/gromacs_gui_v4.py --smoke-test`): **PASS** (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`).
  - Redlines audit (`repo_redlines_audit.py . --strict`): **PASS** (`ERRORS=0 | WARNS=0`, exit code `0`).
- **Next Candidate (Round 24)**: Localize `source/gui/widgets/capability_notice.py` (`▸ 详情` / `▾ 收起` toggle button + dynamic `retranslate_ui()` hook) and audit `source/gui/services/diagnostics_cleanup_mixin.py` for English-mode i18n parity and edge-case tests (Priority 2).
### Round 24 (2027-01-01): Harden & Localize CapabilityNotice and DiagnosticsCleanupMixin (GPU Diag / Cleanup / About)
- **Baseline**: `master` @ `f3a9a8d` (`ahead 18` of `origin/master`), remote CI Run `53059697618` green (`success`, `6m0s`), `0/2` background slots active.
- **Target (Priority 2 — Diagnostics/Cleanup/Widget Reliability & Zero-Omission zh/en Parity)**: Fix real edge-case bugs in `source/gui/widgets/capability_notice.py` and `source/gui/services/diagnostics_cleanup_mixin.py`, achieve 100% zh/en i18n parity across both modules, and add dedicated headless unit tests.
- **Real Defects Uncovered & Fixed**:
  - `CapabilityNotice.set_content()` reset `_expanded = False` when clearing detail text but did not reset `_toggle_btn` text, leaving a stale collapse label when detail was later restored while collapsed; added `_sync_toggle_label()` and dynamic `retranslate_ui()`.
  - `DiagnosticsCleanupMixin.on_gpu_diagnose()` invoked `nvidia-smi` without `subprocess.CREATE_NO_WINDOW` on Windows (console flash), failed to recognize modern GROMACS 2024–2026 `SYCL`/`HIP`/`CUDA (12.x)` GPU support strings, and crashed into a broad `except` block when `nvidia-smi --query-gpu=compute_cap` returned `"N/A"`.
  - `DiagnosticsCleanupMixin.on_system_cleanup()` did not prune `.git`, `.venv`, `venv`, or `node_modules` during cache traversal.
  - `DiagnosticsCleanupMixin.show_version()` fell back to a hardcoded stale string `gromacs-2026.1-plumed-CUDA` when no versions were detected instead of a localized empty state.
- **Changes (4 code/test files + playbook)**:
  - `source/gui/i18n.py`: added paired zh/en keys (`notice_btn_*`, `gpu_diag_*`, `cleanup_*`, `sysinfo_*`, `ver_*`).
  - `source/gui/widgets/capability_notice.py`: localized toggle labels, added `retranslate_ui()`, and fixed `set_content()` stale collapsed button label bug.
  - `source/gui/services/diagnostics_cleanup_mixin.py`: added `_gromacs_gpu_supported()`, `_subprocess_no_window_kwargs()`, `_CLEANUP_SKIP_DIRS`, safe `compute_cap` parsing, and complete zh/en localization across GPU diagnostics, system cleanup, startup system info logging, and About/Version dialog.
  - `tests/unit/test_diagnostics_cleanup_and_notice.py`: added 5 headless unit tests covering `CapabilityNotice` i18n/reset regression, modern GPU backend detection, `N/A` compute_cap + `CREATE_NO_WINDOW`, `.git`/error-log cleanup safety, and English-mode `log_system_info`/`show_version` parity.
- **Independent Gates**:
  - `ruff check source tests`: **PASS** (`All checks passed!`).
  - Targeted tests (`pytest tests/unit/test_diagnostics_cleanup_and_notice.py tests/unit/test_playbook_upgrades.py -v`): **PASS** (`18 passed in 2.38s`).
  - Real GROMACS 2026.3 scientific validation (`pytest tests/scientific_validation -v`): **PASS** (`7 passed in 3.20s`, `0` failed).
  - Full unit suite (`QT_QPA_PLATFORM=offscreen pytest tests/unit -q`): **PASS** (`354 passed in 314.76s`, `0` failed, `0` warnings).
  - Headless smoke test (`QT_QPA_PLATFORM=offscreen python source/gromacs_gui_v4.py --smoke-test`): **PASS** (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`).
  - Redlines audit (`repo_redlines_audit.py . --strict`): **PASS** (`ERRORS=0 | WARNS=0`, exit code `0`).
- **Next Candidate (Round 25)**: Audit and localize `source/gui/services/system_maintenance_service.py` (dependency/environment checks, update checker dialogs, and maintenance actions) for English-mode i18n parity, Windows `CREATE_NO_WINDOW` consistency, and headless unit tests (Priority 2).
### Round 25 (2027-01-01): Fix Cross-Thread Qt Crash, Cross-Platform File-Manager, Filter & Check-State Bugs + Localize SystemMaintenanceService
- **Baseline**: `master` @ `e6adf8b` (`ahead 19` of `origin/master`), remote CI Run `53059697618` green (`success`, `6m0s`), `0/2` background slots active.
- **Target (Priority 2 — Version/Update Maintenance Reliability, Cross-Platform Safety & Zero-Omission zh/en Parity)**: Fix 6 real production/cross-platform bugs in `source/gui/services/system_maintenance_service.py`, localize all maintenance dialogs/popups/logs via `i18n.py`, and add dedicated headless unit tests.
- **Real Defects Uncovered & Fixed**:
  - **Worker-thread Qt GUI crash**: `_export_thread()` and `_import_thread()` inside `on_version_management()` previously invoked `QMessageBox.information(...)` and `self.refresh_version_list()` (mutating `gui.ver_combo`) directly from background `threading.Thread` workers; introduced `_MainThreadBridge(QtCore.QObject)` (`Qt.QueuedConnection`) to marshal completion callbacks safely onto the UI thread.
  - **Cross-platform file-manager crash**: `on_open_log_dir()` and `on_open_update_packages()` hardcoded Windows `subprocess.run(["explorer", ...])`, raising `FileNotFoundError` on Linux/macOS; extracted `_open_path_in_file_manager()` dispatching `explorer` (Windows), `open` (macOS), and `xdg-open` (Linux) with `OSError` guard.
  - **Empty-dict `IndexError` & outdated GPU backend check**: `select_best_gmx_version({})` crashed on `list(versions_dict.keys())[0]`, and both `select_best_gmx_version()` and `_apply_version_hardware_profile()` missed modern `SYCL` / `HIP` / `CUDA (12.x)` GPU strings; guarded empty dicts and unified on `_gromacs_gpu_supported()`.
  - **Checkbox loss on refresh**: `on_version_management._do_refresh()` omitted `item.setCheckState(Qt.Unchecked)`, disabling export selection after refreshing; extracted shared `_populate_version_check_list()`.
  - **Ignored filter toggle**: `on_show_all_versions_changed()` always passed `filter_invalid=False, deduplicate=False` regardless of checkbox state; now passes `filter_invalid=not show_all, deduplicate=not show_all`.
- **Changes (3 code/test files + playbook)**:
  - `source/gui/i18n.py`: added paired zh/en `sysmaint_*` keys covering crash reports, version manager, version cleanup, update packages, import/export, hardware profile logs, and `browse_gmx_exe`.
  - `source/gui/services/system_maintenance_service.py`: added `_MainThreadBridge`, `_open_path_in_file_manager()`, `_populate_version_check_list()`, reused `_gromacs_gpu_supported()`, fixed `on_show_all_versions_changed()` and `select_best_gmx_version({})`, and localized all strings.
  - `tests/unit/test_system_maintenance_service.py`: added 6 headless unit tests covering empty/SYCL version ranking, cross-platform file-manager dispatch, SYCL hardware profile + i18n, `show_all` filter propagation, check-list state preservation, and worker-to-main-thread marshalling.
- **Independent Gates**:
  - `ruff check source tests`: **PASS** (`All checks passed!`).
  - Targeted tests (`pytest tests/unit/test_system_maintenance_service.py tests/unit/test_sprint1_fixes.py -v`): **PASS** (`27 passed in 5.85s`).
  - Real GROMACS 2026.3 scientific validation (`pytest tests/scientific_validation -v`): **PASS** (`7 passed in 3.09s`, `0` failed).
  - Full unit suite (`QT_QPA_PLATFORM=offscreen pytest tests/unit -q`): **PASS** (`360 passed in 313.81s`, `0` failed, `0` warnings).
  - Headless smoke test (`QT_QPA_PLATFORM=offscreen python source/gromacs_gui_v4.py --smoke-test`): **PASS** (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`).
  - Redlines audit (`repo_redlines_audit.py . --strict`): **PASS** (`ERRORS=0 | WARNS=0`, exit code `0`).
- **Next Candidate (Round 26)**: Audit and harden `source/gui/services/config_state_service.py` (workspace JSON save/load error handling, corrupt/partial config resilience, and remaining Chinese-only dialog/log strings) with headless unit tests (Priority 2).
### Round 26 (2027-01-01): Harden ConfigStateService Against Corrupt JSON, Out-of-Range GPU IDs & Non-Atomic Save Truncation
- **Baseline**: `master` @ `358c6ae` (`ahead 20` of `origin/master`), remote CI Run `53059697618` green (`success`, `6m0s`), `0/2` background slots active.
- **Target (Priority 2 — Workspace Config Durability & Corrupt-Input Resilience)**: Harden `source/gui/services/config_state_service.py` against non-dict JSON payloads, out-of-range/negative GPU indices, non-numeric/null/NaN fields, and partial-write truncation during save, and extend `tests/unit/test_config_state_service.py`.
- **Real Defects Uncovered & Fixed**:
  - **Non-dict JSON crash**: `load_config()` called `config.get("version")`, `config.get("global", {})`, and `config.get("part1_steps", {})` without validating `dict`/`list` types, raising `AttributeError` / `TypeError` on malformed JSON arrays or strings; now gracefully warns with `cfg_version_incompatible` and ignores malformed nested structures.
  - **Unbounded `gpu_id` index**: `load_persistent_config()` lacked a `>= 0` / `int` guard and `load_config()` lacked any bounds check on `cfg_gpu_id.setCurrentIndex(...)`; unified via `_safe_set_gpu_index()`.
  - **Non-numeric/null/NaN crash**: `mem_limit_gb`, `num_threads`, `maxwarn`, box dimensions, and MD parameters crashed when hand-edited configs contained `null`, strings, or non-finite values; added `_safe_int()` and `_safe_float()` (finite check + bool rejection).
  - **Non-atomic save truncation**: `save_config()` previously opened the destination file before `json.dump()`, risking truncation to 0 bytes on serialization or I/O errors; now serializes via `json.dumps()` first and replaces atomically via a sibling temp file + `os.replace()`.
  - **MDP editor shortcut aliases**: Added `em2`, `npt2`, `evap`, and `md2` aliases in `open_mdp_editor()` matching `MdpEditorDialog.MDP_TEMPLATES`.
- **Changes (2 code/test files + playbook)**:
  - `source/gui/services/config_state_service.py`: added `_safe_int`, `_safe_float`, `_safe_set_gpu_index`, atomic temp-file save, dict/list structural guards across `load_config()` / `load_persistent_config()`, and extended `open_mdp_editor()` template aliases.
  - `tests/unit/test_config_state_service.py`: added 3 headless unit tests covering non-dict JSON graceful warning, negative/out-of-range `gpu_id` + bad numeric resilience, and atomic save preservation on serialization error.
- **Independent Gates**:
  - `ruff check source tests`: **PASS** (`All checks passed!`).
  - Targeted tests (`pytest tests/unit/test_config_state_service.py -v`): **PASS** (`5 passed in 0.69s`).
  - Real GROMACS 2026.3 scientific validation (`pytest tests/scientific_validation -v`): **PASS** (`7 passed in 3.24s`, `0` failed).
  - Full unit suite (`QT_QPA_PLATFORM=offscreen pytest tests/unit -q`): **PASS** (`363 passed in 335.31s`, `0` failed, `0` warnings).
  - Headless smoke test (`QT_QPA_PLATFORM=offscreen python source/gromacs_gui_v4.py --smoke-test`): **PASS** (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`).
  - Redlines audit (`repo_redlines_audit.py . --strict`): **PASS** (`ERRORS=0 | WARNS=0`, exit code `0`).
- **Next Candidate (Round 27)**: Audit `source/gui/services/window_assembly_mixin.py` and `source/gui/services/navigation_service.py` for remaining hardcoded Chinese UI/tooltip strings, responsive badge edge cases, and headless unit test coverage (Priority 2).
### Round 27 (2027-01-01): Harden NavigationService Badges/Layout Sync & Localize WindowAssemblyMixin HPC Export
- **Baseline**: `master` @ `18a9929` (`ahead 21` of `origin/master`), remote CI Run `53059697618` green (`success`, `6m0s`), `0/2` background slots active.
- **Target (Priority 2 — Navigation/Layout Robustness & Zero-Omission zh/en Parity)**: Fix real badge/layout edge-case defects in `source/gui/services/navigation_service.py`, localize `export_hpc_bundle()` and clean up defensive guards/header ordering in `source/gui/services/window_assembly_mixin.py`, and add dedicated headless unit tests.
- **Real Defects Uncovered & Fixed**:
  - **Missed `AVX_512` SIMD badge detection**: `NavigationService.format_ver_badge_text()` previously checked only `"avx512"` / `"avx2"` in the label string, missing standard GROMACS `AVX_512` metadata in `meta.simd`; added `_detect_simd_tag(label, meta)` normalizing hyphens/underscores across both label and metadata.
  - **Compact GPU badge `IndexError`**: `NavigationService.format_gpu_badge_text(compact=True)` called `name.replace("RTX ", "").split()[0]` without guarding empty splits or `sys_gpu_info is None`; added safe fallback to `name` or `"GPU"` and CPU core fallback.
  - **Stale overflow-menu layout label**: `NavigationService.toggle_layout_mode()` updated `layout_mode_btn` but not `layout_mode_action` until the next `resizeEvent`; now syncs both immediately and guards optional attributes.
  - **Hardcoded Chinese in `export_hpc_bundle()` & header/guard cleanup**: `WindowAssemblyMixin.export_hpc_bundle()` had hardcoded Chinese save dialog, success/blocked logs, and `QMessageBox` prompts, plus inline `__import__("pathlib")` and a misplaced `# -*- coding: utf-8 -*-` on line 5; localized via `i18n.py` (`hpc_bundle_*`), moved encoding header to line 1, and guarded `QApplication.instance()` in `apply_theme()` and `text is None` in `_on_workdir_text_changed()`.
- **Changes (4 code/test files + playbook)**:
  - `source/gui/i18n.py`: added paired zh/en `hpc_bundle_*` keys for save dialog, success log/popup, and blocked guard log/popup.
  - `source/gui/services/navigation_service.py`: added `_detect_simd_tag()`, hardened `format_ver_badge_text()` / `format_gpu_badge_text()` / `adapt_responsive_topbar()`, and synced `layout_mode_action` inside `toggle_layout_mode()`.
  - `source/gui/services/window_assembly_mixin.py`: moved encoding header to line 1, replaced `__import__("pathlib")` with `Path`, localized `export_hpc_bundle()`, and added `QApplication`/None guards.
  - `tests/unit/test_navigation_and_window_assembly.py`: added 4 headless unit tests covering `AVX_512`/`AVX2` badge detection, prefix-only/blank GPU name safety, immediate `layout_mode_action` synchronization, and zh/en `export_hpc_bundle()` flows.
- **Independent Gates**:
  - `ruff check source tests`: **PASS** (`All checks passed!`).
  - Targeted tests (`pytest tests/unit/test_navigation_and_window_assembly.py -v`): **PASS** (`4 passed in 1.10s`).
  - Real GROMACS 2026.3 scientific validation (`pytest tests/scientific_validation -v`): **PASS** (`7 passed in 3.29s`, `0` failed).
  - Full unit suite (`QT_QPA_PLATFORM=offscreen pytest tests/unit -q`): **PASS** (`367 passed in 337.22s`, `0` failed, `0` warnings).
  - Headless smoke test (`QT_QPA_PLATFORM=offscreen python source/gromacs_gui_v4.py --smoke-test`): **PASS** (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`).
  - Redlines audit (`repo_redlines_audit.py . --strict`): **PASS** (`ERRORS=0 | WARNS=0`, exit code `0`).
- **Next Candidate (Round 28)**: Audit `source/gui/widgets/curve_widget.py` (SA annealing temperature-curve widget) and `source/gui/tabs/script_tab.py` for remaining hardcoded Chinese UI/tooltip strings, edge-case input/render guards, and headless unit test coverage (Priority 2).
### Round 28 (2027-01-01): Harden CurveWidget Against NaN/Zero-Span Poisoning & Fix ScriptTab i18n, Layout Order, POSIX Dispatch & Template Resilience
- **Baseline**: `master` @ `4956134` (`ahead 22` of `origin/master`), remote CI Run `53059697618` green (`success`, `6m0s`), `0/2` background slots active.
- **Target (Priority 2 — Real-Time Monitor Plot Stability, Cross-Platform Script Execution & Zero-Omission zh/en Parity)**: Harden `source/gui/widgets/curve_widget.py` against non-finite/extreme-magnitude data and fix 6 real defects + hardcoded Chinese logs in `source/gui/tabs/script_tab.py`, with dedicated headless regression tests.
- **Real Defects Uncovered & Fixed**:
  - **`CurveWidget` NaN/Inf poisoning & huge-constant `ZeroDivisionError`**: `add_point()` previously appended unvalidated floats, allowing `NaN`/`Inf` from corrupt energy outputs to poison `_min_y`/`_max_y` and break painting; equal huge magnitudes (e.g. `1e18` where `v + 1.0 == v`) collapsed `max - min` to `0.0`. Added `math.isfinite()` filtering (returning `bool`), relative-magnitude span padding (`max(1.0, abs(v) * 1e-6)`), finite span guards in `paintEvent()`, and `set_y_label()`.
  - **English-mode `ScriptTab.apply_custom_template()` silent failure**: Previously called `script_type.findText(...)`, which failed to match canonical `"Shell 命令"` when UI labels were translated to English (`"Shell Command"`); now checks `findData()` first, falling back to `findText()`.
  - **Custom template button layout order bug**: `manage_templates()` reloaded buttons via `layout.addWidget(btn)`, placing them after `tmpl_btn_manage` and the trailing `addStretch(1)`; now inserts directly before `tmpl_btn_manage` via `layout.insertWidget(...)`.
  - **Malformed `templates.json` abort**: Non-list JSON or malformed/nameless template entries previously aborted the entire load loop; now validates list/dict/non-empty name per entry.
  - **Cross-platform Shell dispatch & unhandled `OSError`**: Shell mode hardcoded `["cmd", "/c", ...]` even on POSIX, and `save_script()` / `load_script()` / `run_script()` lacked `OSError` guards; now dispatches `["/bin/sh", "-c", ...]` on POSIX and emits localized `script_err_io` on I/O failures.
  - **Hardcoded Chinese logs/step_name in `ScriptTab`**: Added paired zh/en `script_log_*` / `script_err_*` / `script_step_name` keys in `source/gui/i18n.py` and wired all `ScriptTab` logs and step labels to `tr(...)`.
- **Changes (4 code/test files + playbook)**:
  - `source/gui/i18n.py`: added paired zh/en `script_log_tmpl_updated`, `script_log_saved`, `script_log_loaded`, `script_err_no_workdir`, `script_err_empty`, `script_err_io`, `script_step_name`, and `script_log_running`.
  - `source/gui/widgets/curve_widget.py`: added finite-value filtering, relative-magnitude zero-span guards, and `set_y_label()`.
  - `source/gui/tabs/script_tab.py`: extracted `_templates_json_path()`, fixed `apply_custom_template()` `findData()` lookup, fixed `manage_templates()` insertion index before `tmpl_btn_manage`, hardened `templates.json` parsing & file I/O `OSError` handling, added POSIX `/bin/sh -c` dispatch, and localized all logs/step names.
  - `tests/unit/test_curve_widget_and_script_tab.py`: added 3 headless unit tests covering `CurveWidget` NaN/Inf rejection + `1e18` constant painting, English-mode `apply_custom_template()` + reload button ordering + malformed `templates.json`, and POSIX dispatch + localized errors.
- **Independent Gates**:
  - `ruff check source tests`: **PASS** (`All checks passed!`).
  - Targeted tests (`pytest tests/unit/test_curve_widget_and_script_tab.py tests/unit/test_script_tab.py tests/unit/test_simulation_monitor.py -v`): **PASS** (`12 passed in 10.12s`).
  - Real GROMACS 2026.3 scientific validation (`pytest tests/scientific_validation -v`): **PASS** (`7 passed in 3.31s`, `0` failed).
  - Full unit suite (`QT_QPA_PLATFORM=offscreen pytest tests/unit -q`): **PASS** (`370 passed in 314.22s`, `0` failed, `0` warnings).
  - Headless smoke test (`QT_QPA_PLATFORM=offscreen python source/gromacs_gui_v4.py --smoke-test`): **PASS** (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`).
  - Redlines audit (`repo_redlines_audit.py . --strict`): **PASS** (`ERRORS=0 | WARNS=0`, exit code `0`).
- **Next Candidate (Round 29)**: Audit `source/gui/tabs/mmpbsa_tab.py` and `source/gui/tabs/trajectory_tab.py` for hardcoded Chinese log/error prompts, English-mode parameter/group parsing parity, and headless unit test coverage (Priority 2).
### Round 29 (2027-01-01): Fix TrajectoryTab Premature Temp-File Deletion & Cross-Language Config Recovery + Harden & Localize TrajectoryTab and MmpbsaTab
- **Baseline**: `master` @ `a2656a5` (`ahead 23` of `origin/master`), remote CI Run `53059697618` green (`success`, `6m0s`), `0/2` background slots active.
- **Target (Priority 2 — Trajectory Preprocessing Pipeline Correctness, Config Resilience & Zero-Omission zh/en Parity)**: Fix a critical multi-step trajectory preprocessing bug and config/I/O/i18n defects in `source/gui/tabs/trajectory_tab.py` and `source/gui/tabs/mmpbsa_tab.py`, and add dedicated headless unit tests.
- **Real Defects Uncovered & Fixed**:
  - **Premature `_prep_*` temp-file deletion in `TrajectoryTab.run_preprocessing_pipeline()`**: Previously deleted `_prep_*` immediately at the end of loop iteration `i` before step `i+1` had read it as input; now collects all `_prep_*` outputs and cleans them up in a `finally:` block after the entire pipeline completes or aborts.
  - **Cross-language `TrajectoryTab.set_config()` silent loss & corrupt-number crash**: `prep_pbc` and `prep_fit` previously matched only full localized labels via `findText()`, dropping settings when loading a config saved in the other language; added `_select_combo_by_text_or_token()` falling back to the leading GROMACS token (`mol`/`nojump`/`rot+trans`), plus finite `_safe_float()` guards for `prep_b`/`prep_e`/`prep_dt` and `os.path.isabs()` input-path handling.
  - **Unhandled `OSError` & corrupt-config crashes in `MmpbsaTab`**: Wrapped `mmpbsa.in` and `mmpbsa_plot_spec.json` writes in `try ... except OSError` emitting localized error logs instead of crashing, and added `_safe_float()` / `_safe_int()` guards in `MmpbsaTab.set_config()`.
  - **100% hardcoded Chinese warnings/logs in both tabs**: Added 22 paired zh/en keys (`traj_*` / `mmpbsa_*`) in `source/gui/i18n.py` and wired all warnings, error messages, NDX scan logs, and frame-conversion logs to `tr(...)`.
- **Changes (4 code/test files + playbook)**:
  - `source/gui/i18n.py`: added `# 31. MmpbsaTab & TrajectoryTab logs/warnings` (22 paired zh/en keys).
  - `source/gui/tabs/trajectory_tab.py`: deferred `_prep_*` cleanup to `finally:`, added `_safe_float()` & `_select_combo_by_text_or_token()`, normalized `isabs` checks, and localized all warnings/logs.
  - `source/gui/tabs/mmpbsa_tab.py`: added `OSError` write guard, `_safe_float()`/`_safe_int()` config guards, and localized all NDX/group/sampling/frame logs.
  - `tests/unit/test_mmpbsa_and_trajectory_hardening.py`: added 4 headless unit tests covering multi-step `_prep_*` retention + `finally:` cleanup on success and midway failure, cross-language `set_config()` token recovery + corrupt numeric resilience, and `MmpbsaTab` English-mode i18n + `OSError` write guard + corrupt config resilience.
- **Independent Gates**:
  - `ruff check source tests`: **PASS** (`All checks passed!`).
  - Targeted tests (`pytest tests/unit/test_mmpbsa_and_trajectory_hardening.py tests/unit/test_mmpbsa_tab.py tests/unit/test_trajectory_tab.py -v`): **PASS** (`16 passed in 11.01s`).
  - Real GROMACS 2026.3 scientific validation (`pytest tests/scientific_validation -v`): **PASS** (`7 passed in 3.04s`, `0` failed).
  - Full unit suite (`QT_QPA_PLATFORM=offscreen pytest tests/unit -q`): **PASS** (`374 passed in 321.57s`, `0` failed, `0` warnings).
  - Headless smoke test (`QT_QPA_PLATFORM=offscreen python source/gromacs_gui_v4.py --smoke-test`): **PASS** (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`).
  - Redlines audit (`repo_redlines_audit.py . --strict`): **PASS** (`ERRORS=0 | WARNS=0`, exit code `0`).
- **Next Candidate (Round 30)**: Audit `source/gui/tabs/structure_tab.py` and `source/gui/tabs/advanced_tab.py` for hardcoded Chinese warnings/logs, config/path resilience, and English-mode i18n parity with dedicated headless unit tests (Priority 2).
### Round 30 (2027-01-01): Fix StructureTab Duplicate editconf Overwrite & AdvancedTab Custom PLUMED/ABF Guards + Localize Both Tabs
- **Baseline**: `master` @ `2c174a3` (`ahead 24` of `origin/master`), remote CI Run `53059697618` green (`success`, `6m0s`), `0/2` background slots active.
- **Target (Priority 2 — Structure/Advanced Tab Correctness, Config/IO Resilience & Zero-Omission zh/en Parity)**: Fix real functional bugs in `source/gui/tabs/structure_tab.py` and `source/gui/tabs/advanced_tab.py`, add config/IO/range guards, localize all warnings/logs/step names via `i18n.py`, and add dedicated headless unit tests.
- **Real Defects Uncovered & Fixed**:
  - **Duplicate `"editconf"` widget key overwrite in `StructureTab`**: `convert_tools` previously reused `"editconf"`, silently overwriting `self.struc_widgets["editconf"]` from `prep_tools` so the first card's Run button read the second card's fields, lost config persistence, and stayed enabled during `set_running_state(True)`. Assigned distinct `"editconf_convert"` key mapped to `editconf` in `run_structure_tool()`, and included `import_bundle_btn` in `set_running_state()`.
  - **Windows forward-slash path mismatch in `StructureTab._browse_file()`**: Normalized path comparison via `os.path.normcase(os.path.dirname(os.path.abspath(...)))` so files inside `wd` shorten cleanly to basename on Windows.
  - **`AdvancedTab.run_metadynamics()` ignored custom `meta_plumed` filename**: Previously hardcoded `"-plumed", "plumed.dat"`; now reads `self.meta_plumed.text().strip() or "plumed.dat"`, and `run_wham()` falls back to `"pull*.xvg"` if cleared.
  - **Missing ABF range guard, unhandled `OSError` writes & corrupt `set_config()` crashes in `AdvancedTab`**: Blocked `abf_min >= abf_max` before writing invalid PLUMED `GRID_MIN >= GRID_MAX` files, wrapped all umbrella/PLUMED file writes in `try ... except OSError`, and added finite `_safe_float()` / `_safe_int()` guards across all 11 numeric fields in `set_config()`.
  - **100% hardcoded Chinese warnings/logs/step names in both tabs**: Added 17 paired zh/en keys (`struc_*` / `adv_*`) in `source/gui/i18n.py` and wired both tabs to `tr(...)`.
- **Changes (4 code/test files + playbook)**:
  - `source/gui/i18n.py`: added `# 32. StructureTab & AdvancedTab logs/warnings` (17 paired zh/en keys).
  - `source/gui/tabs/structure_tab.py`: separated `editconf_convert` card key, synced `import_bundle_btn` in `set_running_state()`, normalized `_browse_file()` path check, and localized all logs/dialogs.
  - `source/gui/tabs/advanced_tab.py`: honored custom `meta_plumed`, added `abf_min >= abf_max` guard, added `OSError` write guards & `_safe_float()`/`_safe_int()` config guards, and localized all logs/step names.
  - `tests/unit/test_structure_and_advanced_hardening.py`: added 3 headless unit tests covering distinct `editconf`/`editconf_convert` dispatch & running-state locking, English-mode `StructureTab` i18n + path normalization, and `AdvancedTab` custom PLUMED passthrough + ABF range guard + `OSError` guard + corrupt config resilience.
- **Independent Gates**:
  - `ruff check source tests`: **PASS** (`All checks passed!`).
  - Targeted tests (`pytest tests/unit/test_structure_and_advanced_hardening.py tests/unit/test_structure_tab.py tests/unit/test_advanced_tab.py -v`): **PASS** (`14 passed in 14.60s`).
  - Real GROMACS 2026.3 scientific validation (`pytest tests/scientific_validation -v`): **PASS** (`7 passed in 3.21s`, `0` failed).
  - Full unit suite (`QT_QPA_PLATFORM=offscreen pytest tests/unit -q`): **PASS** (`377 passed in 321.47s`, `0` failed, `0` warnings).
  - Headless smoke test (`QT_QPA_PLATFORM=offscreen python source/gromacs_gui_v4.py --smoke-test`): **PASS** (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`).
  - Redlines audit (`repo_redlines_audit.py . --strict`): **PASS** (`ERRORS=0 | WARNS=0`, exit code `0`).
- **Next Candidate (Round 31)**: Audit `source/gui/tabs/analysis_tab.py` and `source/gui/tabs/md_tab.py` for hardcoded Chinese warnings/logs, config/path resilience, and English-mode i18n parity with dedicated headless unit tests (Priority 2).
### Round 31 (2027-01-02): Fix AnalysisTab Batch Processing KeyError & Invalid Row-0 Crash, Harden Range/Plot/Config Guards + Localize Analysis Panels
- **Baseline**: `master` @ `b190153` (`ahead 25` of `origin/master`), remote CI Run `53059697618` green (`success`, `6m0s`), `0/2` background slots active.
- **Target (Priority 2 — AnalysisTab & Panels Correctness, Batch/Range/Plot Resilience & Zero-Omission zh/en Parity)**: Fix real runtime bugs in `source/gui/tabs/analysis_tab.py`, `source/gui/tabs/analysis_panels/fragment_batch_mixin.py`, and `source/gui/tabs/analysis_panels/plotting_state_mixin.py`, localize all warnings/logs/status reports via `i18n.py`, and add dedicated headless unit tests.
- **Real Defects Uncovered & Fixed**:
  - **Runtime `KeyError: 'sel'` & invalid row-0 crash in `FragmentBatchMixin.run_batch_processing()`**: Previously omitted `"sel"`, `"ref"`, and `"out"` from `opts` passed to `build_analysis_command()` (causing immediate `KeyError: 'sel'` on batch execution) and indexed `self.batch_table.item(0, 0).text().strip()` directly for `target_wd` (crashing on `None` or pointing to a skipped invalid row-0 directory). Now resolves per-analysis widget `sel`/`ref`/`out` options and tracks `first_valid_wd` across valid rows.
  - **Unhandled `shlex.split` crash & silent empty terms in `run_energy_decomposition()`**: Guarded `shlex.split(extra_range)` against `ValueError` on unmatched quotes, warned on empty energy terms, and handled absolute `edr` paths via `os.path.isabs()`.
  - **Invalid atom range acceptance & empty `fragment.ndx` write in `_expand_ranges()` / `generate_fragment_ndx()`**: Rejected inverted (`10-5`), malformed (`1-2-3`), or `< 1` atom indices, and aborted with a localized warning when no valid fragment rows exist instead of writing an empty `fragment.ndx`.
  - **Cross-language `plot_type` loss, corrupt numeric config crash & conflated plot `ValueError` in `PlottingStateMixin`**: Stored canonical `plot_type` via `currentData()` with `findData()` -> `findText()` fallback, added finite `_safe_float()` / `_safe_int()` guards in `set_config()`, and separated `resolve_within_dir` path-traversal errors from empty XVG data errors in `generate_plot()`.
  - **Windows path normalization & 100% zh/en localization across `AnalysisTab` and both panel mixins**: Normalized `_browse_file()` relative-path check, added `os.path.isabs()` checks in `run_file_check()` / `check_file_status()`, and added `# 33. AnalysisTab & analysis_panels logs/warnings` paired zh/en keys (`ana_*`) in `source/gui/i18n.py`.
- **Changes (5 code/test files + playbook)**:
  - `source/gui/i18n.py`: added `# 33. AnalysisTab & analysis_panels logs/warnings` paired zh/en keys (`ana_*`).
  - `source/gui/tabs/analysis_panels/fragment_batch_mixin.py`: fixed `run_batch_processing()` `opts` `KeyError` and `first_valid_wd`, hardened `run_energy_decomposition()` / `_expand_ranges()` / `generate_fragment_ndx()`, and localized all warnings/logs/steps.
  - `source/gui/tabs/analysis_panels/plotting_state_mixin.py`: fixed cross-language `plot_type` persistence, added `_safe_float()`/`_safe_int()` config guards, separated path-guard vs empty-data errors in `generate_plot()`, and localized all warnings/logs.
  - `source/gui/tabs/analysis_tab.py`: normalized `_browse_file()`, added `os.path.isabs()` guards in file checks, and localized all warnings/status reports.
  - `tests/unit/test_analysis_tab_hardening.py`: added 3 headless unit tests covering batch invalid row-0 fallback & `opts` dispatch, energy-decomposition quote-syntax & fragment range validation, and plot path-traversal guard + cross-language config + English file status.
- **Independent Gates**:
  - `ruff check source tests`: **PASS** (`All checks passed!`).
  - Targeted tests (`pytest tests/unit/test_analysis_tab_hardening.py tests/unit/test_analysis_tab.py -v`): **PASS** (`11 passed in 6.65s`).
  - Real GROMACS 2026.3 scientific validation (`pytest tests/scientific_validation -v`): **PASS** (`7 passed in 2.99s`, `0` failed).
  - Full unit suite (`QT_QPA_PLATFORM=offscreen pytest tests/unit -q`): **PASS** (`380 passed in 341.40s`, `0` failed, `0` warnings).
  - Headless smoke test (`QT_QPA_PLATFORM=offscreen python source/gromacs_gui_v4.py --smoke-test`): **PASS** (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`).
  - Redlines audit (`repo_redlines_audit.py . --strict`): **PASS** (`ERRORS=0 | WARNS=0`, exit code `0`).
- **Pattern Learned**: Adding a real end-to-end unit test for `run_batch_processing()` immediately exposed a latent `KeyError: 'sel'` bug in batch command assembly that earlier mock-only or single-analysis tests never exercised.
- **Next Candidate (Round 32)**: Audit `source/gui/tabs/md_tab.py` and `source/gui/tabs/md_panels/` for runtime parameter/path edge cases, corrupt config resilience, hardcoded Chinese warnings/logs, and English-mode i18n parity with dedicated headless unit tests (Priority 2).
### Round 32 (2027-01-02): Fix MdTab Triclinic Box & Use-Existing Visibility Bugs, Harden Annealing Physical Guards + Localize MD/SA/Anneal Execution Logs
- **Baseline**: `master` @ `fb90475` (`ahead 26` of `origin/master`), remote CI Run `53059697618` green (`success`, `6m0s`), `0/2` background slots active.
- **Target (Priority 2 — MdTab & MD Panels Correctness, Annealing Physical Validation, PySide6 Toggle Safety & Zero-Omission zh/en Parity)**: Fix real UI/runtime defects in `source/gui/tabs/md_tab.py` and `source/gui/tabs/md_panels/` (`step_cards_mixin.py`, `md_execution_mixin.py`, `sa_anneal_mixin.py`), localize all MD/SA/annealing warnings, audit prompts, and step names via `i18n.py`, and add dedicated headless unit tests.
- **Real Defects Uncovered & Fixed**:
  - **Triclinic box length `a` hidden in global box settings (`step_cards_mixin.py`)**: `_on_box_type_changed()` previously hid `lbl_box_a` and `md_box_a` whenever `is_triclinic` was true (leaving users unable to edit `a` in global `triclinic` + `-box` mode even though `_get_box_params()` consumed it). Now shows `lbl_box_a` / `md_box_a` for both single-value and triclinic `-box` modes.
  - **Unchecking `use_existing_top` left box geometry controls permanently hidden (`step_cards_mixin.py`)**: `_on_use_existing_toggled(False)` previously computed `not checked and widget.isVisible()` (which evaluated `False` because the widgets were hidden while `checked=True`) and forgot to hide/show `lbl_box_mode`. Now toggles `lbl_box_mode` consistently and invokes `_on_box_type_changed()` on uncheck to restore exact box controls.
  - **Annealing curve lacked physical bounds & 1-based error index (`sa_anneal_mixin.py`)**: `run_anneal_step()` previously accepted `NaN`/`inf`, negative times, non-positive temperatures (`<= 0 K`), and `<= 0 ps` total duration, reported 0-based `i` on non-increasing points, matched `annealing_mode` via text substring (`"single" in mode_text`), and only caught `PermissionError` on write check. Now enforces finite numbers, `t >= 0`, `T > 0 K`, `total_time > 0`, 1-based point index, index-based `annealing_mode`, and `OSError` write guard.
  - **PySide6 integer `stateChanged` hazard in `_on_evap_restart_changed()` (`sa_anneal_mixin.py`)**: Replaced `state == Qt.Checked` with `self.evap_restart_check.isChecked()` gated by `self.evap_mode.currentIndex() == 0`.
  - **Windows forward-slash path mismatch in `MdTab._browse_file()` & 100% zh/en localization**: Normalized relative-path check via `os.path.normcase(os.path.dirname(os.path.abspath(...)))`, added `os.path.isabs()` guards in `md_execution_mixin.py`, and added `# 34. MdTab & md_panels logs/warnings` paired zh/en keys in `source/gui/i18n.py`.
- **Changes (6 code/test files + playbook)**:
  - `source/gui/i18n.py`: added `# 34. MdTab & md_panels logs/warnings` paired zh/en keys (`md_*`).
  - `source/gui/tabs/md_tab.py`: normalized `_browse_file()` path comparison.
  - `source/gui/tabs/md_panels/step_cards_mixin.py`: fixed triclinic `md_box_a` visibility and `_on_use_existing_toggled()` geometry restoration + `lbl_box_mode` sync.
  - `source/gui/tabs/md_panels/md_execution_mixin.py`: localized all MD execution errors, `-maxwarn` safety audit prompts/logs, MDP template logs, and full-pipeline step name; added `os.path.isabs()` checks.
  - `source/gui/tabs/md_panels/sa_anneal_mixin.py`: fixed `_on_evap_restart_changed()` PySide6 check, hardened annealing curve physical validation (`NaN`/`inf`/`t<0`/`T<=0`/`total<=0`, 1-based index, `OSError`, index-based mode), and localized all SA/annealing logs and step names.
  - `tests/unit/test_md_tab_hardening.py`: added 3 headless unit tests covering triclinic/use-existing restoration & `_browse_file`, annealing physical guards & PySide6 restart checkbox, and English-mode MD/SA/annealing i18n parity.
- **Independent Gates**:
  - `ruff check source tests`: **PASS** (`All checks passed!`).
  - Targeted tests (`pytest tests/unit/test_md_tab_hardening.py tests/unit/test_md_tab.py -v`): **PASS** (`11 passed in 5.95s`).
  - Real GROMACS 2026.3 scientific validation (`pytest tests/scientific_validation -v`): **PASS** (`7 passed in 2.96s`, `0` failed).
  - Full unit suite (`QT_QPA_PLATFORM=offscreen pytest tests/unit -q`): **PASS** (`383 passed in 353.91s`, `0` failed, `0` warnings).
  - Headless smoke test (`QT_QPA_PLATFORM=offscreen python source/gromacs_gui_v4.py --smoke-test`): **PASS** (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`).
  - Redlines audit (`repo_redlines_audit.py . --strict`): **PASS** (`ERRORS=0 | WARNS=0`, exit code `0`).
- **Pattern Learned**: Restoring widget visibility via `not checked and widget.isVisible()` is a classic state-machine trap because hiding the widget during `checked=True` wipes out its prior state; always recompute visibility from the canonical model state (`_on_box_type_changed`) on uncheck.
- **Next Candidate (Round 33)**: Audit `source/gui/main_window.py` and remaining `source/gui/services/` / `source/gui/widgets/` runtime logs and error handlers for hardcoded Chinese strings, edge-case path/config handling, and English-mode i18n parity, or expand `tests/scientific_validation/` real GROMACS 2026.3 coverage for SA/analysis pipelines (Priority 2 / Priority 4).

### Round 33 (2027-01-02) — TaskCoordinator 预检/状态机/路径与日志国际化加固
- **Diagnosis**: 审查 `source/gui/services/task_coordinator.py` 发现 5 处运行时与体验缺陷：
  1. `global_pre_check()` 未判断 `cfg_mem_limit.isChecked()` 与 `sys_memory_gb > 0`，即使用户关闭内存限制或内存探测异常也会误拦截任务；
  2. `set_running_state()` 遗漏 `mmpbsa_tab.set_running_state(running)` 同步，且 `set_running_state()` / `run_command()` 直接下标访问 `gui.sys_gpu_info["available"]` 在空字典或 `None` 时存在 `KeyError`/`TypeError` 风险；
  3. `on_finished()` 后置物理自检仅读取 `gui.path_edit.text().strip()` 而非优先取 `worker.work_dir`（导致自定义目录任务如 Demo 02 漏检），且结束后未重置 `_telemetry_tailer`/`_active_step_name`，启动异常时未停止 `_heartbeat_timer`；
  4. `show_error_diagnosis()` 在 `_recent_errors` 非空但诊断引擎未匹配到规则时静默无弹窗；
  5. 心跳、预检、状态栏、任务启停、`[Physics Check]` 与 `grompp` 警告提示等 35 处中文日志/弹窗文案硬编码，未接入 `i18n.tr()`。
- **Changes**:
  - `source/gui/i18n.py`: 新增 `# 35. TaskCoordinator runtime status, pre-checks, lifecycle & error logs`（35 对中英文 `tc_*` 键）。
  - `source/gui/services/task_coordinator.py`: 仅在启用 `cfg_mem_limit` 且 `sys_mem > 0` 时校验内存上限；安全读取 `sys_gpu_info` 并同步 `mmpbsa_tab.set_running_state()`；`on_finished()` 优先使用 `worker.work_dir` 执行物理日志自检并彻底清理 `_telemetry_tailer`/`_active_step_name`，启动异常时停止 `_heartbeat_timer`；无匹配诊断规则时回退至无错提示框；全面替换硬编码文案为 `tr("tc_*")`。
  - `tests/unit/test_task_coordinator.py`: 新增 4 项无头单元测试，覆盖 `global_pre_check()` 内存开关边界、`set_running_state()` 跨 Tab 与 `sys_gpu_info=None` 防护、`on_finished()` 优先 `worker.work_dir` 物理自检与状态复位，以及 `show_error_diagnosis()` 未匹配规则回退提示与英文化输出。
- **Gate Results**:
  - `ruff check source tests`: PASS (`All checks passed!`)
  - `pytest tests/unit/test_task_coordinator.py -v`: PASS (`4 passed in 0.62s`)
  - `pytest tests/unit -q` (offscreen): PASS (`387 passed in 364.59s`, 0 failed, 0 warnings)
  - `source/gromacs_gui_v4.py --smoke-test` (offscreen): PASS (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`)
  - `pytest tests/scientific_validation -v` (real GROMACS 2026.3): PASS (`7 passed in 3.20s`)
  - `repo_redlines_audit.py . --strict`: PASS (`ERRORS=0 | WARNS=0`)
- **Pattern Learned**: 核心调度协调器（`TaskCoordinator`）的预检开关、跨标签页运行态同步与自定义工作目录路径传递必须与具体 Tab 状态一致，且所有错误诊断分支都应保证有明确的 UI 反馈，避免“点击按钮却静默无响应”。
- **Next Milestone Candidate**: 审查 `source/gui/main_window.py` 剩余运行时日志/弹窗国际化与关键入口健壮性防护，或扩展 `tests/scientific_validation/` 真实 GROMACS 2026.3 物理自检覆盖面。

### Round 34 (2027-01-02) — MainWindow & WindowAssemblyMixin 运行时防崩溃加固与双引擎日志国际化
- **Diagnosis**: 审查 `source/gui/main_window.py` 与 `source/gui/services/window_assembly_mixin.py` 发现 6 处运行时稳定性与国际化缺陷：
  1. `_on_error_event()` 直接将 `dict` 形式的 `error_info` 追加进 `self._recent_errors`，导致 `TaskCoordinator.run_error_diagnosis()` 执行 `"\n".join(gui._recent_errors[-20:])` 时触发 `TypeError`，且 `add_log()` 对 `_recent_errors` 无上限截断；
  2. 启动期硬件探测未对 `sys_cpu_info` / `sys_gpu_info` 做空字典防护，且 `cfg_nt` / `cfg_mem_value` 的 `setRange()` 未做下限钳位；`_resolve_path_gmx_label()` 与 `_normalize_gmx_version_text()` 未过滤英文 `"unknown"`；
  3. `_browse_file()` 使用 `startswith(wd + os.sep)` 与 `os.path.basename()`，在跨斜杠/大小写或子目录场景下会破坏相对路径；`_expand_ranges()` 回退分支未校验反序或非正整数区间；
  4. `export_hpc_bundle()` 未捕获 `compile_reproducible_hpc_bundle()` 抛出的 `OSError`/异常，写入只读路径时会未捕获崩溃；`_on_viewport_sa_delete_synced()` 未防御非整数输入；
  5. `_on_engine_backend_changed()` 中 3 处双引擎切换日志硬编码中文，且 `create_top_bar()` 初始化主题菜单项始终使用 `label_zh`。
- **Changes**:
  - `source/gui/i18n.py`: 新增 `# 36. MainWindow dual-engine & runtime logs`（`mw_engine_dynamol_ok`、`mw_engine_dynamol_warn`、`mw_engine_gromacs`）。
  - `source/gui/main_window.py`: 新增 `_append_recent_error()` 将错误统一转为字符串并限制最近 200 条；加固 `_on_error_event()`、硬件探测与 SpinBox 范围边界、`"unknown"` 版本号规范化；`_browse_file()` 改用 `commonpath` + `relpath` 保留子目录相对路径；加固 `_expand_ranges()` 回退校验；国际化双引擎切换日志与主题菜单初始语言。
  - `source/gui/services/window_assembly_mixin.py`: `export_hpc_bundle()` 增加 `try/except` 错误日志与弹窗回退；`_on_viewport_sa_delete_synced()` 增加整数解析异常防护与 `finally` 恢复信号。
  - `tests/unit/test_main_window_hardening.py`: 新增 4 项无头单测，覆盖 `_on_error_event()` 字符串化/有界截断与 `TaskCoordinator.run_error_diagnosis()` 联调、双引擎中英日志与 `"unknown"` 规范化、`_browse_file()` 跨斜杠子目录相对路径与 `_expand_ranges()` 边界校验，以及 `export_hpc_bundle()` `OSError` 捕获与视口 SA 计数同步防护。
- **Gate Results**:
  - `ruff check source tests`: PASS (`All checks passed!`)
  - `pytest tests/unit/test_main_window_hardening.py tests/unit/test_navigation_and_window_assembly.py -v`: PASS (`8 passed in 1.15s`)
  - `pytest tests/unit -q` (offscreen): PASS (`391 passed in 364.18s`, 0 failed, 0 warnings)
  - `source/gromacs_gui_v4.py --smoke-test` (offscreen): PASS (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`)
  - `pytest tests/scientific_validation -v` (real GROMACS 2026.3): PASS (`7 passed in 3.02s`)
  - `repo_redlines_audit.py . --strict`: PASS (`ERRORS=0 | WARNS=0`)
- **Pattern Learned**: 跨服务共享缓存（如 `MainWindow._recent_errors` 被 `EventBus`、`add_log()` 与 `TaskCoordinator` 三方读写）必须强制单一类型契约（纯 `str`）与有界容量，否则任意异常事件都会在后续诊断阶段引发二次崩溃。
- **Next Milestone Candidate**: 审查 `source/gui/services/config_state_service.py` 与 `source/gui/dialogs/simulation_monitor.py` 的残余异常边界/国际化细节，或扩展 `tests/scientific_validation/` 真实 GROMACS 2026.3 物理自检覆盖面。

### Round 35 (2027-01-02) — GromacsWorker & DataExtractorThread 生命周期/边界/管道防泄漏加固与日志国际化
- **Diagnosis**: 审查 `source/gui/workers/gromacs_worker.py` 与 `source/gui/workers/data_extractor.py` 发现 6 处底层执行稳定性与国际化缺陷：
  1. `GromacsWorker.run()` 遇到空 `cmd_list` 会直接跳过循环并将 `outcome_status` 误判为 `"success"`；`_run_single()` 遇到空命令字符串或空列表会触发 `subprocess.Popen([])` 异常；
  2. `_create_job_with_mem_limit()` 未校验 `mem_limit_gb` 的有限性与正数下限（`NaN`/`inf`/`<= 0` 在 Windows 下会异常或写入 0 字节限制）；
  3. `_run_single()` 结束后未关闭 `proc.stdout` 且未清空 `self.process`，多步流水线存在文件句柄泄漏与 `stop()` 并发竞态风险；
  4. `_emit_line()` 超过 2000 行后每行执行 `list.pop(0)`（$O(N)$ 拷贝），重负载 MD 日志吞吐下存在不必要开销；
  5. `GromacsWorker` 的 8 处运行日志（内存限制、stdin 警告、停止、退出码、成功/失败/异常）全部硬编码中文，未接入 `i18n.tr()`；
  6. `DataExtractorThread._parse_xvg()` 未过滤非有限数值（`NaN`/`inf`），爆炸模拟的 `.xvg` 点会污染 `CurveWidget`，且 `_extract_data()` 异常路径未确保清理仍在运行的子进程。
- **Changes**:
  - `source/gui/i18n.py`: 新增 `# 37. GromacsWorker execution & lifecycle logs`（10 对中英文 `worker_*` 键）。
  - `source/gui/workers/gromacs_worker.py`: 明确拦截空命令列表与空单条命令并返回 `outcome_status="failed"`；统一 `_validated_mem_limit_bytes()` 校验有限正数内存上限；在 `_run_single()` 的 `finally` 中安全关闭 `stdout` 并清空 `self.process`，在 `stop()` 中快照局部 `proc` 消除竞态；将 `output_lines` 裁剪改为均摊切片；全面替换硬编码中文日志为 `tr("worker_*")`。
  - `source/gui/workers/data_extractor.py`: `_parse_xvg()` 过滤非有限时间与能量值；`_extract_data()` 的 `finally` 在子进程仍存活时调用 `kill_process_tree()` 兜底清理。
  - `tests/unit/test_workers_hardening.py`: 新增 4 项无头单测，覆盖空命令失败、英文日志/进程句柄清理/日志缓存有界、非法内存限制与 `stop()` 竞态防护，以及 `DataExtractorThread._parse_xvg()` 对 `NaN`/`inf` 行的过滤。
- **Gate Results**:
  - `ruff check source tests`: PASS (`All checks passed!`)
  - `pytest tests/unit/test_workers_hardening.py tests/unit/test_validation.py -v`: PASS (`12 passed in 1.14s`)
  - `pytest tests/unit -q` (offscreen): PASS (`395 passed in 370.71s`, 0 failed, 0 warnings)
  - `source/gromacs_gui_v4.py --smoke-test` (offscreen): PASS (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`)
  - `pytest tests/scientific_validation -v` (real GROMACS 2026.3): PASS (`7 passed in 2.90s`)
  - `repo_redlines_audit.py . --strict`: PASS (`ERRORS=0 | WARNS=0`)
- **Pattern Learned**: 后台执行线程（`GromacsWorker` / `DataExtractorThread`）必须将空输入显式判为失败、在 `finally` 中统一回收管道与子进程句柄，并对外部数值流（`NaN`/`inf`）做有限性过滤，才能同时防止假成功、FD 泄漏与实时曲线崩溃。
- **Next Milestone Candidate**: 审查 `source/gui/dialogs/mdp_editor.py` / `mdp_codec_mixin.py` 的残余校验/国际化边界，或扩展 `tests/scientific_validation/` 真实 GROMACS 2026.3 物理自检覆盖面。
### Round 36 (2027-01-02) — MdpCodecMixin 键名规范化、科学计数法/畸形数值容错与原子落盘加固
- **Diagnosis**: 审查 `source/gui/dialogs/mdp_codec_mixin.py`（339 行）发现 4 处 `.mdp` 解析、UI 同步与文件写入缺陷：
  1. `parse_mdp()` 将 `self._updating` 置为 `True` 后缺少 `try/finally` 保护，且 `_apply_params_to_ui()` 对 20+ 数值参数直接裸调 `int()`/`float()`：遇到 GROMACS 合法的科学计数法整数（如 `nsteps = 1e5`、`nstenergy = 5e3`）或畸形/非有限值（`NaN`/`inf`/非数字）时会直接抛出 `ValueError` 并永久锁死 `self._updating = True`，导致后续全部 UI 预览静默失效；
  2. 缺少 GROMACS 规范键名归一化（GROMACS 视 `-` 与 `_` 等价且不区分大小写，如 `pme-order`/`pme_order`、`tau-t`/`tau_t`、`vdw_type`/`vdw-type`、`dispcorr`/`DispCorr`、`gen-vel`/`gen_vel`），外部 `.mdp` 文件加载时大量合法参数被静默丢弃；
  3. `QComboBox.findText()` 默认区分大小写，遇到 `coulombtype = pme`、`DispCorr = enerpres`、`integrator = MD` 等常见小写/大写写法无法命中下拉项；
  4. `save_to_file()` 直接以 `"w"` 模式覆盖目标文件，写入中途异常会截断原有 `.mdp`；且 `load_from_file()`/`save_to_file()` 的错误弹窗缺少 `offscreen` 守卫。
- **Changes**:
  - `source/gui/dialogs/mdp_codec_mixin.py`: 新增 `_norm_mdp_key()`、`_safe_mdp_float()`、`_safe_mdp_int()`、`_set_combo_ci()`、`_set_spin_float()`、`_set_spin_int()`；`parse_mdp()` 改用 `splitlines()` 与 `try/finally` 保证 `_updating` 必然复位；`_apply_params_to_ui()` 全面接入规范化键查找、大小写无关下拉框匹配与有限数值/科学计数法整数安全写入；`save_to_file()` 改为同目录 `tempfile.mkstemp()` + `os.replace()` 原子落盘并在失败时自动清理临时文件与保留原文件，同时为异常弹窗补充 `QT_QPA_PLATFORM != "offscreen"` 守卫。
  - `tests/unit/test_mdp_codec_hardening.py`: 新增 4 项无头单测，覆盖连字符/下划线与大小写混合键/值解析、科学计数法整数与 `NaN`/`inf`/非法字符串容错且不锁死 `_updating`、`generate_mdp()` -> `parse_mdp()` 往返一致性，以及 `save_to_file()` 原子写入与替换失败时原文件完好且无残留临时文件。
- **Gate Results**:
  - `ruff check source tests`: PASS (`All checks passed!`)
  - `pytest tests/unit/test_mdp_codec_hardening.py -v`: PASS (`4 passed in 0.67s`)
  - `pytest tests/unit -q` (offscreen): PASS (`399 passed in 338.54s`, 0 failed, 0 warnings)
  - `source/gromacs_gui_v4.py --smoke-test` (offscreen): PASS (`SMOKE_TEST_OK version=4.4.8 qt=PySide6 tabs=7`)
  - `pytest tests/scientific_validation -v` (real GROMACS 2026.3): PASS (`7 passed in 2.96s`)
  - `repo_redlines_audit.py . --strict`: PASS (`ERRORS=0 | WARNS=0`)
- **Pattern Learned**: 所有修改 UI 静默重入标志位（如 `_updating = True`）的解析与同步方法必须使用 `try/finally` 复位，并对 GROMACS `.mdp` 键名（`-`/`_` 与大小写）及科学计数法整数做显式归一化，避免真实用户文件触发静默丢参或状态锁死。
- **Next Milestone Candidate**: 审查 `source/gui/dialogs/simulation_monitor.py` 与 `source/gui/services/config_state_service.py` 的残余异常边界/国际化细节，或扩展 `tests/scientific_validation/` 真实 GROMACS 2026.3 物理自检覆盖面。
### Round 37 (2027-01-02) — SimulationMonitorDialog 实时数据非有限值过滤与监控线程生命周期加固
- **Diagnosis**: 审查 `source/gui/dialogs/simulation_monitor.py`（273 行）发现 3 处实时监控稳定性与生命周期边界缺陷：
  1. `_on_data_received()` 未校验载荷类型及数值有限性，若收到非 `dict`/非序列载荷或爆炸模拟产生的 `NaN`/`inf`/布尔/非数值点，会污染 `CurveWidget` 绘图并在实时标签中显示 `nan`；
  2. `_on_start()` 缺少线程已运行时的重入保护，且 `DataExtractorThread.finished` 信号未绑定 UI 状态恢复回调，若后台提取线程自然退出或异常终止，`btn_start`/`btn_browse`/`interval_spin` 会永久保持禁用；
  3. `load_edr()` 未裁剪空白并拦截空路径，`reject()`/`closeEvent()`/`_on_stop()` 的线程停止与按钮状态切换逻辑存在重复。
- **Changes**:
  - `source/gui/dialogs/simulation_monitor.py`: 新增 `_as_finite_float()` 过滤非有限/布尔/非数值数据并加固 `_on_data_received()`；新增 `_set_monitoring_active()`、`_stop_extract_thread()` 与 `_on_thread_finished()` 并绑定 `finished` 信号，`_on_start()` 增加重入保护；`load_edr()` 规范化路径并忽略空白输入。
  - `tests/unit/test_simulation_monitor.py`: 新增 2 项无头单测（共 5 项），覆盖非 `dict`/`NaN`/`inf`/字符串/布尔载荷过滤与实时标签保持有效值，以及 `load_edr()` 空白防护、`_on_start()` 重入拦截、`finished` 信号恢复按钮状态与 `closeEvent()` 安全停线程。
- **Gate Results**:
  - `ruff check source tests`: PASS (`All checks passed!`)
  - `pytest tests/unit/test_simulation_monitor.py -v`: PASS (`5 passed in 1.21s`)
  - `pytest tests/unit -q` (offscreen): PASS (`401 passed in 334.61s`, 0 failed, 0 warnings)
  - `source/gromacs_gui_v4.py --smoke-test` (offscreen): PASS (`SMOKE_TEST_OK version=4.4.9 qt=PySide6 tabs=7`)
  - `pytest tests/scientific_validation -v` (real GROMACS 2026.3): PASS (`7 passed in 4.10s`)
  - `repo_redlines_audit.py . --strict`: PASS (`ERRORS=0 | WARNS=0`)
- **Pattern Learned**: 所有基于 `QThread` 驱动的实时监控窗口都必须绑定 `finished` 信号回落空闲态并加 `_on_start()` 重入护栏，同时在 UI 入口二次过滤 `NaN`/`inf`/非数值载荷，确保后台异常退出或发散轨迹都不会锁死控制栏。
- **Next Milestone Candidate**: 审查 `source/gui/widgets/curve_widget.py` 与 `source/gui/services/config_state_service.py` 的渲染/异常边界，或扩展 `tests/scientific_validation/` 真实 GROMACS 2026.3 物理自检覆盖面。
### Round 38 (2027-01-02) — CurveWidget 批量入队、滚动容量上限、Polyline 渲染优化与监控联动
- **Diagnosis**: 审查 `source/gui/widgets/curve_widget.py`（174 行）与 `SimulationMonitorDialog._on_data_received()` 发现 3 处长程 MD 实时绘图性能与健壮性缺陷：
  1. `CurveWidget.add_point()` 每次追加单点都全量扫描 `self._data` 重算 Y 轴范围并触发 `self.update()`，且 `self._data` 无上限；当 `SimulationMonitorDialog._on_data_received()` 批量喂入数千个 `.edr` 数据点时会退化为 $O(N^2)$ 扫描与数千次重绘，并在长程模拟中持续增长内存；
  2. `add_point()` 未拦截 `bool` 类型（`float(True) == 1.0` 会被误绘入曲线）；
  3. `paintEvent()` 在网格循环中重复分配 `QFont` 且逐段调用 `painter.drawLine()` 绘制曲线，高点数下 Python 循环开销偏大。
- **Changes**:
  - `source/gui/widgets/curve_widget.py`: 新增 `_parse_finite_point()` 显式拒绝 `bool`/非有限值；新增 `DEFAULT_MAX_POINTS = 5000` 与 `_trim_to_capacity()` 滚动窗口裁剪；新增 `add_points(points)` 批量入队接口（单次裁剪、单次范围扫描、单次 `update()`）；`paintEvent()` 将 `QFont` 提升出循环并改用单次 `painter.drawPolyline(points)` 绘制折线。
  - `source/gui/dialogs/simulation_monitor.py`: `_on_data_received()` 改用每条曲线聚合批量 `(t, y)` 后调用 `curve.add_points(batch)`，将整批 `.edr` 刷新收敛为每条曲线 1 次重绘。
  - `tests/unit/test_curve_widget_and_script_tab.py`: 新增 2 项无头单测（并在原有测试补充 `bool` 拒绝断言），覆盖 `add_points()` 批量过滤/滚动窗口上限/单次 `update()`/Polyline 渲染，以及 `SimulationMonitorDialog` 批量刷新仅触发 1 次曲线重绘。
- **Gate Results**:
  - `ruff check source tests`: PASS (`All checks passed!`)
  - `pytest tests/unit/test_curve_widget_and_script_tab.py tests/unit/test_simulation_monitor.py -v`: PASS (`10 passed in 2.11s`)
  - `pytest tests/unit -q` (offscreen): PASS (`403 passed in 438.64s`, 0 failed, 0 warnings)
  - `source/gromacs_gui_v4.py --smoke-test` (offscreen): PASS (`SMOKE_TEST_OK version=4.4.9 qt=PySide6 tabs=7`)
  - `pytest tests/scientific_validation -v` (real GROMACS 2026.3): PASS (`7 passed in 3.98s`)
  - `repo_redlines_audit.py . --strict`: PASS (`ERRORS=0 | WARNS=0`)
- **Pattern Learned**: 实时轨迹/能量监控曲线控件必须同时具备有界滚动容量（`max_points`）与批量入队接口（`add_points`），并用单次 `drawPolyline` 替代 Python 逐段 `drawLine`，才能避免长程 MD 监控时的 $O(N^2)$ 卡顿与内存累积。
- **Next Milestone Candidate**: 审查 `source/gui/services/config_state_service.py` 与 `source/gui/services/gromacs_service.py` 的残余异常边界/国际化细节，或扩展 `tests/scientific_validation/` 真实 GROMACS 2026.3 物理自检覆盖面。

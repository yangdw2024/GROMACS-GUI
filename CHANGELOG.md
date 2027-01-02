# 更新日志 (CHANGELOG)

所有版本的重要架构演进、科研可靠性修复与工程变更均记录于本文件。

---

## [v4.4.9] - 2027-01-02

Consolidates 38 commits (`+14,177 / -3,007` lines) of self-evolution hardening, modern GROMACS 2026+ parity, full EN/ZH i18n, and module decomposition since `v4.4.8`:

- **Modern GROMACS 2026+ MDP Parity & Real `grompp` Regression**: Removed obsolete `nstcheckpoint` / `ns-type` keys, replaced deprecated `nstxtcout` → `nstxout-compressed` and `xtc-precision` → `compressed-x-precision`, corrected NVT/NPT `nsteps` scaling, defaulted `constraints = h-bonds` for 2 fs `dt`, canonicalized keys/combos with atomic writes in `MdpEditorDialog`, and verified all 7 full `mdp_builder` templates + all 9 editor presets under real GROMACS 2026 `grompp`.
- **100% EN/ZH i18n Parity Across All 7 Tabs, Dialogs & Services**: Eliminated all 244 EN-mode Chinese leaks across Part 2–7 tabs via `i18n_bind.py`, and localized `MdpEditorDialog`, `SimulationMonitorDialog`, `CurveWidget`, `HelpDialog`, `CustomTemplateDialog`, `ErrorDiagnosisDialog`, `CapabilityNotice`, `ConfigStateService`, `SystemMaintenanceService`, `TaskCoordinator`, `WindowAssemblyMixin`, `DiagnosticsCleanupMixin`, and workers.
- **Reliability, Atomic IO & Thread-Safety Hardening**: Hardened empty-cmd/memory/pipe lifecycles, NaN XVG filtering & legend-based column mapping (`DataExtractorThread`), corrupt JSON / out-of-range GPU IDs / atomic config saves (`ConfigStateService`), Qt thread safety & cross-platform file opener (`SystemMaintenanceService`), `AlertLevel.CRITICAL`, triclinic box visibility, `editconf` overwrite, custom PLUMED/ABF guards, and `deleteLater()` teardown to prevent O(N²) Qt CI timeouts.
- **Zero-Warning Publication Plotting & OPV UX**: Normalized Unicode sub/superscripts to `dejavusans` mathtext for zero-warning Matplotlib output, added one-click Demo 02 (OPV) loader + reactive SA annealing status banner, and decomposed `MdTab` (`MdWorkflowPresetsMixin`, `<900` lines) and `viewport_dock.py` (`native_canvas.py`, `<700` lines).
- **Repo Hygiene**: Removed remaining 11 hardcoded local paths from archive scripts/docs and migrated all 14 legacy unit tests to `qt_compat` (`0` bare `PyQt5` imports).

## [v4.4.8] - 2026-12-28

- **Dual-Engine `MdEngineAdapter` (`GROMACS (gmx)` | `DynaMol (dynamol)`)**: Added `simulation/engine_adapter.py` with dynamic `DYNAMOL_BIN`/`PATH` probing, fail-closed executable validation (blocking workspace binaries), `dynamol.run_bundle.v1` manifest writer, and one-click GPU-resident in-situ solvent evaporation (`dynamol run --evap-z`) wired directly into `GromacsGUI` (`engine_backend_combo`) and `MdTab`.
- **Live `outputs/telemetry.jsonl` Heartbeat Monitoring**: Added incremental byte-offset `TelemetryStreamTailer` (safe against partial writes and file truncation) wired into `TaskCoordinator._update_heartbeat()` to stream live `step`, `t`, `T`, `Epot`, `ns/day`, `VRAM`, and `evap_count` directly to the status bar.
- **Full `ecofig.style.v1` Top-Journal Plotting Contract**: Added WaveCraft-aligned `okabe_ito` and `classic_br` colorblind-safe palettes, `acs_bold`, `nature_clean`, `transparent_pub`, and `cn_thesis` presets, and `export_ecofig_style_v1()` JSON serialization in `simulation/scientific_plotting.py`.

## [v4.4.7] - 2026-12-28

- **Optional `.xtc` C-Extension Acceleration & Large-System 3D LOD Guard**: Added `detect_xtc_accelerator()` (`chemfiles` > `mdtraj` > bit-exact pure-Python `3dfcoord` fallback) in `TrajectoryStreamReader` with live backend tags in `ViewportDockPanel`, plus automatic large-system LOD decimation (`>= 30,000` atoms), drag-time anti-aliasing suspension, and a non-intrusive `Launch MolNova GPU` badge in `NativeQt3DCanvas`.
- **Two 5-Minute End-to-End Demo Workspaces (`examples/demos/`)**: Added self-contained `01_quick_solution_md` (SPC water validation, HPC bundle & plotting) and `02_opv_solvent_evap` (anonymized `DON`+`NFA`+`CF` multi-`.itp` `[ atomtypes ]` hoisting, `z_top` SA cutting plane, Slurm/PBS bundle & OPV RDF plotting), covered by automated E2E tests (`test_p1_accel_lod_and_demos.py`).
- **JOSS Paper Draft & Full-Chain Storefront Metadata**: Added JOSS-ready `paper/paper.md` + `paper/paper.bib`, upgraded `pyproject.toml` to PEP 639 `license = "MIT"` + `Project-URL`s + PyPI classifiers (0 setuptools deprecation warnings), and aligned `docs/index.html`, `README.md`, and `README_ZH.md` with `PySide6/Qt6 LGPL` & PyPI installation.

## [v4.4.6] - 2026-12-27

- **100% `PySide6` (LGPL-3.0) Migration**: Migrated all 31 GUI modules to `gui.qt_compat` (`0` bare `PyQt5` imports outside `qt_compat.py`), promoted `PySide6>=6.8.0,<6.11.0` to primary dependency for native macOS Apple Silicon (`arm64`), Windows 10/11, and Linux support, and switched Windows Portable Release packaging to LGPL-3.0 `PySide6`.
- **Non-Shadowing Namespace & Wheel Version Parity**: Replaced `sys.path` mutation in `gromacs_gui` with a tail `MetaPathFinder` (preventing `utils`/`core` shadowing) and fixed clean-room wheel `__version__` detection.
- **Native `.xtc` Binary Trajectory Streamer & Vectorized 3D Viewport**: Added pure-Python GROMACS `3dfcoord` `.xtc` / multi-frame `.gro` sparse indexing & bit-exact decoding (`TrajectoryStreamReader`), topology `[ bonds ]` & spatial cell-list covalent bond rendering, Martini CG bead colors, NumPy-vectorized 3D projection, and timeline frame scrubbing.
- **First-Mile Organic / `MolForge` System Importer**: Added `simulation.system_importer`, `StructureTab` import card, and `gromacs-gui-import-bundle` CLI to import `MolForge` (`dynamol.run_bundle.v1`) and Sobtop/ACPYPE/LigParGen `.itp`+`.gro` systems with automatic `[ atomtypes ]` hoisting and deduplication.
- **Cross-Platform Process Hygiene & OpenSSH HPC Sync**: Enforced explicit UTF-8 subprocess decoding across 51 call sites (0 GBK thread warnings), added Linux POSIX `RLIMIT_AS` memory guard, and added `sync_hpc_cluster_ssh` (`push`/`status`/`pull`) to `gromacs-gui-hpc-bundle`.

## [Unreleased]

- **Sprint 1–4 Self-Evolution Hardening (Commits `44b587d`, `263c2d3`, `cb7a0fd`, `5d50258`)**:
  - **Cross-Platform & PySide6 Purity**: Fixed Step 1 default filename off-by-one and Step 5 `protein_ions.gro` default, fixed `AlertLevel.Critical -> AlertLevel.CRITICAL` typo in `resource_monitor.py`, enabled POSIX/Linux `gmx` / `gmx_mpi` selection in `browse_gmx_exe`, added `PATH` fallback & version-badge normalization in `GromacsService`, fixed Linux/macOS CPU/memory detection, removed `PyQt5` from default/dev/test dependency sets, and migrated all 14 remaining legacy `tests/unit/*.py` files to `gui.qt_compat` (**0** bare `PyQt5` imports remaining).
  - **100% EN/ZH i18n Across All 7 Tabs**: Eliminated all 244 English-mode Chinese widget leaks across Part 2–Part 7 (Structure 45, Advanced 22, Trajectory 35, Analysis 118, MM/PBSA 16, Custom Scripts 8) via `source/gui/i18n_bind.py`, preserving internal `QComboBox` item data and dynamic file-dialog localization, backed by `tests/unit/test_sprint3_all_tabs_i18n.py` (13 tests).
  - **Workflow Presets & Pipeline Stepper**: Added 3 Workflow Mode presets (`opv_film`, `solution_md`, `protein_md`) and an interactive 4-stage Pipeline Stepper in `MdTab`, covered by `tests/unit/test_sprint2_i18n_and_workflow.py` (13 tests).
  - **One-Click Built-in Demo 02 (OPV) & Reactive SA Status Banner**: Wired `examples/demos/02_opv_solvent_evap/` directly into `MdTab` (`load_demo02_btn` + `load_builtin_demo02()`) with live import/validation status echo backed by real `import_organic_or_molforge_system` + `validate_gro_structure` + `validate_mdp_parameters` outputs, plus a reactive SA annealing cycle status banner (`sa_status_lbl`), covered by `tests/unit/test_sprint4_opv_demo02_and_sa.py` (12 tests).

---

## [v4.4.5] - 2026-12-27 (4.4 系列封板版：实时同步 3D 视口插件、HPC 可复现作业包、PySide6 兼容与标准打包)

### 外挂式实时同步 3D 视口插件 (`source/plugins/viewport/` · v4.4.4)
- **双轨 3D 渲染与 `molnova.scene.v1` 原生联动**：内置零外部依赖交互式 3D 画布（`NativeQt3DCanvas`，支持正交/透视旋转缩放、晶胞框与离屏快照），并通过 `MolNovaSidecarPlugin` 原生输出 `molnova.scene.v1` 清单驱动外部 `MolNova v4.4+` 伴生 GPU 视口及 600 DPI 透明底 SSAO 出版级渲染。
- **四大科研实时同步场景**：支持 `.ndx` 索引组实时高亮、OPV 溶剂蒸发（SA）空间 `z_top`/`z_bottom` 切割面可视化与滑块↔`MdTab` 删除数双向联动、`mdrun`/SA 运行期 `LiveTrajectoryWatcher` 节流帧同步，以及 `127.0.0.1` 随机端口 + Bearer Token 鉴权 WebSocket/JSONL 本地 IPC 总线。

### 可复现 HPC 作业包导出器 (`source/simulation/hpc_bundle.py` · v4.4.5)
- **前置物理护栏与路径防穿越打包**：一键校验 `.mdp`/`.gro`/SA 参数并递归解析本地 `.itp`（拦截 `..` 越界引用），自动打包输入结构/拓扑、`simulation_manifest.json`、`molnova_scene.v1.json`、`SHA256SUMS.txt` 以及严格 POSIX `LF` 换行的 `submit.slurm`、`submit.pbs` 与 `run_local.sh`（内置 `-cpi` 续跑与 OPV SA 循环）。

### 架构解耦、PySide6 双栈兼容与标准命名空间打包 (v4.4.2 – v4.4.3)
- **标准 `gromacs_gui` Wheel 命名空间与 CLI**：消除 `site-packages` 顶级目录污染，提供 `gromacs-gui`、`gromacs-gui-validate` 与 `gromacs-gui-hpc-bundle` 三个命令行入口；隔离 `pytest` 临时配置文件并清除全部零引用历史脚本与硬编码路径。
- **`qt_compat` 双栈运行时与巨石文件拆解**：支持 `PySide6`（LGPL-3.0）与 `PyQt5` 自动适配，并将 `md_tab.py`、`analysis_tab.py`、`main_window.py`、`mdp_editor.py`、`system_maintenance_service.py` 全部拆解为高内聚子模块（全库单文件 `< 990` 行）。

---

## [v4.4.1] - 2026-12-22 (WaveCraft 生态规范升级、安全加固与真实 GROMACS 2026.3 回归版)

### 安全加固与静默错误修复 (Security & Correctness)
- **消除 `shell=True` 与路径穿越**：`analysis_tab.py`（能量分解）与 `trajectory_tab.py`（轨迹预处理）改用参数列表 + `stdin` 传递；新增 [`source/core/io_safety.py`](source/core/io_safety.py) 提供 `safe_extract_zip()`（防 Zip Slip、符号链接、绝对路径与 NUL）、`resolve_within_dir()`（防 `..` 与 NTFS junction 逃逸）、`validate_gmx_executable_path()`、`validate_update_url()`（`https://` + SSRF/重定向 IP 拦截 Fail-Closed）、`sanitize_filename()` 与 `calc_file_sha256()`（流式分块）。
- **修复批量分析与片段 RDF 静默丢任务**：合并为单一串行命令队列提交，避免并发锁丢弃第 2 项起任务。
- **修复 `validate_md_log()` 误报 `epsilon-rf = inf`**：通过真实 GROMACS 2026.3 端到端回归捕获并修复，避免默认输入参数被误判为 `LOG_NON_FINITE_VALUE`（`BLOCKED`）。
- **WSL2 与跨平台加固**：双引号包裹 `"$PATH"`，新增 `_run_wsl_script`（`bash -s` stdin），超时统一调用 `kill_process_tree()`；新增统一 `decode_text_bytes()`（UTF-16LE/BE → UTF-8 BOM → UTF-8 → GBK）；`detect_total_memory_gb()` 改用 `psutil` / `/proc/meminfo`；单 rank 下不再强制添加 `-dlb yes`。

### UI/UX 与出版级出图 (UI/UX & Publication Plotting)
- **9 套深浅色主题与字号缩放**：扩展至 9 套（新增 `emerald`、`amber`、`obsidian`、`glacier`），支持 `12–26px` 等比缩放与 8 套字体预设。
- **可调节布局与长任务反馈**：持久化 `QSplitter` 尺寸，移除 `simulation_monitor` / `analysis_tab` 死最大高度与 `app.py` 死弹窗尺寸；新增单行默认折叠 [`CapabilityNotice`](source/gui/widgets/capability_notice.py)；接入 `progress_signal` 与每秒阶段/耗时心跳。
- **出版级绘图升级**：新增 `transparent_black` 与 `dark_slide` 预设、成对 `invert_x` / `invert_y` 反轴开关，以及 `export_xvg_data_table()`（CSV / LaTeX / JSON，保留 `sign(λ₂)ρ` 等物理符号大小写）；修复 `docs/index.html` 的 `-webkit-font-smoothing: auto`。

### 工程卫生、CI 与真实回归 (CI, Packaging & Parity)
- **参数化活跃编译脚本**：`build_scripts/build_sm120_final.bat`、`build_avx512_plumed.bat`、`build_avx512_plumed_sm120.bat` 移除硬编码盘符路径，纯 ASCII + CRLF。
- **三平台 CI 与启动器**：`.github/workflows/ci.yml` 新增 `macos-latest` 与 `node --check npm/bin/gromacs-gui.js`；`launch_gromacs_gui.bat` 移除 `chcp 65001` 并附静默 `launch_gromacs_gui.vbs`。
- **真实 GROMACS 回归与红队 QA**：新增 [`tests/scientific_validation/test_real_gromacs_parity.py`](tests/scientific_validation/test_real_gromacs_parity.py) 与 [`docs/VALIDATION.md`](docs/VALIDATION.md)；14/14 红队 + E2E 检查全部通过。

### 许可证规范化 (License Standardization)
- **统一规范化为标准 MIT License**：将根目录 [`LICENSE`](LICENSE)、[`pyproject.toml`](pyproject.toml)、[`version.config`](version.config)、启动声明弹窗 [`source/gui/app.py`](source/gui/app.py)、[`README.md`](README.md) 与 [`README_ZH.md`](README_ZH.md) 全部对齐为 OSI 标准 **MIT License**（与 [`CITATION.cff`](CITATION.cff) 保持一致，解决 GitHub `Other` 协议识别异常），并补充 GROMACS（LGPL-2.1+ 外部调用）与 PyQt5（便携二进制包遵循 GPL-3.0）第三方开源合规说明。

---

## [v4.4.0] - 2026-12-05 (仓库收口、可复现 OPV 工作流与文档国际化正式版)

### 仓库卫生与版本治理 (Repo Hygiene & Consolidation)
- **消除路径硬编码与清理追踪残留**：将历史临时目录 `scratch/` 移出 Git 索引（保留本地文件），强化 `.gitignore`（屏蔽临时目录与凭证模式），并清除 `source/` 与 `tests/` 中全部本机硬编码路径，改为环境变量（`GMX_EXE` / `GMX_ROOT_DIR` / `GMX_CALC_REF_DIR`）+ `PATH` + 相对目录自动探测。
- **版本号与启动入口统一**：全面对齐 `version.config`、`pyproject.toml`、`README.md`、`README_ZH.md` 至正式版 **`v4.4.0`**；新增跨机器英文启动脚本 [launch_gromacs_gui.bat](launch_gromacs_gui.bat) 并保留 [启动GROMACS_GUI_v4.bat](启动GROMACS_GUI_v4.bat) 作为兼容包装入口。
- **工程打包与 CI 加固**：将平铺依赖升级为规范 PEP 621 `pyproject.toml`（区分核心运行依赖与 `[test]`/`[dev]`/`[build]` 可选依赖），CI 接入 `ruff check` 与双平台 `pytest tests/unit`。

### 科研可复现性与环境诊断 (Pre-run Validation & Env Diagnostics)
- **前置 MDP 与 SA 蒸发物理校验 (`source/simulation/validation.py`)**：新增 `validate_mdp_parameters()` 与 `validate_sa_cycle_params()`，运行前自动拦截非法截断、Verlet `rlist` 过小、`dt > 1 fs` 缺失键约束、有控压无控温、`tc-grps` 数量不匹配、SA 过量删溶剂与非单调退火曲线，并在 MDP 编辑器保存时给出校验警示。
- **可复现模拟方案清单 (`simulation_manifest.json`)**：新增 `build_simulation_protocol_manifest()` 与 `write_simulation_protocol_manifest()`，记录 `.mdp`/`.top`/`.gro` SHA-256 摘要、GROMACS 版本/SIMD/GPU 元数据、工作流参数及既有 `maxwarn_overrides`。
- **跨平台 GROMACS 自动探测与诊断 (`source/core/env_diagnostics.py`)**：统一支持 Windows、原生 Linux 标准路径与 WSL2 自动扫描、版本打分推荐与可读诊断报告生成。

### 科研级绘图、字体标准化与多主题视觉系统 (Publication Plotting & 5-Theme UI)
- **期刊级科研绘图引擎 (`source/simulation/scientific_plotting.py`)**：内置 **OPV 二元体系**、**OPV 三元体系**、**Nature (NPG)**、**Adv. Mater.**、**JACS / ACS**、**Science (AAAS)** 六套出版配色与 **Origin 四轴内刻度 (`origin_box`)** / **Nature 开放轴 (`nature_open`)** 排版规范，默认去除干扰虚线网格与图例边框，采用 **Arial + 微软雅黑** 字体栈，支持最高 1200 DPI PNG 与矢量 **PDF / SVG** 同步导出。
- **UI 字体与 5 套完整配色方案 (`source/gui/themes/theme_tokens.py`)**：全界面采用 **Arial + Microsoft YaHei UI** 中英文混排，内置 `dark`（深海石板）、`light`（科学晨光）、`nord`（北欧极夜）、`midnight`（午夜炭蓝）、`ivory`（象牙论文纸）5 套完整 QSS 主题，并在「更多 ▾ → 🎨 界面配色方案」提供菜单快速切换，保留顶栏明/暗主开关极性记忆。

### 文档国际化与真实视觉资产 (Documentation & Real Assets)
- 主 [`README.md`](README.md) 升级为面向国际用户的英文科研文档，保留完整中文文档 [`README_ZH.md`](README_ZH.md)，并在 `docs/images/` 补充实测 PyQt5 界面与 GROMACS 真实分析图表。

---

## [v4.4.0-pyqt5-archive] - 2026-11-18 (PyQt5 架构收尾与归档里程碑)

> 本里程碑标志着 PyQt5 桌面端实现阶段正式归档，为下一代全新底层语言与现代化 UI/UX 重构提供经过全面验证的功能基线与迁移规范。

### 许可证与治理 (Licensing & Governance)
- **统一非商业科研授权协议 (`Non-Commercial-1.0`)**：将 [LICENSE](LICENSE)、[version.config](version.config)、[pyproject.toml](pyproject.toml)、[source/gui/app.py](source/gui/app.py)、[README.md](README.md) 与 [README_EN.md](README_EN.md) 统一为《GROMACS-GUI 非商业科研与个人使用许可协议 v1.0》，解除 Gate 8 发布门禁阻断。

### 科研计算安全与 WSL 治理 (Scientific Safety & WSL Hardening)
- **`grompp -maxwarn` 默认零放行策略**：将 [source/simulation/md_runner.py](source/simulation/md_runner.py) 的 `DEFAULT_MAXWARN` 收紧为 `0`；在 [source/simulation/validation.py](source/simulation/validation.py) 新增 `extract_grompp_warnings()` 与 `record_maxwarn_override_manifest()`，在 [source/gui/tabs/md_tab.py](source/gui/tabs/md_tab.py) 接入 `md_maxwarn`（默认 `0`）与确认弹窗，放行 `> 0` 时展示警告原文、强制要求填写理由并留痕至工作目录 `simulation_manifest.json`。
- **WSL 服务层去硬编码与安全转义**：重构 [source/core/wsl_gromacs_service.py](source/core/wsl_gromacs_service.py) 与 [source/core/wsl_update_manager.py](source/core/wsl_update_manager.py)，移除个人机器路径硬编码，支持环境变量与 `configure()` 参数化配置、全盘符路径转换与 `shlex.quote` 参数转义。

### 架构服务化拆分与归档文档 (Service Extraction & Rewrite Blueprint)
- **主窗口服务化精简**：新增 `source/gui/services/`（`NavigationService`、`TaskCoordinator`、`ConfigStateService`、`SystemMaintenanceService`），将 [source/gui/main_window.py](source/gui/main_window.py) 从 3,336 行进一步精简至 **1,109 行**（较最初 7,445 行累计精简 **85.1%**）。
- **新增归档与下一代重构蓝图**：新增 [docs/archive/PYQT5_V4_FEATURE_INVENTORY.md](docs/archive/PYQT5_V4_FEATURE_INVENTORY.md) 与 [docs/archive/NEXTGEN_REWRITE_BLUEPRINT.md](docs/archive/NEXTGEN_REWRITE_BLUEPRINT.md)。

---

## [v4.4.0-rc.1] - 2026-11-12 (Release Candidate)

### 架构与模块化 (Architecture)
- **七大功能页面全面组件化**：完成 Part 1 (`MdTab`)、Part 2 (`StructureTab`)、Part 3 (`AdvancedTab`)、Part 4 (`TrajectoryTab`)、Part 5 (`AnalysisTab`)、Part 6 (`MmpbsaTab`)、Part 7 (`ScriptTab`) 从巨石单体 `main_window.py` 的全面剥离（`main_window.py` 由 7,445 行精简 57% 至纯外壳装配调度层）。
- **任务生命周期精准化 (`GromacsWorker`)**：严格区分任务 `success` / `stopped`（用户主动中止）/ `failed`（非零退出）/ `unknown`（退出码缺失），并在窗口关闭 `closeEvent` 优雅释放运行中后台线程。

### UI / UX 与国际化 (Design System & i18n)
- **落地完整 Design System (`source/gui/themes/theme_tokens.py`)**：建立 Slate 深/浅色专业科研配色与语义属性选择器，全面移除各 Tab 内硬编码的彩虹高饱和按钮与深色底低对比度文本。
- **双层非重叠响应式顶栏**：重构 `topHeaderBar` 与独立全宽 `workdirBar`、双行紧凑硬件配置抽屉 `sysConfigDrawer` 及加宽左导航栏，在 `880×620` 至 `1920×1080` 及 `100%–200%` DPI 下实现几何零重叠。
- **中英文国际化 (`source/gui/i18n.py`)**：支持界面一键实时切换 `中文 / EN`，并将计算逻辑与 ComboBox 显示文案完全解耦，保证切换语言后生成的 GROMACS 命令 100% 一致，且全面兼容旧版 V1.0 中文配置 JSON。

### 科研计算可靠性 (Scientific Reliability)
- **Issue #2 安全治理 (`source/simulation/validation.py`, `md_runner.py`, `embedded_scripts.py`)**：
  - 将盲目的 `-maxwarn 200` 收敛为受控策略 `SA_SAFE_MAXWARN = 5` 与 `validate_maxwarn` 边界校验；
  - 新增 `validate_gro_structure()` 与 `validate_md_log()` 后置物理自检（检测 `NaN/Inf`、盒子塌陷、LINCS/SETTLE 爆炸，且显式豁免正常 NPT 瞬时压力波动）；
  - 为溶剂删除新增物理空间 Z 轴排序模式 (`z_top` / `z_bottom`)，同时 100% 保留原有 `bottom`/`top` GRO 顺序兼容行为。
- **Issue #5 MMPBSA 全功能增强 (`source/simulation/analysis.py`, `mmpbsa_tab.py`)**：
  - 实现 `convert_ps_to_mmpbsa_frames()` 时间到 1-based 帧索引严谨换算；
  - 新增 `parse_ndx_groups()` 真实读取 `.ndx` 组号消除 `-cg 1 13` 硬编码；
  - 自动生成 `mmpbsa.in` 并接入 MPI 并行 (`mpirun -np`)、图表导出规格及外部 `gmx_MMPBSA` 环境前置检测。

### 质量工程与 Windows 打包 (Quality & Packaging)
- **跨平台 CI 矩阵**：`.github/workflows/ci.yml` 扩展为 `ubuntu-latest` + `windows-latest` × Python `3.11 / 3.12` 四路矩阵，全部 **198 passed, 6 skipped**。
- **修复 Windows 冻结打包版启动崩溃**：解决 `py-cpuinfo` 在 PyInstaller 冻结态下子进程死锁与 Windows GBK 控制台日志输出 Emoji 引发的 `UnicodeEncodeError`，新增 `--smoke-test` 启动验证与 `build_windows_portable.py` 自动化构建流水线。

---

## [v4.3.0] - 2026-07-16
- 修复 GPU 检测崩溃、无 GPU 兼容模式与程序图标重设计。

## [v4.2.0] - 2026-07-09
- 修复溶剂蒸发循环结构继承、UI 布局与断点续跑校验。

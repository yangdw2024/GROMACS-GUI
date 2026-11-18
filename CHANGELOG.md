# 更新日志 (CHANGELOG)

所有版本的重要架构演进、科研可靠性修复与工程变更均记录于本文件。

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

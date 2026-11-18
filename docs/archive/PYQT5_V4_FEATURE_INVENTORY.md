# GROMACS-GUI PyQt5 v4.4.0 全量功能保真清单与业务规则手册

> **用途**：本文件作为 PyQt5 版本的最终功能资产归档，完整记录现有系统已实现的全部功能模块、GROMACS 命令映射、参数契约、状态机与科研安全不变量。下一代底层重构必须保证本清单中所有能力的 **100% 功能保真（Feature Parity）**。

---

## 一、应用外壳与系统级基础设施

| 能力域 | 现有实现位置 | 核心能力与业务规则 |
|---|---|---|
| **启动引导与单实例锁** | `source/gui/app.py` | 只读安装目录自动回退至 `%LOCALAPPDATA%\GROMACS-GUI` / `~/.gromacs_gui`；`msvcrt`/`fcntl` 单实例文件锁；全局 `sys.excepthook` 崩溃日志；`--smoke-test` 无头启动校验；启动使用协议确认 (`license_accepted`) |
| **双布局与响应式顶栏** | `source/gui/services/navigation_service.py` | 现代化工作台（左导航 + 底部可折叠终端）与经典双栏布局一键切换；顶栏自适应宽度 (`<1180px` 自动收纳低频工具至“更多”菜单，`<960px` 紧凑徽标)；`880×620` ~ `1920×1080` 及高 DPI 下零重叠 |
| **主题与 Design System** | `source/gui/themes/theme_tokens.py` | 深色 / 浅色 Slate 专业科研配色 Token；语义化 `role` 选择器 (`phaseGroup`, `toolCard`, `primaryRun`, `dangerStop`, `actionBtn`, `secondaryTool`, `envBadge`, `gpuBadge`)；DPI 缩放 QSS |
| **中英文实时切换 (i18n)** | `source/gui/i18n.py` | `zh` / `en` 无重启级联翻译；表单输入值 100% 保留；**科学计算命令语言无关性**（ComboBox 显示文本不参与命令构建，仅通过 `itemData` 或稳定枚举识别） |
| **硬件与版本管理** | `source/core/version_manager.py`, `resource_monitor.py`, `system_maintenance_service.py` | CPU 核心/SIMD 指令集（AVX-512/AVX2/SSE4.2）、内存、NVIDIA GPU/CUDA 探测；GROMACS 多版本扫描、6 级有效性校验、PLUMED 库完整性校验、MD5 哈希去重、最优版本自动优选、版本 ZIP 导入/导出/清理；5 步 GPU 加速诊断 |
| **异步执行与内存限制** | `source/gui/workers/gromacs_worker.py`, `task_coordinator.py` | `QThread` 串行执行命令链；支持 `stdin_input` 交互式管道注入；Windows `JobObject` 进程级物理内存硬限制；区分 `success` / `stopped` / `failed` / `unknown` 四态；优雅 `terminate()` 保留 `.cpt` 检查点 |
| **配置持久化与日志** | `source/core/config_manager.py`, `logger.py`, `config_state_service.py` | 应用级持久化配置；工作区 V1.0 JSON 参数快照完整保存与加载（向后兼容旧版中文配置）；分级日志、日志导出、过期日志与缓存清理 |
| **WSL2 适配层** | `source/core/wsl_gromacs_service.py`, `wsl_update_manager.py` | 环境变量与 `configure()` 参数化（`GMX_WSL_DISTRO`/`GMX_WSL_ROOT`/`GMX_WSL_ENV_SCRIPT`）；任意 Windows 盘符 `/mnt/<drive>/` 转换；`shlex.quote` 安全转义 |

---

## 二、七大核心功能模块全量清单

### Part 1 · 基础与全流程 MD 模拟 (`source/gui/tabs/md_tab.py`, `simulation/md_runner.py`, `simulation/mdp_builder.py`)
1. **全局模拟参数**：
   - 力场（19 种，含 `amber03`~`amber19sb`、`charmm27`、`gromos43a1`~`54a7`、`oplsaa`、`gaff`/`gaff2`）
   - 水模型（`spc`, `spce`, `tip3p`, `tip4p`, `tip4pew`, `tip5p`, `opc`, `opc3`）
   - 盒子类型（`cubic`, `triclinic`, `dodecahedron`, `octahedron`, `rectangular`）及尺寸模式（按边距 `-d` / 按盒子边长 `-box` + 三斜夹角 `α/β/γ` + `-princ` 主惯性轴对齐）
   - 离子浓度 (M)、温度 (K)、压力 (bar)、积分步长 `dt` (ps)、总步数 `nsteps`、计算引擎 (`auto`/`gpu`/`cpu`)、线程数 `-nt`、告警放行 `-maxwarn`（默认 `0`，硬上限 `10`）
   - 已有拓扑复用开关（`use_existing_top`）与跳过控制（`skip_editconf`, `skip_solvate`, `skip_genion`）
2. **标准 12 步工作流与一键全自动流 (`build_full_md_pipeline`)**：
   - Step 1 `pdb2gmx` → Step 2 `editconf` → Step 3 `solvate` → Step 4 `grompp` + `genion` → Step 5/6 EM (`grompp` + `mdrun -v`) → Step 7/8 NVT → Step 9/10 NPT → Step 11/12 生产 MD
   - 每步支持自定义输出前缀 (`-deffnm`)、`.cpt` 断点续跑 (`-cpi ... -append`)、重复 `.tpr.tpr` 扩展名自动修正、一键生成简化/完整 MDP 模板及唤起高级 MDP 编辑器。
3. **第五阶段 · SA 溶剂/添加剂蒸发闭环 (`build_evap_loop_commands`, `embedded_scripts.py`)**：
   - **分批蒸发模式 (`solvent`)**：每轮自动调用 `delete_solvent.py` → `grompp`（先写入 `{prefix}_{N}_pending.top`）→ `mdrun` → 成功后提交 `pending.top` 至 `work_top`，并把本轮末帧 `{prefix}_{N}.gro` 继承至 `work_gro` 供下一轮使用。
   - **删除策略区分**：严格区分旧版 GRO 文件记录顺序 (`bottom`/`top`) 与物理空间分子质心 Z 坐标排序 (`z_top`/`z_bottom`)。
   - **断点续跑与严格校验**：`detect_existing_loops` 严格校验 `{prefix}_{N}.gro` 行宽与原子数、配对 `{prefix}_{N}.top` 及无残留 `pending.top`；支持同轮 `.cpt` 中断恢复（校验 `TPR`/`CPT`/`pending_top` 分子数守恒 `base - delete_num`，禁止跨轮复用旧 `.cpt`）。
   - **一次性删除全部添加剂模式 (`additive`)**。
4. **第六阶段 · 退火模拟 (`build_annealing_mdp`, `build_annealing_commands`)**：
   - 可编辑时间-温度曲线表格（校验点数 `>= 2`、时间严格递增），支持 `single` / `periodic` 退火模式，自动换算 `nsteps` 生成 `.mdp` 并执行 `grompp + mdrun`。

### Part 2 · 结构处理工具 (`source/gui/tabs/structure_tab.py`, `simulation/analysis.py`)
- `editconf`（结构编辑/盒子定义）、`pdb2gmx`（生成拓扑）、`genconf`（晶胞/体系复制扩展）、`gmx hbond`、`gmx rms`、`gmx sasa`、`gmx make_ndx`、`gmx rmsf`、`gmx rdf`、`gmx mindist`、`gmx genrestr`（位置限制生成）、`gmx check`、`gmx dump`。

### Part 3 · 高级增强采样 (`source/gui/tabs/advanced_tab.py`, `simulation/mdp_builder.py`)
- **伞形采样 (Umbrella Sampling)**：批量生成牵引/伞形采样 MDP 配置（牵引坐标、参考组、拉扯组、力常数、起止距离、窗口数）。
- **WHAM 自由能分析**：调用 `gmx wham` 计算 PMF 自由能曲线。
- **元动力学 (Metadynamics)**：生成 `plumed.dat`（`biasfactor`、`height`、`sigma`）并调用 `mdrun -plumed` 执行。
- **自适应偏置力 (ABF)**：生成 ABF PLUMED 输入文件（`min`、`max`、`nbins`）。

### Part 4 · 轨迹预处理与工具 (`source/gui/tabs/trajectory_tab.py`, `simulation/analysis.py`)
- **五步标准预处理流水线 (`build_preprocessing_commands`)**：PBC 修复 (`-pbc mol/whole/nojump`) → 体系居中 (`-center`) → 平动/转动拟合 (`-fit rot+trans`) → 平衡段截取 (`-b`/`-e`) → 降采样 (`-dt`)。
- **独立轨迹工具**：`trjconv`、`trjcat`、`trjorder`、`trjreshape`、`trjreduce`、`trjcluster`、`trjstrip`。

### Part 5 · 结果分析与科研绘图 (`source/gui/tabs/analysis_tab.py`, `simulation/analysis.py`)
- **19 种 GROMACS 分析工具**：`energy`、`density`、`msd`、`rms`、`rmsf`、`gyrate`、`distance`、`angle`、`pairdist`、`hbond`、`rdf`、`sasa`、`saltbr`、`do_dssp`、`covar`、`eigenvalue`、`principal`、`trajectory`、`cluster`（均支持起止时间 `-b`/`-e`、步长 `-dt`、自定义 `.ndx` 与自动 `stdin` 组别选择）。
- **特色科研辅助功能**：
  - 轨迹文件检查 (`gmx check`) 与工作区核心文件状态自检；
  - **片段索引生成器 (`generate_fragment_ndx`)** + **批量片段 RDF 分析 (`run_fragment_rdf_batch`)**；
  - **能量分解分析 (`run_energy_decomposition`)**；
  - **多体系批量处理 (`run_batch_processing`)**；
  - **XVG 结果自动科研绘图 (`generate_plot`)**：基于 `matplotlib` 离屏渲染，支持自定义标题、坐标轴标签、DPI 与高分辨率图片导出。

### Part 6 · MMPBSA 结合自由能计算 (`source/gui/tabs/mmpbsa_tab.py`, `simulation/analysis.py`)
- 物理时间 (ps) 按 `traj_dt_ps` 换算为 `gmx_MMPBSA` 1-based 帧索引 (`convert_ps_to_mmpbsa_frames`)。
- 扫描 `.ndx` 自动提取组号与组名 (`parse_ndx_groups`)，消除硬编码组号。
- 自动生成 `mmpbsa.in` (`build_mmpbsa_input_file`)、支持 `mpirun -np` 并行、图片尺寸/格式设置与外部 `gmx_MMPBSA` 环境前置检测 (`detect_gmx_mmpbsa_runner`)。

### Part 7 · 自定义脚本工作台 (`source/gui/tabs/script_tab.py`, `script_templates.py`, `custom_template.py`)
- 支持 PowerShell (`.ps1`)、Windows Batch (`.bat`)、Linux/WSL Shell (`.sh`) 编辑、保存、加载与执行，自动注入 `GMX` 环境变量。
- 内置标准流程模板（标准 MD、SA 分批蒸发、添加剂去除、退火、独立平衡/生产流程）及用户自定义模板管理对话框。

---

## 三、辅助弹窗与科研安全闭环

1. **MDP 可视化编辑器 (`source/gui/dialogs/mdp_editor.py`)**：9 个参数分类子标签页，支持常见模拟预设模板加载、实时文本预览与文件读写。
2. **实时监控面板 (`source/gui/dialogs/simulation_monitor.py`, `widgets/curve_widget.py`, `workers/data_extractor.py`)**：后台提取 `md.edr` / `.log` 温度、压力、能量、密度数据并实时绘制动态曲线。
3. **智能错误诊断器 (`source/gui/dialogs/error_diagnosis.py`)**：对 GROMACS 常见报错进行模式匹配，提供中文原因分析与修复建议。
4. **科研安全门禁与后置校验 (`source/simulation/validation.py`)**：
   - `grompp -maxwarn` 默认 `0`，放行 `> 0` 必须展示 `extract_grompp_warnings()` 提取的警告原文、用户填写确认理由并记录至 `simulation_manifest.json`；
   - 运行后自动执行 `validate_gro_structure()` 与 `validate_md_log()`，拦截 `NaN/Inf`、盒子塌陷、LINCS/SETTLE 崩溃、GRO 原子数不匹配，同时豁免正常 NPT 凝聚相瞬时压力波动。

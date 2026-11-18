# 下一代 GROMACS-GUI 底层重构架构与现代化 UI/UX 设计蓝图

> **背景**：PyQt5 v4.4.0 已作为初代原型与工程化基线完成归档（参见 [PYQT5_V4_FEATURE_INVENTORY.md](PYQT5_V4_FEATURE_INVENTORY.md)）。下一代重构目标是从底层语言、核心框架与界面交互全面重设计，打造科研级 **最强现代化 UI/UX**，并 100% 保留原有全流程科研能力。

---

## 一、底层技术栈选型评估与推荐

### 候选方案对比

| 维度 | **方案 A（推荐）：Tauri 2 (Rust Core) + React 19 / TypeScript** | **方案 B：C++20 + Qt 6 (QML / Quick Controls)** | **方案 C：Tauri 2 + Python Scientific Sidecar** |
|---|---|---|---|
| **包体积与启动速度** | **极佳**（安装包 ~15–25 MB，冷启动 < 0.5 s，无 Python 运行时打包死锁） | 良好（~40–70 MB，原生编译启动快） | 较重（仍需打包 Python 科学栈 ~150+ MB） |
| **UI/UX 表现力** | **顶级**：Tailwind CSS / Radix / Framer Motion 动画、Command Palette (`Ctrl+K`)、自定义工作流画布、高 DPI 原生渲染 | 良好：QML 动画流畅，但复杂富交互组件（DAG 画布、现代表格/表单）生态弱于 Web | **顶级**（同方案 A 前端） |
| **3D 分子/盒子预览** | **直接复用 Mol\* (Molstar) / 3Dmol.js WebGL 引擎**，零成本实现 PDB/GRO/轨迹与 Z 轴切割平面实时渲染 | 需自行封装 OpenGL/Vulkan 分子渲染器，工作量极大 | 同方案 A（直接复用 Mol\*） |
| **科研数据流与性能** | Rust 原生流式解析 GB 级 `.gro` / `.xtc` / `.edr` / `.xvg`（零 GC 停顿、多线程 `rayon`），**uPlot / ECharts** 百万点毫秒渲染 | C++ 原生性能极强，可直接链接 `libgromacs` 或 `xdrfile` | Python 解析大文件较慢且受 GIL 限制 |
| **系统安全与跨平台** | Rust 内存安全 + 强类型 IPC（`tauri-specta` 自动生成 TS 类型）；Windows / Linux / macOS 原生一体 | 跨平台成熟，但需管理 CMake + vcpkg/Conan 编译链 | 需同时维护 Rust + Python 两套构建 |

### 推荐结论
推荐采用 **方案 A：Rust (Tauri 2) + TypeScript / React 19** 作为下一代主技术栈；若需要调用纯 Python 生态（如 `gmx_MMPBSA` 或用户自定义 Python 分析脚本），由 Rust 进程调度层将其作为**外部可插拔工具链（External Toolchain Provider）**调用，而不再将应用本体绑定在 Python 运行时中。

---

## 二、全新底层代码框架设计（五层领域驱动架构）

```text
┌───────────────────────────────────────────────────────────────────────────┐
│  Layer 5: Modern UI Shell (React 19 + TypeScript + Tailwind + Mol* + ECharts) │
│  - 工作区视图 / 3D 分子与盒子视口 / DAG 流水线画布 / 全局命令面板 (Ctrl+K)  │
└────────────────────────────────────┬──────────────────────────────────────┘
                                     │ Strongly-Typed IPC (JSON-RPC / Tauri Commands + Event Stream)
┌────────────────────────────────────▼──────────────────────────────────────┐
│  Layer 4: Application & Workflow Engine (Rust)                            │
│  - Project Workspace (project.gmxstudio.toml)                             │
│  - DAG Pipeline Scheduler (依赖拓扑、断点状态机、Dry-Run 预览)            │
│  - Simulation Manifest Ledger (不可变审计账本: 命令、哈希、-maxwarn 理由)  │
└────────────────────────────────────┬──────────────────────────────────────┘
                                     │ Domain Ports (Traits)
┌────────────────────────────────────▼──────────────────────────────────────┐
│  Layer 3: Scientific Domain Core (Pure Rust, Zero UI Dependencies)        │
│  - File Parsers & Validators: GRO/PDB/TOP/NDX/MDP/XVG/EDR 流式解析与校验    │
│  - Command & Input Builders: MD 12步、SA 蒸发、退火、PLUMED、MMPBSA、分析  │
│  - Physical Sanity Guard: NaN/Inf、盒子坍塌、原子/分子守恒、NPT 压力豁免   │
└────────────────────────────────────┬──────────────────────────────────────┘
                                     │ Execution Adapter Trait
┌────────────────────────────────────▼──────────────────────────────────────┐
│  Layer 2: Execution & Runtime Infrastructure (Rust Async / Tokio)         │
│  - ExecutionTarget 统一抽象:                                              │
│      [LocalWindows] | [LocalLinux] | [WSL2 (参数化+安全转义)] | [SSH/SLURM]│
│  - Process Supervisor: PTY/Pipe 流式日志、JobObject/cgroups 内存限制、优雅终止 │
│  - Binary & Hardware Discovery: GMX 版本探测、SIMD/CUDA/PLUMED 校验        │
└───────────────────────────────────────────────────────────────────────────┘
```

### 关键架构设计原则
1. **彻底消除字符串命令拼接**：所有 `ExecutionTarget` 均接收结构化 `CommandSpec { program, args: Vec<String>, cwd, env, stdin }`；WSL2 适配器在进入 `bash -c` 前强制经过参数级 POSIX 单引号转义与控制字符校验。
2. **单一事实来源（SSOT）的工程项目文件**：每个模拟目录维护一份版本化的 `simulation_manifest.json` + `workflow.toml`，记录：
   - 每一步的输入文件 SHA256、输出文件 SHA256、GROMACS 版本、实际执行命令；
   - `grompp` 编译警告原文与用户确认放行 `-maxwarn > 0` 的理由；
   - SA 溶剂蒸发每一轮的分子数递减账本（杜绝跨轮 `.cpt` 误用与拓扑不同步）。
3. **非阻塞实时遥测（Telemetry Stream）**：进程输出与 `.log`/`.edr`/`.xvg` 增量解析通过独立 Tokio 任务推送给前端，彻底告别 PyQt 时代的定时器轮询与主线程卡顿。

---

## 三、现代化最强 UI/UX 设计体系

### 1. 空间布局重构：三区自适应科学工作台
摒弃传统桌面软件“长表单无尽滚动 + 按钮堆叠”的交互，采用现代 IDE/科研工作台的三区布局：
- **左侧栏（Project & Workflow Rail，可折叠）**：
  - 项目工作区文件树（直观标出 `.gro` / `.top` / `.mdp` / `.tpr` / `.cpt` / `.xtc` 的就绪状态与校验徽章）；
  - 七大核心工作区导航（保持与旧版 Part 1~7 语义一致，但以任务流组织）。
- **中央主工作区（Multi-Mode Canvas）**：
  - **模式 1：DAG 流程画布 / 分步卡片视图**（用于 MD 12 步、SA 蒸发闭环、轨迹预处理五步流水线，直观看到每步依赖、已跳过状态与断点恢复点）；
  - **模式 2：嵌入式 3D 分子与盒子视口（Mol\* WebGL）**（实时预览 `editconf` 盒子大小/形状、查看 SA 蒸发 `z_top`/`z_bottom` 空间切割平面，所见即所得）；
  - **模式 3：交互式科研出图画布**（实时渲染热力学监控曲线与分析 `.xvg` 结果，支持缩放、峰值标注、多曲线对比及 SVG/PNG/PDF 高分导出）。
- **右侧上下文检查器（Inspector Drawer）**：动态展示当前选中步骤/工具的表单参数、MDP 实时差异对比（Diff）与物理参数边界提示。
- **底部可停靠抽屉（Terminal & Telemetry Dock）**：分级高亮终端 + 实时进度/剩余时间估算（ns/day）+ 一键错误诊断卡片 + 即将执行的 **Dry-Run 命令行实时预览**。

### 2. 核心 UX 体验跃迁
1. **全局命令面板 (`Ctrl+K` / `Cmd+K`)**：一键跳转任意分析工具（如 `rdf`、`rmsd`、`trjconv`、`mmpbsa`）、切换中英文、切换深浅主题、快速打开 MDP 参数搜索。
2. **安全确认弹窗体验升级**：当 `grompp` 触发警告拦截（默认 `-maxwarn 0`）时，弹窗内直接以结构化卡片高亮展示每条警告的**文件路径、行号、物理含义与常见修复建议**，并提供“去修改 MDP/拓扑”或“填写确认理由并记录至模拟清单”两个清晰路径。
3. **GUI 与 CLI 双向同步**：任何参数表单修改都会实时渲染出等价的跨平台 CLI 脚本（PowerShell / Bash），支持一键复制或导出到 Part 7 脚本工作台批处理复用。
4. **双主题与无障碍**：延续并升级 Slate Dark / Slate Light 高对比度科研配色，采用等宽数字 (`tabular-nums`) 显示坐标、能量与帧索引，全面支持 `zh-CN` / `en-US` 实时切换。

---

## 四、PyQt5 v4.4.0 → 下一代功能映射总表（100% 能力保留）

| PyQt5 原模块 | 下一代工作区落点 | 体验增强要点 |
|---|---|---|
| **Part 1: MD 模拟 + SA 蒸发 + 退火** | **Simulation Pipeline Studio** | 12 步可视化 DAG + 一键运行 + SA 轮次进度条/分子数守恒账本 + 3D 盒子/Z 轴蒸发平面预览 + 退火曲线拖拽编辑器 |
| **Part 2: 结构处理 (13 工具)** | **Structure Prep & Inspector** | `pdb2gmx`/`editconf`/`make_ndx`/`genrestr` 等全部保留；集成 3D 结构预览与 `.ndx` 原子组高亮 |
| **Part 3: 高级采样 (Umbrella/WHAM/Meta/ABF)** | **Enhanced Sampling Lab** | 伞形采样窗口矩阵预览 + PLUMED CV 脚本实时语法高亮与校验 |
| **Part 4: 轨迹处理 (5 步流水线 + 7 工具)** | **Trajectory Studio** | 五步 PBC/居中/拟合流水线可视化链路 + 帧范围滑块截取 |
| **Part 5: 结果分析 (19 工具 + 片段 RDF + 绘图)** | **Analysis & Plotting Lab** | 19 种分析工具面板 + 片段索引表格编辑器 + 交互式多图叠加绘图器 + 多体系批处理队列 |
| **Part 6: MMPBSA** | **Free Energy (MMPBSA) Workspace** | 保留 `ps → 1-based 帧` 精确换算、`.ndx` 组别下拉选择、`mmpbsa.in` 实时预览与环境前置诊断 |
| **Part 7: 自定义脚本** | **Automation & Script Runner** | Monaco Editor（语法高亮/补全）+ 一键从任意 GUI 操作导入等价脚本 + 模板库管理 |
| **MDP 编辑器 / 实时监控 / 错误诊断 / 版本管理** | **内嵌面板与系统中心** | MDP Diff 编辑器、实时 `.edr`/`.log` 遥测图表、结构化错误修复向导、多环境 ExecutionTarget 管理器 |

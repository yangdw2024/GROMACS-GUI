# GROMACS-GUI 完整用户使用说明书（User Guide · v4.4.1）

> **定位**：面向有机光伏（OPV）共混薄膜与常规分子动力学（MD）研究的可复现 **PyQt5 桌面工作台**，对齐 **WaveCraft 工程、安全与 UI/UX 生态规范**。  
> **英文总览**：[README.md](../README.md) · **中文简介**：[README_ZH.md](../README_ZH.md) · **验证边界**：[VALIDATION.md](VALIDATION.md) · **更新日志**：[CHANGELOG.md](../CHANGELOG.md)

---

## 一、快速上手与安装

### 1.1 系统与依赖要求
- **操作系统**：Windows 10/11（64 位原生或 WSL2）· Linux（X11/Wayland/headless）· macOS（实验性 CI 覆盖）
- **Python**：`3.11` / `3.12` / `3.13`
- **GROMACS**：需由用户单独安装 `2025.x` / `2026.x`（本软件**不捆绑**第三方 GROMACS 二进制）。推荐通过以下任一方式被自动探测：
  1. 环境变量 `GMX_EXE`（直指 `gmx` / `gmx.exe`）
  2. 环境变量 `GMX_ROOT_DIR`（含 `bin/` 或多个版本子目录的根目录）
  3. 系统 `PATH` 中的 `gmx` / `gmx_mpi`
  4. 与软件同级的 `gromacs/<version>/bin/gmx(.exe)` 目录
  5. WSL2 环境（设置 `GMX_WSL_DISTRO` / `GMX_WSL_ROOT` / `GMX_WSL_ENV_SCRIPT`）

### 1.2 三种启动方式
1. **Windows 便携包**（GitHub Releases）：解压 `GROMACS-GUI-v4.4.1-win64-portable.zip` 后校验 `SHA256SUMS.txt`，双击 `GROMACS-GUI.exe`（源码运行双击 [launch_gromacs_gui.bat](../launch_gromacs_gui.bat) 或无黑框静默启动器 [launch_gromacs_gui.vbs](../launch_gromacs_gui.vbs)）。
2. **源码安装（开发 / 科研定制）**：
   ```bash
   git clone https://github.com/yangdw2024/GROMACS-GUI.git
   cd GROMACS-GUI
   pip install -e ".[dev]"
   python source/gromacs_gui_v4.py
   # 无头自检
   python source/gromacs_gui_v4.py --smoke-test
   ```
3. **npm 启动器**：
   ```bash
   npx @yangdw2024/gromacs-gui --version
   npx @yangdw2024/gromacs-gui
   ```

---

## 二、界面架构与 WaveCraft 统一设计系统

### 2.1 工作台布局
- **顶部双层控制栏**：
  - 第一层：`GMX` 动态品牌徽标（随主题主色联动）、`▶ 一键运行`、`■ 停止`、`MDP编辑`、`监控`、`保存`、`加载`、`更多 ▾`（含 9 套主题菜单）、`深/浅色快切`、`经典/现代双布局切换`、`EN/中` 双语切换。
  - 第二层：工作目录选择框 + 可点击展开的 **`GMX 版本`** 与 **`GPU/CPU 硬件`** 徽标（展开后可切换多版本、线程数 `-nt`、内存限制、GPU ID 与运行 GPU 五步诊断）。
- **左侧垂直导航栏**：按科研工作流分组呈现 Part 1–7 及系统工具（`系统清理`、`日志目录`、`版本与系统信息`）。
- **底部可折叠运行终端**：支持日志分级着色（自动适配深浅色背景）、进度条、每秒阶段/已运行秒数心跳、错误诊断、日志导出与折叠/拖拽调高（`QSplitter` 比例自动持久化）。

### 2.2 9 套单色系主题（与 WaveCraft 同源）
| 分类 | 主题名 | 风格说明 |
| :--- | :--- | :--- |
| 暗色 (6) | `深空蓝 (Deep Space)` | 默认深海炭底 + 蔚蓝单色强调 |
| 暗色 (6) | `翡翠极光 (Emerald Aurora)` | 中性炭底 + 翠绿单色强调 |
| 暗色 (6) | `午夜紫 (Midnight Violet)` | 低饱和夜紫底 + 薰衣草紫强调 |
| 暗色 (6) | `日暮琥珀 (Sunset Amber)` | 暖炭灰底 + 琥珀橙单色强调 |
| 暗色 (6) | `曜石黑 (Obsidian OLED)` | 纯黑高对比 OLED + 青蓝细线强调 |
| 暗色 (6) | `北欧冰川 (Nord Frost)` | 冷灰青蓝学术暗色 |
| 浅色 (3) | `科研纯白 (Pure White)` | 明亮纯白 + 天空蓝单色强调（投影首选） |
| 浅色 (3) | `暖纸护眼 (Warm Paper)` | 柔和米白 + 焦橙强调（久读不累） |
| 浅色 (3) | `清朗青白 (Mint Pure)` | 浅青白底 + 翡翠绿单色强调 |

---

## 三、七大科研功能模块详解

### Part 1 · MD 模拟（全流程 / SA 溶剂蒸发 / 退火）
- **全局参数**：力场、水模型、盒子类型/尺寸、离子浓度、温度、压力、步长 `dt`、总步数 `nsteps`、计算引擎（`gpu`/`cpu`/`mpi`）、线程数与 **`-maxwarn` 安全放行策略（默认 `0`，硬上限 `10`）**。
- **阶段化流水线（Step 1–12）**：`pdb2gmx` → `editconf` → `solvate` → `genion` → `EM` → `NVT` → `NPT` → `Production MD`；支持「使用已有拓扑」与分步跳过。
- **溶剂/添加剂蒸发（SA）**：支持空间 Z 轴顶部/底部删溶剂（`z_top`/`z_bottom`）与传统索引顺序（`bottom`/`top`），逐轮隔离检查点 `.cpt` 并校验拓扑守恒，支持断点续跑。
- **退火模拟**：可视化编辑 `annealing_time` / `annealing_temp` 分段曲线并自动校验单调递增。

### Part 2 · 结构处理
- 封装 `pdb2gmx`、`editconf`、`solvate`、`genion`、`insert-molecules`、`genconf`、`genrestr`、`make_ndx` 与 GRO 结构完整性校验。

### Part 3 · 高级模拟（增强采样）
- 伞形采样窗口批生成、`gmx wham` 自由能分析、PLUMED 元动力学（`metad`）与 ABF 输入生成。

### Part 4 · 轨迹处理
- 多步 PBC 预处理流水线（`-pbc whole/nojump/mol` → 居中 → `rot+trans` 拟合 → 截取/降采样），全部通过 `stdin` 参数化安全执行（零 `shell=True`，兼容含空格路径）。

### Part 5 · 结果分析与出版级出图
- **基础分析**：能量（`energy`）、密度、MSD、RMSD、RMSF、回旋半径（`gyrate`）、氢键、RDF、SASA、盐桥、二级结构、PCA、聚类。
- **片段 RDF 与最近邻距离**：可编辑片段定义表生成 `fragment.ndx`，批量计算 `mol_com` 片段 RDF（已修复为单一**串行命令队列**，杜绝并发丢任务）。
- **出版级绘图（`scientific_plotting.py`）**：
  - 6 套文献配色：`OPV 二元`、`OPV 三元`、`Nature (NPG)`、`Adv. Mater.`、`JACS/ACS`、`Science (AAAS)`；
  - 4 套排版预设：`Origin 四轴内刻度`、`Nature 极简开放轴`、`透明黑字 (PPT/AI)`、`暗色汇报`；
  - 支持成对 **X/Y 反轴开关**（`invert_x` / `invert_y`）、**600 DPI PNG + 矢量 PDF/SVG** 导出；
  - 支持 **`export_xvg_data_table()`** 多格式导出为 **CSV / LaTeX 三线表 / JSON**（严格保留 `sign(λ₂)ρ` 等物理符号大小写）；
  - 兼容 Windows PowerShell `UTF-16LE/BE`、带 BOM `UTF-8`、`UTF-8` 与 `GBK` 编码。

### Part 6 · MM/PBSA 结合自由能（实验性）
- 封装 `gmx_MMPBSA` 参数生成与 `.ndx` 组自动扫描（物理时间 `ps` 自动换算为 1-based 帧索引）。**科研提示**：用于非标准有机给/受体体系时请先核实介电常数、原子半径与拓扑兼容性。

### Part 7 · 自定义脚本
- 内置 14 套 PowerShell / Batch / Shell 常用及 OPV 科研脚本模板（全部统一为圆角主题芯片），支持自定义模板管理、保存与加载。

---

## 四、内置科学护栏与安全基线

1. **运行前物理预检（`validation.py`）**：
   - 默认 `-maxwarn 0`，任何 `> 0` 放行均需填写理由并记录至工作目录 `simulation_manifest.json`（含输入 `.mdp`/`.top`/`.gro` SHA-256）；
   - 拦截非法截断半径、Verlet `rlist < max(rcoulomb, rvdw)`、`dt > 1 fs` 且无键约束、有控压无控温、`tc-grps` 列数不匹配及非单调退火曲线；
   - 自动提示 **GPU 高频同步陷阱**（`Parrinello-Rahman` 配 `tau_p <= 0.5`、`nstcomm <= 10`）。
2. **运行后日志与结构校验**：
   - 校验 GRO 原子数对账、`NaN`/`Inf` 坐标与盒子坍塌；
   - 解析 `md.log` 致命错误、`LINCS` / `SETTLE` 崩溃与真实能量 `NaN`/`Inf`（已精确豁免 GROMACS 默认打印的 `epsilon-rf = inf` 输入参数行）。
3. **跨平台安全基线（`io_safety.py`）**：
   - 零 `shell=True`；防御 Zip Slip / 符号链接 / NUL 逃逸；防御 `..` 与 NTFS junction 输出路径穿越；
   - 可执行文件名白名单（禁指向工作目录或上传目录）；
   - 远程更新严格 `https://` + SSRF/重定向内网 IP 拦截（DNS 失败 Fail-Closed）+ `update_manifest.json` SHA-256 强制校验；
   - WSL2 `bash -s` stdin 脚本传参 + `"$PATH"` 双引号包裹 + 超时杀进程树。

---

## 五、本机 GPU 高性能运行建议（Windows + RTX 5060 Ti `sm_120`）
- 务必选择含 `sm_120` CUDA target 的 GROMACS 构建（如 `2026.3-AVX512-CUDA-sm120`），避免 `CUDA error #218`；
- 生产 NPT/NVT 推荐：`-ntmpi 1 -ntomp 8 -pin on -nb gpu -pme gpu -bonded gpu -update gpu`；单 rank 下**不要**传 `-dlb yes`；
- 推荐现代 `.mdp`：`tau_p = 2.0–5.0`、`nstcomm = 100`、`nstlist = 100–200`、关闭冗余 `.trr` 输出（仅留 `.xtc`）；
- 若遭遇 Windows Low Integrity 写入 `mdout.mdp` 报错 `error code 13`，请在仓库 `scratch/` 目录下运行并在完成后校验归档。

---

## 六、常见问题排查（FAQ）
1. **启动提示未检测到 GROMACS**：检查 `GMX_EXE` / `GMX_ROOT_DIR` / `PATH`，或点击顶部状态徽标展开抽屉手动浏览选择 `gmx.exe`（仅允许 `gmx`/`gmx_mpi`/`gmx_d`，且不得放在工作/上传目录内）。
2. **WSL2 无法调用 `gmx`**：在环境诊断中确认发行版名称与 `GMX_WSL_ROOT` / `GMX_WSL_ENV_SCRIPT`（如 `GMXRC`）。
3. **无 NVIDIA 显卡启动报错**：程序会自动切换 CPU 兼容模式（`GMX_DISABLE_GPU_DETECTION=1`）。
4. **日志与崩溃排查**：主日志、分级日志（`error`/`warning`/`info`/`debug`）与崩溃报告可通过左侧栏 `日志目录` 一键打开；只读安装目录下自动回退至 `%LOCALAPPDATA%\GROMACS-GUI`。

---

## 七、许可与第三方声明
- **GROMACS-GUI 源码**：**MIT License**（[LICENSE](../LICENSE)）。
- **外部引擎 GROMACS**：**GNU LGPL v2.1+**（仅作为外部 CLI 调用，绝不捆绑分发）。
- **PyQt5**：**GNU GPL v3.0**（包含 PyQt5 运行时库的预编译便携 ZIP 整体遵循 GPL-3.0）。

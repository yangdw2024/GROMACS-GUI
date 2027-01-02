# GROMACS-GUI · 可复现有机光电 (OPV) 与分子动力学桌面工作台

<div align="center">

![Version](https://img.shields.io/badge/version-v4.4.9-blue)
[![PyPI](https://img.shields.io/pypi/v/gromacs-gui?style=flat-square&color=0ea5e9&label=PyPI)](https://pypi.org/project/gromacs-gui/)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-green)
![Qt](https://img.shields.io/badge/PySide6-Qt6%20LGPL-41cd52)
![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Linux%20%7C%20macOS%20%7C%20WSL2-lightgrey)
[![CI](https://github.com/yangdw2024/GROMACS-GUI/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/yangdw2024/GROMACS-GUI/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24931958.svg)](https://doi.org/10.5281/zenodo.24931958)

[English README](README.md) | [完整使用说明书](docs/USER_GUIDE.md) | [科学验证边界](docs/VALIDATION.md) | [更新日志 (CHANGELOG)](CHANGELOG.md) | [工程验收总报告](docs/engineering/FINAL_ENGINEERING_REPORT.md)

</div>

---

## 一、项目定位与科研声明

**GROMACS-GUI** 是一款基于 Python + **PySide6 (Qt 6 · LGPL-3.0)** 开发的专业分子动力学模拟与后处理桌面平台，聚焦**可复现科研工作流编排、物理安全校验与超算协同**——尤其面向**有机半导体（OPV）给体-受体共混成膜、多 `.itp` `[ atomtypes ]` 自动合并导入、溶剂挥发退火（SA）、零依赖原生 `.xtc` 3D 实时视口、Slurm/PBS OpenSSH 超算同步、PLUMED 增强采样、MMPBSA 自由能计算与纳米形貌/片段 RDF 出版级出图**。

> **科研严谨性声明**：图形界面用于降低命令行操作摩擦并强制执行参数防错与审计留痕，**并非“零门槛盲跑”**。研究者仍需根据具体分子体系自行核查力场参数、系综选择、截断策略与平衡判据，确保模拟物理结论严谨可靠。

<div align="center">
  <img src="docs/images/ui_workbench_en.png" alt="GROMACS-GUI v4.4.9 现代化深色工作台" width="32%" />
  <img src="docs/images/ui_analysis_light.png" alt="GROMACS-GUI v4.4.9 结果分析界面 (浅色主题)" width="32%" />
  <img src="docs/images/ui_theme_ivory.png" alt="GROMACS-GUI v4.4.9 象牙论文纸主题 (Arial + 微软雅黑)" width="32%" />
</div>

<div align="center">
  <img src="docs/images/workflow_analysis_real.png" alt="出版级双面板科研图输出 (OPV 二元配色 · Origin 四轴内刻度 · Arial 字体)" width="96%" />
</div>

---

## 二、核心科研工作流与安全机制

- **双布局、9 套 WaveCraft 对齐科研主题、12–26px 字号缩放与全 7 Tab 零残留中英文实时切换**：支持「左侧垂直导航工作台」与「经典双栏标签视图」，提供 `dark` / `emerald` / `midnight` / `amber` / `obsidian` / `nord` / `light` / `ivory` / `glacier` **9 套单强调色专业配色方案**，以及 **中文 / English 无重启切换**（Part 1–Part 7 全部静态控件零中文残留，命令生成与界面语言完全解耦）。
- **七大独立模块 + 实时 3D 视口插件 + HPC 编译器**：
  1. `md_tab.py`：12 步经典 MD 流程、**3 种工作流模式预设**（OPV 有机薄膜 / 溶液 / 蛋白）与 **4 阶段交互流水线导览**、**首屏一键加载内置 Demo 02（OPV 溶剂蒸发）**与实时校验回显、SA 溶剂分批蒸发（支持空间 `z_top`/`z_bottom` 排序与旧版 GRO 顺序兼容、**响应式 SA 循环状态条**、严格跨轮 `.cpt` 隔离与拓扑分子数守恒校验）及自定义分段退火曲线；
  2. `structure_tab.py` + `system_importer.py`：结构处理、盒子构建、溶剂化、加离子、`make_ndx`、GRO 校验，以及 **有机/OPV 体系首公里导入器**（导入 `MolForge` `dynamol.run_bundle.v1` 或 Sobtop/ACPYPE/LigParGen 目录，自动提取、去重并提升 `[ atomtypes ]` 并检测 LJ 冲突）；
  3. `advanced_tab.py`：伞形采样窗口批量构建、`wham`、PLUMED 元动力学与 ABF；
  4. `trajectory_tab.py`：PBC 修复流水线与轨迹剪裁拼接；
  5. `analysis_tab.py` + `scientific_plotting.py`：热力学能量、RMSD/RMSF/Rg/MSD、片段级 RDF 与**出版级科研自动绘图**（内置 OPV 二元/三元、Nature/NPG、Adv. Mater.、JACS/ACS、Science/AAAS 6 套配色，Origin 经典四轴内刻度、Nature 开放轴、透明底/深色幻灯片预设，成对反轴开关，默认 600 DPI PNG + 矢量 PDF/SVG + CSV/LaTeX/JSON 导出）；
  6. `mmpbsa_tab.py`：支持时间(ps)→1-based 帧索引换算与 `.ndx` 动态选组的 MMPBSA 自由能界面；
  7. `script_tab.py`：PowerShell / Batch / POSIX Shell 批处理自动化；
  8. `plugins/viewport/` + `hpc_bundle.py`：**原生纯 Python `.xtc` 流式解码 3D 交互视口**（支持共价键/Martini 粗粒化、`.ndx` 高亮、SA `z_top`/`z_bottom` 切割面滑块双向联动及 `MolNova` `molnova.scene.v1` GPU 伴生渲染）与 **Slurm/PBS 可复现作业包编译器 + OpenSSH (`push`/`status`/`pull`) 同步**。
- **事前物理参数校验 + 事后一致性检查 (`source/simulation/validation.py`)**：
  - `validate_mdp_parameters()`：拦截非正截断、Verlet `rlist < max(rcoulomb, rvdw)`、`dt > 1 fs` 且无键约束、有控压无控温、`tc-grps` 数量不匹配及非单调退火时间曲线，并对 Berendsen 控温/控压给出警告提示；
  - `validate_sa_cycle_params()`：防止 SA 蒸发循环过量删除、提示单轮剧烈抽提风险（>30%）并检查控压系综；
  - `grompp -maxwarn` 默认严格零跳过（`DEFAULT_MAXWARN = 0`），放行必须记录理由并连同输入文件 SHA256、GROMACS 版本信息写入 **`simulation_manifest.json`** 可复现方案清单；
  - `validate_gro_structure()` 与 `validate_md_log()`：拦截 `NaN/Inf`、LINCS/SETTLE 爆炸与盒子塌陷，对正常凝聚相 NPT 压力自然波动零误报。
- **Windows / 原生 Linux / WSL2 自动探测与诊断 (`source/core/env_diagnostics.py`)**：
  - 自动探测 `GMX_EXE`、`GMX_ROOT_DIR`、`PATH`、本地相对 `gromacs/` 目录、Linux 标准前缀及 WSL2 发行版，输出可执行的环境配置诊断报告。

---

## 三、安装、运行与测试

### 推荐方式：直接通过 PyPI 安装
```bash
pip install gromacs-gui

# 启动桌面工作台
gromacs-gui

# 附带 3 个科研命令行工具
gromacs-gui-validate --help        # 前/后置 MDP、GRO 与日志物理校验
gromacs-gui-import-bundle --help   # MolForge / 多 .itp 有机体系导入与 atomtypes 自动合并
gromacs-gui-hpc-bundle --help      # Slurm/PBS 可复现超算作业包编译与 OpenSSH 同步
```

### 从源码安装与测试
```bash
git clone https://github.com/yangdw2024/GROMACS-GUI.git
cd GROMACS-GUI

# 推荐通过 pyproject.toml 安装（含 pytest 与 ruff）
pip install -e ".[dev]"

# 启动桌面工作台（Windows 可直接双击 launch_gromacs_gui.bat；保留 启动GROMACS_GUI_v4.bat 兼容别名）
gromacs-gui
# 或直接运行：python source/gromacs_gui_v4.py

# 无头冒烟自检
python source/gromacs_gui_v4.py --smoke-test

# 运行全量单元测试与静态检查
ruff check source tests
QT_QPA_PLATFORM=offscreen python -m pytest tests/unit -v
```

### Windows 可复现便携版打包
```bash
pip install -e ".[build]"
python build_scripts/build_windows_portable.py --smoke-test
```
将在 `release/` 目录生成 `GROMACS-GUI-v4.4.9-win64-portable.zip` 与 `SHA256SUMS.txt`（不含任何第三方 GROMACS 二进制文件；只读安装目录下自动回退至 `%LOCALAPPDATA%\GROMACS-GUI`）。

---

## 四、已知限制与授权说明

1. **MMPBSA 实验性提示**：复杂有机共混/主客体体系使用 `gmx_MMPBSA` 属于实验性辅助计算，需用户核实介电常数与力场半径参数。
2. **内置 3D 视口适用尺度**：`NativeQt3DCanvas` 采用 CPU `QPainter` 投影与纯 Python `.xtc` 解码以保证零依赖跨平台运行，适合中小体系预览与交互切割；针对 5 万–30 万原子级 OPV 大体系薄膜或 600 DPI 光追出版图，建议通过内置 `molnova.scene.v1` 一键交由 `MolNova`（或 VMD/ChimeraX）渲染。
3. **非标准体系拓扑**：聚合物或非富勒烯受体小分子的原始力场参数（如 MolForge/Sobtop/ACPYPE/LigParGen）在外部生成后，可通过内置 **有机体系导入器**（`gromacs-gui-import-bundle`）自动完成 `[ atomtypes ]` 合并去重与 `system.top` 装配。
4. **MIT 开源协议与第三方合规声明**：GROMACS-GUI 自身源代码采用 **MIT License**（见根目录 [`LICENSE`](LICENSE)，与 [`CITATION.cff`](CITATION.cff) 保持一致）。GROMACS 动力学引擎遵循 **GNU LGPL v2.1+**（作为外部命令行工具调用，不捆绑分发）；自 `v4.4.6` 起，主运行依赖及 Windows 预编译便携包已全面迁移至 **PySide6 / Qt 6（GNU LGPL v3.0）**（仅手动选装遗留 `[pyqt5]` 扩展时适用 GPL-3.0 约束）。

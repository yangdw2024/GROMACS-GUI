# GROMACS-GUI · 可复现有机光电 (OPV) 与分子动力学桌面工作台

<div align="center">

![Version](https://img.shields.io/badge/version-v4.4.1-blue)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-green)
![PyQt5](https://img.shields.io/badge/PyQt5-5.15+-orange)
![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Linux%20%7C%20WSL2-lightgrey)
[![CI](https://github.com/yangdw2024/GROMACS-GUI/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/yangdw2024/GROMACS-GUI/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24931958.svg)](https://doi.org/10.5281/zenodo.24931958)

[English README](README.md) | [完整使用说明书](docs/USER_GUIDE.md) | [科学验证边界](docs/VALIDATION.md) | [更新日志 (CHANGELOG)](CHANGELOG.md) | [工程验收总报告](docs/engineering/FINAL_ENGINEERING_REPORT.md)

</div>

---

## 一、项目定位与科研声明

**GROMACS-GUI** 是一款基于 Python + PyQt5 开发的专业分子动力学模拟与后处理桌面平台，聚焦**可复现科研工作流编排与物理安全校验**——尤其面向**有机半导体（OPV）给体-受体共混成膜、溶剂挥发退火（SA）、PLUMED 增强采样、MMPBSA 自由能计算与纳米形貌/片段 RDF 分析**。

> **科研严谨性声明**：图形界面用于降低命令行操作摩擦并强制执行参数防错与审计留痕，**并非“零门槛盲跑”**。研究者仍需根据具体分子体系自行核查力场参数、系综选择、截断策略与平衡判据，确保模拟物理结论严谨可靠。

<div align="center">
  <img src="docs/images/ui_workbench_en.png" alt="GROMACS-GUI v4.4.1 现代化深色工作台" width="32%" />
  <img src="docs/images/ui_analysis_light.png" alt="GROMACS-GUI v4.4.1 结果分析界面 (浅色主题)" width="32%" />
  <img src="docs/images/ui_theme_ivory.png" alt="GROMACS-GUI v4.4.1 象牙论文纸主题 (Arial + 微软雅黑)" width="32%" />
</div>

<div align="center">
  <img src="docs/images/workflow_analysis_real.png" alt="出版级双面板科研图输出 (OPV 二元配色 · Origin 四轴内刻度 · Arial 字体)" width="96%" />
</div>

---

## 二、核心科研工作流与安全机制

- **双布局、5 套科研配色主题、Arial + 微软雅黑混排与中英文实时切换**：支持「左侧垂直导航工作台」与「经典双栏标签视图」，提供 Slate Dark、Scientific Light、Nord Frost、Midnight Carbon、Ivory Paper **5 套完整配色方案**，以及 **中文 / English 无重启切换**（命令生成与界面语言完全解耦）。
- **七大独立模块 (`source/gui/tabs/`)**：
  1. `md_tab.py`：12 步经典 MD 流程、已有拓扑复用（适用于 OPV 共混与小分子体系）、SA 溶剂分批蒸发（支持空间 `z_top`/`z_bottom` 排序与旧版 GRO 顺序兼容、严格跨轮 `.cpt` 隔离与拓扑分子数守恒校验）及自定义分段退火曲线；
  2. `structure_tab.py`：结构处理、盒子构建、溶剂化、加离子、`make_ndx` 与 GRO 校验；
  3. `advanced_tab.py`：伞形采样窗口批量构建、`wham`、PLUMED 元动力学与 ABF；
  4. `trajectory_tab.py`：PBC 修复流水线与轨迹剪裁拼接；
  5. `analysis_tab.py` + `scientific_plotting.py`：热力学能量、RMSD/RMSF/Rg/MSD、片段级 RDF 与**出版级科研自动绘图**（内置 OPV 二元/三元、Nature/NPG、Adv. Mater.、JACS/ACS、Science/AAAS 6 套配色，Origin 经典四轴内刻度与 Nature 开放轴预设，默认 600 DPI PNG + 矢量 PDF/SVG 导出）；
  6. `mmpbsa_tab.py`：支持时间(ps)→1-based 帧索引换算与 `.ndx` 动态选组的 MMPBSA 自由能界面；
  7. `script_tab.py`：PowerShell / Batch / POSIX Shell 批处理自动化。
- **事前物理参数校验 + 事后一致性检查 (`source/simulation/validation.py`)**：
  - `validate_mdp_parameters()`：拦截非正截断、Verlet `rlist < max(rcoulomb, rvdw)`、`dt > 1 fs` 且无键约束、有控压无控温、`tc-grps` 数量不匹配及非单调退火时间曲线，并对 Berendsen 控温/控压给出警告提示；
  - `validate_sa_cycle_params()`：防止 SA 蒸发循环过量删除、提示单轮剧烈抽提风险（>30%）并检查控压系综；
  - `grompp -maxwarn` 默认严格零跳过（`DEFAULT_MAXWARN = 0`），放行必须记录理由并连同输入文件 SHA256、GROMACS 版本信息写入 **`simulation_manifest.json`** 可复现方案清单；
  - `validate_gro_structure()` 与 `validate_md_log()`：拦截 `NaN/Inf`、LINCS/SETTLE 爆炸与盒子塌陷，对正常凝聚相 NPT 压力自然波动零误报。
- **Windows / 原生 Linux / WSL2 自动探测与诊断 (`source/core/env_diagnostics.py`)**：
  - 自动探测 `GMX_EXE`、`GMX_ROOT_DIR`、`PATH`、本地相对 `gromacs/` 目录、Linux 标准前缀及 WSL2 发行版，输出可执行的环境配置诊断报告。

---

## 三、安装、运行与测试

```bash
git clone https://github.com/yangdw2024/GROMACS-GUI.git
cd GROMACS-GUI

# 推荐通过 pyproject.toml 安装（含 pytest 与 ruff）
pip install -e ".[dev]"

# 启动桌面工作台（Windows 可直接双击 launch_gromacs_gui.bat；保留 启动GROMACS_GUI_v4.bat 兼容别名）
python source/gromacs_gui_v4.py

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
将在 `release/` 目录生成 `GROMACS-GUI-v4.4.1-win64-portable.zip` 与 `SHA256SUMS.txt`（不含任何第三方 GROMACS 二进制文件；只读安装目录下自动回退至 `%LOCALAPPDATA%\GROMACS-GUI`）。

---

## 四、已知限制与授权说明

1. **MMPBSA 实验性提示**：复杂有机共混/主客体体系使用 `gmx_MMPBSA` 属于实验性辅助计算，需用户核实介电常数与力场半径参数。
2. **非标准体系拓扑**：聚合物或非富勒烯受体小分子的力场参数（如 GAFF/Sobtop/ACPYPE）需预先准备后通过「复用已有拓扑 (`.gro` + `.top`)」导入。
3. **MIT 开源协议与第三方合规声明**：GROMACS-GUI 自身源代码采用 **MIT License**（见根目录 [`LICENSE`](LICENSE)，与 [`CITATION.cff`](CITATION.cff) 保持一致）。GROMACS 动力学引擎遵循 **GNU LGPL v2.1+**（作为外部命令行工具调用，不捆绑分发）；由于桌面图形界面依赖 **PyQt5（GNU GPL v3.0）**，包含 PyQt5 运行时库的预编译便携二进制包（如 PyInstaller Windows 便携版）整体遵循 **GPL-3.0** 合规要求。

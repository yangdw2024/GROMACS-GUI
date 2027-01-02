<div align="center">

<img src="./docs/assets/icon-256.png" width="84" height="84" alt="GROMACS-GUI 图标" />

# GROMACS-GUI

**可复现的 `PySide6 / Qt 6 (LGPL-3.0)` 分子动力学桌面工作台与 CLI 工具集 —— 原生协同 GROMACS 与 DynaMol，零捆绑 GPL 二进制，30 秒装完即用。**

[![CI](https://github.com/yangdw2024/GROMACS-GUI/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/yangdw2024/GROMACS-GUI/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/yangdw2024/GROMACS-GUI?color=0ea5e9&label=Release)](https://github.com/yangdw2024/GROMACS-GUI/releases)
[![PyPI](https://img.shields.io/pypi/v/gromacs-gui?color=2563eb&label=PyPI)](https://pypi.org/project/gromacs-gui/)
[![npm](https://img.shields.io/npm/v/@yangdw2024/gromacs-gui?color=dc2626&label=npm)](https://www.npmjs.com/package/@yangdw2024/gromacs-gui)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24931958.svg)](https://doi.org/10.5281/zenodo.24931958)
[![License: MIT](https://img.shields.io/badge/License-MIT-10b981.svg)](./LICENSE)

<p>
  <a href="https://yangdw2024.github.io/GROMACS-GUI/?lang=zh">产品官网</a> ·
  <a href="./docs/USER_GUIDE.md">完整说明书</a> ·
  <a href="./examples/demos/README.md">5 分钟算例</a> ·
  <a href="./docs/VALIDATION.md">验证与适用边界</a> ·
  <a href="./paper/paper.md">JOSS 论文草稿</a> ·
  <a href="./CHANGELOG.md">更新日志</a>
</p>

<p><a href="./README.md">English</a> · <strong>简体中文</strong></p>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/hero-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="./docs/assets/hero-light.svg" />
  <img src="./docs/assets/hero-light.svg" width="900" alt="GROMACS-GUI v4.4.9 架构图：多 ITP 防错预检、双引擎核心、原生 XTC 3D 视口、HPC 同步与 ecofig.style.v1 出版级绘图" />
</picture>

</div>

> **科研诚实声明（`v4.4.9`）**：非标准有机给体-受体共混体系的 `gmx_MMPBSA` 工作流属 **Experimental（实验性辅助）**；内置 CPU `QPainter` 3D 视口面向中小体系预览（`>= 30,000` 原子自动开启 LOD 降采样，超大薄膜请一键移交 `MolNova` / VMD / ChimeraX）。进程退出码为 `0` 仅代表程序正常完成，不替代力场参数审查、系综选择与平衡收敛检验。详见 [`docs/VALIDATION.md`](./docs/VALIDATION.md)。

---

## 30 秒极速安装

### Python（`pip`）· Node.js（`npx`）· 源码

```bash
# 推荐科研用户：一键安装图形界面 + 全部 4 个命令行工具（PySide6 LGPL-3.0）
pip install -U gromacs-gui

# Node.js 快捷启动器
npx @yangdw2024/gromacs-gui --version

# 从源码安装（含 pytest 与 ruff）
git clone https://github.com/yangdw2024/GROMACS-GUI.git
cd GROMACS-GUI
pip install -e ".[dev]"
```

> **交给 AI Agent 一句话体验**：
> ```text
> 请帮我安装 GROMACS-GUI（pip install -U gromacs-gui），运行 `gromacs-gui-import-bundle --source examples/demos/02_opv_solvent_evap --target ./demo02_work`，再用 `gromacs-gui-validate` 校验 `sa_npt.mdp`，汇报原子总数、净电荷和校验结论。
> ```

### GitHub Release 下载（`v4.4.9`）

| 平台 / 渠道 | 安装包 | 大小 | 运行环境与说明 |
| --- | --- | ---: | --- |
| **Windows x64** | [`GROMACS-GUI-v4.4.9-win64-portable.zip`](https://github.com/yangdw2024/GROMACS-GUI/releases/latest/download/GROMACS-GUI-v4.4.9-win64-portable.zip) | **75.06 MB** | `PySide6 / Qt 6 (LGPL-3.0)` 免安装便携包（不含 `gmx` 本体） |
| **PyPI（全平台）** | [`gromacs-gui`](https://pypi.org/project/gromacs-gui/) | wheel | Python 3.11–3.13，原生支持 macOS Apple Silicon (`arm64`) |
| **npm 启动器** | [`@yangdw2024/gromacs-gui`](https://www.npmjs.com/package/@yangdw2024/gromacs-gui) | **2.0 kB** | 纯 JS 启动校验包装器 |
| **校验清单** | [`SHA256SUMS.txt`](https://github.com/yangdw2024/GROMACS-GUI/releases/latest/download/SHA256SUMS.txt) | — | Release 全量 SHA-256 校验文件 |

> **外部引擎说明**：本工具**不内置、不二次分发** GROMACS (`gmx`) 或 `dynamol` 二进制程序。请通过环境变量 `PATH`、`GMX_EXE`、`GMX_ROOT_DIR`、`GMX_WSL_DISTRO` 或 `DYNAMOL_BIN` 配置本地引擎。

### 4 条命令走完核心流程

```bash
gromacs-gui                                                # 启动桌面工作台（7 大模块 + 3D 视口）
gromacs-gui-validate --gro examples/demos/01_quick_solution_md/water_box.gro --mdp examples/demos/01_quick_solution_md/npt.mdp --stage npt
gromacs-gui-import-bundle --source examples/demos/02_opv_solvent_evap --target ./demo02_work
gromacs-gui-hpc-bundle --work-dir ./demo02_work --output demo02_opv_sa.zip --job-name opv_sa --sa-enabled
```

---

## 实机录屏与全功能截图

<p align="center">
  <img src="./docs/assets/demo_walkthrough.gif" width="900" alt="GROMACS-GUI v4.4.9 实机演示录屏：工作流预设、旋转 3D SA Z 轴切割面、多 ITP 导入、PLUMED、多主题与 ecofig.style.v1 出图" />
  <br/>
  <sub>18 秒原生 Windows PySide6 v4.4.9 实机录屏 · <a href="./docs/assets/demo_walkthrough.mp4">观看高清 MP4（591 KB）</a></sub>
</p>

<table align="center">
  <tr>
    <td align="center" width="33%"><img src="./docs/images/ui_workbench_en.png" alt="Part 1 MD 模拟与工作流预设" /><br/><sub><b>Part 1 · MD 模拟与预设</b><br/>OPV 薄膜 · 溶液 · 蛋白 · 内置 Demo 02</sub></td>
    <td align="center" width="33%"><img src="./docs/images/ui_viewport_3d.png" alt="实时 3D 视口与 SA Z 轴切割面" /><br/><sub><b>实时 3D 视口 · SA 切割面</b><br/>零依赖 .xtc · ≥3 万原子 LOD · MolNova</sub></td>
    <td align="center" width="33%"><img src="./docs/images/ui_structure_itp.png" alt="Part 2 结构准备与多 ITP 导入器" /><br/><sub><b>Part 2 · 多 .itp 自动合并</b><br/>抽提去重 [ atomtypes ] · MolForge 包</sub></td>
  </tr>
  <tr>
    <td align="center" width="33%"><img src="./docs/images/ui_advanced_plumed.png" alt="Part 3 增强采样伞形采样 WHAM PLUMED" /><br/><sub><b>Part 3 · 增强采样</b><br/>伞形采样 · WHAM · PLUMED · ABF</sub></td>
    <td align="center" width="33%"><img src="./docs/images/ui_analysis_light.png" alt="Part 5 结果分析浅色主题" /><br/><sub><b>Part 5 · 结果分析（浅色）</b><br/>RMSD · RDF · 能量 · 中英无缝切换</sub></td>
    <td align="center" width="33%"><img src="./docs/images/ui_mmpbsa_emerald.png" alt="Part 6 MM/PBSA 翡翠主题" /><br/><sub><b>Part 6 · MM/PBSA（翡翠）</b><br/>动态 .ndx 读组 · 科学适用提示</sub></td>
  </tr>
</table>

<p align="center">
  <img src="./docs/images/ui_theme_ivory.png" width="49%" alt="象牙论文纸主题（中文界面）" />
  <img src="./docs/assets/demo_ecofig_preview.svg" width="49%" alt="基于 Demo 01 与 Demo 02 真实数据生成的 ecofig.style.v1 出版级双面板图" />
</p>

---

## 开箱即用科研生态

`GROMACS-GUI` 既可独立开箱即用，也可通过轻量级纯 JSON 契约无缝串联整个有机光电与计算化学开源工具链（零强耦合、零捆绑 GPL 二进制）：

| 阶段 | 协同工具 | 互通契约 | 开箱即用自动化体验 |
| :--- | :--- | :--- | :--- |
| **1. 建模与力场导入** | [`MolForge`](https://github.com/yangdw2024/MolForge) · Sobtop · ACPYPE | `dynamol.run_bundle.v1` / `.itp + .gro` | 一键导入并自动抽提去重 `[ atomtypes ]`、检测 LJ 冲突与净电荷 |
| **2. 量化参数供给** | [`CalChem`](https://github.com/yangdw2024/CalChem) | `opv.qc_couplings.v1` / RESP `.itp` | 将精准电荷与二聚体耦合直接衔接至下游 MD 与传输计算 |
| **3. 双引擎 MD 调度** | **`GROMACS-GUI v4.4.9`** | `MdEngineAdapter` + `telemetry.jsonl` | 一键切换 `GROMACS (gmx)` / `DynaMol (CUDA)`，默认 `-maxwarn 0` 与 SHA-256 清单 |
| **4. GPU 出版级 3D** | [`MolNova`](https://github.com/yangdw2024/MolNova) | `molnova.scene.v1` | 大体系薄膜（5 万–30 万+ 原子）可从 3D 视口一键移交 GPU 渲染 |
| **5. 顶刊 2D 图表** | [`WaveCraft`](https://github.com/yangdw2024/WaveCraft) | `ecofig.style.v1` | 零警告导出 600 DPI PNG + 矢量 SVG/PDF + Origin CSV / LaTeX 表格 |

---

## 能力矩阵与方法状态

| 核心能力 | 状态 | 对应模块 / CLI / 说明 |
| --- | :---: | --- |
| **12 步经典 MD 与已有拓扑复用** | `Production` | `MdTab`（`pdb2gmx` → `mdrun`），3 套工作流预设（`opv_film`、`solution_md`、`protein_md`），全面对齐 GROMACS 2026+ 现代 MDP 键 |
| **多 `.itp` 有机体系导入器** | `Production` | `system_importer.py` / `gromacs-gui-import-bundle`：自动抽提去重 `[ atomtypes ]` 并检测 LJ 冲突，支持 `MolForge` `dynamol.run_bundle.v1` |
| **OPV 溶剂蒸发退火（SA）** | `Production` | 空间 `z_top`/`z_bottom` 与旧版顺序删除，严格跨轮 `.cpt` 隔离，响应式 SA 状态横幅，一键加载内置 Demo 02 |
| **双引擎适配器 `MdEngineAdapter`** | `Production` | `engine_adapter.py`：`GROMACS (gmx)` / `DynaMol (CUDA)` 一键切换，支持原位 `--evap-z` 与 `telemetry.jsonl` 实时遥测心跳 |
| **前后置物理安全护栏** | `Production` | `validation.py` / `gromacs-gui-validate`：默认 `-maxwarn 0`，拦截高频 GPU 同步陷阱、`NaN/Inf` 与盒子塌陷，写出 SHA-256 `simulation_manifest.json` |
| **原生 `.xtc` 3D 视口与 LOD** | `Production` | `plugins/viewport/`：稀疏字节索引 `3dfcoord` 解码（自动探测 `chemfiles`/`mdtraj` 加速），共价键、Martini 粗粒化、SA Z 切割面、`MolNova` 伴生渲染 |
| **HPC 打包编译器与 OpenSSH 同步** | `Production` | `hpc_bundle.py` / `gromacs-gui-hpc-bundle`：POSIX-LF `submit.slurm` / `submit.pbs` / `run_local.sh`，防路径穿越，`push`/`status`/`pull` |
| **增强采样（PLUMED / 伞形采样）** | `Production` | `AdvancedTab`：伞形采样窗口 MDP 批量生成、`gmx wham`、PLUMED `METAD` 与 ABF 模板 |
| **出版级绘图（`ecofig.style.v1`）** | `Production` | `scientific_plotting.py`：`okabe_ito`、`acs_bold`、`nature_clean`、`transparent_pub`、`cn_thesis`，零警告 Unicode 数学排版，600 DPI PNG + SVG/PDF + CSV/LaTeX |
| **结合自由能（`gmx_MMPBSA`）** | `Experimental` | `MmpbsaTab`：时间(ps)→1-based 帧号换算、动态 `.ndx` 读组、`mmpbsa.in` 生成（复杂有机体系需自行核对介电常数与半径） |

---

## 验证与可复现基线（`v4.4.9`）

| 验证维度 | 命令 / 套件 | 实测结果 |
| --- | --- | --- |
| **三平台单元测试** | `QT_QPA_PLATFORM=offscreen MPLBACKEND=Agg pytest tests/unit -v` | **`399 passed, 0 failed, 0 warnings`**（本地）· **5/5 CI 全绿**（Ubuntu / Windows / macOS） |
| **真实 GROMACS 2026 回归** | `pytest tests/scientific_validation -v` | **`7 passed in 8.74s`**（全部 7 套 `mdp_builder` 模板、9 套编辑器预设、SA 退火与多序列提取零警告通过） |
| **静态检查与红线审计** | `ruff check source tests` · `repo_redlines_audit.py .` | `All checks passed!` · **`TrackedFiles=272 \| ERRORS=0 \| WARNS=0`** |
| **安全隔离基线** | `io_safety.py` & `engine_adapter.py` | GUI 零 `shell=True`、防 Zip Slip / SSRF / 工作区执行、`127.0.0.1` 随机端口 + Bearer IPC |

---

## 两个 5 分钟零门槛端到端算例（`examples/demos/`）

| 算例 | 体系说明 | 无需安装 GROMACS 即可体验 |
| --- | --- | --- |
| [`01_quick_solution_md`](./examples/demos/01_quick_solution_md/README.md) | SPC 水溶液盒子（`water_box.gro`、`topol.top`、`em.mdp`、`npt.mdp`、`rmsd_sample.xvg`） | GRO/MDP 校验、3D 预览、Slurm/PBS 打包、`ecofig.style.v1` 出图 |
| [`02_opv_solvent_evap`](./examples/demos/02_opv_solvent_evap/README.md) | 匿名化三组分 OPV 共混膜（`DON` + `NFA` + `CF`，含重叠 `ca` 类型） | 多 `.itp` `[ atomtypes ]` 自动合并、`z_top` 切割预览、SA 超算打包、片段 RDF 图 |

---

## 引用与开源协议

```bibtex
@software{yang2026gromacsgui,
  author    = {Yang, Dewu},
  title     = {GROMACS-GUI: Reproducible PySide6/Qt6 Workbench for GROMACS and Organic Semiconductor Molecular Dynamics},
  version   = {4.4.9},
  year      = {2027},
  publisher = {Zenodo},
  doi       = {10.5281/zenodo.24931958},
  url       = {https://doi.org/10.5281/zenodo.24931958}
}
```

- **源码协议**：**MIT License**（见 [`LICENSE`](./LICENSE)，与 [`CITATION.cff`](./CITATION.cff) 一致）。
- **第三方合规说明**：GROMACS 引擎遵循 **GNU LGPL v2.1+**（作为外部命令行调用，不捆绑分发）；自 `v4.4.6` 起，主运行依赖及 Windows 便携包全面采用 **PySide6 / Qt 6（GNU LGPL v3.0）**（仅手动选装遗留 `[pyqt5]` 扩展时适用 GPL-3.0）。
- **治理文档**：[安全政策](SECURITY.md) · [贡献指南](CONTRIBUTING.md) · [行为准则](CODE_OF_CONDUCT.md) · [官方主页](https://yangdw2024.github.io/GROMACS-GUI/?lang=zh)

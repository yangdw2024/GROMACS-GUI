# GROMACS-GUI 工程与生态协同规范（AGENTS.md）

本文件为接入 `GROMACS-GUI` 仓库的 AI 编程 Agent（Antigravity、Codex、Claude Code 等）提供最高执行约束：

1. **零硬编码与零凭据泄露**：严禁在源码、测试、文档或 CI 中写入本机盘符路径、用户名、私网地址或 API Token；外部工具一律通过 `PATH` / 环境变量 / 配置向导动态探测。
2. **真实验证与洁净室合规**：单元测试通过不等于科学正确；所有物理/化学/渲染改动必须附带可复现基准校验或视觉质检；推送前通过 `repo_redlines_audit.py .`（`ERRORS=0`）。

---

<!-- OPV-ECOSYSTEM-GOVERNANCE-V1 -->
## OPV 全链路生态协同与顶刊出图执行规范

> 本仓库属于 **yangdw2024 有机光电（OPV/OSC）8 仓库一体化计算生态**（`osc-papers-daily` → `MolForge` → `CalChem`/外部量化 → `WaveCraft` → `DynaMol`/`GROMACS-GUI`/`GROMACS-Studio`/`LAMMPS` → `MolNova`）。完整架构图、3 份跨仓库 JSON 契约与跨仓执行提示词请务必先阅读 **[`docs/OPV_ECOSYSTEM_BLUEPRINT.md`](docs/OPV_ECOSYSTEM_BLUEPRINT.md)**。

- **本仓库唯一核心定位（`GROMACS-GUI`）**：可复现 PyQt5 分子动力学桌面工作台，原生支持 `GROMACS (gmx)` 与 `DynaMol (dynamol)` 双引擎切换
- **本仓库必须承担的职责**：
  - 通过统一 `MdEngineAdapter` 同时驱动外部 `gmx` 与无头 `dynamol`（复用同一套 `.gro`/`.top`/`.itp`/`.mdp` 与 `dynamol.run_bundle.v1`）
  - 在 OPV 溶剂蒸发退火与轨迹分析中支持一键切换 DynaMol GPU 驻留原位蒸发，并解析 `telemetry.jsonl` 实时监控
  - 内置 Matplotlib 2D 出版图全面对齐 `ecofig.style.v1`（`ACS Bold` / `Nature Minimal` + Okabe-Ito + 600 DPI PNG / SVG），并支持一键生成 `molnova.scene.v1` 唤起 `MolNova`
- **本仓库严禁越界的红线**：
  - 严禁重写底层 MD 力学积分核或硬编码本地 `gmx`/`dynamol` 绝对路径
- **跨仓库数据与出图契约**：消费/产出 `dynamol.run_bundle.v1`；消费 `telemetry.jsonl`；产出 `molnova.scene.v1` 与符合 `ecofig.style.v1` 的出版图。
- **顶刊出版级出图强制标准（对齐 WaveCraft `ecofig.style.v1` & MolNova `molnova.scene.v1`）**：
  - 2D 图表一律与深色 UI 壳层解耦，默认纯白底 `#FFFFFF`（或 Alpha 透明底 `transparent-pub`），采用 Bold Arial/Helvetica（中文配宋体/微软雅黑）+ 真数学/LaTeX 符号排版（禁代码下划线与 `uppercase` 破坏符号），默认采用 `okabe-ito` / `classic-br` 顶刊色盲友好调色板（禁用 Matplotlib 默认 `tab10`），同步支持 600 DPI PNG/TIFF + 真矢量 SVG + Origin CSV / 三线表导出；
  - 3D 顶刊渲染统一遵循线性色彩空间与 `molnova.scene.v1` 场景移交契约，交由 `MolNova` 输出超越 VMD + Tachyon 质感的 600 DPI 透明/白底高光 AO 大图。

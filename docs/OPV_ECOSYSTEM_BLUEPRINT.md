# 有机光电（OPV/OSC）全链路计算生态统一治理蓝图与跨仓库联动提示词手册

> **核心战略定位**：坚持「**核心引擎无头极致化 + 工作台与渲染器专业化 + 全生态数据与出版出图契约统一**」原则（遵循 Red Line 1，绝不为 DynaMol 重复造第九个 GUI 仓库）。
> - **DynaMol** 对标 **GROMACS (`gmx`)**：专注成为「具备通用 GROMACS 能力 + 有机光电薄膜/蒸发/输运垂类绝对优势」的洁净室 Rust + CUDA 无头核心引擎。
> - **MolForge (MolForge Studio)** 对标 **GaussView / Materials Studio 前处理与总调度中枢**：承载文献 PDF/DOCX 识图转 SMILES → 2D 绘制 → 3D 构型搭建 → 多量子化学引擎与多 MD 引擎编排。
> - **CalChem** 对标 **原生 Rust/CUDA 量化求解核**，与外部成熟引擎（Gaussian / ORCA / REST / PySCF / xTB / Q-Chem / CP2K / VASP / MLIP）并行服务。
> - **WaveCraft** 专注 **波函数实空间分析与 Multiwfn 出版级工作台**，并作为全生态 **2D 顶刊图表样式基准（`ecofig.style.v1`）**。
> - **GROMACS-GUI & GROMACS-Studio** 作为 **MD 图形控制台与 MCP 入口**，通过引擎适配器同时原生驱动 `gmx` 与 `dynamol`。
> - **MolNova** 对标并超越 **VMD + Tachyon**：承担全生态超大体系（30 万–千万原子）MD 轨迹回放、光影/AO/路径追踪级 3D 顶刊渲染与后处理分析。

---

## 一、8 仓库全链路架构拓扑与职责硬边界

```mermaid
flowchart TD
    LIT["osc-papers-daily / OSC文献库\nPDF · DOCX · 图像 OCSR -> SMILES + PCE/Voc/Jsc"]
    MF["MolForge Studio (调度中枢)\n2D文献绘制 · 3D构型/复合物 · 力场/盒子/MDP打包\n协议: opv.molecule.v1 / molforge.provenance.v1"]

    subgraph QC ["量子化学计算层 (单分子 / 二聚体 / 激发态 / 电荷)"]
        CC["CalChem\n纯Rust+CUDA SCF/DFT/TD-DFT/梯度/.fchk"]
        EXT["外部成熟引擎 (MolForge统一调度)\nGaussian · ORCA · REST · PySCF · xTB · Q-Chem · CP2K · VASP · MLIP"]
    end

    WC["WaveCraft (波函数深度分析工作台)\nMultiwfn 3.8/2026.12 · ESP · IGMH · 轨道 · 光谱\n输出 2D 规范 ecofig.style.v1"]

    subgraph MD ["分子动力学引擎与控制台层"]
        DM["DynaMol (无头 Rust+CUDA 引擎)\n通用GROMACS兼容 + OPV原位蒸发/3dc/REMD/ML-MM/KPM-TLT"]
        GMX["GROMACS / LAMMPS"]
        GUI["GROMACS-GUI (PyQt5) & GROMACS-Studio (Tauri/MCP)\n双引擎切换: gmx | dynamol + 实时遥测"]
    end

    MN["MolNova (原生 Rust wgpu 3D渲染与后处理旗舰)\n超越 VMD/Tachyon 600 DPI 顶刊 3D + .xtc/.dmtj 轨迹分析\n协议: molnova.scene.v1 + ecofig.style.v1"]

    PUB["顶刊论文交付物\n600 DPI PNG/TIFF · 真矢量 SVG/PDF · 可编辑 PPTX · Origin CSV · Word/LaTeX 三线表"]

    LIT -->|"opv.molecule.v1"| MF
    MF --> CC
    MF --> EXT
    CC -->|".fchk / opv.qc_couplings.v1"| WC
    EXT -->|".fchk / .molden / .out"| WC
    CC -->|"V_ij / λ / RESP"| DM
    MF -->|"dynamol.run_bundle.v1\n(.gro/.top/.itp/.mdp)"| DM
    MF -->|"GROMACS/LAMMPS 输入"| GMX
    GUI <-->|"CLI + telemetry.jsonl"| DM
    GUI <-->|"gmx CLI"| GMX
    WC -->|"molnova.scene.v1\n(.cub / vtx.pdb / IGMH)"| MN
    DM -->|".xtc / .dmtj / CSV / molnova.scene.v1"| MN
    GMX -->|".xtc / .gro / .xvg"| MN
    WC --> PUB
    MN --> PUB
    GUI --> PUB
```

### 各仓库绝对边界（严禁互相造轮子）

| 仓库 | 唯一核心定位 | 必须做的事 | **严禁越界做的事** |
| :--- | :--- | :--- | :--- |
| **`osc-papers-daily`** | OSC 文献采集、PDF/DOCX/图片 OCSR 识别、器件指标库 | 输出标准化 `opv.molecule.v1` JSON（DOI + SMILES + 角色 Donor/Acceptor/Guest + PCE/$V_{\text{oc}}$/$J_{\text{sc}}$/FF） | 不做 3D 构型优化与量子计算 |
| **`MolForge`** | **全生态前处理与多引擎调度中枢**（Electron/WebGPU/Rust） | 接收 `opv.molecule.v1`、2D/3D 建模、调用 `CalChem` 及 9 类外部引擎、生成 `dynamol.run_bundle.v1`（`.gro`/`.top`/`.itp`/`.mdp`/LAMMPS） | 不重写 30 万原子轨迹渲染器（交给 MolNova），不重写复杂 MD 求解器（交给 DynaMol） |
| **`CalChem`** | 纯 Rust + 多架构 CUDA 量子化学计算核 | 专注精度对标 Gaussian/PySCF、输出 `.fchk`、`QCSchema`、`opv.qc_couplings.v1`（$V_{ij}$、$\lambda_h/\lambda_e$、RESP/CM5） | 不做重型桌面 GUI |
| **`WaveCraft`** | Multiwfn 波函数分析工作台 + 2D 图表样式母版 | 深化 ESP/IGMH/轨道/光谱/NICS 交互分析、维护 `ecofig.style.v1` 规范、支持一键导出 `molnova.scene.v1` | 不做 MD 模拟与 30 万原子大体系轨迹播放 |
| **`DynaMol`** | **无头 Rust + CUDA 经典 MD 引擎**（对标 `gmx`） | 通用 GROMACS 全功能对齐 + OPV 薄膜原位蒸发/3dc/REMD/PME-MLMM/KPM-TLT/ToF kMC + `--telemetry-jsonl` + `--molnova-scene` + `pub_plot_style.py` | **不单独新建 GUI 仓库**（GUI 复用 GROMACS-GUI / GROMACS-Studio / MolForge） |
| **`GROMACS-GUI` / `GROMACS-Studio`** | MD 工作流控制台（PyQt5 / Tauri+MCP） | 增加 `Engine: GROMACS \| DynaMol` 切换器、驱动 `dynamol.run_bundle.v1`、统一接入 `ecofig.style.v1` 2D 出版图 | 不重写底层 MD 积分核 |
| **`MolNova`** | **超越 VMD 的原生 Rust `wgpu` 3D 渲染与 MD 后处理旗舰** | 实时 SSAO + 离线路径追踪/柔影 600 DPI 出版 3D（对齐并超越 VMD+Tachyon CPK/IGMH 质感）、流式 `.xtc`/`.dmtj` 轨迹分析、接收 `molnova.scene.v1`、内置 `ecofig.style.v1` 2D 图表 | 不做量子化学 SCF 求解器或文献爬虫 |

---

## 二、打通 8 个仓库的 3 份轻量级统一数据契约（零强耦合）

不要用重型数据库或 Monorepo 强绑定仓库，只需在各仓库之间约定 **3 个纯 JSON/文件契约**，任何仓库升级都保持向后兼容：

### 契约 1：`opv.molecule.v1`（文献识图 → MolForge → CalChem / WaveCraft）

```json
{
  "schema": "opv.molecule.v1",
  "source": {
    "doi": "10.1002/adma.2026xxxxx",
    "title": "...",
    "extraction_method": "ocsr_pdf_figure",
    "confidence": 0.96
  },
  "molecule": {
    "name": "BTP-ClFFCl",
    "role": "acceptor",
    "smiles": "CCCCCCCC...",
    "charge": 0,
    "multiplicity": 1,
    "geometry_xyz": "BTP-ClFFCl.xyz"
  },
  "device_metrics": {
    "blend_partner": "PM6",
    "pce_pct": 19.6,
    "voc_v": 0.87,
    "jsc_ma_cm2": 28.4,
    "ff_pct": 79.3
  }
}
```

### 契约 2：`dynamol.run_bundle.v1` + `telemetry.jsonl`（MolForge / GROMACS-GUI / GROMACS-Studio ↔ DynaMol）

只要 `MolForge` 或 `GROMACS-GUI/Studio` 生成标准目录并调用 `dynamol`，就能零适配驱动 DynaMol：

```text
run_bundle/
├── bundle.json          # schema: "dynamol.run_bundle.v1", engine: "dynamol"|"gromacs"|"lammps"
├── frame.gro            # 初始结构（或多组分共混膜）
├── system.top           # 顶层拓扑（#include 均为相对路径，零绝对盘符）
├── itp/                 # 分子力场 .itp（可附带 CalChem RESP 电荷）
├── md.mdp               # 标准 GROMACS 参数文件
├── workflow.json        # 可选：DynaMol 多阶段声明式工作流（EM -> NVT -> NPT -> Evap）
└── outputs/
    ├── telemetry.jsonl  # 每 N 步追加一行：{"step", "time_ps", "temp_k", "pot_kj", "ns_per_day", "vram_mib", "evap_count"}
    ├── traj.xtc         # 或 traj.dmtj（变粒子数蒸发轨迹）
    └── molnova_scene.json
```

### 契约 3：`ecofig.style.v1` + `molnova.scene.v1`（全生态顶刊 2D + 3D 出图统一标准）

#### 3A. 2D 顶刊图表规范（`ecofig.style.v1` — 严格对齐 WaveCraft `chartTheme.ts` + ACS/JPCL 标准）
所有仓库（WaveCraft / GROMACS-Studio / GROMACS-GUI / MolForge / MolNova / DynaMol）必须遵守：
1. **画布与 UI 彻底解耦**：深色软件界面下，导出图默认强制纯白底 `#FFFFFF`（或 Alpha 透明底 `transparent-pub`），严禁混入深色 UI 边框。
2. **统一 4 套预设 + 4 套顶刊色盲友好调色板**：
   - `acs-bold`（默认）：纯白底、**Bold Arial / Helvetica**（中英文混排 `Arial + Times New Roman + Microsoft YaHei/SimSun`）、四面闭合黑框（`1.25 pt`）、四面内向主/次刻度、默认无杂乱网格；
   - `nature-clean`：极简 L 轴或细框（`1.1 pt`）、Helvetica/Arial Semibold、无网格；
   - `transparent-pub`：透明底纯黑粗体，直接拖入 PPT / Illustrator 组图；
   - `cn-thesis`：中文硕博论文宋体 + Times New Roman 粗体；
   - 调色板禁用 Matplotlib 默认 `tab10`！默认使用 WaveCraft 规范的 **`okabe-ito`**（`#0072B2`, `#D55E00`, `#009E73`, `#CC79A7`, `#E69F00`, `#56B4E9`, `#334155`）或 **`classic-br`**（`#0284C7`, `#E11D48`, `#10B981`）。
3. **严格数学与物理排版**：严禁出现 `Delta E_tot`、`sigma1(hw)`、`eta_CT` 等代码风格下划线，统一使用真数学排版（`$\Delta E_{\mathrm{tot}}$`、`$\sigma_1(\hbar\omega)$`、`$\eta_{\mathrm{CT}}$`、`$\mathrm{cm^2\;V^{-1}\;s^{-1}}$`）；严禁对物理符号应用 CSS `uppercase`；严禁在同一 X 轴强行拼接无关物理量。
4. **双格式交付**：每次出图同时支持 **600 DPI PNG / 无损 TIFF + 真矢量 SVG / PDF**，并附带可直接导入 Origin / DoubaoPlot 的标准 CSV 与 LaTeX (`booktabs`) / Word 三线表。

#### 3B. 3D 顶刊渲染移交清单（`molnova.scene.v1` — 对标并超越 VMD + Tachyon）

```json
{
  "schema": "molnova.scene.v1",
  "title": "PM6:BTP-ClFFCl Active Layer Morphology & IGMH",
  "preset": "journal-glossy-cpk",
  "background": "transparent",
  "projection": "orthographic",
  "resolution": [3840, 2160],
  "dpi": 600,
  "lighting": {
    "style": "ao-glossy-tachyon",
    "ao_samples": 32,
    "ao_ambient": 0.80,
    "ao_direct": 0.42,
    "shadows": "soft"
  },
  "inputs": {
    "structure": "dried_film.gro",
    "trajectory": "evap_film.dmtj",
    "topology": "dried_film.top",
    "volumetric_cubes": [
      { "path": "dg_inter.cub", "color_cube": "sl2r.cub", "isovalue": 0.004, "colormap": "bgr", "range": [-0.05, 0.05], "material": "glossy" }
    ]
  },
  "layers": [
    { "selection": "resname PM6", "style": "licorice", "radius_ang": 0.16, "color_mode": "uniform", "color": "#0072B2", "opacity": 0.85 },
    { "selection": "resname BTP", "style": "cpk_ball_stick", "ball_scale": 0.85, "bond_radius": 0.30, "material": "ao_chalky", "opacity": 1.0 }
  ]
}
```

---

## 三、DynaMol 路线图：GROMACS 通用能力补齐 + OPV 垂类护城河（`v1.17 → v2.0`）

| 维度 | DynaMol `v1.16.0` 已达成 | `v1.17 – v1.19` 补齐 GROMACS 通用能力 | `v2.0` OPV 垂类绝对护城河 |
| :--- | :--- | :--- | :--- |
| **力场与拓扑** | 组合规则 1/2/3、`nonbond_params`、CMAP、vsite 2/3/4、LINCS/SETTLE、4 fs HMR、SPME + `3dc` + 9-3 墙 | **表格势（Tabulated LJ/Bonded）**、**Martini 2/3 粗粒化（Reaction-Field + 弱键/角约束）**、**冻结组 `freezegrps`**、**外加恒定/交变电场 `electric-field`**、**能量分组 `energygrps`** | 原生 OPV 侧链/共轭骨架多尺度力场库 + 自动从 `CalChem` 导入二面角扫描与 RESP 电荷一键更新 `.itp` |
| **增强采样与自由能** | T-REMD、REST2、HREX、REUS、1D/2D WT-MetaD、WHAM、MBAR/BAR/TI | **通用 Pull 反应坐标**（距离/角度/二面角/矢量牵引 + SMD 恒速拉伸）、**Expanded Ensemble / AWH**、PLUMED 兼容接口 | 给受体二聚体解离 PMF 一键工作流 + 退火成膜多温 REST2 加速相分离 |
| **文件兼容与 GUI 接入** | 直读 `.gro`/`.top`/`.itp`/`.mdp`/`.xtc`，写 `.xtc`/`.dmtj`/`.gro`/`.pdb` | 兼容导出 GROMACS `.xvg` 能量表与标准 `.log` 统计段；新增 **`--telemetry-jsonl`** 实时进度流供 GROMACS-GUI / Studio 监控；新增 **`--molnova-scene`** 一键生成渲染清单 | 事务级多溶剂动态蒸发（CF/CB/o-XY/CN/DIO 真实气液蒸气压梯度控制）+ 实时界面演进推送至 MolNova |
| **硬件扩展** | 单卡全驻留 CUDA Graph（RTX 5060 Ti 145.7 ns/day）、自动跨架构 `sm_80..sm_120` | 多 GPU 独立副本自动调度（`--gpu-ids 0,1,2,3`）→ 跨卡/MPI 空间域分解（DD） | 单卡/多卡 50 万原子全尺寸 OPV 薄膜（$20\times 20\times 100\;\mathrm{nm}$）成膜 → CalChem $V_{ij}$ → KPM-TLT + 3D ToF IQE 闭环 |

---

## 四、6 套可直接复制执行的跨仓库联动专业提示词（Master Prompts）

以下每套提示词都已根据你对应仓库的**真实目录结构、技术栈与现有协议**定制，直接打开对应仓库粘给 Agent 即可落地：

---

### Prompt 1：联动 `osc-papers-daily` + `MolForge`（文献 PDF/DOCX 识图转 SMILES → 3D → 多引擎总调度台）

```markdown
你正在开发 `MolForge`（MolForge Studio，Electron 35 + WebGPU + Rust `molforge-core`）。请将其升级为「有机光电（OPV/OSC）多引擎统一前处理与调度中枢」，严格遵循全局 8 条工程红线（零硬编码路径、零生产 `.unwrap()`、不重复造大轨迹渲染器或 MD 引擎轮子）。

请按以下 4 个任务逐步实现并验证：
1. **文献分子识别入口（对接 `osc-papers-daily` 的 `opv.molecule.v1` 协议）**：
   - 新增「文献分子导入（PDF / DOCX / 化学结构截图）」模块：支持提取文档中的分子结构图或直接上传截图，通过可插拔 OCSR 后端（优先本地开放引擎如 DECIMER / MolScribe / OSRA，或用户自配多模态模型 API，严禁硬编码 Key/本地盘符）识别为规范化 SMILES，并用 RDKit/Indigo 做价键合法性校验与 2D 化学式二次交互修正；
   - 支持直接导入/导出 `opv.molecule.v1` JSON（含 DOI、分子名、Donor/Acceptor/Additive 角色、SMILES、PCE/Voc/Jsc/FF 元数据）。
2. **3D 构型生成与 OPV 复合物/共混体系搭建**：
   - 2D 编辑区同步生成低能 3D 构象（支持多构象筛选、给受体 $\pi$-$\pi$ 堆叠二聚体搭建、Packmol 风格薄膜/溶液周期盒子打包）；
   - 扩展 `molforge.provenance.v1` 溯源包，记录从 SMILES → 3D 构象 → 力场参数/电荷的完整 SHA-256 链。
3. **统一多量子化学 + 多 MD 引擎编排器**：
   - 量化引擎插件接口统一支持：**`CalChem`（首选原生高速核）** + `Gaussian 16`、`ORCA`、`REST`、`PySCF`、`xTB`、`Q-Chem`、`CP2K`、`VASP` 及 `MLIP (MACE/Orb/ONNX)`；所有外部引擎路径动态探测 `PATH`/环境变量，独立 `run_dir` 执行并带 `ActiveRunGuard` 清理；
   - 新增 **「导出至 MD 引擎」** 一键向导，输出标准 `dynamol.run_bundle.v1` 目录（相对路径 `.gro`/`.top`/`.itp`/`.mdp` + `workflow.json`），同时兼容 **`DynaMol`、`GROMACS`、`LAMMPS`** 三引擎一键移交，并支持一键拉起 `WaveCraft`（传 `.fchk`/`.molden`）与 `MolNova`（传 `molnova.scene.v1`）。
4. **验收门禁**：
   - 端到端跑通一条真实 OPV 分子闭环：SMILES/截图 → 2D 修正 → 3D 构象 → `CalChem` 生成 `.fchk` → 导出 `dynamol.run_bundle.v1`；
   - 补齐单元测试、`cargo clippy -- -D warnings`、前端 typecheck/vitest 与 `repo_redlines_audit.py . --strict`。
```

---

### Prompt 2：联动 `CalChem`（OPV 量化专用流水线：二聚体耦合 $V_{ij}$ / 重组能 $\lambda$ / RESP / `.fchk` 标准化）

```markdown
你正在开发 `CalChem`（纯 Rust + 多架构 CUDA 量子化学引擎）。请围绕「有机光电（OPV）多尺度跨尺度参数桥」做专项增强，严禁修改既有 Gaussian/PySCF 精度回归门槛，严禁引入重型 GUI 或硬编码路径。

请按以下 3 个任务实现并对照外部基准验证：
1. **OPV 电荷传输核心参数批处理子命令（`calchem opv-params`）**：
   - 支持读取 `MolForge` 或 `DynaMol`（`export_kmc_pairs`）导出的单分子与 $\pi$-$\pi$ 二聚体 `.xyz`/JSON 列表；
   - 实现四点法内重组能（$\lambda_h, \lambda_e$）自动化调度、基于投影二聚体轨道（POD2L / DIPRO / Frontier MO 投影）的电子/空穴转移积分 $V_{ij}$ 批量计算，以及与 `DynaMolEngine.import_qc_couplings()` 100% 契约对齐的 `opv.qc_couplings.v1` JSON 输出。
2. **MD 力场定参桥接（RESP / CM5 电荷 & 柔性二面角扫描）**：
   - 输出标准 GROMACS/DynaMol 可直接 `#include` 的原子电荷补丁与势能面扫描 CSV（兼容 `MolForge` 自动拟合 `[ dihedraltypes ]`）；
   - 确保所有单点/优化任务均可无损导出与 `WaveCraft` / `Multiwfn 2026.12` 字节级兼容的 Gaussian v3 `.fchk`（已验证 `ΔE = 0.00e+00 Ha`）。
3. **跨引擎科学基准验收**：
   - 在典型 OPV 片段（如噻吩/BDT/IC 二聚体）上与 Gaussian 16 / PySCF 核对 $V_{ij}$、$\lambda$ 与 RESP 电荷误差，将实测误差表写入 `docs/NATIVE_METHOD_BOUNDARIES.md` 并通过 `cargo test --workspace --locked`、`cargo clippy -- -D warnings` 与 `repo_redlines_audit.py . --strict`。
```

---

### Prompt 3：联动 `WaveCraft`（确立全生态 `ecofig.style.v1` 母版 + 一键移交 `MolNova` 顶刊 3D 渲染）

```markdown
你正在维护 `WaveCraft`（Rust + React 19 / Three.js 波函数分析工作台，当前生态最高治理标杆）。请将其升级为「全生态 2D 顶刊图表规范源」并与 `MolNova` 打通 3D 顶刊渲染接力，严格保持 `0` 生产 `.unwrap()`、零硬编码与现有安全红线。

请完成以下 3 项升级：
1. **标准化 `ecofig.style.v1` 样式配置导入/导出**：
   - 将 `frontend/src/utils/chartTheme.ts` 中的预设（`acs-bold`、`nature-clean`、`transparent-pub`、`classic-serif`、`cn-thesis`）与 6 套调色板（含 `okabe-ito`）抽象为可导出的 `ecofig.style.v1` JSON 契约，并在图表浮窗 `FloatingPlotCard` 中支持「导出样式 JSON / 导入样式 JSON」以及 **1:1 物理印刷尺寸（如 `3.20 × 2.40 in @ 600 DPI` 或整栏 `6.50 in`）** 导出选项。
2. **一键移交 `MolNova`（`molnova.scene.v1` 场景包）**：
   - 在 ESP 出版套件、弱相互作用（IGMH/NCI）与 3D 轨道工作台增加「在 MolNova 中进行 600 DPI 出版级渲染」按钮；
   - 自动打包当前分子坐标、`.cub` 体积网格、`vtx.pdb` / 片段划分、BGR/BWR 色标范围与等值面阈值，生成 `molnova.scene.v1` JSON 并支持通过已配置的本机 `molnova` 可执行文件（白名单校验，禁止指向工作区/上传目录）一键唤起渲染。
3. **与 `MolForge` / `CalChem` 的无缝接力验证**：
   - 验证接收 `CalChem` `.fchk` 与 `MolForge` 导出目录时的零重算复用与完整回归测试（前端 `pnpm run typecheck && pnpm test && pnpm run build` + Rust `cargo test && cargo clippy -- -D warnings` + 无头浏览器 UI 冒烟）。
```

---

### Prompt 4：联动 `GROMACS-GUI` & `GROMACS-Studio`（原生接入 `DynaMol` 双引擎调度 + 统一出版级 2D 图表）

```markdown
你正在维护 `GROMACS-GUI`（PyQt5）与 `GROMACS-Studio`（Tauri 2 + React 19 + Rust `gmx-mcp`）。根据生态整体规划，我们**不**为 DynaMol 单独创建新 GUI 仓库，而是让你直接升级为「GROMACS + DynaMol 双引擎统一分子动力学工作台」。严格遵循零硬编码、`ActiveRunGuard` 进程回收、`-maxwarn 0` 审计与安全路径白名单红线。

请按以下 4 步实施：
1. **双引擎抽象层（`MdEngineAdapter`: `GROMACS (gmx)` | `DynaMol (dynamol CPU/CUDA)`）**：
   - 在设置页动态探测本机 `dynamol` 二进制（`DYNAMOL_BIN` / `PATH` / 缓存目录），支持一键切换引擎后端；
   - 当用户选择 `DynaMol` 时，直接复用现有 `.gro` / `.top` / `.itp` / `.mdp` 文件，通过 `dynamol.run_bundle.v1` 调用 `dynamol run` / `dynamol workflow` / `dynamol remd` / `dynamol analyze` / `dynamol transport`；
   - 对接 DynaMol 的 `--evap-z` 原位不停机蒸发（在「溶剂蒸发 SA」面板中自动对比提示：GROMACS 模式走多轮停机删溶剂，DynaMol 模式走单次 GPU 驻留事务蒸发零拓扑错位），并实时解析 `telemetry.jsonl` 驱动进度条、温度/势能曲线与显存监控。
2. **`GROMACS-Studio` MCP 扩展（`gmx-mcp`）**：
   - 在现有 14 个安全受控 MCP 工具中新增 `engine: "gromacs" | "dynamol"` 参数支持，允许 AI Agent 经由同一 MCP 协议安全编排 DynaMol 模拟与后处理。
3. **2D 出版图全面对齐 `ecofig.style.v1`（对齐 WaveCraft 标准）**：
   - `GROMACS-GUI`（Matplotlib）接入与 DynaMol/WaveCraft 一致的 `ACS Bold` / `Nature Minimal` / `Transparent Ink` 预设与 Okabe-Ito 调色板，支持 600 DPI PNG + 真矢量 SVG + Origin CSV；
   - `GROMACS-Studio`（ECharts `FloatingPlotCard`）增加 `ecofig.style.v1` 样式导入/导出与 OPV `dynamol analyze` / `transport` CSV（相纯度、$g(r)$、Herman $P_2$、ToF 瞬态光电流、KPM-TLT）一键出版作图。
4. **一键移交 `MolNova` 3D 渲染**：
   - 模拟完成后增加「用 MolNova 打开轨迹与形貌渲染」按钮，自动生成 `molnova.scene.v1`（含 `.gro`/`.xtc`/`.dmtj` 及给受体分组配色预设）。
   - 完成全套单元测试、安全红线扫描与 `repo_redlines_audit.py . --strict`。
```

---

### Prompt 5：联动 `MolNova`（对标并超越 VMD + Tachyon 的 600 DPI 顶刊 3D 渲染与 MD 后处理旗舰）

```markdown
你正在开发 `MolNova`（纯原生 Rust `wgpu` + `egui` + WGSL 分子、轨迹与体数据可视化引擎，已实测 32 万原子加载速度领先 VMD 1.7–3.3 倍、内存降 47%）。你的目标是将 MolNova 打磨为**视觉质感与出图效率全面超越 VMD + Tachyon** 的生态级科研可视化与 MD 后处理旗舰。

请按以下 4 个核心工程任务实施并做真实 600 DPI 视觉验收：
1. **超越 VMD + Tachyon 的出版级 3D 渲染引擎（`Journal Studio Renderer`）**：
   - 新增 **`Journal Glossy CPK + IGMH` 顶刊一键预设**（精准复现并超越 Multiwfn `IGM_inter.vmd` + Tachyon AO 质感）：球棍比例 `CPK 0.85 / bond 0.30`、哑光柔焦 `AOChalky` 原子材质 + 高光 `Glossy` BGR `[-0.05, +0.05]` 等值面、**高质量屏幕空间环境光遮蔽（GTAO/SSAO）+ 柔和接触阴影 + 离线多采样累积（Offline Progressive Accumulation / Path-Traced Shadow Pass，32–128 SPP）**；
   - 严格保证 Three.js/wgpu 线性色彩空间一致性（sRGB 顶点色与等值面 BGR/BWR 色标零发白失真），透明底 300/600 DPI PNG/TIFF 导出自带可选双单位 2D 矢量色标条与物理比例尺（Scale Bar，单位 `Å` / `nm`）。
2. **原生流式接入 `DynaMol` + `GROMACS` + `LAMMPS` 轨迹**：
   - 在现有 `.gro`/`.pdb`/`.xtc` 基础上，原生实现 **DynaMol `.dmtj` 变粒子数蒸发轨迹流式解码器**（支持拓扑版本切换与溶剂分子消失动画回放，零全量内存爆炸）；
   - 实现 `molnova.scene.v1` 场景契约解析与 CLI 无头批渲染模式（`molnova render scene.json --out fig.png --dpi 600`），让 `WaveCraft`、`MolForge`、`DynaMol`、`GROMACS-GUI/Studio` 全部能一键移交或脚本化批量出图。
3. **`molnova-science` 2D 后处理图表全面对齐 `ecofig.style.v1`**：
   - 统一内置图表（RMSD、RMSF、$R_g$、RDF $g(r)$、$\rho(z)$、Face-on/Edge-on 分布、RDG 散点、ESP 直方图）为 `ACS Bold` / `Nature Minimal` / `Transparent Ink` + Okabe-Ito 调色板，支持 600 DPI PNG + 真矢量 SVG + LaTeX/Word 三线表导出。
4. **视觉与性能硬门禁**：
   - 针对真实 32 万原子 OPV 薄膜与二聚体 IGMH 体系，用无头渲染产出 600 DPI 对比图并人工/视觉校验零裁切、零黑边、色标与 3D 映射严格一致；通过 `cargo test --workspace`、`cargo clippy -- -D warnings` 与 `repo_redlines_audit.py . --strict`。
```

---

### Prompt 6：联动 `DynaMol` 下一阶段（`v1.17 → v2.0` GROMACS 全功能对齐 + 生态协议接口 + OPV 深度优化）

```markdown
你正在推进 `DynaMol`（`v1.17.0 → v2.0.0`，洁净室 Rust + CUDA 经典分子动力学引擎）。严格遵守 `AGENTS.md` 五条铁律（严禁修改 `PHYSICS_SPEC.md` 与 `ACCEPTANCE_CRITERIA.md`、严禁拷贝 GROMACS LGPL / LAMMPS GPL 源码、所有缓存隔离至 `.cache/`、`0` 生产 `.unwrap()`）。

请按以下 3 个里程碑推进：
1. **生态无缝接入接口（`v1.17.0`）**：
   - 为 `dynamol run` / `remd` / `workflow` 新增 `--telemetry-jsonl <path>` 实时遥测输出（供 `GROMACS-GUI` / `GROMACS-Studio` / `MolForge` 实时刷新曲线与显存）；
   - 新增 `--xvg-out <dir>` 导出 GROMACS 兼容 `.xvg` 能量/温度/压强曲线，以及 `--molnova-scene <out.json>` 自动生成 `molnova.scene.v1` 场景清单（按给体/受体/溶剂模板自动分层着色）；
   - 扩展 `verification/pub_plot_style.py` 支持批量读取 `dynamol analyze` & `transport` 全部 CSV 生成 600 DPI 整栏 `6.50 in` 组图与真矢量 SVG。
2. **GROMACS 通用核心功能补齐（`v1.18.0`）**：
   - 实现 `freezegrps`（冻结基底/电极原子）、外加静/交变电场 `--efield`（对标 GROMACS `electric-field-x/y/z`）、`energygrps` 组分间相互作用能实时分解（D–D / A–A / D–A / 溶剂交互能，OPV 核心刚需）、通用矢量/距离/二面角 Pull 与恒速拉伸 SMD，以及 Martini 粗粒化所需 Reaction-Field 与表格势支持；
   - 每一项新物理项必须通过三层裁决：L1 力与仿射盒微扰维里有限差分（`< 1e-7`）+ L2 GROMACS 2026.3 双精度 `gmx_d` 逐原子对齐 + 独立只读物理审计。
3. **OPV 垂类极限优化与多卡扩展（`v1.19.0 – v2.0.0`）**：
   - 实现 `--gpu-ids` 多 GPU 并发 REMD/REST2/HREX 副本调度；
   - 强化「自然真空蒸气压梯度蒸发」模式（真实蒸发潜热局域控温监控 + 动态界面张力统计），并打通 `MolForge` → `CalChem`（$V_{ij}$ / $\lambda$ / RESP）→ `DynaMol`（15–50 万原子成膜 + KPM-TLT + ToF IQE）→ `MolNova`（600 DPI 3D 形貌与堆叠渲染）全自动端到端基准流水线。
```

---

## 五、防失控的四阶段落地执行顺序（强烈建议按此推进）

为了避免同时改 8 个仓库导致接口来回返工，请严格按 **「先定契约 → 再打通渲染与出图 → 再接入 GUI → 最后冲刺引擎深水区」** 的顺序分四阶段执行：

| 阶段 | 执行顺序 | 涉及仓库 | 本阶段里程碑（可验证的接缝闭环） |
| :--- | :---: | :--- | :--- |
| **Phase 0（已完成）** | 立即 | `DynaMol` | 仓库治理对齐 WaveCraft + 六端 `v1.16.0` 全绿 + 新增 `pub_plot_style.py` 出版级图表引擎并重绘 `v1.15`/`v1.16` 展示图 |
| **Phase 1（视觉与出图立竿见影）** | 第 1 周 | `MolNova` → `WaveCraft` | ① `MolNova` 上线 **Journal Glossy CPK/IGMH 离线累积 AO 渲染器 + `.dmtj` 流式解码 + `molnova.scene.v1` CLI**；② `WaveCraft` 导出 `ecofig.style.v1` + 一键移交 `MolNova`。**立刻把所有仓库的 2D/3D 门面图拉升到 Nature/JACS 级别！** |
| **Phase 2（让 DynaMol 拥有两个现成顶配 GUI）** | 第 2 周 | `DynaMol (v1.17)` → `GROMACS-Studio` / `GROMACS-GUI` | ① `DynaMol` 加 `--telemetry-jsonl`、`--xvg-out`、`--molnova-scene`；② `GROMACS-Studio` 与 `GROMACS-GUI` 加 `Engine: GROMACS \| DynaMol` 切换器并一键唤起 `MolNova`。**零新建仓库，DynaMol 立刻获得桌面 GUI + MCP + 出版级 3D！** |
| **Phase 3（打通文献到计算的前半程闭环）** | 第 3–4 周 | `osc-papers-daily` → `MolForge` → `CalChem` | ① `osc-papers-daily` + `MolForge` 打通 PDF/DOCX 识图 OCSR → SMILES → 3D；② `MolForge` 统一调度 `CalChem`/9 大外置引擎并导出 `dynamol.run_bundle.v1`；③ `CalChem` 上线 `opv-params` 批算 $V_{ij}/\lambda$/RESP 直连 `DynaMol`。 |
| **Phase 4（引擎通用化与学术影响力爆发）** | 持续迭代 | `DynaMol (v1.18–v2.0)` | 补齐 `energygrps`、`freezegrps`、`efield`、通用 Pull/SMD、Martini CG 与多 GPU 副本调度；用整套 **8 仓库全自研流水线** 跑出一篇真实 OPV 顶刊体系的完整演示案例（含 MolNova 600 DPI 薄膜 3D 图 + WaveCraft ESP/IGMH 图 + DynaMol KPM-TLT/ToF 图），做成全生态 Showcase 发到 GitHub 与计算化学公社！ |

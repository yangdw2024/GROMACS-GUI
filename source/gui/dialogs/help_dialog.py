#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
帮助对话框
"""

from gui.i18n import get_language, tr
from gui.qt_compat import (
    QDialog,
    QPushButton,
    Qt,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

_HELP_TABS = (
    ("intro", "help_tab_intro"),
    ("md", "help_tab_md"),
    ("script", "help_tab_script"),
    ("analysis", "help_tab_analysis"),
    ("mdp", "help_tab_mdp"),
    ("ndx", "help_tab_ndx"),
)

_HELP_CONTENT_ZH = {
    "intro": """GROMACS GUI 分子动力学模拟平台

这是一个基于 PySide6 / PyQt5 双栈的 GROMACS 可视化工作台，帮助用户高效完成分子动力学模拟与有机光电（OPV）薄膜科研全流程。

主要功能模块：
1. 分子动力学模拟 - 能量最小化、NVT/NPT平衡、生产模拟、SA溶剂蒸发与退火
2. 模拟监控 - 实时查看温度、压力、势能与总能量曲线
3. MDP编辑器 - 可视化编辑与校验模拟参数文件
4. 快速脚本 - 一键生成常用模拟与分析脚本
5. 结果分析 - RMSD、RDF、氢键、SASA、PCA等分析

支持三种脚本类型：
- PowerShell (.ps1) - Windows PowerShell脚本
- Batch (.bat) - Windows批处理脚本
- Shell 命令 - Linux/macOS命令行脚本

使用前请确保：
1. 已安装 GROMACS 并正确检测/配置可执行路径
2. 已选择有效的工作目录
3. 已准备好输入文件（.gro, .top, .mdp 等）
""",
    "md": """分子动力学模拟模块

支持以下模拟步骤：
1. 能量最小化 (EM)
   - EM-1: 最速下降法（steep），初步消除原子重叠
   - EM-2: 共轭梯度法（cg），精细优化结构

2. 离子化 (Ionize)
   - 在体系中添加反离子中和净电荷

3. NVT平衡 (恒温恒容)
   - 在恒定温度和体积下进行预平衡
   - 推荐时间：100 ps - 1 ns

4. NPT平衡 (恒温恒压)
   - 在恒定温度和压力下平衡体系密度
   - NPT-1: 初始平衡（100 ps - 1 ns）
   - NPT-2: 扩展平衡（500 ps - 5 ns）

5. MD生产模拟
   - 长时间生产轨迹采样（默认 10 ns，可按需调整）

6. SA溶剂蒸发
   - 逐步移除溶剂分子并弛豫，模拟有机薄膜成膜过程
   - 每轮 10 ps，可配置总轮数（如 100 轮）

7. 退火模拟
   - 升温-保温-降温温度循环模拟
""",
    "script": """快速脚本模板

预定义模板说明：
1. 能量最小化 - 完整EM流程（EM-1 + EM-2）
2. 完整MD流程 - EM + NVT + NPT + MD全流程
3. RMSD分析 - 计算参考组原子相对初始结构的RMSD
4. RDF分析 - 径向分布函数分析
5. 氢键分析 - 统计体系中的氢键数量
6. SASA分析 - 溶剂可及表面积分析
7. PCA分析 - 主成分分析（需先进行轨迹去平动/转动拟合）
8. NVT - 恒温平衡模拟
9. NPT - 恒压平衡模拟
10. MD - 生产模拟

NFA-A / OPV 专用模板：
11. NFA-A EM+NPT - NFA-A体系专用EM+NPT流程
12. NFA-A SA蒸发 - NFA-A体系溶剂蒸发流程
13. NFA-A MD-1 - NFA-A体系MD-1生产模拟（10 ns）
14. NFA-A evapDIO - NFA-A体系蒸发动力学分析

管理自定义模板：
- 添加：创建新的自定义脚本模板
- 编辑：修改已有模板
- 删除：移除不需要的模板
- 模板保存在 templates.json 文件中

模板变量说明：
{gmx} - GROMACS命令路径
{nt} - 线程数
{pwd} - 当前工作目录
""",
    "analysis": """结果分析模块

1. RMSD分析
   - 计算原子位置相对于参考结构的均方根偏差
   - 输入：traj.xtc, index.ndx, conf.gro

2. RDF分析
   - 径向分布函数，描述原子/分子间距离分布
   - 输入：traj.xtc, index.ndx, conf.gro
   - 输出：rdf.xvg

3. 氢键分析
   - 统计体系中氢键的数量和寿命
   - 输入：traj.xtc, index.ndx, conf.gro
   - 输出：hbond.xvg, hbond_analysis.xvg

4. SASA分析
   - 溶剂可及表面积分析
   - 输入：traj.xtc, index.ndx, conf.gro
   - 输出：sasa.xvg

5. PCA分析
   - 主成分分析，提取主要集体运动模式
   - 需先做轨迹拟合（gmx trjconv -fit rot+trans）
   - 输入：traj_fit.xtc, index.ndx, conf.gro
   - 输出：eigenvalues.xvg, eigenvectors.trr, pcaprojection.xvg

6. 能量分析
   - 提取势能、动能、总能量等
   - 输入：ener.edr -> 输出：energy.xvg

7. 温度/压力分析
   - 提取温度、压力变化曲线
   - 输入：ener.edr -> 输出：temperature.xvg, pressure.xvg
""",
    "mdp": """MDP编辑器

MDP（Molecular Dynamics Parameters）文件定义 GROMACS 模拟参数。

常用参数说明：

模拟类型：
- integrator: 积分器类型（md, md-vv, steep, cg）
- nsteps: 总步数
- dt: 时间步长（单位：ps，例如 0.002 ps = 2 fs）

温度耦合：
- tcoupl: 温度耦合算法（推荐 V-rescale）
- tc-grps: 温度耦合组
- tau_t: 温度耦合时间常数（ps）
- ref_t: 参考温度（K）

压力耦合：
- pcoupl: 压力耦合算法（推荐 C-rescale 或 Parrinello-Rahman）
- tau_p: 压力耦合时间常数（ps）
- ref_p: 参考压力（bar）
- compressibility: 等温压缩率（bar^-1）

约束：
- constraints: 约束类型（none, h-bonds, all-bonds）
- constraint_algorithm: 约束算法（LINCS, SHAKE）

邻域搜索：
- cutoff-scheme: 截断方案（GROMACS 2020+ 统一使用 Verlet）
- rlist: 邻域列表截断半径（nm）
- rcoulomb: 库仑相互作用截断半径（nm）
- rvdw: 范德华相互作用截断半径（nm）

输出控制：
- nstxout-compressed: 压缩轨迹 (.xtc) 输出频率
- nstenergy: 能量输出频率
- nstlog: 日志输出频率

预定义模板：
- EM-1 / EM-2: 能量最小化
- NPT-1 / NPT-2: 平衡模拟
- MD / MD2: 生产模拟
- SA溶剂蒸发 / 退火模拟
""",
    "ndx": """索引文件 (.ndx)

索引文件用于定义原子组，在 GROMACS 模拟和分析中非常重要。

用途：
- 定义温度耦合组（tc-grps）
- 选择特定原子组进行分析（RMSD、RDF、SASA 等）
- 定义能量组（energygrps）
- 指定位置限制的原子组

常见选择表达式（适用于 gmx select）：
- 'protein' - 选择所有蛋白质原子
- 'resname LIG' - 选择指定残基名
- 'resname SOL' - 选择水分子
- 'backbone' - 选择主链原子
- 'name CA' - 选择 α-碳原子
- 'chain A' - 选择 A 链
- 'resid 1 to 100' - 选择 1-100 号残基
- 'not water' - 选择非水原子
- 'within 0.5 of group Protein' - 选择目标组周围 0.5 nm 内的原子

创建索引文件：
- 交互式创建：gmx make_ndx -f conf.gro -o index.ndx
- 非交互式选择：gmx select -s conf.gro -on index.ndx -select 'resname LIG'

在分析中使用索引文件：
大多数分析命令支持 -n 参数指定索引文件：
gmx rms -f md.xtc -s md.tpr -o rmsd.xvg -n index.ndx
gmx rmsf -f md.xtc -s md.tpr -o rmsf.xvg -n index.ndx -res
""",
}

_HELP_CONTENT_EN = {
    "intro": """GROMACS GUI Molecular Dynamics Workbench

A PySide6 / PyQt5 desktop workbench for GROMACS molecular dynamics simulations and organic photovoltaic (OPV) thin-film workflows.

Core Modules:
1. MD Simulation - Energy minimization, NVT/NPT equilibration, production MD, solvent evaporation (SA), and simulated annealing
2. Simulation Monitor - Live curves for temperature, pressure, potential energy, and total energy
3. MDP Editor - Visual parameter editing, preset templates, and validation
4. Quick Scripts - One-click script generation for common workflows
5. Analysis - RMSD, RDF, hydrogen bonds, SASA, PCA, and energy analysis

Supported Script Formats:
- PowerShell (.ps1) - Windows PowerShell scripts
- Batch (.bat) - Windows batch scripts
- Shell (.sh) - Linux/macOS shell scripts

Before Starting:
1. Ensure GROMACS is installed and detected in the binary selector
2. Select a valid working directory
3. Prepare your input files (.gro, .top, .mdp, etc.)
""",
    "md": """Molecular Dynamics Simulation Module

Supported Simulation Stages:
1. Energy Minimization (EM)
   - EM-1: Steepest descent (steep) to remove steric clashes
   - EM-2: Conjugate gradient (cg) for finer relaxation

2. Ionization (genion)
   - Add counter-ions to neutralize net system charge

3. NVT Equilibration (Constant T, V)
   - Stabilize temperature at constant volume
   - Typical duration: 100 ps - 1 ns

4. NPT Equilibration (Constant T, P)
   - Equilibrate density at target temperature and pressure
   - NPT-1: Initial equilibration (100 ps - 1 ns)
   - NPT-2: Extended equilibration (500 ps - 5 ns)

5. Production MD
   - Long-time trajectory sampling (default 10 ns, customizable)

6. Solvent Evaporation (SA)
   - Iteratively remove solvent molecules and relax the thin film
   - Configurable cycles (e.g., 10 ps per cycle x 100 cycles)

7. Simulated Annealing
   - Controlled heating, holding, and cooling temperature cycles
""",
    "script": """Quick Script Templates

Built-in Templates:
1. Energy Minimization - Full EM pipeline (EM-1 + EM-2)
2. Full MD Pipeline - EM + NVT + NPT + Production MD
3. RMSD Analysis - Compute RMSD against a reference structure
4. RDF Analysis - Radial distribution function
5. H-Bond Analysis - Hydrogen bond counts and lifetimes
6. SASA Analysis - Solvent-accessible surface area
7. PCA Analysis - Principal component analysis (requires fitted trajectory)
8. NVT - Constant-temperature equilibration
9. NPT - Constant-pressure equilibration
10. MD - Production MD run

NFA-A / OPV Templates:
11. NFA-A EM+NPT - Equilibration workflow for NFA-A systems
12. NFA-A SA Evaporation - Solvent evaporation workflow
13. NFA-A MD-1 - Production MD (10 ns)
14. NFA-A evapDIO - Evaporation dynamics analysis

Managing Custom Templates:
- Add: Create a new custom script template
- Edit: Modify an existing template
- Delete: Remove an unneeded template
- Saved in templates.json

Template Placeholders:
{gmx} - GROMACS executable path
{nt} - Thread count
{pwd} - Current working directory
""",
    "analysis": """Analysis Module

1. RMSD Analysis
   - Root-mean-square deviation relative to a reference structure
   - Inputs: traj.xtc, index.ndx, conf.gro

2. RDF Analysis
   - Radial distribution function of interatomic/intermolecular distances
   - Inputs: traj.xtc, index.ndx, conf.gro -> Output: rdf.xvg

3. Hydrogen Bond Analysis
   - Number and lifetime statistics of hydrogen bonds
   - Inputs: traj.xtc, index.ndx, conf.gro -> Outputs: hbond.xvg, hbond_analysis.xvg

4. SASA Analysis
   - Solvent-accessible surface area
   - Inputs: traj.xtc, index.ndx, conf.gro -> Output: sasa.xvg

5. PCA Analysis
   - Principal component analysis for collective motions
   - Fit trajectory first (gmx trjconv -fit rot+trans)
   - Outputs: eigenvalues.xvg, eigenvectors.trr, pcaprojection.xvg

6. Energy Analysis
   - Extract potential, kinetic, and total energy from ener.edr -> energy.xvg

7. Temperature / Pressure Analysis
   - Extract temperature and pressure curves from ener.edr -> temperature.xvg, pressure.xvg
""",
    "mdp": """MDP Editor

MDP (Molecular Dynamics Parameters) files control GROMACS simulation settings.

Common Parameters:

Run Control:
- integrator: Integration algorithm (md, md-vv, steep, cg)
- nsteps: Total number of steps
- dt: Integration timestep in ps (e.g., 0.002 ps = 2 fs)

Temperature Coupling:
- tcoupl: Thermostat algorithm (V-rescale recommended)
- tc-grps: Temperature coupling groups
- tau_t: Coupling time constant (ps)
- ref_t: Reference temperature (K)

Pressure Coupling:
- pcoupl: Barostat algorithm (C-rescale or Parrinello-Rahman recommended)
- tau_p: Coupling time constant (ps)
- ref_p: Reference pressure (bar)
- compressibility: Isothermal compressibility (bar^-1)

Constraints:
- constraints: Bond constraints (none, h-bonds, all-bonds)
- constraint_algorithm: Constraint solver (LINCS, SHAKE)

Neighbor Searching:
- cutoff-scheme: Verlet (required in modern GROMACS 2020+)
- rlist: Neighbor list cut-off (nm)
- rcoulomb: Electrostatic cut-off (nm)
- rvdw: Van der Waals cut-off (nm)

Output Control:
- nstxout-compressed: Compressed trajectory (.xtc) output interval
- nstenergy: Energy output interval
- nstlog: Log output interval

Preset Templates:
- EM-1 / EM-2: Energy minimization
- NPT-1 / NPT-2: Equilibration
- MD / MD2: Production MD
- SA Solvent Evaporation / Simulated Annealing
""",
    "ndx": """Index Files (.ndx)

Index files define custom atom groups used across GROMACS simulations and analysis.

Common Uses:
- Temperature coupling groups (tc-grps)
- Atom selection for RMSD, RDF, SASA, and other analyses
- Energy monitoring groups (energygrps)
- Position restraint groups

Example Selection Expressions (for gmx select):
- 'protein' - All protein atoms
- 'resname LIG' - Atoms belonging to residue LIG
- 'resname SOL' - Solvent molecules
- 'backbone' - Polymer/protein backbone atoms
- 'name CA' - Alpha-carbon atoms
- 'chain A' - Chain A atoms
- 'resid 1 to 100' - Residues 1 through 100
- 'not water' - All non-water atoms
- 'within 0.5 of group Protein' - Atoms within 0.5 nm of Protein

Creating Index Files:
- Interactive: gmx make_ndx -f conf.gro -o index.ndx
- Non-interactive: gmx select -s conf.gro -on index.ndx -select 'resname LIG'

Using Index Files in Analysis:
Pass -n index.ndx to analysis tools:
gmx rms -f md.xtc -s md.tpr -o rmsd.xvg -n index.ndx
gmx rmsf -f md.xtc -s md.tpr -o rmsf.xvg -n index.ndx -res
""",
}


# =============================================================================
# 帮助对话框
# =============================================================================
class HelpDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("help_window_title"))
        self.resize(800, 600)
        self._create_ui()

    def _create_ui(self):
        main_layout = QVBoxLayout(self)

        is_en = str(get_language()).lower().startswith("en")
        content_map = _HELP_CONTENT_EN if is_en else _HELP_CONTENT_ZH

        self.tab_widget = QTabWidget()
        for key, title_key in _HELP_TABS:
            tab = QWidget()
            layout = QVBoxLayout(tab)
            editor = QTextEdit()
            editor.setReadOnly(True)
            editor.setText(content_map[key])
            layout.addWidget(editor)
            self.tab_widget.addTab(tab, tr(title_key))

        main_layout.addWidget(self.tab_widget)

        self.close_btn = QPushButton(tr("help_btn_close"))
        self.close_btn.clicked.connect(self.close)
        main_layout.addWidget(self.close_btn, alignment=Qt.AlignRight)

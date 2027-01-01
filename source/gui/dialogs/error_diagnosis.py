#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
错误诊断器与错误诊断对话框
"""

import html
import re

from gui.i18n import get_language, tr
from gui.qt_compat import (
    QApplication,
    QDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)


# =============================================================================
# 错误诊断器
# =============================================================================
class ErrorDiagnoser:
    _ERROR_PATTERNS = [
        {
            "pattern": r"(?i)file.*not.*found|cannot.*find.*file|no.*such.*file.*or.*directory|cannot.*open.*file",
            "error_type": "文件不存在",
            "error_type_en": "File Not Found",
            "severity": "high",
            "description": "输入文件不存在或无法打开",
            "description_en": "Input file does not exist or cannot be opened",
            "suggestions": [
                "检查文件路径是否正确",
                "确保所有输入文件（如PDB、GRO、TOP、MDP）都在工作目录中",
                "确认文件名拼写正确",
                "检查文件是否被其他程序占用",
                "使用浏览按钮重新选择文件",
            ],
            "suggestions_en": [
                "Verify that the file path is correct",
                "Ensure all input files (PDB, GRO, TOP, MDP) are in the working directory",
                "Check the file name spelling",
                "Ensure the file is not locked by another application",
                "Use the Browse button to re-select the file",
            ],
        },
        {
            "pattern": r"(?i)fatal.*error.*topology|topology.*error|missing.*topology|cannot.*find.*atom.*type.*in.*topology",
            "error_type": "拓扑错误",
            "error_type_en": "Topology Error",
            "severity": "high",
            "description": "拓扑文件存在问题，可能缺少定义或参数",
            "description_en": "Topology file has issues such as missing definitions or parameters",
            "suggestions": [
                "检查topol.top文件是否完整",
                "确保所有include的itp文件都存在",
                "验证posre.itp文件是否正确生成",
                "检查原子类型是否在力场中定义",
                "使用pdb2gmx重新生成拓扑",
            ],
            "suggestions_en": [
                "Check whether topol.top is complete",
                "Ensure all included .itp files exist",
                "Verify that posre.itp was generated properly",
                "Confirm all atom types are defined in the selected force field",
                "Regenerate the topology with pdb2gmx if applicable",
            ],
        },
        {
            "pattern": r"(?i)out.*of.*memory|memory.*allocation.*failed|not.*enough.*memory|insufficient.*memory",
            "error_type": "内存不足",
            "error_type_en": "Out of Memory",
            "severity": "high",
            "description": "系统内存不足，无法完成计算",
            "description_en": "Insufficient system memory to complete the calculation",
            "suggestions": [
                "减少模拟体系规模",
                "降低网格参数（如fourierspacing）",
                "减少-np或-nt线程数",
                "关闭其他占用内存的程序",
                "考虑增加系统物理内存",
                "启用内存限制选项",
            ],
            "suggestions_en": [
                "Reduce the simulation system size",
                "Coarsen PME grid parameters (e.g., increase fourierspacing)",
                "Reduce -np or -nt thread count",
                "Close other memory-intensive applications",
                "Consider running on a machine with more RAM",
                "Enable the memory limit option",
            ],
        },
        {
            "pattern": r"(?i)cannot.*find.*gpu|cuda.*error|gpu.*not.*supported|gpu.*not.*found|nvidia.*error|opencl.*error",
            "error_type": "GPU错误",
            "error_type_en": "GPU Error",
            "severity": "high",
            "description": "GPU加速失败或GPU不可用",
            "description_en": "GPU acceleration failed or no compatible GPU is available",
            "suggestions": [
                "确保NVIDIA GPU驱动已安装并更新",
                "检查CUDA版本与GROMACS版本兼容",
                "确认系统中有可用的NVIDIA GPU",
                "尝试禁用GPU加速（使用CPU模式）",
                "检查-gpu_id参数是否正确",
                "使用nvidia-smi检查GPU状态",
            ],
            "suggestions_en": [
                "Ensure NVIDIA GPU drivers are installed and up to date",
                "Verify CUDA version compatibility with your GROMACS build",
                "Confirm a compatible GPU is available in the system",
                "Try disabling GPU acceleration (switch to CPU mode)",
                "Check that the -gpu_id argument is valid",
                "Run nvidia-smi to inspect GPU status",
            ],
        },
        {
            "pattern": r"(?i)syntax.*error|parse.*error|invalid.*syntax|unexpected.*token",
            "error_type": "语法错误",
            "error_type_en": "Syntax Error",
            "severity": "high",
            "description": "输入文件存在语法错误",
            "description_en": "Input file contains a syntax or parsing error",
            "suggestions": [
                "检查MDP文件格式（等号两边应有空格）",
                "验证所有参数值是否正确",
                "确保注释以分号开头",
                "检查TOP文件中的include语法",
                "使用MDP编辑器验证格式",
            ],
            "suggestions_en": [
                "Check MDP file syntax (spaces around '=' signs)",
                "Verify that all parameter values are valid",
                "Ensure comments start with a semicolon (;)",
                "Verify #include syntax in the .top file",
                "Validate formatting in the built-in MDP Editor",
            ],
        },
        {
            "pattern": r"(?i)permission.*denied|access.*denied|cannot.*write.*to.*file|read.*only.*file",
            "error_type": "权限问题",
            "error_type_en": "Permission Denied",
            "severity": "high",
            "description": "没有足够的权限读写文件",
            "description_en": "Insufficient permissions to read or write files",
            "suggestions": [
                "确保工作目录有写入权限",
                "检查目标文件是否被其他程序锁定",
                "尝试以管理员身份运行程序",
                "检查输出目录是否存在",
                "确保磁盘没有被写保护",
            ],
            "suggestions_en": [
                "Ensure the working directory is writable",
                "Check whether the target file is locked by another program",
                "Try running with elevated permissions if needed",
                "Verify that the output directory exists",
                "Ensure the disk is not write-protected",
            ],
        },
        {
            "pattern": r"(?i)version.*mismatch|not.*compatible|incompatible.*version|version.*conflict",
            "error_type": "版本不兼容",
            "error_type_en": "Version Mismatch",
            "severity": "high",
            "description": "文件或组件版本不兼容",
            "description_en": "File or component versions are incompatible",
            "suggestions": [
                "检查TPR文件与GROMACS版本是否匹配",
                "使用相同版本的GROMACS重新编译TPR",
                "更新GROMACS到最新版本",
                "检查PLUMED版本兼容性",
                "验证力场文件版本",
            ],
            "suggestions_en": [
                "Check that the TPR file matches your GROMACS version",
                "Recompile the TPR file with the same GROMACS version",
                "Update GROMACS to a compatible version",
                "Verify PLUMED version compatibility",
                "Check force field file version compatibility",
            ],
        },
        {
            "pattern": r"(?i)invalid.*argument|unknown.*option|bad.*argument|illegal.*option|unknown.*flag",
            "error_type": "参数错误",
            "error_type_en": "Invalid Argument",
            "severity": "high",
            "description": "命令行参数无效或不被识别",
            "description_en": "Command-line argument or option is invalid or unrecognized",
            "suggestions": [
                "检查命令参数拼写是否正确",
                "验证参数顺序是否正确",
                "检查参数值是否在有效范围内",
                "参考GROMACS官方文档",
                "使用gmx <命令> -h查看帮助",
            ],
            "suggestions_en": [
                "Check command-line option spelling",
                "Verify the order of command arguments",
                "Ensure parameter values are within valid ranges",
                "Consult the official GROMACS documentation",
                "Run 'gmx <command> -h' to inspect supported flags",
            ],
        },
        {
            "pattern": r"(?i)cannot.*find.*force.*field|ff.*library.*not.*found|force.*field.*not.*found|unknown.*force.*field",
            "error_type": "力场问题",
            "error_type_en": "Force Field Not Found",
            "severity": "high",
            "description": "指定的力场不存在或无法加载",
            "description_en": "The specified force field does not exist or cannot be loaded",
            "suggestions": [
                "检查力场名称拼写是否正确",
                "确认力场文件已安装在GROMACS力场目录中",
                "尝试使用标准力场（如amber99sb-ildn）",
                "检查GMXLIB环境变量是否正确设置",
                "重新安装GROMACS力场文件",
            ],
            "suggestions_en": [
                "Verify the force field name spelling",
                "Confirm the force field directory is installed in GROMACS share/top",
                "Try a standard force field (e.g., amber99sb-ildn or oplsaa)",
                "Check whether the GMXLIB environment variable is set properly",
                "Reinstall or restore GROMACS force field files",
            ],
        },
        {
            "pattern": r"(?i)unknown.*atom.*type|cannot.*find.*atom.*type|undefined.*atom.*type|atom.*type.*not.*found",
            "error_type": "原子类型错误",
            "error_type_en": "Unknown Atom Type",
            "severity": "high",
            "description": "拓扑中包含未定义的原子类型",
            "description_en": "Topology references an undefined atom type",
            "suggestions": [
                "检查PDB文件中是否有不标准的原子名称",
                "使用-ignh参数忽略氢原子",
                "确认选择的力场支持所有原子类型",
                "手动编辑拓扑文件添加缺失的原子类型",
                "尝试使用其他力场（如gaff需要AmberTools预处理）",
            ],
            "suggestions_en": [
                "Check for non-standard atom names in the PDB/GRO file",
                "Use -ignh to regenerate hydrogens when using pdb2gmx",
                "Verify the selected force field defines all required atom types",
                "Ensure custom [ atomtypes ] entries are included in the topology",
                "Use an appropriate organic force field (e.g., GAFF/OPLS-AA via preprocessing)",
            ],
        },
        {
            "pattern": r"(?i)invalid.*box|box.*too.*small|box.*size.*error|box.*dimensions|cannot.*create.*box",
            "error_type": "盒子问题",
            "error_type_en": "Simulation Box Error",
            "severity": "medium",
            "description": "模拟盒子参数无效",
            "description_en": "Simulation box dimensions or settings are invalid",
            "suggestions": [
                "增大盒子尺寸或边距",
                "确保盒子足够容纳所有分子",
                "检查editconf参数是否正确",
                "验证PBC设置",
                "尝试使用更大的-d参数值",
            ],
            "suggestions_en": [
                "Increase the simulation box dimensions or padding margin",
                "Ensure the box is large enough to contain all molecules",
                "Verify editconf box parameters",
                "Check periodic boundary condition (PBC) settings",
                "Try increasing the -d distance value",
            ],
        },
        {
            "pattern": r"(?i)cannot.*solvate|solvent.*box.*too.*small|solvate.*error|no.*space.*for.*solvent",
            "error_type": "溶剂化错误",
            "error_type_en": "Solvation Error",
            "severity": "medium",
            "description": "无法向盒子中添加溶剂",
            "description_en": "Failed to add solvent molecules into the simulation box",
            "suggestions": [
                "增大盒子尺寸给溶剂留出空间",
                "检查结构是否超出盒子边界",
                "确保editconf已正确执行",
                "尝试使用更紧凑的盒子类型（如dodecahedron）",
                "检查水模型文件是否存在",
            ],
            "suggestions_en": [
                "Increase the box size to leave room for solvent molecules",
                "Check whether the solute extends outside the box boundaries",
                "Ensure editconf completed successfully before solvate",
                "Try a more compact box type (e.g., dodecahedron)",
                "Verify that the solvent coordinate file exists",
            ],
        },
        {
            "pattern": r"(?i)fft.*grid|pme.*grid|grid.*spacing|grid.*error|fourier.*grid",
            "error_type": "网格问题",
            "error_type_en": "PME / FFT Grid Error",
            "severity": "medium",
            "description": "PME/FFT网格参数有问题",
            "description_en": "PME/FFT grid spacing or dimension configuration failed",
            "suggestions": [
                "调整fourierspacing参数（推荐0.12-0.16）",
                "增大网格尺寸",
                "检查盒子尺寸与网格的兼容性",
                "尝试使用-sm all参数",
                "降低pme_order值",
            ],
            "suggestions_en": [
                "Adjust fourierspacing (recommended 0.12-0.16 nm)",
                "Increase grid dimensions or box size",
                "Check box dimensions against PME grid requirements",
                "Verify cut-off and domain decomposition settings",
                "Check pme_order setting (typically 4)",
            ],
        },
        {
            "pattern": r"(?i)lincs.*error|lincs.*warning|too.*many.*lincs.*warnings|constraint.*violation|shake.*error|bond.*constraint|can\s*not.*be.*settled",
            "error_type": "约束问题",
            "error_type_en": "Constraint / LINCS Error",
            "severity": "medium",
            "description": "约束算法遇到问题或体系出现数值不稳定",
            "description_en": "Constraint algorithm (LINCS/SHAKE/SETTLE) failed or system became unstable",
            "suggestions": [
                "减小时间步长（dt）",
                "增加lincs_iter或lincs_order",
                "检查结构中是否有不合理的键长",
                "尝试使用SHAKE替代LINCS",
                "重新运行能量最小化",
                "减少约束数量",
            ],
            "suggestions_en": [
                "Reduce the integration timestep (dt, e.g., 0.001 ps)",
                "Increase lincs_iter or lincs_order",
                "Inspect the initial structure for atomic overlaps or bad bond lengths",
                "Run a more thorough energy minimization before equilibration",
                "Try using SHAKE instead of LINCS if applicable",
                "Review constraints setting (e.g., h-bonds vs all-bonds)",
            ],
        },
        {
            "pattern": r"(?i)temperature.*coupling|tc-grps|tcoupl.*error|temperature.*group",
            "error_type": "温度耦合问题",
            "error_type_en": "Temperature Coupling Error",
            "severity": "medium",
            "description": "温度耦合参数配置错误",
            "description_en": "Temperature coupling parameters or groups are misconfigured",
            "suggestions": [
                "检查tc-grps是否定义了有效的组",
                "确保tau_t值合理（通常0.1-1.0 ps）",
                "验证ref_t值在合理范围内",
                "检查index文件中的组定义",
                "尝试使用tc-grps = System",
            ],
            "suggestions_en": [
                "Verify that tc-grps specifies valid index groups",
                "Ensure tau_t is reasonable (typically 0.1-1.0 ps)",
                "Confirm ref_t values are physically reasonable",
                "Check group definitions in index.ndx",
                "Try setting tc-grps = System for single-group coupling",
            ],
        },
        {
            "pattern": r"(?i)pressure.*coupling|pcoupl|barostat.*error|pressure.*group",
            "error_type": "压力耦合问题",
            "error_type_en": "Pressure Coupling Error",
            "severity": "medium",
            "description": "压力耦合参数配置错误",
            "description_en": "Pressure coupling (barostat) parameters are misconfigured",
            "suggestions": [
                "检查pcoupl类型是否支持当前模拟",
                "确保tau_p值合理（通常1.0-5.0 ps）",
                "验证ref_p值在合理范围内",
                "检查compressibility值",
                "尝试使用pcoupltype = isotropic",
            ],
            "suggestions_en": [
                "Check whether the chosen pcoupl barostat is supported (e.g., C-rescale)",
                "Ensure tau_p is reasonable (typically 1.0-5.0 ps)",
                "Verify ref_p values are physically reasonable",
                "Check the compressibility setting (e.g., 4.5e-5 bar^-1)",
                "Try pcoupltype = isotropic if anisotropic scaling is unstable",
            ],
        },
        {
            "pattern": r"(?i)cannot.*write.*to.*file|disk.*full|out.*of.*disk.*space|write.*error|disk.*error",
            "error_type": "输出文件问题",
            "error_type_en": "Output Write Error",
            "severity": "high",
            "description": "无法写入输出文件",
            "description_en": "Failed to write output file to disk",
            "suggestions": [
                "检查磁盘空间是否充足",
                "确保输出目录有写入权限",
                "检查输出文件名是否有效",
                "删除不再需要的旧文件释放空间",
                "尝试更换输出目录",
            ],
            "suggestions_en": [
                "Check available disk space",
                "Ensure the output directory has write permissions",
                "Verify that the output file name is valid",
                "Remove unneeded temporary or old trajectory files",
                "Try switching to a different output directory",
            ],
        },
        {
            "pattern": r"(?i)invalid.*format|format.*error|wrong.*format|corrupt.*file|file.*format",
            "error_type": "输入文件格式错误",
            "error_type_en": "Input File Format Error",
            "severity": "high",
            "description": "输入文件格式不正确或已损坏",
            "description_en": "Input file format is invalid or corrupted",
            "suggestions": [
                "检查PDB/GRO文件格式是否正确",
                "验证文件编码（使用UTF-8）",
                "检查文件是否被意外修改",
                "重新生成输入文件",
                "使用editconf转换文件格式",
            ],
            "suggestions_en": [
                "Check PDB/GRO column formatting and line structure",
                "Verify file encoding is plain UTF-8 without BOM issues",
                "Check whether the file was truncated or corrupted",
                "Regenerate the input structure file",
                "Use gmx editconf to convert or sanitize the structure format",
            ],
        },
        {
            "pattern": r"(?i)mpi.*error|openmp.*error|parallel.*error|thread.*error|cannot.*create.*thread",
            "error_type": "并行计算问题",
            "error_type_en": "Parallel / Threading Error",
            "severity": "medium",
            "description": "并行计算配置有问题",
            "description_en": "Parallel (MPI/OpenMP/thread) configuration error",
            "suggestions": [
                "减少-nt线程数",
                "检查MPI环境是否正确配置",
                "尝试使用单线程模式",
                "确保线程绑定正确（-pin on）",
                "检查系统资源限制",
            ],
            "suggestions_en": [
                "Reduce the -nt thread count",
                "Verify MPI / OpenMP runtime environment settings",
                "Try running in single-threaded mode (-nt 1)",
                "Check thread pinning options (-pin on / -pin auto)",
                "Inspect system CPU/thread resource limits",
            ],
        },
        {
            "pattern": r"(?i)checkpoint.*file|cannot.*read.*checkpoint|cpt.*error|restart.*error|continue.*error",
            "error_type": "检查点问题",
            "error_type_en": "Checkpoint Error",
            "severity": "medium",
            "description": "检查点文件无法读取或不兼容",
            "description_en": "Checkpoint (.cpt) file cannot be read or is incompatible",
            "suggestions": [
                "检查CPT文件是否存在",
                "确认CPT文件与TPR文件版本匹配",
                "尝试不使用-cpi参数重新运行",
                "检查CPT文件是否损坏",
                "使用-continuation = yes",
            ],
            "suggestions_en": [
                "Verify that the .cpt checkpoint file exists",
                "Confirm the .cpt file matches the .tpr file and GROMACS version",
                "Try restarting without the -cpi flag if starting fresh",
                "Check whether the .cpt file is corrupted or truncated",
                "Verify continuation = yes in the MDP file when resuming",
            ],
        },
        {
            "pattern": r"(?i)segmentation.*fault|segfault|crash|abort|terminate.*called",
            "error_type": "程序崩溃",
            "error_type_en": "Process Crash",
            "severity": "high",
            "description": "程序意外崩溃",
            "description_en": "The GROMACS process crashed or aborted unexpectedly",
            "suggestions": [
                "减少体系规模或模拟步数",
                "检查输入文件是否正确",
                "尝试使用调试模式运行",
                "更新GROMACS到最新版本",
                "检查硬件是否正常",
                "报告问题到GROMACS论坛",
            ],
            "suggestions_en": [
                "Inspect initial structure and topology for extreme overlaps",
                "Try running a smaller test system or shorter step count",
                "Test CPU-only execution to rule out GPU driver issues",
                "Update GROMACS or GPU drivers to a stable release",
                "Check system memory and hardware stability",
                "Inspect the full .log file for preceding warnings",
            ],
        },
        {
            "pattern": r"(?i)bond.*length.*warning|angle.*warning|dihedral.*warning|bad.*contact|clash",
            "error_type": "结构问题",
            "error_type_en": "Structure / Clash Warning",
            "severity": "low",
            "description": "结构中存在不良接触",
            "description_en": "Bad atomic contacts or geometric clashes detected in structure",
            "suggestions": [
                "增加能量最小化步数",
                "使用更严格的emtol值",
                "检查PDB文件中是否有异常原子位置",
                "使用editconf检查结构",
                "考虑修复初始结构",
            ],
            "suggestions_en": [
                "Increase the number of energy minimization steps",
                "Use a stricter emtol convergence threshold",
                "Inspect the structure for overlapping or misplaced atoms",
                "Check coordinates and box geometry with editconf",
                "Repair or re-pack the initial structure before EM",
            ],
        },
    ]

    def diagnose(self, error_message, command="", lang=None):
        text = error_message or ""
        active_lang = "en" if str(lang or get_language()).lower().startswith("en") else "zh"
        results = []
        for pattern_info in self._ERROR_PATTERNS:
            match = re.search(pattern_info["pattern"], text)
            if match:
                if active_lang == "en":
                    error_type = pattern_info.get("error_type_en", pattern_info["error_type"])
                    description = pattern_info.get("description_en", pattern_info["description"])
                    suggestions = list(pattern_info.get("suggestions_en", pattern_info["suggestions"]))
                else:
                    error_type = pattern_info["error_type"]
                    description = pattern_info["description"]
                    suggestions = list(pattern_info["suggestions"])
                results.append(
                    {
                        "error_type": error_type,
                        "description": description,
                        "suggestions": suggestions,
                        "severity": pattern_info["severity"],
                        "matched_text": match.group(0),
                    }
                )
        if not results:
            if active_lang == "en":
                results.append(
                    {
                        "error_type": "Unknown Error",
                        "description": "Unrecognized error type",
                        "suggestions": [
                            "Read the full GROMACS error log carefully",
                            "Verify all input files and paths",
                            "Consult the official GROMACS documentation",
                            "Search the GROMACS user forum for similar messages",
                            "Try simplifying the simulation parameters to isolate the issue",
                        ],
                        "severity": "medium",
                        "matched_text": "",
                    }
                )
            else:
                results.append(
                    {
                        "error_type": "未知错误",
                        "description": "无法识别的错误类型",
                        "suggestions": [
                            "仔细阅读错误信息",
                            "检查所有输入文件",
                            "参考GROMACS官方文档",
                            "在GROMACS论坛搜索解决方案",
                            "尝试简化模拟参数",
                        ],
                        "severity": "medium",
                        "matched_text": "",
                    }
                )
        return results

    def _extract_matched_text(self, text, pattern):
        match = re.search(pattern, text or "")
        if match:
            return match.group(0)
        return ""


# =============================================================================
# 诊断结果对话框
# =============================================================================
class ErrorDiagnosisDialog(QDialog):
    def __init__(self, parent=None, diagnoses=None):
        super().__init__(parent)
        self.setWindowTitle(tr("diag_window_title"))
        self.resize(700, 500)
        self._diagnoses = diagnoses or []
        self._create_ui()

    def _create_ui(self):
        main_layout = QVBoxLayout(self)

        summary_label = QLabel(tr("diag_summary_count").format(count=len(self._diagnoses)))
        summary_label.setStyleSheet("font-weight: bold; font-size: 14px; color: #1565C0;")
        main_layout.addWidget(summary_label)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setSpacing(12)

        for i, diag in enumerate(self._diagnoses):
            severity_color = self._get_severity_color(diag["severity"])
            severity_label = self._get_severity_label(diag["severity"])

            group = QGroupBox(
                tr("diag_group_title").format(
                    index=i + 1,
                    error_type=diag["error_type"],
                    severity=severity_label,
                )
            )
            group.setStyleSheet(f"QGroupBox {{ font-weight: bold; color: {severity_color}; }}")

            glayout = QVBoxLayout(group)

            safe_desc = html.escape(str(diag["description"]))
            desc_label = QLabel(f"<b>{html.escape(tr('diag_label_desc'))}</b> {safe_desc}")
            desc_label.setStyleSheet("color: #333;")
            desc_label.setWordWrap(True)
            glayout.addWidget(desc_label)

            if diag.get("matched_text"):
                safe_matched = html.escape(str(diag["matched_text"]))
                matched_label = QLabel(
                    f"<b>{html.escape(tr('diag_label_matched'))}</b> {safe_matched}"
                )
                matched_label.setStyleSheet("color: #666; font-family: Consolas; font-size: 11px;")
                matched_label.setWordWrap(True)
                glayout.addWidget(matched_label)

            suggestions_group = QGroupBox(tr("diag_group_suggestions"))
            sg_layout = QVBoxLayout(suggestions_group)

            for j, suggestion in enumerate(diag["suggestions"]):
                item_label = QLabel(f"{j + 1}. {suggestion}")
                item_label.setStyleSheet("color: #2E7D32; padding-left: 5px;")
                item_label.setWordWrap(True)
                sg_layout.addWidget(item_label)

            glayout.addWidget(suggestions_group)
            content_layout.addWidget(group)

        content_layout.addStretch()
        scroll_area.setWidget(content)
        main_layout.addWidget(scroll_area, stretch=1)

        button_layout = QHBoxLayout()
        button_layout.addStretch()
        self.btn_copy = QPushButton(tr("diag_btn_copy"))
        self.btn_copy.clicked.connect(self._on_copy)
        self.btn_close = QPushButton(tr("diag_btn_close"))
        self.btn_close.clicked.connect(self.close)
        button_layout.addWidget(self.btn_copy)
        button_layout.addWidget(self.btn_close)
        main_layout.addLayout(button_layout)

    def _get_severity_color(self, severity):
        if severity == "high":
            return "#D32F2F"
        elif severity == "medium":
            return "#F57C00"
        else:
            return "#FBC02D"

    def _get_severity_label(self, severity):
        if severity == "high":
            return tr("diag_sev_high")
        elif severity == "medium":
            return tr("diag_sev_medium")
        else:
            return tr("diag_sev_low")

    def _on_copy(self):
        text = self._generate_summary_text()
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(text)
        parent = self.parent()
        if parent is not None and hasattr(parent, "add_log"):
            parent.add_log(tr("diag_copied_log"), "success")

    def _generate_summary_text(self):
        lines = ["=" * 60, tr("diag_report_header"), "=" * 60]
        for i, diag in enumerate(self._diagnoses):
            lines.append(
                "\n"
                + tr("diag_report_item").format(
                    index=i + 1,
                    error_type=diag["error_type"],
                    severity=self._get_severity_label(diag["severity"]),
                )
            )
            lines.append(tr("diag_report_desc").format(desc=diag["description"]))
            if diag.get("matched_text"):
                lines.append(tr("diag_report_matched").format(matched=diag["matched_text"]))
            lines.append(tr("diag_report_suggestions"))
            for j, suggestion in enumerate(diag["suggestions"]):
                lines.append(f"  {j + 1}. {suggestion}")
        lines.append("\n" + "=" * 60)
        return "\n".join(lines)

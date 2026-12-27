# -*- coding: utf-8 -*-
"""
GROMACS 科研运行后置物理一致性与异常检测模块 (治理 Issue #2)

严格区分三类结果：
- PASS: 无阻断错误且结构/日志物理量均处于合理范围；
- WARNING: 出现可恢复的轻微警告（如零星 LINCS 警告、未发现正常结束脚注），需提醒用户核查；
- BLOCKED: 出现严重物理发散或结构损坏（如 NaN/Inf、Fatal Error、Too many LINCS warnings、
  水分子 SETTLE 崩溃、盒子体积坍塌或 GRO 原子数与实际行不匹配），必须阻断下游继承。

物理误报豁免声明：
- NPT 控压模拟中，凝聚相（如 10~20 nm 有机薄膜或水溶液盒子）的瞬时压力自然波动可达 ±500~2000 bar，
  此模块绝不因瞬时压力负值或大波动误报计算失败。
"""

from datetime import datetime
import hashlib
import json
import math
import os
import platform
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.io_safety import read_text_file_safe


@dataclass
class ValidationIssue:
    code: str
    severity: str  # "WARNING" | "BLOCKED"
    message: str
    recommendation: str = ""


@dataclass
class ValidationResult:
    status: str = "PASS"  # "PASS" | "WARNING" | "BLOCKED"
    issues: List[ValidationIssue] = field(default_factory=list)
    summary: str = ""

    def add_issue(self, code: str, severity: str, message: str, recommendation: str = ""):
        self.issues.append(ValidationIssue(code, severity, message, recommendation))
        if severity == "BLOCKED":
            self.status = "BLOCKED"
        elif severity == "WARNING" and self.status == "PASS":
            self.status = "WARNING"

    @property
    def has_errors(self) -> bool:
        return self.status == "BLOCKED" or any(i.severity in {"BLOCKED", "ERROR"} for i in self.issues)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status,
            "summary": self.summary,
            "issues": [
                {
                    "code": i.code,
                    "severity": i.severity,
                    "message": i.message,
                    "recommendation": i.recommendation,
                }
                for i in self.issues
            ],
        }


def validate_gro_structure(gro_path: str) -> ValidationResult:
    """校验 GRO 结构文件物理完整性：原子数对账、坐标有限性 (NaN/Inf)、正定盒子矢量"""
    res = ValidationResult(summary="GRO 结构校验通过")
    if not os.path.isfile(gro_path):
        res.add_issue("GRO_MISSING", "BLOCKED", f"GRO 文件不存在: {gro_path}", "请确认上一步骤已正确输出结构文件。")
        res.summary = res.issues[0].message
        return res

    try:
        lines = read_text_file_safe(gro_path).splitlines(keepends=True)
    except Exception as exc:
        res.add_issue("GRO_READ_ERROR", "BLOCKED", f"读取 GRO 文件失败: {exc}")
        res.summary = res.issues[0].message
        return res

    if len(lines) < 3:
        res.add_issue("GRO_TRUNCATED", "BLOCKED", f"GRO 文件行数过少 ({len(lines)} 行)", "结构文件已损坏或截断。")
        res.summary = res.issues[0].message
        return res

    try:
        declared_atoms = int(lines[1].strip())
    except ValueError:
        res.add_issue("GRO_BAD_COUNT", "BLOCKED", f"GRO 第 2 行原子数格式无效: {lines[1].strip()!r}")
        res.summary = res.issues[0].message
        return res

    atom_lines = lines[2:-1]
    if len(atom_lines) != declared_atoms:
        res.add_issue(
            "GRO_COUNT_MISMATCH",
            "BLOCKED",
            f"GRO 声明原子数 ({declared_atoms}) 与实际原子行数 ({len(atom_lines)}) 不一致",
            "可能发生磁盘写入截断或非法编辑，禁止继承此结构文件。"
        )
        res.summary = res.issues[-1].message
        return res

    # 检查坐标非有限数值 (NaN / Inf)
    for idx, line in enumerate(atom_lines, start=3):
        if len(line) < 44:
            res.add_issue("GRO_SHORT_LINE", "BLOCKED", f"第 {idx} 行格式不完整: {line.rstrip()!r}")
            res.summary = res.issues[-1].message
            return res
        try:
            x = float(line[20:28])
            y = float(line[28:36])
            z = float(line[36:44])
        except ValueError:
            res.add_issue("GRO_BAD_COORD", "BLOCKED", f"第 {idx} 行坐标存在非法字符: {line[20:44]!r}")
            res.summary = res.issues[-1].message
            return res
        if not (math.isfinite(x) and math.isfinite(y) and math.isfinite(z)):
            res.add_issue(
                "GRO_NON_FINITE_COORD",
                "BLOCKED",
                f"第 {idx} 行发现非有限数值坐标 (NaN/Inf): ({x}, {y}, {z})",
                "体系已发生数值爆炸，请检查初始接触、能量最小化或减小积分步长。"
            )
            res.summary = res.issues[-1].message
            return res

    # 检查末端盒子矢量 (至少 3 个浮点数且主对角线 > 0)
    box_parts = lines[-1].split()
    if len(box_parts) < 3:
        res.add_issue("GRO_BAD_BOX", "BLOCKED", f"GRO 末行盒子矢量不完整: {lines[-1].strip()!r}")
        res.summary = res.issues[-1].message
        return res
    try:
        box_vals = [float(v) for v in box_parts]
    except ValueError:
        res.add_issue("GRO_BAD_BOX", "BLOCKED", f"GRO 盒子矢量含非数值: {lines[-1].strip()!r}")
        res.summary = res.issues[-1].message
        return res

    if any(not math.isfinite(v) for v in box_vals) or box_vals[0] <= 0 or box_vals[1] <= 0 or box_vals[2] <= 0:
        res.add_issue(
            "GRO_COLLAPSED_BOX",
            "BLOCKED",
            f"GRO 盒子主轴尺寸无效或已坍塌: {box_vals[:3]}",
            "请检查模拟控压或盒子定义参数。"
        )
        res.summary = res.issues[-1].message
        return res

    return res


def validate_md_log(log_path: str) -> ValidationResult:
    """分析 GROMACS md.log 日志中的致命错误、LINCS 约束崩溃与非有限数值，容忍正常 NPT 压力波动"""
    res = ValidationResult(summary="MD 日志物理一致性校验通过")
    if not os.path.isfile(log_path):
        res.add_issue("LOG_MISSING", "WARNING", f"未找到日志文件: {log_path}")
        res.summary = res.issues[0].message
        return res

    try:
        content = read_text_file_safe(log_path)
    except Exception as exc:
        res.add_issue("LOG_READ_ERROR", "WARNING", f"读取日志失败: {exc}")
        res.summary = res.issues[0].message
        return res

    # 1. 致命错误检测
    if re.search(r"Fatal error|Segmentation fault|Program .* aborted", content, re.IGNORECASE):
        res.add_issue(
            "GMX_FATAL_ERROR",
            "BLOCKED",
            "日志中检测到 GROMACS Fatal error 或段错误 (Segmentation fault)",
            "请检查错误诊断日志定位初始结构冲突、拓扑参数缺失或硬件内存越界。"
        )

    # 2. 非有限数值 (NaN / Inf) 检测（仅匹配独立数值 token，排除单词如 'than'/'info' 及默认输入参数 epsilon-rf = inf）
    nonfinite_re = re.compile(r"(?<![A-Za-z])[-+]?(?:nan|inf)(?![A-Za-z])", re.IGNORECASE)
    benign_param_re = re.compile(r"^\s*epsilon[-_]rf\s*=\s*inf\s*$", re.IGNORECASE)
    if any(
        nonfinite_re.search(line) and not benign_param_re.match(line)
        for line in content.splitlines()
    ):
        res.add_issue(
            "LOG_NON_FINITE_VALUE",
            "BLOCKED",
            "日志能量/力场输出中出现非有限数值 (NaN 或 Inf)",
            "模拟发生动力学爆炸，请重新做更充分的 EM 或缩短积分步长 dt。"
        )

    # 3. LINCS 与 SETTLE 约束报警分析
    if "Too many LINCS warnings" in content:
        res.add_issue(
            "TOO_MANY_LINCS",
            "BLOCKED",
            "发生 Too many LINCS warnings 导致积分崩溃",
            "原子受强力作用键长剧烈拉伸，建议检查拓扑键参数、进行两步 EM 或减小 dt。"
        )
    if re.search(r"water molecule starting at atom .* can not be settled", content, re.IGNORECASE):
        res.add_issue(
            "SETTLE_FAILURE",
            "BLOCKED",
            "水分子刚体约束 SETTLE 失败",
            "溶剂局部重叠或温度/压力骤变过大，请先执行充分的 EM 与温和 NVT 预平衡。"
        )

    lincs_warnings = len(re.findall(r"LINCS WARNING", content))
    if lincs_warnings > 5 and "Too many LINCS warnings" not in content:
        res.add_issue(
            "HIGH_LINCS_WARNINGS",
            "WARNING",
            f"日志中累计出现 {lincs_warnings} 次瞬时 LINCS 警告",
            "虽未触发崩溃，但建议抽查末帧结构稳定性并核实局部高能原子接触。"
        )
    elif 1 <= lincs_warnings <= 5:
        res.add_issue(
            "TRANSIENT_LINCS_WARNINGS",
            "WARNING",
            f"日志中出现 {lincs_warnings} 次轻微瞬时 LINCS 警告（通常在平衡早期可自行弛豫）"
        )

    # 4. 正常完成标记检查
    if "Finished mdrun on rank" not in content and "Performance:" not in content:
        res.add_issue(
            "INCOMPLETE_RUN",
            "WARNING",
            "未检测到 GROMACS 正常结束性能汇总 (Finished mdrun / Performance)",
            "计算可能被外部强行中断或尚在运行中，请确认是否需要使用 CPT 断点续跑。"
        )

    if res.issues:
        res.summary = f"校验结果: {res.status} (发现 {len(res.issues)} 项提示/问题)"
    return res


def extract_grompp_warnings(output_text: str) -> List[str]:
    """从 GROMACS grompp 输出日志中提取完整的 WARNING 原文块（支持单行与多行警告）"""
    if not output_text:
        return []
    pattern = re.compile(
        r"^(WARNING(?:\s+\d+)?(?:\s*\[[^\]]+\])?:.*?)"
        r"(?=\r?\n\s*\r?\n|\r?\nWARNING(?:\s+\d+)?(?:\s*\[[^\]]+\])?:|\r?\nNOTE\b|\r?\nThere (?:was|were)\b|\r?\nFatal error|\Z)",
        re.DOTALL | re.MULTILINE,
    )
    warnings_found: List[str] = []
    seen = set()
    for match in pattern.finditer(output_text):
        block = match.group(1).strip()
        if block and block not in seen:
            seen.add(block)
            warnings_found.append(block)
    return warnings_found


def record_maxwarn_override_manifest(
    work_dir: str,
    step_name: str,
    maxwarn: int,
    reason: str,
    warnings_list: Optional[List[str]] = None,
    command: Optional[str] = None,
) -> str:
    """将用户显式确认放行 grompp -maxwarn 的理由与警告原文记录至工作目录 simulation_manifest.json"""
    mw = int(maxwarn)
    clean_reason = (reason or "").strip()
    if mw > 0 and not clean_reason:
        raise ValueError("放行 grompp 警告 (-maxwarn > 0) 必须提供明确的确认理由")

    os.makedirs(work_dir, exist_ok=True)
    manifest_path = os.path.join(work_dir, "simulation_manifest.json")

    manifest = {"schema_version": "1.0", "maxwarn_overrides": []}
    if os.path.isfile(manifest_path):
        try:
            with open(manifest_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                manifest.update(loaded)
                if not isinstance(manifest.get("maxwarn_overrides"), list):
                    manifest["maxwarn_overrides"] = []
        except Exception:
            manifest = {"schema_version": "1.0", "maxwarn_overrides": []}

    entry = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "step_name": step_name,
        "maxwarn": mw,
        "reason": clean_reason,
        "warnings": list(warnings_list or []),
        "command": command or "",
    }
    manifest["maxwarn_overrides"].append(entry)

    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    return os.path.abspath(manifest_path)


# =============================================================================
# 前置 MDP 参数、SA 蒸发循环参数校验与可复现模拟方案清单 (Protocol Manifest)
# =============================================================================

_EM_INTEGRATORS = {"steep", "cg", "l-bfgs"}
_DYNAMICS_INTEGRATORS = {"md", "sd", "md-vv", "bd"}
_VALID_SA_STRATEGIES = {"z_top", "z_bottom", "top", "bottom"}


def parse_mdp_text(mdp_text: str) -> Dict[str, str]:
    """解析 MDP 文本为标准化键字典（去分号注释、键名小写且下划线转连字符）。"""
    params: Dict[str, str] = {}
    if not mdp_text:
        return params
    for raw_line in mdp_text.splitlines():
        line = raw_line.split(";", 1)[0].strip()
        if not line or "=" not in line:
            continue
        key, val = line.split("=", 1)
        norm_key = key.strip().lower().replace("_", "-")
        norm_val = " ".join(val.strip().split())
        if norm_key:
            params[norm_key] = norm_val
    return params


def _safe_float(val: Optional[str]) -> Optional[float]:
    if val is None or val == "":
        return None
    try:
        return float(val.split()[0])
    except (ValueError, IndexError):
        return None


def _safe_float_list(val: Optional[str]) -> Optional[List[float]]:
    if val is None or not val.strip():
        return None
    out: List[float] = []
    for tok in val.split():
        try:
            out.append(float(tok))
        except ValueError:
            return None
    return out


def validate_mdp_parameters(mdp_text: str, stage: str = "auto") -> ValidationResult:
    """运行前 MDP 物理与数值参数合法性检查（截断半径、控温/控压组合、步长/约束冲突与退火曲线）。"""
    res = ValidationResult(summary="MDP 参数物理一致性校验通过")
    params = parse_mdp_text(mdp_text)
    if not params:
        res.add_issue(
            "MDP_EMPTY",
            "BLOCKED",
            "MDP 参数内容为空，无法通过预检",
            "请先生成或填写有效的 GROMACS MDP 参数。",
        )
        res.summary = res.issues[0].message
        return res

    integrator = params.get("integrator", "md").lower()
    is_em = integrator in _EM_INTEGRATORS
    is_dyn = integrator in _DYNAMICS_INTEGRATORS

    # 1. 截断半径与 Verlet 邻域列表检查
    cutoff_scheme = params.get("cutoff-scheme", "verlet").lower()
    if cutoff_scheme == "group":
        res.add_issue(
            "MDP_DEPRECATED_CUTOFF_SCHEME",
            "WARNING",
            "cutoff-scheme = group 在现代 GROMACS 中已弃用且不支持 GPU 加速",
            "建议使用 cutoff-scheme = Verlet。",
        )

    rcoulomb = _safe_float(params.get("rcoulomb"))
    rvdw = _safe_float(params.get("rvdw"))
    rlist = _safe_float(params.get("rlist"))
    for key_name, val in (("rcoulomb", rcoulomb), ("rvdw", rvdw), ("rlist", rlist)):
        if key_name in params and val is None:
            res.add_issue(
                "MDP_INVALID_CUTOFF",
                "BLOCKED",
                f"截断参数 {key_name} 数值无效: {params[key_name]!r}",
                "截断半径必须为正浮点数 (nm)。",
            )
        elif val is not None:
            if val <= 0.0:
                res.add_issue(
                    "MDP_INVALID_CUTOFF",
                    "BLOCKED",
                    f"截断半径 {key_name} = {val} nm 非法（必须 > 0）",
                    "常规全原子/OPV 有机力场通常使用 1.0–1.5 nm 截断半径。",
                )
            elif val < 0.6 or val > 3.0:
                res.add_issue(
                    "MDP_EXTREME_CUTOFF",
                    "WARNING",
                    f"截断半径 {key_name} = {val} nm 超出常规物理范围 (0.6–3.0 nm)",
                    "请核查所用力场文献推荐的静电与范德华截断半径。",
                )

    max_cut = max([v for v in (rcoulomb, rvdw) if v is not None and v > 0], default=None)
    if cutoff_scheme == "verlet" and rlist is not None and rlist > 0 and max_cut is not None:
        if rlist < max_cut - 1e-9:
            res.add_issue(
                "MDP_RLIST_TOO_SMALL",
                "BLOCKED",
                f"Verlet 方案下 rlist ({rlist} nm) 小于 max(rcoulomb, rvdw) ({max_cut} nm)",
                "请将 rlist 设为 >= max(rcoulomb, rvdw)，避免邻域列表漏算非键相互作用。",
            )

    # 2. 积分步长与约束冲突检查（仅对动力学积分器）
    dt = _safe_float(params.get("dt"))
    constraints = params.get("constraints", "none").lower()
    if is_dyn:
        if "dt" in params and (dt is None or dt <= 0.0):
            res.add_issue(
                "MDP_INVALID_DT",
                "BLOCKED",
                f"积分步长 dt 非法: {params.get('dt')!r}",
                "积分步长 dt 必须大于 0 ps（常规 0.001–0.002 ps）。",
            )
        elif dt is not None:
            if dt > 0.005:
                res.add_issue(
                    "MDP_DT_TOO_LARGE",
                    "BLOCKED",
                    f"全原子动力学步长 dt = {dt} ps (> 5 fs) 极易引发积分发散",
                    "请将 dt 降低至 <= 0.002 ps（粗粒化体系请自行单独校验）。",
                )
            elif dt > 0.001 and constraints in ("", "none"):
                res.add_issue(
                    "MDP_DT_WITHOUT_CONSTRAINTS",
                    "BLOCKED",
                    f"步长 dt = {dt} ps (> 1 fs) 但未启用化学键约束 (constraints = {constraints})",
                    "使用 dt = 0.002 ps 时需设置 constraints = h-bonds，或将 dt 降至 <= 0.001 ps。",
                )
            elif dt > 0.002 and constraints == "h-bonds":
                res.add_issue(
                    "MDP_DT_HIGH_FOR_HBONDS",
                    "WARNING",
                    f"步长 dt = {dt} ps (> 2 fs) 仅约束含氢键时存在能量漂移与 LINCS 报警风险",
                    "建议采用 dt <= 0.002 ps 或核查重原子键振动周期。",
                )

    # 3. 控温与控压器组合检查
    tcoupl = params.get("tcoupl", "no").lower()
    pcoupl = params.get("pcoupl", "no").lower()
    continuation = params.get("continuation", "no").lower()
    gen_vel = params.get("gen-vel", "no").lower()

    if is_dyn:
        if pcoupl != "no" and tcoupl in ("", "no"):
            res.add_issue(
                "MDP_BAROSTAT_WITHOUT_THERMOSTAT",
                "BLOCKED",
                f"启用了控压器 (pcoupl = {pcoupl}) 但未启用控温器 (tcoupl = {tcoupl})",
                "等温等压 (NPT) 模拟必须同时配置控温器（如 tcoupl = V-rescale）。",
            )

        if tcoupl == "berendsen":
            res.add_issue(
                "MDP_BERENDSEN_THERMOSTAT",
                "WARNING",
                "tcoupl = Berendsen 不能严格生成正则 (NVT) 动量分布",
                "建议生产阶段改用 tcoupl = V-rescale 或 Nose-Hoover。",
            )
        if pcoupl == "berendsen":
            res.add_issue(
                "MDP_BERENDSEN_BAROSTAT",
                "WARNING",
                "pcoupl = Berendsen 不对应严格 NPT 系综体积涨落，且新版 GROMACS 已逐步弃用",
                "平衡阶段建议用 C-rescale，生产采样建议用 Parrinello-Rahman 或 C-rescale。",
            )
        if pcoupl == "parrinello-rahman" and continuation == "no" and gen_vel == "yes":
            res.add_issue(
                "MDP_PR_WITH_GENVEL",
                "WARNING",
                "在初始生成速度且 continuation = no 阶段直接开启 Parrinello-Rahman 易引起盒子剧烈震荡",
                "建议先用 NVT/C-rescale 预平衡后，再于 continuation = yes 阶段启用 Parrinello-Rahman。",
            )

        if tcoupl != "no":
            tau_t_list = _safe_float_list(params.get("tau-t"))
            ref_t_list = _safe_float_list(params.get("ref-t"))
            tc_grps_tokens = params.get("tc-grps", "").split()
            if tau_t_list is not None and any(t <= 0 for t in tau_t_list):
                res.add_issue(
                    "MDP_INVALID_TAU_T",
                    "BLOCKED",
                    f"控温弛豫时间 tau_t 含非正值: {params.get('tau-t')!r}",
                    "tau_t 必须大于 0 ps。",
                )
            if ref_t_list is not None and any(t <= 0 for t in ref_t_list):
                res.add_issue(
                    "MDP_INVALID_REF_T",
                    "BLOCKED",
                    f"目标温度 ref_t 含非正值: {params.get('ref-t')!r}",
                    "热力学温度 ref_t 必须大于 0 K。",
                )
            if tc_grps_tokens and tau_t_list is not None and len(tc_grps_tokens) != len(tau_t_list):
                res.add_issue(
                    "MDP_TC_GRPS_MISMATCH",
                    "BLOCKED",
                    f"tc-grps 组数 ({len(tc_grps_tokens)}) 与 tau-t 参数个数 ({len(tau_t_list)}) 不匹配",
                    "请保持 tc-grps、tau-t 与 ref-t 的列数一致。",
                )
            if tc_grps_tokens and ref_t_list is not None and len(tc_grps_tokens) != len(ref_t_list):
                res.add_issue(
                    "MDP_TC_GRPS_MISMATCH",
                    "BLOCKED",
                    f"tc-grps 组数 ({len(tc_grps_tokens)}) 与 ref-t 参数个数 ({len(ref_t_list)}) 不匹配",
                    "请保持 tc-grps、tau-t 与 ref-t 的列数一致。",
                )

        if pcoupl != "no":
            tau_p = _safe_float(params.get("tau-p"))
            if "tau-p" in params and (tau_p is None or tau_p <= 0):
                res.add_issue(
                    "MDP_INVALID_TAU_P",
                    "BLOCKED",
                    f"控压弛豫时间 tau_p 非法: {params.get('tau-p')!r}",
                    "tau_p 必须大于 0 ps（建议 1.0–5.0 ps）。",
                )
            elif tau_p is not None and pcoupl == "parrinello-rahman" and tau_p <= 0.5:
                res.add_issue(
                    "MDP_SMALL_TAU_P",
                    "WARNING",
                    f"Parrinello-Rahman 控压器下 tau_p = {tau_p} ps 偏小，可能导致压振或高频 GPU-CPU 同步开销（nstpcouple 过低）",
                    "建议调至 tau_p = 2.0–5.0 ps，并将 nstcomm 设为 100 以释放 GPU 算力。",
                )
        nstcomm = _safe_float(params.get("nstcomm"))
        if nstcomm is not None and 0 < nstcomm <= 10:
            res.add_issue(
                "MDP_FREQUENT_NSTCOMM",
                "WARNING",
                f"nstcomm = {int(nstcomm)} 过于频繁，会频繁打断 GPU 驻留步进并拉低 ns/day 吞吐",
                "现代 GPU 生产模拟推荐 nstcomm = 100。",
            )

    elif not is_em:
        res.add_issue(
            "MDP_UNKNOWN_INTEGRATOR",
            "WARNING",
            f"未识别的积分器类型 integrator = {integrator!r}",
            "请确认 MDP 中 integrator 拼写符合 GROMACS 规范。",
        )

    # 4. 退火温度曲线检查
    annealing = params.get("annealing", "no").lower()
    if annealing != "no":
        npoints = _safe_float(params.get("annealing-npoints"))
        times = _safe_float_list(params.get("annealing-time"))
        temps = _safe_float_list(params.get("annealing-temp"))
        if times is None or temps is None or len(times) < 2 or len(times) != len(temps):
            res.add_issue(
                "MDP_INVALID_ANNEALING_CURVE",
                "BLOCKED",
                "退火时间序列 (annealing_time) 与温度序列 (annealing_temp) 长度不匹配或少于 2 个点",
                "请确保时间点与温度点数量相等且至少包含起止两点。",
            )
        else:
            if npoints is not None and int(npoints) != len(times):
                res.add_issue(
                    "MDP_INVALID_ANNEALING_CURVE",
                    "BLOCKED",
                    f"annealing_npoints ({int(npoints)}) 与实际时间点个数 ({len(times)}) 不一致",
                )
            if any(times[i] > times[i + 1] for i in range(len(times) - 1)):
                res.add_issue(
                    "MDP_NONMONOTONIC_ANNEAL_TIME",
                    "BLOCKED",
                    f"退火时间序列未保持单调递增: {times}",
                    "annealing_time 必须按累积时间单调递增 (ps)。",
                )
            if any(t <= 0 for t in temps):
                res.add_issue(
                    "MDP_INVALID_ANNEAL_TEMP",
                    "BLOCKED",
                    f"退火温度序列包含非正温度 (<= 0 K): {temps}",
                )

    if stage == "npt" and pcoupl == "no":
        res.add_issue(
            "MDP_STAGE_MISSING_BAROSTAT",
            "WARNING",
            "NPT 阶段 MDP 未启用控压器 (pcoupl = no)",
            "如确需恒压平衡密度，请配置 C-rescale 或 Parrinello-Rahman。",
        )

    if res.issues:
        res.summary = f"MDP 预检结果: {res.status} (发现 {len(res.issues)} 项提示/问题)"
    return res


def validate_sa_cycle_params(
    initial_solvent_count: int,
    delete_per_loop: int,
    total_loops: int,
    strategy: str = "z_top",
    mdp_text: Optional[str] = None,
    maxwarn: int = 0,
) -> ValidationResult:
    """溶剂挥发退火 (SA) 循环参数合法性与物理合理性校验。"""
    res = ValidationResult(summary="SA 溶剂蒸发循环参数校验通过")

    if initial_solvent_count <= 0:
        res.add_issue(
            "SA_NO_SOLVENT",
            "BLOCKED",
            f"初始溶剂分子数 ({initial_solvent_count}) 必须大于 0",
            "请确认输入结构与拓扑中包含目标溶剂分子。",
        )
    if delete_per_loop <= 0:
        res.add_issue(
            "SA_INVALID_DELETE_COUNT",
            "BLOCKED",
            f"单轮删除溶剂分子数 ({delete_per_loop}) 必须大于 0",
        )
    if total_loops <= 0:
        res.add_issue(
            "SA_INVALID_LOOP_COUNT",
            "BLOCKED",
            f"蒸发总轮数 ({total_loops}) 必须大于 0",
        )

    if initial_solvent_count > 0 and delete_per_loop > 0 and total_loops > 0:
        total_to_delete = delete_per_loop * total_loops
        if total_to_delete > initial_solvent_count:
            res.add_issue(
                "SA_OVER_DELETION",
                "BLOCKED",
                f"计划总删除溶剂数 ({delete_per_loop} × {total_loops} = {total_to_delete}) "
                f"超过初始溶剂总数 ({initial_solvent_count})",
                "请减少总轮数或降低单轮删除数，避免后期空盒/拓扑错误。",
            )
        if delete_per_loop / float(initial_solvent_count) > 0.30:
            res.add_issue(
                "SA_ABRUPT_REMOVAL",
                "WARNING",
                f"单轮删除比例过高 ({delete_per_loop}/{initial_solvent_count} = "
                f"{delete_per_loop / initial_solvent_count:.1%} > 30%)，可能造成溶质非物理空腔坍塌",
                "有机半导体成膜模拟通常建议每轮温和移除 5%–15% 的表层溶剂分子并充分 NPT 弛豫。",
            )

    if strategy not in _VALID_SA_STRATEGIES:
        res.add_issue(
            "SA_INVALID_STRATEGY",
            "BLOCKED",
            f"不支持的溶剂删除空间策略: {strategy!r}（可选: z_top, z_bottom, top, bottom）",
        )
    elif strategy in ("top", "bottom"):
        res.add_issue(
            "SA_LEGACY_ORDER_STRATEGY",
            "WARNING",
            f"当前选用 GRO 记录顺序模式 ({strategy})，若分子经 PBC 跨盒移动可能并非真实薄膜表层",
            "成膜界面挥发推荐显式选用物理 Z 坐标策略 (z_top / z_bottom)。",
        )

    if maxwarn < 0 or maxwarn > 10:
        res.add_issue(
            "SA_UNSAFE_MAXWARN",
            "BLOCKED",
            f"grompp -maxwarn={maxwarn} 超出安全上限 [0, 10]",
            "请先修复 MDP/拓扑警告，严禁使用超高 maxwarn 盲目放行。",
        )

    if mdp_text is not None:
        mdp_res = validate_mdp_parameters(mdp_text, stage="sa")
        for issue in mdp_res.issues:
            res.add_issue(issue.code, issue.severity, issue.message, issue.recommendation)
        parsed = parse_mdp_text(mdp_text)
        if parsed.get("pcoupl", "no").lower() == "no":
            res.add_issue(
                "SA_MISSING_NPT_BAROSTAT",
                "WARNING",
                "SA 蒸发每轮平衡 MDP 未启用控压 (pcoupl = no)，移除溶剂后盒子体积无法自适应收缩",
                "挥发成膜循环建议在每轮弛豫中启用 NPT 控压。",
            )

    if res.issues:
        res.summary = f"SA 参数校验结果: {res.status} (发现 {len(res.issues)} 项提示/问题)"
    return res


def _sha256_file(path: Path) -> Optional[str]:
    if not path.is_file():
        return None
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _read_gui_version() -> str:
    vc_path = Path(__file__).resolve().parents[2] / "version.config"
    if vc_path.is_file():
        try:
            data = json.loads(vc_path.read_text(encoding="utf-8"))
            return str(data.get("version_string", "4.4.0"))
        except Exception:
            pass
    return "4.4.0"


def build_simulation_protocol_manifest(
    work_dir: str,
    stage: str = "md_workflow",
    mdp_files: Optional[List[str]] = None,
    topology_files: Optional[List[str]] = None,
    structure_files: Optional[List[str]] = None,
    gromacs_metadata: Optional[Dict[str, Any]] = None,
    workflow_params: Optional[Dict[str, Any]] = None,
    mdp_validation: Optional[ValidationResult] = None,
) -> Dict[str, Any]:
    """构建可复现模拟方案清单（记录 MDP、拓扑、结构 SHA256 与 GROMACS 环境元数据）。"""
    wd = Path(work_dir)

    def _collect(rel_or_abs_list: Optional[List[str]]) -> List[Dict[str, Any]]:
        entries: List[Dict[str, Any]] = []
        for item in rel_or_abs_list or []:
            p = Path(item)
            target = p if p.is_absolute() else (wd / p)
            digest = _sha256_file(target)
            entries.append(
                {
                    "path": str(item),
                    "exists": target.is_file(),
                    "size_bytes": target.stat().st_size if target.is_file() else None,
                    "sha256": digest,
                }
            )
        return entries

    val_summary: Optional[Dict[str, Any]] = None
    if mdp_validation is not None:
        val_summary = {
            "status": mdp_validation.status,
            "summary": mdp_validation.summary,
            "issues": [
                {
                    "code": i.code,
                    "severity": i.severity,
                    "message": i.message,
                }
                for i in mdp_validation.issues
            ],
        }

    return {
        "schema_version": "1.1",
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "gui_version": _read_gui_version(),
        "platform": platform.platform(),
        "stage": stage,
        "work_dir": str(wd.resolve()) if wd.exists() else str(wd),
        "gromacs": dict(gromacs_metadata or {}),
        "inputs": {
            "mdp_files": _collect(mdp_files),
            "topology_files": _collect(topology_files),
            "structure_files": _collect(structure_files),
        },
        "mdp_validation": val_summary,
        "workflow_params": dict(workflow_params or {}),
    }


def write_simulation_protocol_manifest(
    work_dir: str,
    protocol: Dict[str, Any],
) -> str:
    """将可复现模拟方案清单写入工作目录 `simulation_manifest.json`（保留历史 maxwarn_overrides）。"""
    os.makedirs(work_dir, exist_ok=True)
    manifest_path = os.path.join(work_dir, "simulation_manifest.json")

    manifest: Dict[str, Any] = {
        "schema_version": "1.1",
        "maxwarn_overrides": [],
        "protocols": [],
    }
    if os.path.isfile(manifest_path):
        try:
            loaded = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                manifest.update(loaded)
        except Exception:
            pass

    if not isinstance(manifest.get("maxwarn_overrides"), list):
        manifest["maxwarn_overrides"] = []
    if not isinstance(manifest.get("protocols"), list):
        manifest["protocols"] = []

    manifest["schema_version"] = "1.1"
    manifest["latest_protocol"] = protocol
    manifest["protocols"].append(protocol)

    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    return os.path.abspath(manifest_path)

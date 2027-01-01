"""Publication-grade scientific plotting for GROMACS XVG datasets.

Provides literature-aligned color palettes (OPV binary/ternary and major
chemistry/materials journals), OriginPro-style 4-axis inward-tick framing,
Arial + Microsoft YaHei font pairing, and high-DPI PNG + vector PDF/SVG export.
"""

from __future__ import annotations

import csv
import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import matplotlib

if not os.environ.get("MPLBACKEND"):
    matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import AutoMinorLocator

from core.io_safety import read_text_file_safe

# Standardized font stack: Arial for Latin/numbers, Microsoft YaHei for CJK.
PUBLICATION_FONT_SANS: List[str] = ["Arial", "Microsoft YaHei", "DejaVu Sans"]

_UNICODE_SUBSCRIPT_MAP: Dict[str, str] = {
    "₀": "0",
    "₁": "1",
    "₂": "2",
    "₃": "3",
    "₄": "4",
    "₅": "5",
    "₆": "6",
    "₇": "7",
    "₈": "8",
    "₉": "9",
    "₊": "+",
    "₋": "-",
    "₌": "=",
    "₍": "(",
    "₎": ")",
    "ₐ": "a",
    "ₑ": "e",
    "ₒ": "o",
    "ₓ": "x",
    "ₕ": "h",
    "ₖ": "k",
    "ₗ": "l",
    "ₘ": "m",
    "ₙ": "n",
    "ₚ": "p",
    "ₛ": "s",
    "ₜ": "t",
}
_UNICODE_SUPERSCRIPT_MAP: Dict[str, str] = {
    "⁰": "0",
    "¹": "1",
    "²": "2",
    "³": "3",
    "⁴": "4",
    "⁵": "5",
    "⁶": "6",
    "⁷": "7",
    "⁸": "8",
    "⁹": "9",
    "⁺": "+",
    "⁻": "-",
    "⁼": "=",
    "⁽": "(",
    "⁾": ")",
    "ⁿ": "n",
    "ⁱ": "i",
}
_SUBSCRIPT_RUN_RE = re.compile("[" + "".join(_UNICODE_SUBSCRIPT_MAP) + "]+")
_SUPERSCRIPT_RUN_RE = re.compile("[" + "".join(_UNICODE_SUPERSCRIPT_MAP) + "]+")


def format_mpl_scientific_text(text: str) -> str:
    """Convert Unicode subscripts/superscripts to Matplotlib mathtext for glyph-safe rendering.

    Prevents missing-glyph tofu boxes and UserWarnings when Arial is the primary
    sans-serif font (e.g. ``sign(λ₂)ρ``, ``H₂O``, ``cm⁻¹``, ``nm²``). Strings that
    already contain ``$`` mathtext delimiters are returned unchanged.
    """
    if not text or "$" in text:
        return text
    formatted = _SUBSCRIPT_RUN_RE.sub(
        lambda m: "$_{" + "".join(_UNICODE_SUBSCRIPT_MAP[ch] for ch in m.group(0)) + "}$",
        text,
    )
    formatted = _SUPERSCRIPT_RUN_RE.sub(
        lambda m: "$^{" + "".join(_UNICODE_SUPERSCRIPT_MAP[ch] for ch in m.group(0)) + "}$",
        formatted,
    )
    return formatted

SCIENTIFIC_PALETTES: Dict[str, Dict[str, Any]] = {
    "okabe_ito": {
        "label_zh": "Okabe-Ito 顶刊色盲友好 (ecofig 默认)",
        "label_en": "Okabe-Ito Colorblind-Safe (ecofig default)",
        "colors": ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#334155"],
    },
    "classic_br": {
        "label_zh": "Classic Blue-Red (ecofig 对比色)",
        "label_en": "Classic Blue-Red (ecofig)",
        "colors": ["#0284C7", "#E11D48", "#10B981", "#F59E0B", "#6366F1", "#334155"],
    },
    "opv_binary": {
        "label_zh": "OPV 二元体系 (Donor / Acceptor)",
        "label_en": "OPV Binary (Donor / Acceptor)",
        "colors": ["#17304C", "#D95F43", "#1F6F78", "#8A7DB3", "#D5A44C", "#5C6B73"],
    },
    "opv_ternary": {
        "label_zh": "OPV 三元体系 (D / A1 / A2)",
        "label_en": "OPV Ternary (D / A1 / A2)",
        "colors": ["#17304C", "#1F6F78", "#E07A5F", "#7A5195", "#D5A44C", "#4D9078"],
    },
    "nature_npg": {
        "label_zh": "Nature (NPG 经典)",
        "label_en": "Nature (NPG Classic)",
        "colors": ["#E64B35", "#4DBBD5", "#00A087", "#3C5488", "#F39B7F", "#8491B4"],
    },
    "adv_mater": {
        "label_zh": "Adv. Mater. / AM 期刊",
        "label_en": "Adv. Mater. / Wiley",
        "colors": ["#1D3557", "#E63946", "#2A9D8F", "#E9C46A", "#457B9D", "#6D597A"],
    },
    "jacs_acs": {
        "label_zh": "JACS / ACS 期刊",
        "label_en": "JACS / ACS Publications",
        "colors": ["#003F5C", "#BC5090", "#FF6361", "#FFA600", "#58508D", "#2F4B7C"],
    },
    "science_aaas": {
        "label_zh": "Science (AAAS)",
        "label_en": "Science (AAAS)",
        "colors": ["#3B4992", "#EE0000", "#008B45", "#631879", "#008280", "#BB0021"],
    },
}

JOURNAL_PRESETS: Dict[str, Dict[str, Any]] = {
    "acs_bold": {
        "label_zh": "ACS Bold 顶刊闭合四轴 (ecofig 默认)",
        "label_en": "ACS Bold Closed Box (ecofig)",
        "closed_box": True,
        "tick_direction": "in",
        "top_right_ticks": True,
        "minor_ticks": True,
        "spine_width": 1.65,
        "line_width": 2.15,
        "figsize": (6.4, 4.4),
        "bg": "#FFFFFF",
        "fg": "#000000",
        "transparent": False,
    },
    "nature_clean": {
        "label_zh": "Nature Minimal 极简开放轴 (ecofig)",
        "label_en": "Nature Minimal Open Spines (ecofig)",
        "closed_box": False,
        "tick_direction": "out",
        "top_right_ticks": False,
        "minor_ticks": True,
        "spine_width": 1.4,
        "line_width": 2.0,
        "figsize": (6.4, 4.4),
        "bg": "#FFFFFF",
        "fg": "#0F172A",
        "transparent": False,
    },
    "transparent_pub": {
        "label_zh": "Transparent Pub 透明出版底 (ecofig)",
        "label_en": "Transparent Publication (ecofig)",
        "closed_box": True,
        "tick_direction": "in",
        "top_right_ticks": True,
        "minor_ticks": True,
        "spine_width": 1.7,
        "line_width": 2.15,
        "figsize": (6.4, 4.4),
        "bg": "none",
        "fg": "#000000",
        "transparent": True,
    },
    "cn_thesis": {
        "label_zh": "中文硕博论文标准 (宋体 + Times)",
        "label_en": "Chinese Thesis (SimSun + Times)",
        "closed_box": True,
        "tick_direction": "in",
        "top_right_ticks": True,
        "minor_ticks": True,
        "spine_width": 1.5,
        "line_width": 2.0,
        "figsize": (6.4, 4.4),
        "bg": "#FFFFFF",
        "fg": "#000000",
        "transparent": False,
    },
    "origin_box": {
        "label_zh": "Origin 经典四轴内刻度 (Closed Box)",
        "label_en": "Origin 4-Spine Inward Ticks",
        "closed_box": True,
        "tick_direction": "in",
        "top_right_ticks": True,
        "minor_ticks": True,
        "spine_width": 1.65,
        "line_width": 2.1,
        "figsize": (6.4, 4.4),
    },
    "nature_open": {
        "label_zh": "Nature 极简开放轴 (Open Spines)",
        "label_en": "Nature Open Spines",
        "closed_box": False,
        "tick_direction": "out",
        "top_right_ticks": False,
        "minor_ticks": True,
        "spine_width": 1.5,
        "line_width": 2.0,
        "figsize": (6.4, 4.4),
        "bg": "#FFFFFF",
        "fg": "#0F172A",
        "transparent": False,
    },
    "transparent_black": {
        "label_zh": "透明黑字 (PPT/Illustrator)",
        "label_en": "Transparent Black (PPT/AI)",
        "closed_box": True,
        "tick_direction": "in",
        "top_right_ticks": True,
        "minor_ticks": True,
        "spine_width": 1.7,
        "line_width": 2.15,
        "figsize": (6.4, 4.4),
        "bg": "none",
        "fg": "#000000",
        "transparent": True,
    },
    "dark_slide": {
        "label_zh": "暗色汇报 (Dark Presentation)",
        "label_en": "Dark Presentation",
        "closed_box": True,
        "tick_direction": "in",
        "top_right_ticks": True,
        "minor_ticks": True,
        "spine_width": 1.6,
        "line_width": 2.1,
        "figsize": (6.4, 4.4),
        "bg": "#0F172A",
        "fg": "#F8FAFC",
        "transparent": False,
    },
}

_XVG_LEGEND_RE = re.compile(r'^@\s*s(\d+)\s+legend\s+"([^"]*)"', re.IGNORECASE)
_XVG_META_QUOTED_RE = re.compile(r'"([^"]*)"')


def export_ecofig_style_v1(
    palette_key: str = "okabe_ito",
    preset_key: str = "acs_bold",
    dpi: int = 600,
    output_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Serialize active publication plotting style to the cross-repo `ecofig.style.v1` JSON contract."""
    pal_key = palette_key if palette_key in SCIENTIFIC_PALETTES else "okabe_ito"
    pre_key = preset_key if preset_key in JOURNAL_PRESETS else "acs_bold"
    pal = SCIENTIFIC_PALETTES[pal_key]
    pre = JOURNAL_PRESETS[pre_key]
    payload: Dict[str, Any] = {
        "schema": "ecofig.style.v1",
        "preset": pre_key,
        "palette": pal_key,
        "colors": list(pal["colors"]),
        "font_sans": list(PUBLICATION_FONT_SANS),
        "dpi": int(dpi),
        "background": "transparent" if pre.get("transparent", False) else str(pre.get("bg", "#FFFFFF")),
        "foreground": str(pre.get("fg", "#000000")),
        "closed_box": bool(pre.get("closed_box", True)),
        "tick_direction": str(pre.get("tick_direction", "in")),
        "spine_width_pt": float(pre.get("spine_width", 1.65)),
        "line_width_pt": float(pre.get("line_width", 2.1)),
        "figsize_in": list(pre.get("figsize", (6.4, 4.4))),
    }
    if output_path:
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return payload


def list_scientific_palettes() -> List[Tuple[str, str, str, List[str]]]:
    """Return ordered palette descriptors `(key, label_zh, label_en, colors)`."""
    return [
        (key, meta["label_zh"], meta["label_en"], list(meta["colors"]))
        for key, meta in SCIENTIFIC_PALETTES.items()
    ]


def list_journal_presets() -> List[Tuple[str, str, str]]:
    """Return ordered journal layout presets `(key, label_zh, label_en)`."""
    return [
        (key, meta["label_zh"], meta["label_en"])
        for key, meta in JOURNAL_PRESETS.items()
    ]


def get_palette_colors(palette_key: str) -> List[str]:
    """Resolve a palette key into a non-empty hex color list."""
    entry = SCIENTIFIC_PALETTES.get(palette_key) or SCIENTIFIC_PALETTES["opv_binary"]
    return list(entry["colors"])


def apply_publication_rcparams(base_fontsize: int = 11) -> None:
    """Apply standardized Arial + Microsoft YaHei rcParams for clean figures."""
    matplotlib.rcParams["font.family"] = "sans-serif"
    matplotlib.rcParams["font.sans-serif"] = list(PUBLICATION_FONT_SANS)
    matplotlib.rcParams["font.weight"] = "bold"
    matplotlib.rcParams["mathtext.fontset"] = "dejavusans"
    matplotlib.rcParams["mathtext.default"] = "regular"
    matplotlib.rcParams["axes.unicode_minus"] = False
    matplotlib.rcParams["font.size"] = base_fontsize
    matplotlib.rcParams["axes.labelsize"] = base_fontsize + 1
    matplotlib.rcParams["axes.labelweight"] = "bold"
    matplotlib.rcParams["axes.titlesize"] = base_fontsize + 2
    matplotlib.rcParams["axes.titleweight"] = "bold"
    matplotlib.rcParams["xtick.labelsize"] = base_fontsize - 0.5
    matplotlib.rcParams["ytick.labelsize"] = base_fontsize - 0.5
    matplotlib.rcParams["legend.fontsize"] = base_fontsize - 1
    matplotlib.rcParams["figure.facecolor"] = "#FFFFFF"
    matplotlib.rcParams["axes.facecolor"] = "#FFFFFF"
    matplotlib.rcParams["savefig.facecolor"] = "#FFFFFF"
    matplotlib.rcParams["svg.fonttype"] = "none"
    matplotlib.rcParams["pdf.fonttype"] = 42


def style_publication_axes(
    ax: plt.Axes,
    preset_key: str = "origin_box",
    show_grid: bool = False,
) -> None:
    """Style Matplotlib axes according to the selected journal preset."""
    preset = JOURNAL_PRESETS.get(preset_key) or JOURNAL_PRESETS["origin_box"]
    closed_box = bool(preset["closed_box"])
    tick_dir = str(preset["tick_direction"])
    top_right = bool(preset["top_right_ticks"])
    spine_width = float(preset["spine_width"])
    bg = str(preset.get("bg", "#FFFFFF"))
    fg = str(preset.get("fg", "#0F172A"))
    is_trans = bool(preset.get("transparent", False))

    ax.set_facecolor("none" if is_trans else bg)
    for side in ("bottom", "left", "top", "right"):
        spine = ax.spines[side]
        visible = True if closed_box or side in ("bottom", "left") else False
        spine.set_visible(visible)
        if visible:
            spine.set_color(fg)
            spine.set_linewidth(spine_width)

    ax.tick_params(
        which="major",
        direction=tick_dir,
        length=5.5,
        width=spine_width,
        color=fg,
        labelcolor=fg,
        top=top_right,
        right=top_right,
        pad=5,
    )

    if preset.get("minor_ticks", True):
        ax.xaxis.set_minor_locator(AutoMinorLocator(2))
        ax.yaxis.set_minor_locator(AutoMinorLocator(2))
        ax.tick_params(
            which="minor",
            direction=tick_dir,
            length=3.2,
            width=max(1.1, spine_width * 0.72),
            color=fg,
            top=top_right,
            right=top_right,
        )

    for tick_lbl in ax.get_xticklabels() + ax.get_yticklabels():
        tick_lbl.set_fontweight("bold")

    if show_grid:
        grid_color = "#475569" if bg == "#0F172A" else "#CBD5E1"
        ax.grid(True, which="major", linestyle=":", linewidth=0.7, color=grid_color, alpha=0.85)
    else:
        ax.grid(False)


def parse_xvg_dataset(xvg_path: str) -> Dict[str, Any]:
    """Parse a GROMACS `.xvg` file into numeric columns and metadata."""
    rows: List[List[float]] = []
    legends: Dict[int, str] = {}
    title = ""
    xlabel = ""
    ylabel = ""

    content = read_text_file_safe(xvg_path)
    for raw_line in content.splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("@"):
                legend_match = _XVG_LEGEND_RE.match(line)
                if legend_match:
                    legends[int(legend_match.group(1))] = legend_match.group(2).strip()
                    continue
                lower = line.lower()
                quoted = _XVG_META_QUOTED_RE.findall(line)
                if "title" in lower and "subtitle" not in lower and quoted and not title:
                    title = quoted[-1].strip()
                elif "xaxis" in lower and "label" in lower and quoted and not xlabel:
                    xlabel = quoted[-1].strip()
                elif "yaxis" in lower and "label" in lower and quoted and not ylabel:
                    ylabel = quoted[-1].strip()
                continue

            parts = line.split()
            try:
                rows.append([float(tok) for tok in parts])
            except ValueError:
                continue

    if not rows:
        raise ValueError(f"No numeric data rows found in XVG file: {xvg_path}")

    min_cols = min(len(r) for r in rows)
    if min_cols < 2:
        raise ValueError(f"XVG file must contain at least 2 numeric columns: {xvg_path}")

    trimmed = [r[:min_cols] for r in rows]
    columns = [[r[idx] for r in trimmed] for idx in range(min_cols)]
    ordered_legends = [
        legends.get(i, f"Series {i + 1}") for i in range(min_cols - 1)
    ]

    return {
        "x": columns[0],
        "y_series": columns[1:],
        "legends": ordered_legends,
        "title": title,
        "xlabel": xlabel,
        "ylabel": ylabel,
    }


def _normalize_plot_type(plot_type: str) -> str:
    text = str(plot_type).strip().lower()
    if "multi" in text or "多曲线" in text:
        return "multi"
    if "bar" in text or "柱状" in text:
        return "bar"
    if "scatter" in text or "散点" in text:
        return "scatter"
    return "line"


def _save_figure_outputs(
    fig: plt.Figure,
    output_path: str,
    dpi: int,
    export_vector: bool,
    transparent: bool = False,
    facecolor: str = "#FFFFFF",
) -> List[str]:
    out = Path(output_path)
    if out.parent:
        out.parent.mkdir(parents=True, exist_ok=True)
    saved: List[str] = []
    save_kwargs: Dict[str, Any] = {
        "bbox_inches": "tight",
        "pad_inches": 0.08,
        "transparent": transparent,
    }
    if not transparent:
        save_kwargs["facecolor"] = facecolor
    fig.savefig(str(out), dpi=dpi, **save_kwargs)
    saved.append(str(out))

    if export_vector:
        suffix = out.suffix.lower()
        for vec_ext in (".pdf", ".svg"):
            if suffix == vec_ext:
                continue
            vec_path = out.with_suffix(vec_ext)
            fig.savefig(str(vec_path), **save_kwargs)
            saved.append(str(vec_path))
    return saved


def render_publication_xvg_figure(
    xvg_path: str,
    output_path: str,
    plot_type: str = "line",
    xlabel: str = "",
    ylabel: str = "",
    title: str = "",
    palette_key: str = "opv_binary",
    preset_key: str = "origin_box",
    dpi: int = 600,
    show_grid: bool = False,
    export_vector: bool = True,
    invert_x: bool = False,
    invert_y: bool = False,
) -> List[str]:
    """Render a GROMACS `.xvg` dataset into a publication-grade figure."""
    parsed = parse_xvg_dataset(xvg_path)
    x = parsed["x"]
    y_series = parsed["y_series"]
    legends = parsed["legends"]
    colors = get_palette_colors(palette_key)
    preset = JOURNAL_PRESETS.get(preset_key) or JOURNAL_PRESETS["origin_box"]
    fg = str(preset.get("fg", "#0F172A"))
    bg = str(preset.get("bg", "#FFFFFF"))
    is_trans = bool(preset.get("transparent", False))

    apply_publication_rcparams(base_fontsize=11)
    fig, ax = plt.subplots(figsize=preset["figsize"], dpi=min(dpi, 300))
    if is_trans:
        fig.patch.set_alpha(0.0)
    else:
        fig.patch.set_facecolor(bg)

    norm_type = _normalize_plot_type(plot_type)
    line_width = float(preset["line_width"])

    if norm_type == "multi" or (norm_type == "line" and len(y_series) > 1):
        for idx, y in enumerate(y_series):
            color = colors[idx % len(colors)]
            raw_label = legends[idx] if idx < len(legends) else f"Series {idx + 1}"
            ax.plot(x, y, color=color, linewidth=line_width, label=format_mpl_scientific_text(raw_label))
        ax.legend(frameon=False, loc="best", handlelength=2.0, prop={"weight": "bold"})
    elif norm_type == "bar":
        width = (x[1] - x[0]) * 0.72 if len(x) > 1 and (x[1] - x[0]) > 0 else 0.7
        ax.bar(
            x,
            y_series[0],
            width=width,
            color=colors[0],
            edgecolor="#0F172A",
            linewidth=0.6,
            alpha=0.9,
            label=format_mpl_scientific_text(legends[0]) if legends else None,
        )
    elif norm_type == "scatter":
        ax.scatter(
            x,
            y_series[0],
            color=colors[0],
            edgecolors="#FFFFFF",
            linewidths=0.45,
            s=28,
            alpha=0.88,
            label=format_mpl_scientific_text(legends[0]) if legends else None,
        )
    else:
        ax.plot(
            x,
            y_series[0],
            color=colors[0],
            linewidth=line_width,
            label=format_mpl_scientific_text(legends[0]) if legends else None,
        )

    eff_xlabel = format_mpl_scientific_text(xlabel.strip() or parsed["xlabel"] or "Time (ns)")
    eff_ylabel = format_mpl_scientific_text(ylabel.strip() or parsed["ylabel"] or "Value")
    eff_title = format_mpl_scientific_text(title.strip())

    ax.set_xlabel(eff_xlabel, fontweight="bold", color=fg)
    ax.set_ylabel(eff_ylabel, fontweight="bold", color=fg)
    if eff_title:
        ax.set_title(eff_title, fontweight="bold", pad=10, color=fg)

    style_publication_axes(ax, preset_key=preset_key, show_grid=show_grid)
    if invert_x:
        ax.invert_xaxis()
    if invert_y:
        ax.invert_yaxis()
    ax.margins(x=0.02, y=0.06)
    fig.tight_layout()

    try:
        return _save_figure_outputs(
            fig, output_path, dpi=dpi, export_vector=export_vector,
            transparent=is_trans, facecolor=("#FFFFFF" if is_trans else bg),
        )
    finally:
        plt.close(fig)


def render_publication_multipanel(
    panels: Sequence[Dict[str, Any]],
    output_path: str,
    palette_key: str = "opv_binary",
    preset_key: str = "origin_box",
    dpi: int = 600,
    show_grid: bool = False,
    export_vector: bool = False,
    figsize: Optional[Tuple[float, float]] = None,
) -> List[str]:
    """Render a publication multi-panel figure from 1-N panel specs.

    Each panel spec accepts `x`, `series` (list of `(label, y_values)`),
    `xlabel`, `ylabel`, `title`, and optional `panel_tag` (e.g. `(a)`).
    """
    if not panels:
        raise ValueError("panels must not be empty")

    apply_publication_rcparams(base_fontsize=10)
    colors = get_palette_colors(palette_key)
    preset = JOURNAL_PRESETS.get(preset_key) or JOURNAL_PRESETS["origin_box"]
    line_width = float(preset["line_width"])
    count = len(panels)
    eff_size = figsize or (max(5.5, 4.6 * count), 4.2)

    fig, axes = plt.subplots(1, count, figsize=eff_size, dpi=min(dpi, 300))
    axes_list = [axes] if count == 1 else list(axes)

    for p_idx, (ax, spec) in enumerate(zip(axes_list, panels)):
        x = spec["x"]
        series_list = spec["series"]
        for s_idx, (label, y_vals) in enumerate(series_list):
            color = colors[(s_idx + p_idx) % len(colors)] if len(series_list) == 1 else colors[s_idx % len(colors)]
            ax.plot(x, y_vals, color=color, linewidth=line_width, label=format_mpl_scientific_text(label))

        if len(series_list) > 1 or any(lbl for lbl, _ in series_list):
            ax.legend(frameon=False, loc="best", handlelength=1.8, prop={"weight": "bold"})

        ax.set_xlabel(format_mpl_scientific_text(spec.get("xlabel", "")), fontweight="bold", color="#0F172A")
        ax.set_ylabel(format_mpl_scientific_text(spec.get("ylabel", "")), fontweight="bold", color="#0F172A")
        panel_title = format_mpl_scientific_text(spec.get("title", ""))
        if panel_title:
            ax.set_title(panel_title, fontweight="bold", pad=8, color="#0F172A")

        panel_tag = spec.get("panel_tag", "")
        if panel_tag:
            ax.text(
                -0.14,
                1.05,
                panel_tag,
                transform=ax.transAxes,
                fontsize=12,
                fontweight="bold",
                color="#0F172A",
                va="bottom",
                ha="left",
            )

        style_publication_axes(ax, preset_key=preset_key, show_grid=show_grid)
        ax.margins(x=0.02, y=0.08)

    fig.tight_layout(w_pad=2.2)
    try:
        return _save_figure_outputs(fig, output_path, dpi=dpi, export_vector=export_vector)
    finally:
        plt.close(fig)


def export_xvg_data_table(xvg_path: str, output_path: str, fmt: str = "csv") -> str:
    """将 XVG 数据导出为出版级数据表（CSV / LaTeX / JSON），严格保留物理符号大小写。"""
    parsed = parse_xvg_dataset(xvg_path)
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    headers = [parsed["xlabel"] or "X"] + list(parsed["legends"])
    rows = [
        [parsed["x"][i]] + [series[i] for series in parsed["y_series"]]
        for i in range(len(parsed["x"]))
    ]
    norm_fmt = str(fmt).strip().lower()
    if norm_fmt == "json":
        with out.open("w", encoding="utf-8") as handle:
            json.dump({"headers": headers, "rows": rows, "title": parsed.get("title", "")}, handle, indent=2, ensure_ascii=False)
    elif norm_fmt in ("tex", "latex"):
        col_spec = "r" * len(headers)
        lines = [
            "\\begin{tabular}{" + col_spec + "}",
            "\\toprule",
            " & ".join(headers) + " \\\\",
            "\\midrule",
        ]
        for row in rows:
            lines.append(" & ".join(f"{val:.6g}" for val in row) + " \\\\")
        lines.extend(["\\bottomrule", "\\end{tabular}"])
        out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    else:
        with out.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(headers)
            writer.writerows(rows)
    return str(out)


__all__ = [
    "PUBLICATION_FONT_SANS",
    "SCIENTIFIC_PALETTES",
    "JOURNAL_PRESETS",
    "format_mpl_scientific_text",
    "list_scientific_palettes",
    "list_journal_presets",
    "get_palette_colors",
    "apply_publication_rcparams",
    "style_publication_axes",
    "parse_xvg_dataset",
    "render_publication_xvg_figure",
    "render_publication_multipanel",
    "export_xvg_data_table",
]

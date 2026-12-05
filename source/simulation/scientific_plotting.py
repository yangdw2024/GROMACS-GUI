"""Publication-grade scientific plotting for GROMACS XVG datasets.

Provides literature-aligned color palettes (OPV binary/ternary and major
chemistry/materials journals), OriginPro-style 4-axis inward-tick framing,
Arial + Microsoft YaHei font pairing, and high-DPI PNG + vector PDF/SVG export.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import matplotlib
import matplotlib.pyplot as plt
from matplotlib.ticker import AutoMinorLocator

# Standardized font stack: Arial for Latin/numbers, Microsoft YaHei for CJK.
PUBLICATION_FONT_SANS: List[str] = ["Arial", "Microsoft YaHei", "DejaVu Sans"]

SCIENTIFIC_PALETTES: Dict[str, Dict[str, Any]] = {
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
    },
}

_XVG_LEGEND_RE = re.compile(r'^@\s*s(\d+)\s+legend\s+"([^"]*)"', re.IGNORECASE)
_XVG_META_QUOTED_RE = re.compile(r'"([^"]*)"')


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

    ax.set_facecolor("#FFFFFF")
    for side in ("bottom", "left", "top", "right"):
        spine = ax.spines[side]
        visible = True if closed_box or side in ("bottom", "left") else False
        spine.set_visible(visible)
        if visible:
            spine.set_color("#0F172A")
            spine.set_linewidth(spine_width)

    ax.tick_params(
        which="major",
        direction=tick_dir,
        length=5.5,
        width=spine_width,
        color="#0F172A",
        labelcolor="#0F172A",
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
            color="#1E293B",
            top=top_right,
            right=top_right,
        )

    for tick_lbl in ax.get_xticklabels() + ax.get_yticklabels():
        tick_lbl.set_fontweight("bold")

    if show_grid:
        ax.grid(True, which="major", linestyle=":", linewidth=0.7, color="#CBD5E1", alpha=0.85)
    else:
        ax.grid(False)


def parse_xvg_dataset(xvg_path: str) -> Dict[str, Any]:
    """Parse a GROMACS `.xvg` file into numeric columns and metadata."""
    rows: List[List[float]] = []
    legends: Dict[int, str] = {}
    title = ""
    xlabel = ""
    ylabel = ""

    with open(xvg_path, "r", encoding="utf-8", errors="ignore") as handle:
        for raw_line in handle:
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
) -> List[str]:
    out = Path(output_path)
    if out.parent:
        out.parent.mkdir(parents=True, exist_ok=True)
    saved: List[str] = []
    fig.savefig(str(out), dpi=dpi, bbox_inches="tight", pad_inches=0.08, facecolor="#FFFFFF")
    saved.append(str(out))

    if export_vector:
        suffix = out.suffix.lower()
        for vec_ext in (".pdf", ".svg"):
            if suffix == vec_ext:
                continue
            vec_path = out.with_suffix(vec_ext)
            fig.savefig(
                str(vec_path),
                bbox_inches="tight",
                pad_inches=0.08,
                facecolor="#FFFFFF",
            )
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
) -> List[str]:
    """Render a GROMACS `.xvg` dataset into a publication-grade figure."""
    parsed = parse_xvg_dataset(xvg_path)
    x = parsed["x"]
    y_series = parsed["y_series"]
    legends = parsed["legends"]
    colors = get_palette_colors(palette_key)
    preset = JOURNAL_PRESETS.get(preset_key) or JOURNAL_PRESETS["origin_box"]

    apply_publication_rcparams(base_fontsize=11)
    fig, ax = plt.subplots(figsize=preset["figsize"], dpi=min(dpi, 300))

    norm_type = _normalize_plot_type(plot_type)
    line_width = float(preset["line_width"])

    if norm_type == "multi" or (norm_type == "line" and len(y_series) > 1):
        for idx, y in enumerate(y_series):
            color = colors[idx % len(colors)]
            label = legends[idx] if idx < len(legends) else f"Series {idx + 1}"
            ax.plot(x, y, color=color, linewidth=line_width, label=label)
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
            label=legends[0] if legends else None,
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
            label=legends[0] if legends else None,
        )
    else:
        ax.plot(
            x,
            y_series[0],
            color=colors[0],
            linewidth=line_width,
            label=legends[0] if legends else None,
        )

    eff_xlabel = xlabel.strip() or parsed["xlabel"] or "Time (ns)"
    eff_ylabel = ylabel.strip() or parsed["ylabel"] or "Value"
    eff_title = title.strip()

    ax.set_xlabel(eff_xlabel, fontweight="bold", color="#0F172A")
    ax.set_ylabel(eff_ylabel, fontweight="bold", color="#0F172A")
    if eff_title:
        ax.set_title(eff_title, fontweight="bold", pad=10, color="#0F172A")

    style_publication_axes(ax, preset_key=preset_key, show_grid=show_grid)
    ax.margins(x=0.02, y=0.06)
    fig.tight_layout()

    try:
        return _save_figure_outputs(fig, output_path, dpi=dpi, export_vector=export_vector)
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
            ax.plot(x, y_vals, color=color, linewidth=line_width, label=label)

        if len(series_list) > 1 or any(lbl for lbl, _ in series_list):
            ax.legend(frameon=False, loc="best", handlelength=1.8, prop={"weight": "bold"})

        ax.set_xlabel(spec.get("xlabel", ""), fontweight="bold", color="#0F172A")
        ax.set_ylabel(spec.get("ylabel", ""), fontweight="bold", color="#0F172A")
        panel_title = spec.get("title", "")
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


__all__ = [
    "PUBLICATION_FONT_SANS",
    "SCIENTIFIC_PALETTES",
    "JOURNAL_PRESETS",
    "list_scientific_palettes",
    "list_journal_presets",
    "get_palette_colors",
    "apply_publication_rcparams",
    "style_publication_axes",
    "parse_xvg_dataset",
    "render_publication_xvg_figure",
    "render_publication_multipanel",
]

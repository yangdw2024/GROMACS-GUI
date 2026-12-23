# -*- coding: utf-8 -*-
"""Publication plotting and 5-theme UI design system unit tests."""

import os
import sys
import unittest.mock as mock

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pytest
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from gui.themes import (
    DESIGN_SYSTEM_META,
    THEME_REGISTRY,
    build_palette,
    build_shell_stylesheet,
    get_theme_tokens,
    list_themes,
)
from simulation.scientific_plotting import (
    JOURNAL_PRESETS,
    SCIENTIFIC_PALETTES,
    apply_publication_rcparams,
    list_journal_presets,
    list_scientific_palettes,
    parse_xvg_dataset,
    render_publication_multipanel,
    render_publication_xvg_figure,
    style_publication_axes,
)


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    return app


def test_scientific_palettes_and_rcparams():
    palettes = list_scientific_palettes()
    keys = [p[0] for p in palettes]
    assert keys == [
        "opv_binary",
        "opv_ternary",
        "nature_npg",
        "adv_mater",
        "jacs_acs",
        "science_aaas",
    ]
    for key, _zh, _en, colors in palettes:
        assert len(colors) >= 5, f"{key} should define at least 5 colors"
        assert all(c.startswith("#") and len(c) == 7 for c in colors)

    apply_publication_rcparams()
    font_list = matplotlib.rcParams["font.sans-serif"]
    assert "Arial" in font_list
    assert "Microsoft YaHei" in font_list
    assert matplotlib.rcParams["font.weight"] == "bold"
    assert matplotlib.rcParams["axes.labelweight"] == "bold"
    assert matplotlib.rcParams["axes.unicode_minus"] is False


def test_style_publication_axes_presets():
    fig, (ax_box, ax_open) = plt.subplots(1, 2)
    style_publication_axes(ax_box, preset_key="origin_box", show_grid=False)
    style_publication_axes(ax_open, preset_key="nature_open", show_grid=True)

    assert ax_box.spines["top"].get_visible() is True
    assert ax_box.spines["right"].get_visible() is True
    assert ax_box.spines["bottom"].get_linewidth() >= 1.5
    assert ax_open.spines["top"].get_visible() is False
    assert ax_open.spines["right"].get_visible() is False
    plt.close(fig)


def test_render_xvg_figure_all_types_and_vector_exports(tmp_path):
    xvg = tmp_path / "opv_ternary_rmsd.xvg"
    xvg.write_text(
        '@ title "Backbone & Acceptor RMSD"\n'
        '@ xaxis label "Time (ns)"\n'
        '@ yaxis label "RMSD (nm)"\n'
        '@ s0 legend "PM6 Donor"\n'
        '@ s1 legend "Y6 Acceptor"\n'
        '@ s2 legend "PC71BM"\n'
        "0.0 0.05 0.06 0.04\n"
        "1.0 0.14 0.18 0.11\n"
        "2.0 0.19 0.22 0.15\n"
        "3.0 0.20 0.23 0.16\n",
        encoding="utf-8",
    )
    parsed = parse_xvg_dataset(str(xvg))
    assert parsed["legends"] == ["PM6 Donor", "Y6 Acceptor", "PC71BM"]
    assert len(parsed["y_series"]) == 3

    for chart_type in ("multi", "line", "bar", "scatter"):
        out_png = tmp_path / f"fig_{chart_type}.png"
        saved = render_publication_xvg_figure(
            xvg_path=str(xvg),
            output_path=str(out_png),
            plot_type=chart_type,
            palette_key="opv_ternary",
            preset_key="origin_box",
            dpi=300,
            show_grid=False,
            export_vector=(chart_type == "multi"),
        )
        assert out_png.is_file() and out_png.stat().st_size > 1000
        if chart_type == "multi":
            assert len(saved) == 3
            assert (tmp_path / "fig_multi.pdf").is_file()
            assert (tmp_path / "fig_multi.svg").is_file()


def test_render_publication_multipanel(tmp_path):
    out_png = tmp_path / "multipanel.png"
    panels = [
        {
            "x": [0.0, 0.5, 1.0, 1.5],
            "series": [("PM6", [0.1, 0.18, 0.21, 0.22]), ("Y6", [0.12, 0.20, 0.25, 0.24])],
            "xlabel": "Time (ns)",
            "ylabel": "RMSD (nm)",
            "title": "Conformational Convergence",
            "panel_tag": "(a)",
        },
        {
            "x": [0.2, 0.4, 0.6, 0.8],
            "series": [("PM6-Y6", [0.4, 2.9, 1.3, 1.0])],
            "xlabel": "r (nm)",
            "ylabel": "g(r)",
            "title": "pi-pi Stacking RDF",
            "panel_tag": "(b)",
        },
    ]
    saved = render_publication_multipanel(
        panels=panels,
        output_path=str(out_png),
        palette_key="opv_binary",
        preset_key="origin_box",
        dpi=300,
    )
    assert len(saved) == 1
    assert out_png.is_file() and out_png.stat().st_size > 1000


def test_five_themes_and_arial_yahei_fonts(qapp):
    themes = list_themes()
    expected = ["dark", "emerald", "midnight", "amber", "obsidian", "nord", "light", "ivory", "glacier"]
    assert [name for name, _tok in themes] == expected
    assert "Arial" in DESIGN_SYSTEM_META["font_ui"]
    assert "Microsoft YaHei" in DESIGN_SYSTEM_META["font_ui"]
    assert set(THEME_REGISTRY.keys()) == set(expected)

    for name, tokens in themes:
        resolved = get_theme_tokens(name)
        assert resolved["name"] == name
        palette = build_palette(resolved)
        qss = build_shell_stylesheet(resolved)
        assert palette is not None
        assert "Arial" in qss
        assert resolved["bg_app"] in qss

    from gui.main_window import GromacsGUI

    with mock.patch("PyQt5.QtWidgets.QMessageBox.warning"), \
         mock.patch("PyQt5.QtWidgets.QMessageBox.information"), \
         mock.patch("PyQt5.QtWidgets.QMessageBox.critical"):
        win = GromacsGUI()
        win.setAttribute(Qt.WA_DontShowOnScreen, True)
        try:
            for name in ("nord", "midnight", "ivory", "light", "dark"):
                win.apply_theme(name)
                assert win.current_theme == name
                assert win.theme_actions[name].isChecked()

            win.apply_theme("ivory")
            win.toggle_theme()
            assert get_theme_tokens(win.current_theme)["is_dark"] is True
            win.toggle_theme()
            assert win.current_theme == "ivory"
        finally:
            if getattr(win, "worker", None) is not None and win.worker.isRunning():
                win.worker.stop()
                win.worker.wait(1000)
            win.close()
            qapp.processEvents()

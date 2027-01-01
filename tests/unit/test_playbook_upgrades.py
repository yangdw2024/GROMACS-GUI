# -*- coding: utf-8 -*-
"""Regression tests for WaveCraft Playbook security, UI, and plotting upgrades."""

import io
import json
import warnings
import zipfile
from pathlib import Path

import pytest

from core.io_safety import (
    calc_file_sha256,
    decode_text_bytes,
    resolve_within_dir,
    safe_extract_zip,
    sanitize_filename,
    validate_gmx_executable_path,
    validate_update_url,
)
from gui.themes.theme_tokens import build_shell_stylesheet, list_themes
from gui.widgets.capability_notice import CapabilityNotice
from simulation.scientific_plotting import (
    export_xvg_data_table,
    format_mpl_scientific_text,
    list_journal_presets,
    render_publication_multipanel,
    render_publication_xvg_figure,
)
from simulation.validation import validate_mdp_parameters


def test_decode_text_bytes_encodings():
    assert decode_text_bytes("温度 300 K".encode("utf-16-le")) == "温度 300 K"
    assert decode_text_bytes("\ufeffhello\nworld".encode("utf-8")) == "hello\nworld"
    assert decode_text_bytes("中文测试".encode("utf-8")) == "中文测试"
    assert decode_text_bytes("中文测试".encode("gbk")) == "中文测试"


def test_safe_extract_zip_blocks_zip_slip(tmp_path):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("../escape.txt", "evil")
    buf.seek(0)
    with zipfile.ZipFile(buf, "r") as zf:
        with pytest.raises(ValueError, match="Zip Slip"):
            safe_extract_zip(zf, tmp_path / "out")


def test_safe_extract_zip_allows_clean_archive(tmp_path):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("pkg/hello.txt", "ok")
    buf.seek(0)
    out = tmp_path / "out"
    with zipfile.ZipFile(buf, "r") as zf:
        names = safe_extract_zip(zf, out)
    assert names == ["pkg/hello.txt"]
    assert (out / "pkg" / "hello.txt").read_text(encoding="utf-8") == "ok"


def test_resolve_within_dir_blocks_traversal(tmp_path):
    with pytest.raises(ValueError):
        resolve_within_dir(tmp_path, "../outside.txt")
    with pytest.raises(ValueError):
        resolve_within_dir(tmp_path, "bad\x00name.txt")
    safe = resolve_within_dir(tmp_path, "sub/ok.xvg")
    assert safe.is_relative_to(tmp_path.resolve())


def test_validate_gmx_executable_path(tmp_path):
    work_dir = tmp_path / "work"
    work_dir.mkdir()
    ok, _ = validate_gmx_executable_path(str(tmp_path / "bin" / "gmx.exe"), str(work_dir))
    assert ok is True

    ok_bad_name, _ = validate_gmx_executable_path(str(tmp_path / "bin" / "evil.exe"), str(work_dir))
    assert ok_bad_name is False

    ok_in_wd, _ = validate_gmx_executable_path(str(work_dir / "gmx.exe"), str(work_dir))
    assert ok_in_wd is False

    uploads = tmp_path / "uploads"
    uploads.mkdir()
    ok_in_uploads, _ = validate_gmx_executable_path(str(uploads / "gmx.exe"), str(work_dir))
    assert ok_in_uploads is False


def test_validate_update_url_fail_closed():
    assert validate_update_url("http://example.com/a.zip")[0] is False
    assert validate_update_url("https://127.0.0.1/a.zip")[0] is False
    assert validate_update_url("https://10.0.0.1/a.zip")[0] is False
    assert validate_update_url("file:///etc/passwd")[0] is False


def test_sanitize_filename():
    assert sanitize_filename("../../evil.zip") == "evil.zip"
    assert sanitize_filename('bad"name\r\n.zip') == "badname.zip"


def test_calc_file_sha256_streaming(tmp_path):
    p = tmp_path / "sample.bin"
    p.write_bytes(b"gromacs-gui-test")
    digest = calc_file_sha256(p, chunk_size=4)
    assert len(digest) == 64


def test_nine_themes_and_font_scaling():
    themes = list_themes()
    assert len(themes) == 9
    for _name, tokens in themes:
        css = build_shell_stylesheet(tokens, scale=1.25, font_family="yahei")
        assert tokens["bg_app"] in css
        assert "Microsoft YaHei" in css


@pytest.fixture(scope="module")
def qapp():
    from gui.qt_compat import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    yield app


def test_capability_notice_collapsible(qapp):
    notice = CapabilityNotice("Summary warning", "Detailed fix command")
    assert notice.is_expanded() is False
    notice.toggle()
    assert notice.is_expanded() is True
    notice.toggle()
    assert notice.is_expanded() is False


def test_mdp_gpu_sync_warnings():
    mdp = """
integrator = md
dt = 0.002
nsteps = 50000
cutoff-scheme = Verlet
rcoulomb = 1.2
rvdw = 1.2
rlist = 1.2
constraints = h-bonds
tcoupl = V-rescale
tc-grps = System
tau_t = 0.5
ref_t = 300
pcoupl = Parrinello-Rahman
tau_p = 0.5
nstcomm = 10
"""
    res = validate_mdp_parameters(mdp)
    codes = {issue.code for issue in res.issues}
    assert "MDP_SMALL_TAU_P" in codes
    assert "MDP_FREQUENT_NSTCOMM" in codes


def test_scientific_plotting_presets_invert_and_export(tmp_path):
    preset_keys = {k for k, _, _ in list_journal_presets()}
    assert {"origin_box", "nature_open", "transparent_black", "dark_slide"}.issubset(preset_keys)

    xvg = tmp_path / "sample.xvg"
    xvg.write_text(
        '@ title "Demo"\n'
        '@ xaxis label "sign(λ₂)ρ"\n'
        '@ yaxis label "Value"\n'
        '@ s0 legend "Run A"\n'
        "0.0 1.0\n"
        "1.0 2.5\n"
        "2.0 1.5\n",
        encoding="utf-16-le",
    )

    out_png = tmp_path / "plot_trans.png"
    saved = render_publication_xvg_figure(
        str(xvg),
        str(out_png),
        preset_key="transparent_black",
        dpi=150,
        export_vector=False,
        invert_x=True,
        invert_y=True,
    )
    assert Path(saved[0]).is_file()

    csv_out = export_xvg_data_table(str(xvg), str(tmp_path / "out.csv"), fmt="csv")
    tex_out = export_xvg_data_table(str(xvg), str(tmp_path / "out.tex"), fmt="latex")
    json_out = export_xvg_data_table(str(xvg), str(tmp_path / "out.json"), fmt="json")
    assert "sign(λ₂)ρ" in Path(csv_out).read_text(encoding="utf-8")
    assert "\\toprule" in Path(tex_out).read_text(encoding="utf-8")
    data = json.loads(Path(json_out).read_text(encoding="utf-8"))
    assert data["headers"][0] == "sign(λ₂)ρ"


def test_scientific_plotting_unicode_subscripts_zero_glyph_warnings(tmp_path):
    assert format_mpl_scientific_text("sign(λ₂)ρ") == "sign(λ$_{2}$)ρ"
    assert format_mpl_scientific_text("H₂O (cm⁻¹)") == "H$_{2}$O (cm$^{-1}$)"
    assert format_mpl_scientific_text("SO₄²⁻ / nm²") == "SO$_{4}$$^{2-}$ / nm$^{2}$"
    assert format_mpl_scientific_text(r"$R_g$ (nm)") == r"$R_g$ (nm)"

    xvg = tmp_path / "chem.xvg"
    xvg.write_text(
        '@ title "H₂O / SO₄²⁻"\n'
        '@ xaxis label "sign(λ₂)ρ (a.u.)"\n'
        '@ yaxis label "Energy (kJ mol⁻¹)"\n'
        '@ s0 legend "CO₂"\n'
        '@ s1 legend "O₂"\n'
        "0.0 1.0 0.8\n"
        "1.0 2.0 1.4\n",
        encoding="utf-8",
    )

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", UserWarning)
        saved_single = render_publication_xvg_figure(
            str(xvg),
            str(tmp_path / "chem_single.png"),
            preset_key="acs_bold",
            dpi=150,
            export_vector=False,
            title="H₂O Adsorption (cm⁻¹)",
        )
        saved_multi = render_publication_multipanel(
            [
                {
                    "x": [0.0, 1.0],
                    "series": [("H₂O", [1.0, 2.0]), ("CO₂", [0.5, 1.5])],
                    "xlabel": "Distance (nm²)",
                    "ylabel": "g(r) (cm⁻¹)",
                    "title": "sign(λ₂)ρ",
                    "panel_tag": "(a)",
                }
            ],
            str(tmp_path / "chem_multi.png"),
            preset_key="origin_box",
            dpi=150,
            export_vector=False,
        )

    assert Path(saved_single[0]).is_file()
    assert Path(saved_multi[0]).is_file()
    glyph_warnings = [str(w.message) for w in caught if "Glyph" in str(w.message)]
    assert glyph_warnings == [], f"Unexpected missing-glyph warnings: {glyph_warnings}"
    assert not caught, f"Unexpected UserWarnings during plotting: {[str(w.message) for w in caught]}"


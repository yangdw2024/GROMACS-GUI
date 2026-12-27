# -*- coding: utf-8 -*-
"""
GROMACS-GUI 现代化视觉设计系统 (WaveCraft-Aligned Single-Accent Design System & QSS Engine)
严格对齐 WaveCraft `frontend/src/index.css` 与 `appearance.ts` 的色彩纪律：
1. 单一强调色纪律：每套主题仅使用一套主色系贯穿品牌徽标 (GMX)、主操作按钮 (一键运行/运行)、
   导航选中态、焦点边框与徽标，彻底消除青/绿/蓝/灰多色冲突；
2. 中性炭底（暗色）+ 柔和白/暖纸/青白底（浅色）：高对比正文、克制发丝线边框；
3. 零裸灰原生按钮：为全部 `QPushButton`（含 Part 7 快速模板芯片）提供统一主题兜底样式；
4. 控制台终端融入当前主题底色，避免浅色主题下突兀黑块割裂感。
"""

from gui.qt_compat import Qt
from gui.qt_compat import QColor, QPalette

DESIGN_SYSTEM_META = {
    "font_ui": '"Arial", "Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI", sans-serif',
    "font_mono": '"Consolas", "Cascadia Mono", "Courier New", monospace',
    "radius_sm": 4,
    "radius_md": 6,
    "radius_lg": 8,
    "space_xs": 4,
    "space_sm": 8,
    "space_md": 12,
    "space_lg": 16,
}

# =============================================================================
# 9 套 WaveCraft 同源主题令牌（单色系强调 + 中性底色 + 克制发丝线边框）
# =============================================================================

DARK_TOKENS = {
    "name": "dark",
    "is_dark": True,
    "label_zh": "深空蓝 (Deep Space)",
    "label_en": "Deep Space",
    "bg_app": "#06090F",
    "bg_surface": "#0F172A",
    "bg_elevated": "#162033",
    "bg_card": "#0E1628",
    "bg_console": "#080C14",
    "console_text": "#CBD5E1",
    "bg_hover": "#1E293B",
    "bg_active_nav": "rgba(56, 189, 248, 0.14)",
    "nav_active_fg": "#7DD3FC",
    "border": "#243045",
    "border_subtle": "#1A2538",
    "border_focus": "#38BDF8",
    "border_phase": "rgba(56, 189, 248, 0.42)",
    "text_primary": "#F1F5F9",
    "text_secondary": "#CBD5E1",
    "text_muted": "#94A3B8",
    "group_title": "#7DD3FC",
    "primary": "#0284C7",
    "primary_hover": "#0EA5E9",
    "primary_pressed": "#0369A1",
    "success": "#0284C7",
    "success_hover": "#0EA5E9",
    "danger": "#E11D48",
    "danger_hover": "#F43F5E",
    "warning": "#F59E0B",
    "warning_bg": "rgba(245, 158, 11, 0.12)",
    "warning_text": "#FCD34D",
    "accent": "#0284C7",
    "accent_hover": "#0EA5E9",
    "accent_soft_bg": "rgba(56, 189, 248, 0.12)",
    "accent_soft_fg": "#7DD3FC",
    "accent_soft_border": "rgba(56, 189, 248, 0.32)",
    "browse_bg": "#1E293B",
    "browse_hover": "#334155",
    "browse_fg": "#E2E8F0",
    "badge_bg": "rgba(56, 189, 248, 0.12)",
    "badge_text": "#7DD3FC",
    "badge_gpu_bg": "rgba(56, 189, 248, 0.08)",
    "badge_gpu_text": "#BAE6FD",
    "badge_gpu_border": "rgba(56, 189, 248, 0.28)",
    "table_header_bg": "#111C30",
    "scrollbar_bg": "#0A101D",
    "scrollbar_handle": "#334155",
}

EMERALD_TOKENS = {
    "name": "emerald",
    "is_dark": True,
    "label_zh": "翡翠极光 (Emerald Aurora)",
    "label_en": "Emerald Aurora",
    "bg_app": "#080C0D",
    "bg_surface": "#11191A",
    "bg_elevated": "#1A2426",
    "bg_card": "#121A1B",
    "bg_console": "#090E0F",
    "console_text": "#C8D5D7",
    "bg_hover": "#1F2B2D",
    "bg_active_nav": "rgba(16, 185, 129, 0.14)",
    "nav_active_fg": "#6EE7B7",
    "border": "#263437",
    "border_subtle": "#1B2628",
    "border_focus": "#10B981",
    "border_phase": "rgba(52, 211, 153, 0.38)",
    "text_primary": "#F3F7F8",
    "text_secondary": "#C8D5D7",
    "text_muted": "#9EB1B4",
    "group_title": "#6EE7B7",
    "primary": "#059669",
    "primary_hover": "#10B981",
    "primary_pressed": "#047857",
    "success": "#059669",
    "success_hover": "#10B981",
    "danger": "#E11D48",
    "danger_hover": "#F43F5E",
    "warning": "#F59E0B",
    "warning_bg": "rgba(245, 158, 11, 0.12)",
    "warning_text": "#FCD34D",
    "accent": "#059669",
    "accent_hover": "#10B981",
    "accent_soft_bg": "rgba(16, 185, 129, 0.12)",
    "accent_soft_fg": "#6EE7B7",
    "accent_soft_border": "rgba(52, 211, 153, 0.30)",
    "browse_bg": "#1F2B2D",
    "browse_hover": "#304144",
    "browse_fg": "#E4ECEE",
    "badge_bg": "rgba(16, 185, 129, 0.12)",
    "badge_text": "#6EE7B7",
    "badge_gpu_bg": "rgba(20, 184, 166, 0.10)",
    "badge_gpu_text": "#99F6E4",
    "badge_gpu_border": "rgba(45, 212, 191, 0.28)",
    "table_header_bg": "#141E20",
    "scrollbar_bg": "#0C1213",
    "scrollbar_handle": "#304144",
}

MIDNIGHT_TOKENS = {
    "name": "midnight",
    "is_dark": True,
    "label_zh": "午夜紫 (Midnight Violet)",
    "label_en": "Midnight Violet",
    "bg_app": "#0A0613",
    "bg_surface": "#16102B",
    "bg_elevated": "#1F1738",
    "bg_card": "#150F26",
    "bg_console": "#0D0819",
    "console_text": "#DDD6F0",
    "bg_hover": "#241A3E",
    "bg_active_nav": "rgba(167, 139, 250, 0.16)",
    "nav_active_fg": "#C4B5FD",
    "border": "#30244D",
    "border_subtle": "#211838",
    "border_focus": "#8B5CF6",
    "border_phase": "rgba(167, 139, 250, 0.38)",
    "text_primary": "#F2EEFB",
    "text_secondary": "#DDD6F0",
    "text_muted": "#9487BD",
    "group_title": "#C4B5FD",
    "primary": "#7C3AED",
    "primary_hover": "#8B5CF6",
    "primary_pressed": "#6D28D9",
    "success": "#7C3AED",
    "success_hover": "#8B5CF6",
    "danger": "#E11D48",
    "danger_hover": "#F43F5E",
    "warning": "#F59E0B",
    "warning_bg": "rgba(245, 158, 11, 0.12)",
    "warning_text": "#FCD34D",
    "accent": "#7C3AED",
    "accent_hover": "#8B5CF6",
    "accent_soft_bg": "rgba(139, 92, 246, 0.14)",
    "accent_soft_fg": "#C4B5FD",
    "accent_soft_border": "rgba(167, 139, 250, 0.32)",
    "browse_bg": "#241A3E",
    "browse_hover": "#342752",
    "browse_fg": "#F2EEFB",
    "badge_bg": "rgba(139, 92, 246, 0.14)",
    "badge_text": "#DDD6FE",
    "badge_gpu_bg": "rgba(167, 139, 250, 0.10)",
    "badge_gpu_text": "#EDE9FE",
    "badge_gpu_border": "rgba(167, 139, 250, 0.28)",
    "table_header_bg": "#1A1331",
    "scrollbar_bg": "#0E091A",
    "scrollbar_handle": "#342752",
}

AMBER_TOKENS = {
    "name": "amber",
    "is_dark": True,
    "label_zh": "日暮琥珀 (Sunset Amber)",
    "label_en": "Sunset Amber",
    "bg_app": "#0B0A09",
    "bg_surface": "#191614",
    "bg_elevated": "#231F1C",
    "bg_card": "#171513",
    "bg_console": "#0E0D0C",
    "console_text": "#D6CFC9",
    "bg_hover": "#2A2623",
    "bg_active_nav": "rgba(249, 115, 22, 0.15)",
    "nav_active_fg": "#FDBA74",
    "border": "#36302C",
    "border_subtle": "#24201D",
    "border_focus": "#F97316",
    "border_phase": "rgba(251, 146, 60, 0.38)",
    "text_primary": "#F8F5F2",
    "text_secondary": "#D6CFC9",
    "text_muted": "#B2A8A0",
    "group_title": "#FDBA74",
    "primary": "#EA580C",
    "primary_hover": "#F97316",
    "primary_pressed": "#C2410C",
    "success": "#EA580C",
    "success_hover": "#F97316",
    "danger": "#E11D48",
    "danger_hover": "#F43F5E",
    "warning": "#F59E0B",
    "warning_bg": "rgba(245, 158, 11, 0.12)",
    "warning_text": "#FDE68A",
    "accent": "#EA580C",
    "accent_hover": "#F97316",
    "accent_soft_bg": "rgba(249, 115, 22, 0.12)",
    "accent_soft_fg": "#FDBA74",
    "accent_soft_border": "rgba(251, 146, 60, 0.30)",
    "browse_bg": "#2A2623",
    "browse_hover": "#3D3733",
    "browse_fg": "#EDE8E3",
    "badge_bg": "rgba(249, 115, 22, 0.13)",
    "badge_text": "#FED7AA",
    "badge_gpu_bg": "rgba(251, 191, 36, 0.10)",
    "badge_gpu_text": "#FDE68A",
    "badge_gpu_border": "rgba(251, 191, 36, 0.28)",
    "table_header_bg": "#1F1B18",
    "scrollbar_bg": "#110F0E",
    "scrollbar_handle": "#3D3733",
}

OBSIDIAN_TOKENS = {
    "name": "obsidian",
    "is_dark": True,
    "label_zh": "曜石黑 (Obsidian OLED)",
    "label_en": "Obsidian OLED",
    "bg_app": "#000000",
    "bg_surface": "#0C0D11",
    "bg_elevated": "#14171D",
    "bg_card": "#0B0D11",
    "bg_console": "#050507",
    "console_text": "#C6CAD4",
    "bg_hover": "#17191F",
    "bg_active_nav": "rgba(103, 232, 249, 0.12)",
    "nav_active_fg": "#67E8F9",
    "border": "#24272F",
    "border_subtle": "#17191F",
    "border_focus": "#22D3EE",
    "border_phase": "rgba(103, 232, 249, 0.32)",
    "text_primary": "#F7F8FA",
    "text_secondary": "#C6CAD4",
    "text_muted": "#9AA0AF",
    "group_title": "#A5F3FC",
    "primary": "#0891B2",
    "primary_hover": "#06B6D4",
    "primary_pressed": "#0E7490",
    "success": "#0891B2",
    "success_hover": "#06B6D4",
    "danger": "#E11D48",
    "danger_hover": "#F43F5E",
    "warning": "#F59E0B",
    "warning_bg": "rgba(245, 158, 11, 0.12)",
    "warning_text": "#FCD34D",
    "accent": "#0891B2",
    "accent_hover": "#06B6D4",
    "accent_soft_bg": "rgba(34, 211, 238, 0.10)",
    "accent_soft_fg": "#67E8F9",
    "accent_soft_border": "rgba(103, 232, 249, 0.28)",
    "browse_bg": "#17191F",
    "browse_hover": "#24272F",
    "browse_fg": "#E6E8EE",
    "badge_bg": "rgba(34, 211, 238, 0.10)",
    "badge_text": "#A5F3FC",
    "badge_gpu_bg": "rgba(148, 163, 184, 0.10)",
    "badge_gpu_text": "#E6E8EE",
    "badge_gpu_border": "rgba(148, 163, 184, 0.28)",
    "table_header_bg": "#101218",
    "scrollbar_bg": "#050608",
    "scrollbar_handle": "#24272F",
}

NORD_TOKENS = {
    "name": "nord",
    "is_dark": True,
    "label_zh": "北欧冰川 (Nord Frost)",
    "label_en": "Nord Frost",
    "bg_app": "#0A1219",
    "bg_surface": "#121B24",
    "bg_elevated": "#1A2733",
    "bg_card": "#121E28",
    "bg_console": "#0B1117",
    "console_text": "#B8C9D9",
    "bg_hover": "#1D2B38",
    "bg_active_nav": "rgba(138, 219, 230, 0.14)",
    "nav_active_fg": "#8ADBE6",
    "border": "#273746",
    "border_subtle": "#1B2834",
    "border_focus": "#48A9C5",
    "border_phase": "rgba(138, 219, 230, 0.36)",
    "text_primary": "#F0F5F9",
    "text_secondary": "#B8C9D9",
    "text_muted": "#8EA4B9",
    "group_title": "#9AD7E8",
    "primary": "#2D8A9C",
    "primary_hover": "#3FA9BA",
    "primary_pressed": "#236E7D",
    "success": "#2D8A9C",
    "success_hover": "#3FA9BA",
    "danger": "#E11D48",
    "danger_hover": "#F43F5E",
    "warning": "#EBCB8B",
    "warning_bg": "rgba(235, 203, 139, 0.12)",
    "warning_text": "#F2D9A6",
    "accent": "#2D8A9C",
    "accent_hover": "#3FA9BA",
    "accent_soft_bg": "rgba(72, 169, 197, 0.13)",
    "accent_soft_fg": "#8ADBE6",
    "accent_soft_border": "rgba(138, 219, 230, 0.30)",
    "browse_bg": "#1D2B38",
    "browse_hover": "#2C3E50",
    "browse_fg": "#DBE5EE",
    "badge_bg": "rgba(72, 169, 197, 0.14)",
    "badge_text": "#B8ECF2",
    "badge_gpu_bg": "rgba(138, 219, 230, 0.10)",
    "badge_gpu_text": "#D9F5F8",
    "badge_gpu_border": "rgba(138, 219, 230, 0.28)",
    "table_header_bg": "#15222D",
    "scrollbar_bg": "#0D161F",
    "scrollbar_handle": "#2C3E50",
}

LIGHT_TOKENS = {
    "name": "light",
    "is_dark": False,
    "label_zh": "科研纯白 (Pure White)",
    "label_en": "Pure White",
    "bg_app": "#F4F7FB",
    "bg_surface": "#FFFFFF",
    "bg_elevated": "#F8FAFC",
    "bg_card": "#FFFFFF",
    "bg_console": "#F1F5F9",
    "console_text": "#1E293B",
    "bg_hover": "#EBF1F6",
    "bg_active_nav": "#E0F2FE",
    "nav_active_fg": "#0369A1",
    "border": "#DCE3EC",
    "border_subtle": "#E8EEF5",
    "border_focus": "#0284C7",
    "border_phase": "#BAE6FD",
    "text_primary": "#0F172A",
    "text_secondary": "#475569",
    "text_muted": "#64748B",
    "group_title": "#0369A1",
    "primary": "#0284C7",
    "primary_hover": "#0369A1",
    "primary_pressed": "#075985",
    "success": "#0284C7",
    "success_hover": "#0369A1",
    "danger": "#DC2626",
    "danger_hover": "#B91C1C",
    "warning": "#D97706",
    "warning_bg": "rgba(217, 119, 6, 0.09)",
    "warning_text": "#92400E",
    "accent": "#0284C7",
    "accent_hover": "#0369A1",
    "accent_soft_bg": "#E0F2FE",
    "accent_soft_fg": "#0369A1",
    "accent_soft_border": "#BAE6FD",
    "browse_bg": "#F1F5F9",
    "browse_hover": "#E2E8F0",
    "browse_fg": "#334155",
    "badge_bg": "#E0F2FE",
    "badge_text": "#0369A1",
    "badge_gpu_bg": "#F0F9FF",
    "badge_gpu_text": "#075985",
    "badge_gpu_border": "#BAE6FD",
    "table_header_bg": "#F8FAFC",
    "scrollbar_bg": "#F4F7FB",
    "scrollbar_handle": "#CBD5E1",
}

IVORY_TOKENS = {
    "name": "ivory",
    "is_dark": False,
    "label_zh": "暖纸护眼 (Warm Paper)",
    "label_en": "Warm Paper",
    "bg_app": "#F7F3EB",
    "bg_surface": "#FFFDF9",
    "bg_elevated": "#F9F5EE",
    "bg_card": "#FFFDF9",
    "bg_console": "#F4EFE6",
    "console_text": "#29221B",
    "bg_hover": "#EFE8DC",
    "bg_active_nav": "#FFEDD5",
    "nav_active_fg": "#C2410C",
    "border": "#E5DDD0",
    "border_subtle": "#ECE5DA",
    "border_focus": "#EA580C",
    "border_phase": "#FED7AA",
    "text_primary": "#1A1510",
    "text_secondary": "#54493C",
    "text_muted": "#706354",
    "group_title": "#C2410C",
    "primary": "#EA580C",
    "primary_hover": "#C2410C",
    "primary_pressed": "#9A3412",
    "success": "#EA580C",
    "success_hover": "#C2410C",
    "danger": "#DC2626",
    "danger_hover": "#B91C1C",
    "warning": "#B45309",
    "warning_bg": "rgba(217, 119, 6, 0.10)",
    "warning_text": "#92400E",
    "accent": "#EA580C",
    "accent_hover": "#C2410C",
    "accent_soft_bg": "#FFEDD5",
    "accent_soft_fg": "#C2410C",
    "accent_soft_border": "#FED7AA",
    "browse_bg": "#F4EFE6",
    "browse_hover": "#E5DDD0",
    "browse_fg": "#3D342A",
    "badge_bg": "#FFEDD5",
    "badge_text": "#9A3412",
    "badge_gpu_bg": "#FFF7ED",
    "badge_gpu_text": "#9A3412",
    "badge_gpu_border": "#FED7AA",
    "table_header_bg": "#F4EFE6",
    "scrollbar_bg": "#F7F3EB",
    "scrollbar_handle": "#CFC4B4",
}

GLACIER_TOKENS = {
    "name": "glacier",
    "is_dark": False,
    "label_zh": "清朗青白 (Mint Pure)",
    "label_en": "Mint Pure",
    "bg_app": "#F2F8F6",
    "bg_surface": "#FFFFFF",
    "bg_elevated": "#F6FBF9",
    "bg_card": "#FFFFFF",
    "bg_console": "#EEF5F3",
    "console_text": "#17332D",
    "bg_hover": "#E5F1ED",
    "bg_active_nav": "#D1FAE5",
    "nav_active_fg": "#047857",
    "border": "#D2E4DE",
    "border_subtle": "#E2EEEA",
    "border_focus": "#059669",
    "border_phase": "#A7F3D0",
    "text_primary": "#0F1F1B",
    "text_secondary": "#3B554E",
    "text_muted": "#5C7870",
    "group_title": "#047857",
    "primary": "#059669",
    "primary_hover": "#047857",
    "primary_pressed": "#065F46",
    "success": "#059669",
    "success_hover": "#047857",
    "danger": "#DC2626",
    "danger_hover": "#B91C1C",
    "warning": "#D97706",
    "warning_bg": "rgba(217, 119, 6, 0.09)",
    "warning_text": "#92400E",
    "accent": "#059669",
    "accent_hover": "#047857",
    "accent_soft_bg": "#D1FAE5",
    "accent_soft_fg": "#047857",
    "accent_soft_border": "#A7F3D0",
    "browse_bg": "#EDF4F1",
    "browse_hover": "#DCEAE5",
    "browse_fg": "#28423C",
    "badge_bg": "#D1FAE5",
    "badge_text": "#065F46",
    "badge_gpu_bg": "#ECFDF5",
    "badge_gpu_text": "#065F46",
    "badge_gpu_border": "#A7F3D0",
    "table_header_bg": "#EFF6F3",
    "scrollbar_bg": "#F2F8F6",
    "scrollbar_handle": "#B8D2C9",
}

THEME_REGISTRY = {
    "dark": DARK_TOKENS,
    "emerald": EMERALD_TOKENS,
    "midnight": MIDNIGHT_TOKENS,
    "amber": AMBER_TOKENS,
    "obsidian": OBSIDIAN_TOKENS,
    "nord": NORD_TOKENS,
    "light": LIGHT_TOKENS,
    "ivory": IVORY_TOKENS,
    "glacier": GLACIER_TOKENS,
}

FONT_PRESETS = {
    "system": DESIGN_SYSTEM_META["font_ui"],
    "yahei": '"Microsoft YaHei UI", "Microsoft YaHei", "PingFang SC", sans-serif',
    "arial": '"Arial", "Helvetica", "Microsoft YaHei", sans-serif',
    "times": '"Times New Roman", "SimSun", serif',
    "georgia": '"Georgia", "KaiTi", serif',
    "kaiti": '"KaiTi", "STKaiti", serif',
    "songti": '"SimSun", "Songti SC", serif',
    "mono": DESIGN_SYSTEM_META["font_mono"],
}


def list_themes() -> list:
    """Return ordered list of `(name, tokens)` for all 9 registered UI themes."""
    order = ("dark", "emerald", "midnight", "amber", "obsidian", "nord", "light", "ivory", "glacier")
    return [(name, THEME_REGISTRY[name]) for name in order]


def get_theme_tokens(theme_name: str) -> dict:
    key = str(theme_name or "dark").strip().lower()
    return THEME_REGISTRY.get(key, DARK_TOKENS)


def build_palette(tokens: dict) -> QPalette:
    """构建与当前主题对应的 QPalette"""
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor(tokens["bg_app"]))
    palette.setColor(QPalette.WindowText, QColor(tokens["text_primary"]))
    palette.setColor(QPalette.Base, QColor(tokens["bg_surface"]))
    palette.setColor(QPalette.AlternateBase, QColor(tokens["bg_elevated"]))
    palette.setColor(QPalette.ToolTipBase, QColor(tokens["bg_surface"]))
    palette.setColor(QPalette.ToolTipText, QColor(tokens["text_primary"]))
    palette.setColor(QPalette.Text, QColor(tokens["text_primary"]))
    palette.setColor(QPalette.Button, QColor(tokens["bg_elevated"]))
    palette.setColor(QPalette.ButtonText, QColor(tokens["text_primary"]))
    palette.setColor(QPalette.BrightText, Qt.red)
    palette.setColor(QPalette.Highlight, QColor(tokens["primary"]))
    palette.setColor(QPalette.HighlightedText, QColor("#FFFFFF"))
    return palette


def build_shell_stylesheet(tokens: dict, scale: float = 1.0, font_family: str = "") -> str:
    """构建 WaveCraft 同源单色系主题样式表（支持 12–26px 字号等比缩放与字体预设）"""
    scale = max(0.75, min(1.625, float(scale or 1.0)))

    def px(val: int) -> str:
        return f"{max(1, int(round(val * scale)))}px"

    def pt(val: float) -> str:
        return f"{max(7, int(round(val * scale)))}pt"

    t = tokens
    nav_active_fg = t.get("nav_active_fg", t["text_primary"])
    nav_active_border = t["border_focus"]
    console_fg = t.get("console_text", t["text_primary"])
    accent_soft_bg = t.get("accent_soft_bg", t["badge_bg"])
    accent_soft_fg = t.get("accent_soft_fg", t["badge_text"])
    accent_soft_border = t.get("accent_soft_border", t["border_focus"])
    badge_gpu_border = t.get("badge_gpu_border", t["border_focus"])
    browse_fg = t.get("browse_fg", t["text_primary"])
    font_ui = FONT_PRESETS.get(font_family, font_family or DESIGN_SYSTEM_META["font_ui"])
    font_mono = DESIGN_SYSTEM_META["font_mono"]

    return f"""
    QMainWindow {{
        background-color: {t["bg_app"]};
        color: {t["text_primary"]};
    }}
    QWidget {{
        color: {t["text_primary"]};
        font-family: {font_ui};
    }}
    QSplitter::handle {{
        background-color: {t["border_subtle"]};
    }}
    QSplitter::handle:hover {{
        background-color: {t["border_focus"]};
    }}

    /* 全局按钮兜底：彻底消灭裸灰原生系统按钮（单选择器，确保 [role="..."] 语义规则优先级更高） */
    QPushButton {{
        background-color: {t["bg_elevated"]};
        color: {t["text_primary"]};
        border: {px(1)} solid {t["border"]};
        border-radius: {px(5)};
        padding: {px(4)} {px(10)};
        font-weight: 500;
    }}
    QPushButton:hover {{
        background-color: {t["bg_hover"]};
        border-color: {t["border_focus"]};
    }}
    QPushButton:pressed {{
        background-color: {accent_soft_bg};
        color: {accent_soft_fg};
    }}
    QPushButton:disabled {{
        background-color: {t["bg_elevated"]};
        color: {t["text_muted"]};
        border-color: {t["border_subtle"]};
    }}

    /* ==================== 顶部双层工作台状态与操作栏 ==================== */
    QFrame#topHeaderBar {{
        background-color: {t["bg_surface"]};
        border-bottom: {px(1)} solid {t["border_subtle"]};
    }}
    QFrame#workdirBar {{
        background-color: {t["bg_elevated"]};
        border-bottom: {px(1)} solid {t["border"]};
    }}
    QFrame#sysConfigDrawer {{
        background-color: {t["bg_elevated"]};
        border-bottom: {px(1)} solid {t["border"]};
    }}
    QLabel#brandLogoBadge {{
        background-color: {t["primary"]};
        color: #FFFFFF;
        font-weight: bold;
        font-size: {pt(8.5)};
        border-radius: {px(6)};
    }}
    QLabel#brandTitle {{
        color: {t["text_primary"]};
        font-size: {pt(11)};
        font-weight: bold;
    }}
    QLabel#brandSubtitle {{
        color: {t["text_muted"]};
        font-size: {pt(8)};
    }}
    QPushButton[role="envBadge"] {{
        background-color: {t["badge_bg"]};
        color: {t["badge_text"]};
        border: {px(1)} solid {accent_soft_border};
        border-radius: {px(6)};
        padding: {px(4)} {px(10)};
        font-size: {pt(8.5)};
        font-weight: 600;
    }}
    QPushButton[role="envBadge"]:hover {{
        background-color: {t["bg_hover"]};
        border-color: {t["border_focus"]};
    }}
    QPushButton[role="gpuBadge"] {{
        background-color: {t["badge_gpu_bg"]};
        color: {t["badge_gpu_text"]};
        border: {px(1)} solid {badge_gpu_border};
        border-radius: {px(6)};
        padding: {px(4)} {px(10)};
        font-size: {pt(8.5)};
        font-weight: 600;
    }}
    QPushButton[role="gpuBadge"]:hover {{
        background-color: {t["bg_hover"]};
        border-color: {t["border_focus"]};
    }}

    /* ==================== 左侧垂直导航工作台 ==================== */
    QFrame#leftNavRail {{
        background-color: {t["bg_surface"]};
        border-right: {px(1)} solid {t["border_subtle"]};
    }}
    QLabel[role="navSectionHeader"] {{
        color: {t["text_muted"]};
        font-size: {pt(8)};
        font-weight: 600;
        padding: {px(8)} {px(10)} {px(2)} {px(10)};
    }}
    QPushButton[role="navItem"] {{
        background-color: transparent;
        color: {t["text_secondary"]};
        border: none;
        border-left: {px(3)} solid transparent;
        border-radius: {px(5)};
        text-align: left;
        padding: {px(6)} {px(10)};
        font-size: {pt(9)};
        font-weight: 500;
    }}
    QPushButton[role="navItem"]:hover {{
        background-color: {t["bg_hover"]};
        color: {t["text_primary"]};
    }}
    QPushButton[role="navItem"][active="true"] {{
        background-color: {t["bg_active_nav"]};
        color: {nav_active_fg};
        border-left: {px(3)} solid {nav_active_border};
        font-weight: 600;
    }}

    /* ==================== 语义化主控与操作按钮（严格单色系纪律） ==================== */
    QPushButton[role="primaryRun"] {{
        background-color: {t["primary"]};
        color: #FFFFFF;
        border: none;
        border-radius: {px(6)};
        padding: {px(5)} {px(14)};
        min-height: {px(26)};
        font-weight: 600;
    }}
    QPushButton[role="primaryRun"]:hover {{
        background-color: {t["primary_hover"]};
    }}
    QPushButton[role="primaryRun"]:pressed {{
        background-color: {t["primary_pressed"]};
    }}
    QPushButton[role="primaryRun"]:disabled {{
        background-color: {t["bg_elevated"]};
        color: {t["text_muted"]};
        border: {px(1)} solid {t["border_subtle"]};
    }}
    QPushButton[role="dangerStop"] {{
        background-color: {t["danger"]};
        color: #FFFFFF;
        border: none;
        border-radius: {px(6)};
        padding: {px(5)} {px(12)};
        min-height: {px(26)};
        font-weight: 600;
    }}
    QPushButton[role="dangerStop"]:hover {{
        background-color: {t["danger_hover"]};
    }}
    QPushButton[role="dangerStop"]:disabled {{
        background-color: {t["bg_elevated"]};
        color: {t["text_muted"]};
        border: {px(1)} solid {t["border"]};
    }}
    QPushButton[role="secondaryTool"], QToolButton[role="secondaryTool"] {{
        background-color: {t["bg_elevated"]};
        color: {t["text_primary"]};
        border: {px(1)} solid {t["border"]};
        border-radius: {px(6)};
        padding: {px(4)} {px(10)};
        min-height: {px(24)};
        font-weight: 500;
    }}
    QPushButton[role="secondaryTool"]:hover, QToolButton[role="secondaryTool"]:hover {{
        background-color: {t["bg_hover"]};
        border-color: {t["border_focus"]};
    }}
    QPushButton[role="actionBtn"] {{
        background-color: {t["primary"]};
        color: #FFFFFF;
        border: none;
        border-radius: {px(6)};
        padding: {px(5)} {px(14)};
        min-height: {px(24)};
        font-weight: 600;
    }}
    QPushButton[role="actionBtn"]:hover {{
        background-color: {t["primary_hover"]};
    }}
    QPushButton[role="actionBtn"]:disabled {{
        background-color: {t["bg_elevated"]};
        color: {t["text_muted"]};
    }}
    QPushButton[role="accentBtn"] {{
        background-color: {accent_soft_bg};
        color: {accent_soft_fg};
        border: {px(1)} solid {accent_soft_border};
        border-radius: {px(6)};
        padding: {px(5)} {px(14)};
        min-height: {px(24)};
        font-weight: 600;
    }}
    QPushButton[role="accentBtn"]:hover {{
        background-color: {t["primary"]};
        color: #FFFFFF;
        border-color: {t["primary"]};
    }}
    QPushButton[role="browseBtn"] {{
        background-color: {t["browse_bg"]};
        color: {browse_fg};
        border: {px(1)} solid {t["border"]};
        border-radius: {px(5)};
        padding: {px(3)} {px(8)};
        font-size: {pt(8.5)};
        font-weight: 500;
    }}
    QPushButton[role="browseBtn"]:hover {{
        background-color: {t["bg_hover"]};
        border-color: {t["border_focus"]};
    }}

    /* ==================== 语义化提示标签与文本 ==================== */
    QLabel[role="hint"], QLabel[role="desc"] {{
        color: {t["text_secondary"]};
        font-size: {pt(8.5)};
    }}
    QLabel[role="warningBanner"] {{
        background-color: {t["warning_bg"]};
        color: {t["warning_text"]};
        padding: {px(6)} {px(10)};
        border-radius: {px(6)};
        border: {px(1)} solid {t["warning"]};
        font-weight: 600;
    }}

    /* ==================== 基础表单与容器样式（克制发丝线边框） ==================== */
    QMainWindow QGroupBox, QWidget#rootWidget QGroupBox {{
        font-weight: 600;
        color: {t["group_title"]};
        background-color: {t["bg_surface"]};
        border: {px(1)} solid {t["border"]};
        border-radius: {px(8)};
        margin-top: {px(10)};
        padding-top: {px(10)};
    }}
    QMainWindow QGroupBox[role="phaseGroup"], QWidget#rootWidget QGroupBox[role="phaseGroup"] {{
        background-color: {t["bg_surface"]};
        border: {px(1)} solid {t["border_phase"]};
        border-radius: {px(8)};
        margin-top: {px(12)};
        padding-top: {px(12)};
    }}
    QMainWindow QGroupBox[role="toolCard"], QWidget#rootWidget QGroupBox[role="toolCard"] {{
        background-color: {t["bg_card"]};
        border: {px(1)} solid {t["border_subtle"]};
        border-radius: {px(6)};
        margin-top: {px(8)};
        padding-top: {px(8)};
    }}
    QMainWindow QGroupBox::title, QWidget#rootWidget QGroupBox::title {{
        subcontrol-origin: margin;
        left: {px(10)};
        padding: 0 {px(6)};
        color: {t["group_title"]};
    }}
    QMainWindow QLineEdit, QWidget#rootWidget QLineEdit,
    QMainWindow QComboBox, QWidget#rootWidget QComboBox,
    QMainWindow QSpinBox, QWidget#rootWidget QSpinBox,
    QMainWindow QDoubleSpinBox, QWidget#rootWidget QDoubleSpinBox {{
        background-color: {t["bg_elevated"]};
        color: {t["text_primary"]};
        border: {px(1)} solid {t["border"]};
        border-radius: {px(5)};
        padding: {px(3)} {px(7)};
        min-height: {px(20)};
    }}
    QMainWindow QLineEdit:focus, QWidget#rootWidget QLineEdit:focus,
    QMainWindow QComboBox:focus, QWidget#rootWidget QComboBox:focus,
    QMainWindow QSpinBox:focus, QWidget#rootWidget QSpinBox:focus,
    QMainWindow QDoubleSpinBox:focus, QWidget#rootWidget QDoubleSpinBox:focus {{
        border: {px(1)} solid {t["border_focus"]};
    }}
    QComboBox QAbstractItemView {{
        background-color: {t["bg_surface"]};
        color: {t["text_primary"]};
        border: {px(1)} solid {t["border"]};
        selection-background-color: {accent_soft_bg};
        selection-color: {accent_soft_fg};
    }}
    QDialog {{
        background-color: {t["bg_app"]};
        color: {t["text_primary"]};
    }}
    QTabWidget::pane {{
        border: {px(1)} solid {t["border"]};
        border-radius: {px(6)};
        background-color: {t["bg_surface"]};
    }}
    QTabBar::tab {{
        background-color: {t["bg_elevated"]};
        color: {t["text_secondary"]};
        padding: {px(5)} {px(10)};
        margin-right: {px(2)};
        border-top-left-radius: {px(5)};
        border-top-right-radius: {px(5)};
        font-weight: 500;
    }}
    QTabBar::tab:selected {{
        background-color: {t["primary"]};
        color: #FFFFFF;
        font-weight: 600;
    }}
    QTabWidget#mainTabWidget::pane {{
        border: {px(1)} solid {t["border_subtle"]};
        border-radius: {px(8)};
        background-color: {t["bg_app"]};
    }}
    QTabWidget#mainTabWidget > QTabBar::tab {{
        background-color: {t["bg_elevated"]};
        color: {t["text_secondary"]};
        padding: {px(5)} {px(9)};
        margin-right: {px(2)};
        border-top-left-radius: {px(5)};
        border-top-right-radius: {px(5)};
        font-weight: 600;
    }}
    QTabWidget#mainTabWidget > QTabBar::tab:selected {{
        background-color: {t["primary"]};
        color: #FFFFFF;
    }}
    QMainWindow QScrollArea, QWidget#rootWidget QScrollArea {{
        border: none;
        background-color: transparent;
    }}
    QMainWindow QTextEdit, QWidget#rootWidget QTextEdit,
    QMainWindow QPlainTextEdit, QWidget#rootWidget QPlainTextEdit,
    QMainWindow QListWidget, QWidget#rootWidget QListWidget,
    QMainWindow QTableWidget, QWidget#rootWidget QTableWidget {{
        background-color: {t["bg_elevated"]};
        color: {t["text_primary"]};
        border: {px(1)} solid {t["border"]};
        border-radius: {px(6)};
        gridline-color: {t["border_subtle"]};
    }}
    QHeaderView::section {{
        background-color: {t["table_header_bg"]};
        color: {t["text_primary"]};
        padding: {px(4)} {px(6)};
        border: none;
        border-bottom: {px(1)} solid {t["border"]};
        font-weight: 600;
    }}
    QScrollBar:vertical {{
        background: {t["scrollbar_bg"]};
        width: {px(7)};
        margin: 0px;
    }}
    QScrollBar::handle:vertical {{
        background: {t["scrollbar_handle"]};
        min-height: {px(24)};
        border-radius: {px(3)};
    }}
    QScrollBar::handle:vertical:hover {{
        background: {t["border_focus"]};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}
    QScrollBar:horizontal {{
        background: {t["scrollbar_bg"]};
        height: {px(7)};
        margin: 0px;
    }}
    QScrollBar::handle:horizontal {{
        background: {t["scrollbar_handle"]};
        min-width: {px(24)};
        border-radius: {px(3)};
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0px;
    }}

    /* ==================== 底部可折叠日志与监控抽屉 ==================== */
    QFrame#bottomConsoleDrawer {{
        background-color: {t["bg_surface"]};
        border-top: {px(1)} solid {t["border"]};
    }}
    QFrame#consoleHeaderBar {{
        background-color: {t["bg_elevated"]};
        border-bottom: {px(1)} solid {t["border_subtle"]};
    }}
    QMainWindow QTextEdit#consoleLogView, QWidget#rootWidget QTextEdit#consoleLogView, QTextEdit#consoleLogView {{
        background-color: {t["bg_console"]};
        color: {console_fg};
        border: none;
        font-family: {font_mono};
    }}
    QProgressBar {{
        background-color: {t["bg_elevated"]};
        color: {t["text_primary"]};
        border: {px(1)} solid {t["border"]};
        border-radius: {px(4)};
        text-align: center;
    }}
    QProgressBar::chunk {{
        background-color: {t["primary"]};
        border-radius: {px(3)};
    }}
    QMenu {{
        background-color: {t["bg_surface"]};
        color: {t["text_primary"]};
        border: {px(1)} solid {t["border"]};
        border-radius: {px(6)};
        padding: {px(4)};
    }}
    QMenu::item {{
        padding: {px(5)} {px(14)};
        border-radius: {px(4)};
    }}
    QMenu::item:selected {{
        background-color: {accent_soft_bg};
        color: {accent_soft_fg};
    }}
    QToolTip {{
        background-color: {t["bg_surface"]};
        color: {t["text_primary"]};
        border: {px(1)} solid {t["border_focus"]};
        padding: {px(5)};
        border-radius: {px(5)};
    }}
    """

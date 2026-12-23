# -*- coding: utf-8 -*-
"""
GROMACS-GUI 现代化视觉设计系统 (Design System & QSS Engine)
集中管理深色/浅色主题的颜色、排版、圆角、间距及语义化组件样式，
遵循克制、专业、高对比度科研桌面软件规范，彻底取代页面内硬编码的彩虹色与低对比度内联样式。
"""

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QPalette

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

DARK_TOKENS = {
    "name": "dark",
    "is_dark": True,
    "label_zh": "深海石板 (Slate Dark)",
    "label_en": "Slate Dark",
    "bg_app": "#0F172A",          # Slate 900 主背景
    "bg_surface": "#1E293B",      # Slate 800 面板/导航栏/顶栏背景
    "bg_elevated": "#263349",     # 悬浮/输入框/次级容器背景
    "bg_card": "#192335",         # 子工具卡片底色
    "bg_console": "#090D16",      # 底部终端背景
    "bg_hover": "#334155",        # 悬停态背景
    "bg_active_nav": "#1D4ED8",   # 导航选中高亮底色
    "border": "#334155",          # 常规分隔边框
    "border_subtle": "#243044",   # 弱边框
    "border_focus": "#3B82F6",    # 焦点高亮边框
    "border_phase": "#3B82F6",    # 阶段性主卡片点缀边框
    "text_primary": "#F8FAFC",    # 主文字 (高对比度)
    "text_secondary": "#CBD5E1",  # 次级说明文字 (Slate 300, 在深色底上清晰可读)
    "text_muted": "#94A3B8",      # 占位/分组小标题
    "group_title": "#93C5FD",     # GroupBox 标题色
    "primary": "#2563EB",         # 主品牌蓝 (Cobalt Blue)
    "primary_hover": "#3B82F6",
    "primary_pressed": "#1D4ED8",
    "success": "#10B981",         # 运行/成功绿 (Emerald)
    "success_hover": "#059669",
    "danger": "#EF4444",          # 停止/错误红 (Rose)
    "danger_hover": "#DC2626",
    "warning": "#F59E0B",         # 警告琥珀色
    "warning_bg": "rgba(245, 158, 11, 0.14)",
    "warning_text": "#FCD34D",
    "accent": "#0284C7",          # 辅助科研操作色 (Sky 600)
    "accent_hover": "#0369A1",
    "browse_bg": "#334155",
    "browse_hover": "#475569",
    "badge_bg": "#1E3A8A",
    "badge_text": "#93C5FD",
    "badge_gpu_bg": "#064E3B",
    "badge_gpu_text": "#6EE7B7",
    "table_header_bg": "#1E293B",
    "scrollbar_bg": "#0F172A",
    "scrollbar_handle": "#475569",
}

LIGHT_TOKENS = {
    "name": "light",
    "is_dark": False,
    "label_zh": "科学晨光 (Scientific Light)",
    "label_en": "Scientific Light",
    "bg_app": "#F1F5F9",          # Slate 100 主背景
    "bg_surface": "#FFFFFF",      # 纯白面板/导航栏/顶栏背景
    "bg_elevated": "#F8FAFC",     # 表单输入框/次级容器背景
    "bg_card": "#F8FAFC",         # 子工具卡片底色
    "bg_console": "#0F172A",      # 终端保持深色高对比度护眼风格
    "bg_hover": "#E2E8F0",        # 悬停态背景
    "bg_active_nav": "#EFF6FF",   # 导航选中浅蓝底
    "border": "#CBD5E1",          # 常规分隔边框
    "border_subtle": "#E2E8F0",   # 弱边框
    "border_focus": "#2563EB",    # 焦点高亮边框
    "border_phase": "#2563EB",    # 阶段性主卡片点缀边框
    "text_primary": "#0F172A",    # 主文字 (Slate 900)
    "text_secondary": "#475569",  # 次级说明文字 (Slate 600)
    "text_muted": "#64748B",      # 占位/分组小标题
    "group_title": "#1E40AF",     # GroupBox 标题色 (Blue 800)
    "primary": "#2563EB",         # 主品牌蓝
    "primary_hover": "#1D4ED8",
    "primary_pressed": "#1E40AF",
    "success": "#059669",         # 运行/成功绿
    "success_hover": "#047857",
    "danger": "#DC2626",          # 停止/错误红
    "danger_hover": "#B91C1C",
    "warning": "#D97706",         # 警告橙
    "warning_bg": "rgba(245, 158, 11, 0.12)",
    "warning_text": "#92400E",
    "accent": "#0284C7",          # 辅助科研操作色
    "accent_hover": "#0369A1",
    "browse_bg": "#475569",
    "browse_hover": "#334155",
    "badge_bg": "#DBEAFE",
    "badge_text": "#1E40AF",
    "badge_gpu_bg": "#D1FAE5",
    "badge_gpu_text": "#065F46",
    "table_header_bg": "#F1F5F9",
    "scrollbar_bg": "#F1F5F9",
    "scrollbar_handle": "#94A3B8",
}

NORD_TOKENS = {
    "name": "nord",
    "is_dark": True,
    "label_zh": "北欧极夜 (Nord Frost)",
    "label_en": "Nord Frost",
    "bg_app": "#2E3440",
    "bg_surface": "#3B4252",
    "bg_elevated": "#434C5E",
    "bg_card": "#353C4A",
    "bg_console": "#242933",
    "bg_hover": "#4C566A",
    "bg_active_nav": "#5E81AC",
    "border": "#4C566A",
    "border_subtle": "#3B4252",
    "border_focus": "#88C0D0",
    "border_phase": "#81A1C1",
    "text_primary": "#ECEFF4",
    "text_secondary": "#D8DEE9",
    "text_muted": "#9AA5B8",
    "group_title": "#88C0D0",
    "primary": "#5E81AC",
    "primary_hover": "#81A1C1",
    "primary_pressed": "#4C6A92",
    "success": "#A3BE8C",
    "success_hover": "#8FA876",
    "danger": "#BF616A",
    "danger_hover": "#A54E57",
    "warning": "#EBCB8B",
    "warning_bg": "rgba(235, 203, 139, 0.14)",
    "warning_text": "#F2D9A6",
    "accent": "#88C0D0",
    "accent_hover": "#8FBCBB",
    "browse_bg": "#4C566A",
    "browse_hover": "#5E6B84",
    "badge_bg": "#434C5E",
    "badge_text": "#88C0D0",
    "badge_gpu_bg": "#2F4538",
    "badge_gpu_text": "#A3BE8C",
    "table_header_bg": "#3B4252",
    "scrollbar_bg": "#2E3440",
    "scrollbar_handle": "#5E6B84",
}

MIDNIGHT_TOKENS = {
    "name": "midnight",
    "is_dark": True,
    "label_zh": "午夜炭蓝 (Midnight Carbon)",
    "label_en": "Midnight Carbon",
    "bg_app": "#090D16",
    "bg_surface": "#111827",
    "bg_elevated": "#1B2436",
    "bg_card": "#141C2B",
    "bg_console": "#05070C",
    "bg_hover": "#253047",
    "bg_active_nav": "#0284C7",
    "border": "#243045",
    "border_subtle": "#192234",
    "border_focus": "#38BDF8",
    "border_phase": "#0EA5E9",
    "text_primary": "#F1F5F9",
    "text_secondary": "#CBD5E1",
    "text_muted": "#8B9BB4",
    "group_title": "#38BDF8",
    "primary": "#0EA5E9",
    "primary_hover": "#38BDF8",
    "primary_pressed": "#0284C7",
    "success": "#10B981",
    "success_hover": "#059669",
    "danger": "#F43F5E",
    "danger_hover": "#E11D48",
    "warning": "#F59E0B",
    "warning_bg": "rgba(245, 158, 11, 0.15)",
    "warning_text": "#FCD34D",
    "accent": "#6366F1",
    "accent_hover": "#818CF8",
    "browse_bg": "#1F2937",
    "browse_hover": "#374151",
    "badge_bg": "#0C4A6E",
    "badge_text": "#7DD3FC",
    "badge_gpu_bg": "#064E3B",
    "badge_gpu_text": "#6EE7B7",
    "table_header_bg": "#111827",
    "scrollbar_bg": "#090D16",
    "scrollbar_handle": "#334155",
}

IVORY_TOKENS = {
    "name": "ivory",
    "is_dark": False,
    "label_zh": "象牙论文纸 (Ivory Paper)",
    "label_en": "Ivory Paper",
    "bg_app": "#FAF7F2",
    "bg_surface": "#FFFEFB",
    "bg_elevated": "#F3EFE6",
    "bg_card": "#FBF9F4",
    "bg_console": "#17202A",
    "bg_hover": "#E9E2D4",
    "bg_active_nav": "#EBF3F4",
    "border": "#D6CEC0",
    "border_subtle": "#E8E2D5",
    "border_focus": "#1F6F78",
    "border_phase": "#1F6F78",
    "text_primary": "#1C1917",
    "text_secondary": "#57534E",
    "text_muted": "#78716C",
    "group_title": "#17304C",
    "primary": "#1F6F78",
    "primary_hover": "#16545B",
    "primary_pressed": "#113E44",
    "success": "#2E7D5B",
    "success_hover": "#236247",
    "danger": "#B91C1C",
    "danger_hover": "#991B1B",
    "warning": "#B45309",
    "warning_bg": "rgba(180, 83, 9, 0.10)",
    "warning_text": "#92400E",
    "accent": "#C85A32",
    "accent_hover": "#A84825",
    "browse_bg": "#57534E",
    "browse_hover": "#44403C",
    "badge_bg": "#E1F0F2",
    "badge_text": "#17304C",
    "badge_gpu_bg": "#DCFCE7",
    "badge_gpu_text": "#166534",
    "table_header_bg": "#F3EFE6",
    "scrollbar_bg": "#FAF7F2",
    "scrollbar_handle": "#A8A29E",
}

EMERALD_TOKENS = {
    "name": "emerald",
    "is_dark": True,
    "label_zh": "翡翠极光 (Emerald Aurora)",
    "label_en": "Emerald Aurora",
    "bg_app": "#0E1113",
    "bg_surface": "#161B1F",
    "bg_elevated": "#1E252A",
    "bg_card": "#141A1E",
    "bg_console": "#090C0E",
    "bg_hover": "#263036",
    "bg_active_nav": "#047857",
    "border": "#2A343B",
    "border_subtle": "#1E262B",
    "border_focus": "#10B981",
    "border_phase": "#10B981",
    "text_primary": "#F3F4F6",
    "text_secondary": "#CBD5E1",
    "text_muted": "#94A3B8",
    "group_title": "#6EE7B7",
    "primary": "#059669",
    "primary_hover": "#10B981",
    "primary_pressed": "#047857",
    "success": "#10B981",
    "success_hover": "#059669",
    "danger": "#EF4444",
    "danger_hover": "#DC2626",
    "warning": "#F59E0B",
    "warning_bg": "rgba(245, 158, 11, 0.14)",
    "warning_text": "#FCD34D",
    "accent": "#10B981",
    "accent_hover": "#34D399",
    "browse_bg": "#2B363D",
    "browse_hover": "#3A4852",
    "badge_bg": "#064E3B",
    "badge_text": "#6EE7B7",
    "badge_gpu_bg": "#064E3B",
    "badge_gpu_text": "#A7F3D0",
    "table_header_bg": "#161B1F",
    "scrollbar_bg": "#0E1113",
    "scrollbar_handle": "#3B4852",
}

AMBER_TOKENS = {
    "name": "amber",
    "is_dark": True,
    "label_zh": "日暮琥珀 (Sunset Amber)",
    "label_en": "Sunset Amber",
    "bg_app": "#121110",
    "bg_surface": "#1C1917",
    "bg_elevated": "#26221F",
    "bg_card": "#1A1715",
    "bg_console": "#0B0A09",
    "bg_hover": "#332D29",
    "bg_active_nav": "#B45309",
    "border": "#38322E",
    "border_subtle": "#292421",
    "border_focus": "#F59E0B",
    "border_phase": "#D97706",
    "text_primary": "#F5F5F4",
    "text_secondary": "#D6D3D1",
    "text_muted": "#A8A29E",
    "group_title": "#FCD34D",
    "primary": "#D97706",
    "primary_hover": "#F59E0B",
    "primary_pressed": "#B45309",
    "success": "#10B981",
    "success_hover": "#059669",
    "danger": "#EF4444",
    "danger_hover": "#DC2626",
    "warning": "#F59E0B",
    "warning_bg": "rgba(245, 158, 11, 0.16)",
    "warning_text": "#FDE68A",
    "accent": "#EA580C",
    "accent_hover": "#F97316",
    "browse_bg": "#3A332F",
    "browse_hover": "#4D443F",
    "badge_bg": "#451A03",
    "badge_text": "#FCD34D",
    "badge_gpu_bg": "#064E3B",
    "badge_gpu_text": "#6EE7B7",
    "table_header_bg": "#1C1917",
    "scrollbar_bg": "#121110",
    "scrollbar_handle": "#57534E",
}

OBSIDIAN_TOKENS = {
    "name": "obsidian",
    "is_dark": True,
    "label_zh": "曜石黑 (Obsidian OLED)",
    "label_en": "Obsidian OLED",
    "bg_app": "#000000",
    "bg_surface": "#0B0D10",
    "bg_elevated": "#14181E",
    "bg_card": "#0D1014",
    "bg_console": "#000000",
    "bg_hover": "#1E242D",
    "bg_active_nav": "#1D4ED8",
    "border": "#232A34",
    "border_subtle": "#171C23",
    "border_focus": "#38BDF8",
    "border_phase": "#38BDF8",
    "text_primary": "#FFFFFF",
    "text_secondary": "#CBD5E1",
    "text_muted": "#94A3B8",
    "group_title": "#7DD3FC",
    "primary": "#2563EB",
    "primary_hover": "#3B82F6",
    "primary_pressed": "#1D4ED8",
    "success": "#10B981",
    "success_hover": "#059669",
    "danger": "#F43F5E",
    "danger_hover": "#E11D48",
    "warning": "#F59E0B",
    "warning_bg": "rgba(245, 158, 11, 0.14)",
    "warning_text": "#FCD34D",
    "accent": "#0EA5E9",
    "accent_hover": "#38BDF8",
    "browse_bg": "#1F2630",
    "browse_hover": "#2E3846",
    "badge_bg": "#0C4A6E",
    "badge_text": "#7DD3FC",
    "badge_gpu_bg": "#064E3B",
    "badge_gpu_text": "#6EE7B7",
    "table_header_bg": "#0B0D10",
    "scrollbar_bg": "#000000",
    "scrollbar_handle": "#334155",
}

GLACIER_TOKENS = {
    "name": "glacier",
    "is_dark": False,
    "label_zh": "清朗青白 (Glacier Teal)",
    "label_en": "Glacier Teal",
    "bg_app": "#F0F7F9",
    "bg_surface": "#FFFFFF",
    "bg_elevated": "#E6F2F5",
    "bg_card": "#F5FAFB",
    "bg_console": "#0F172A",
    "bg_hover": "#D5E8ED",
    "bg_active_nav": "#E0F2F1",
    "border": "#BDD4DC",
    "border_subtle": "#DCECEF",
    "border_focus": "#0E7490",
    "border_phase": "#0E7490",
    "text_primary": "#0F172A",
    "text_secondary": "#334155",
    "text_muted": "#64748B",
    "group_title": "#0E7490",
    "primary": "#0E7490",
    "primary_hover": "#0891B2",
    "primary_pressed": "#155E75",
    "success": "#059669",
    "success_hover": "#047857",
    "danger": "#DC2626",
    "danger_hover": "#B91C1C",
    "warning": "#D97706",
    "warning_bg": "rgba(217, 119, 6, 0.12)",
    "warning_text": "#92400E",
    "accent": "#0284C7",
    "accent_hover": "#0369A1",
    "browse_bg": "#475569",
    "browse_hover": "#334155",
    "badge_bg": "#CFFAFE",
    "badge_text": "#155E75",
    "badge_gpu_bg": "#D1FAE5",
    "badge_gpu_text": "#065F46",
    "table_header_bg": "#E6F2F5",
    "scrollbar_bg": "#F0F7F9",
    "scrollbar_handle": "#94A3B8",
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
    """构建现代化主窗口外壳与全套语义化组件样式表（支持 12–26px 字号等比缩放与字体预设）"""
    scale = max(0.75, min(1.625, float(scale or 1.0)))

    def px(val: int) -> str:
        return f"{max(1, int(round(val * scale)))}px"

    def pt(val: float) -> str:
        return f"{max(7, int(round(val * scale)))}pt"

    t = tokens
    is_dark = bool(t.get("is_dark", t.get("name") != "light"))
    nav_active_fg = "#FFFFFF" if is_dark else t["primary_pressed"]
    nav_active_border = t["border_focus"]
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
        border-radius: {px(5)};
    }}
    QLabel#brandTitle {{
        color: {t["text_primary"]};
        font-size: {pt(11)};
        font-weight: bold;
    }}
    QLabel#brandSubtitle {{
        color: {t["text_secondary"]};
        font-size: {pt(8)};
    }}
    QPushButton[role="envBadge"] {{
        background-color: {t["badge_bg"]};
        color: {t["badge_text"]};
        border: {px(1)} solid {t["border_focus"]};
        border-radius: {px(6)};
        padding: {px(4)} {px(10)};
        font-size: {pt(8.5)};
        font-weight: bold;
    }}
    QPushButton[role="envBadge"]:hover {{
        background-color: {t["bg_hover"]};
    }}
    QPushButton[role="gpuBadge"] {{
        background-color: {t["badge_gpu_bg"]};
        color: {t["badge_gpu_text"]};
        border: {px(1)} solid {t["success"]};
        border-radius: {px(6)};
        padding: {px(4)} {px(10)};
        font-size: {pt(8.5)};
        font-weight: bold;
    }}
    QPushButton[role="gpuBadge"]:hover {{
        background-color: {t["bg_hover"]};
    }}

    /* ==================== 左侧垂直导航工作台 ==================== */
    QFrame#leftNavRail {{
        background-color: {t["bg_surface"]};
        border-right: {px(1)} solid {t["border"]};
    }}
    QLabel[role="navSectionHeader"] {{
        color: {t["text_muted"]};
        font-size: {pt(8)};
        font-weight: bold;
        padding: {px(6)} {px(10)} {px(2)} {px(10)};
    }}
    QPushButton[role="navItem"] {{
        background-color: transparent;
        color: {t["text_secondary"]};
        border: none;
        border-left: {px(3)} solid transparent;
        border-radius: {px(5)};
        text-align: left;
        padding: {px(5)} {px(10)};
        font-size: {pt(9)};
        font-weight: 600;
    }}
    QPushButton[role="navItem"]:hover {{
        background-color: {t["bg_hover"]};
        color: {t["text_primary"]};
    }}
    QPushButton[role="navItem"][active="true"] {{
        background-color: {t["bg_active_nav"]};
        color: {nav_active_fg};
        border-left: {px(3)} solid {nav_active_border};
        font-weight: bold;
    }}

    /* ==================== 语义化主控与操作按钮 ==================== */
    QPushButton[role="primaryRun"] {{
        background-color: {t["success"]};
        color: #FFFFFF;
        border: none;
        border-radius: {px(6)};
        padding: {px(5)} {px(14)};
        min-height: {px(26)};
        font-weight: bold;
    }}
    QPushButton[role="primaryRun"]:hover {{
        background-color: {t["success_hover"]};
    }}
    QPushButton[role="primaryRun"]:disabled {{
        background-color: {t["bg_elevated"]};
        color: {t["text_muted"]};
    }}
    QPushButton[role="dangerStop"] {{
        background-color: {t["danger"]};
        color: #FFFFFF;
        border: none;
        border-radius: {px(6)};
        padding: {px(5)} {px(12)};
        min-height: {px(26)};
        font-weight: bold;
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
        font-weight: 600;
    }}
    QPushButton[role="secondaryTool"]:hover, QToolButton[role="secondaryTool"]:hover {{
        background-color: {t["bg_hover"]};
        border-color: {t["border_focus"]};
    }}
    QPushButton[role="actionBtn"] {{
        background-color: {t["primary"]};
        color: #FFFFFF;
        border: none;
        border-radius: {px(5)};
        padding: {px(5)} {px(14)};
        min-height: {px(24)};
        font-weight: bold;
    }}
    QPushButton[role="actionBtn"]:hover {{
        background-color: {t["primary_hover"]};
    }}
    QPushButton[role="actionBtn"]:disabled {{
        background-color: {t["bg_elevated"]};
        color: {t["text_muted"]};
    }}
    QPushButton[role="accentBtn"] {{
        background-color: {t["accent"]};
        color: #FFFFFF;
        border: none;
        border-radius: {px(5)};
        padding: {px(5)} {px(14)};
        min-height: {px(24)};
        font-weight: bold;
    }}
    QPushButton[role="accentBtn"]:hover {{
        background-color: {t["accent_hover"]};
    }}
    QPushButton[role="browseBtn"] {{
        background-color: {t["browse_bg"]};
        color: #FFFFFF;
        border: none;
        border-radius: {px(4)};
        padding: {px(3)} {px(8)};
        font-size: {pt(8.5)};
    }}
    QPushButton[role="browseBtn"]:hover {{
        background-color: {t["browse_hover"]};
    }}

    /* ==================== 语义化提示标签与文本 ==================== */
    QLabel[role="hint"], QLabel[role="desc"] {{
        color: {t["text_secondary"]};
        font-size: {pt(8.5)};
    }}
    QLabel[role="warningBanner"] {{
        background-color: {t["warning_bg"]};
        color: {t["warning_text"]};
        padding: {px(8)} {px(12)};
        border-radius: {px(6)};
        border: {px(1)} solid {t["warning"]};
        font-weight: bold;
    }}

    /* ==================== 基础表单与容器样式（限定在主窗口与其容器内部） ==================== */
    QMainWindow QGroupBox, QWidget#rootWidget QGroupBox {{
        font-weight: bold;
        color: {t["group_title"]};
        background-color: {t["bg_surface"]};
        border: {px(1)} solid {t["border"]};
        border-radius: {px(6)};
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
        border-radius: {px(4)};
        padding: {px(3)} {px(6)};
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
        selection-background-color: {t["primary"]};
        selection-color: #FFFFFF;
    }}
    QTabWidget#mainTabWidget::pane {{
        border: {px(1)} solid {t["border"]};
        border-radius: {px(6)};
        background-color: {t["bg_surface"]};
    }}
    QTabWidget#mainTabWidget > QTabBar::tab {{
        background-color: {t["bg_elevated"]};
        color: {t["text_secondary"]};
        padding: {px(6)} {px(14)};
        margin-right: {px(2)};
        border-top-left-radius: {px(5)};
        border-top-right-radius: {px(5)};
        font-weight: bold;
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
        border-radius: {px(4)};
        gridline-color: {t["border_subtle"]};
    }}
    QHeaderView::section {{
        background-color: {t["table_header_bg"]};
        color: {t["text_primary"]};
        padding: {px(4)} {px(6)};
        border: none;
        border-bottom: {px(1)} solid {t["border"]};
        font-weight: bold;
    }}
    QScrollBar:vertical {{
        background: {t["scrollbar_bg"]};
        width: {px(8)};
        margin: 0px;
    }}
    QScrollBar::handle:vertical {{
        background: {t["scrollbar_handle"]};
        min-height: {px(24)};
        border-radius: {px(4)};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}

    /* ==================== 底部可折叠日志与监控抽屉 ==================== */
    QFrame#bottomConsoleDrawer {{
        background-color: {t["bg_surface"]};
        border-top: {px(1)} solid {t["border"]};
    }}
    QFrame#consoleHeaderBar {{
        background-color: {t["bg_elevated"]};
        border-bottom: {px(1)} solid {t["border"]};
    }}
    QMainWindow QTextEdit#consoleLogView, QWidget#rootWidget QTextEdit#consoleLogView, QTextEdit#consoleLogView {{
        background-color: {t["bg_console"]};
        color: #E2E8F0;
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
    }}
    QMenu::item:selected {{
        background-color: {t["primary"]};
        color: #FFFFFF;
    }}
    QToolTip {{
        background-color: {t["bg_surface"]};
        color: {t["text_primary"]};
        border: {px(1)} solid {t["border_focus"]};
        padding: {px(4)};
        border-radius: {px(4)};
    }}
    """

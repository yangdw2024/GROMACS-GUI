# -*- coding: utf-8 -*-
"""
导航与布局服务 (NavigationService)
负责左侧垂直导航工作台构建、Tab 索引同步、现代/经典双布局切换、
顶部状态栏响应式自适应以及底部运行终端折叠状态管理。
"""

import re

from gui.qt_compat import Qt
from gui.qt_compat import QFrame, QLabel, QPushButton, QVBoxLayout

from gui.i18n import tr


class NavigationService:
    """管理主窗口导航栏、徽标格式化、响应式顶栏与布局模式切换。"""

    # 匹配 GROMACS 版本号，如 2026.3 / 2022.5 / 2024.1-beta
    _VERSION_RE = re.compile(r"20\d{2}(?:[.\-_]\d+)+")

    def __init__(self, gui):
        self._gui = gui

    @classmethod
    def _extract_version(cls, text) -> str:
        match = cls._VERSION_RE.search(text or "")
        return match.group(0) if match else ""

    def resolve_gmx_version_text(self) -> str:
        """解析顶部徽标使用的真实 GROMACS 版本号。

        优先级：版本元数据 → 主窗口缓存的真实版本号 → 版本标签本身
        → 可执行文件路径中的版本目录名。绝不回退成路径片段
        （否则 /usr/bin/gmx 会被截断显示成 "GMX usr"）。
        """
        gui = self._gui
        label = (getattr(gui, "gmx_version_label", "") or "").strip()

        versions = getattr(gui, "sys_gmx_versions", None) or {}
        meta = versions.get(label) if isinstance(versions, dict) else None
        if meta is not None:
            version = self._extract_version(getattr(meta, "version", ""))
            if version:
                return version

        version = self._extract_version(getattr(gui, "gmx_version_text", "") or "")
        if version:
            return version

        version = self._extract_version(label)
        if version:
            return version

        return self._extract_version(getattr(gui, "gmx_path", "") or "")

    @staticmethod
    def _detect_simd_tag(label: str, meta=None) -> str:
        """从版本标签与元数据提取紧凑 SIMD 指令集徽标（AVX512 / AVX2）。"""
        meta_simd = str(getattr(meta, "simd", "") or "") if meta is not None else ""
        haystack = f"{label} {meta_simd}".lower().replace("-", "_").replace(" ", "_")
        if "avx512" in haystack or "avx_512" in haystack:
            return "AVX512"
        if "avx2" in haystack or "avx_2" in haystack:
            return "AVX2"
        return ""

    def format_ver_badge_text(self, compact: bool = False) -> str:
        """格式化顶部栏 GROMACS 内核版本徽标文本。"""
        label = (getattr(self._gui, "gmx_version_label", "") or "").strip()
        ver = self.resolve_gmx_version_text()
        if not ver:
            return "GMX -" if compact else tr("gmx_not_detected")
        if compact:
            return f"GMX {ver}"
        versions = getattr(self._gui, "sys_gmx_versions", None) or {}
        meta = versions.get(label) if isinstance(versions, dict) else None
        simd = self._detect_simd_tag(label, meta)
        return f"GMX {ver}" + (f" · {simd}" if simd else "")

    def format_gpu_badge_text(self, compact: bool = False) -> str:
        """格式化顶部栏 CPU/GPU 硬件徽标文本。"""
        gpu_info = getattr(self._gui, "sys_gpu_info", None)
        if not isinstance(gpu_info, dict):
            gpu_info = {}
        names = gpu_info.get("names") or []
        if gpu_info.get("available") and names:
            raw_name = str(names[0] or "").strip()
            name = raw_name.replace("NVIDIA GeForce ", "").replace("NVIDIA ", "").strip()
            if compact:
                parts = name.replace("RTX ", "").split()
                short_gpu = parts[0] if parts else (name or "GPU")
                return f"GPU: {short_gpu}"
            return f"GPU: {name or 'GPU'}"
        cores = getattr(self._gui, "sys_cpu_cores", 1)
        return "CPU" if compact else tr("badge_cpu_cores").format(n=cores)

    def toggle_sys_config_drawer(self) -> None:
        """展开或收起顶部系统配置抽屉。"""
        gui = self._gui
        gui._sys_drawer_expanded = not getattr(gui, "_sys_drawer_expanded", False)
        if hasattr(gui, "sys_config_drawer"):
            gui.sys_config_drawer.setVisible(gui._sys_drawer_expanded)

    def adapt_responsive_topbar(self, width: int) -> None:
        """窗口宽度变化时自适应调整顶部栏元素紧凑度与更多菜单，杜绝按钮重叠与截断。"""
        gui = self._gui
        if not hasattr(gui, "more_tools_btn"):
            return
        is_compact = (width < 1180)
        is_narrow = (width < 960)

        if hasattr(gui, "lbl_workdir_title"):
            gui.lbl_workdir_title.setVisible(not is_narrow)
        if hasattr(gui, "path_edit"):
            gui.path_edit.setMinimumWidth(120 if is_narrow else 200)
        if hasattr(gui, "brand_sub_label"):
            gui.brand_sub_label.setVisible(not is_narrow)

        if hasattr(gui, "ver_badge_btn"):
            gui.ver_badge_btn.setText(self.format_ver_badge_text(compact=is_compact))
            gui.ver_badge_btn.adjustSize()

        if hasattr(gui, "gpu_badge_btn"):
            gui.gpu_badge_btn.setText(self.format_gpu_badge_text(compact=is_compact))
            gui.gpu_badge_btn.adjustSize()

        show_direct_tools = not is_compact
        for attr in ("mdp_editor_btn", "monitor_btn", "save_config_btn", "load_config_btn"):
            w = getattr(gui, attr, None)
            if w is not None:
                w.setVisible(show_direct_tools)

        if hasattr(gui, "layout_mode_action"):
            mode_text = (
                tr("menu_layout_classic")
                if getattr(gui, "ui_layout_mode", "modern") == "modern"
                else tr("menu_layout_modern")
            )
            gui.layout_mode_action.setText(mode_text)

    def create_left_nav_rail(self) -> QFrame:
        """创建左侧垂直导航工作台（完整映射原有七大功能模块与系统工具）。"""
        gui = self._gui
        rail = QFrame()
        rail.setObjectName("leftNavRail")
        rail.setMinimumWidth(220)
        vbox = QVBoxLayout(rail)
        vbox.setContentsMargins(10, 12, 10, 10)
        vbox.setSpacing(4)

        nav_groups = [
            ("nav_group_md", [
                (0, "nav_part1", "nav_tip_part1"),
                (1, "nav_part2", "nav_tip_part2"),
                (2, "nav_part3", "nav_tip_part3"),
            ]),
            ("nav_group_ana", [
                (3, "nav_part4", "nav_tip_part4"),
                (4, "nav_part5", "nav_tip_part5"),
                (5, "nav_part6", "nav_tip_part6"),
            ]),
            ("nav_group_script", [
                (6, "nav_part7", "nav_tip_part7"),
            ]),
        ]

        gui.nav_buttons = []
        gui.nav_section_labels = []
        for group_key, items in nav_groups:
            sec_lbl = QLabel(tr(group_key))
            sec_lbl.setProperty("role", "navSectionHeader")
            vbox.addWidget(sec_lbl)
            gui.nav_section_labels.append((group_key, sec_lbl))
            for tab_idx, text_key, tip_key in items:
                btn = QPushButton(tr(text_key))
                btn.setProperty("role", "navItem")
                btn.setProperty("i18n_key", text_key)
                btn.setProperty("i18n_tip_key", tip_key)
                btn.setProperty("active", "true" if tab_idx == 0 else "false")
                btn.setToolTip(tr(tip_key))
                btn.setCursor(Qt.PointingHandCursor)
                btn.clicked.connect(lambda checked=False, idx=tab_idx: gui._on_nav_item_clicked(idx))
                vbox.addWidget(btn)
                gui.nav_buttons.append((tab_idx, btn))
            vbox.addSpacing(4)

        vbox.addStretch(1)

        gui.sys_sec_lbl = QLabel(tr("nav_group_sys"))
        gui.sys_sec_lbl.setProperty("role", "navSectionHeader")
        vbox.addWidget(gui.sys_sec_lbl)

        gui.viewport_nav_btn = QPushButton(tr("nav_viewport_btn"))
        gui.viewport_nav_btn.setProperty("role", "secondaryTool")
        gui.viewport_nav_btn.setToolTip(tr("nav_tip_viewport"))
        gui.viewport_nav_btn.clicked.connect(lambda: gui.toggle_viewport_dock())
        vbox.addWidget(gui.viewport_nav_btn)

        gui.cleanup_btn = QPushButton(tr("sys_cleanup"))
        gui.cleanup_btn.setProperty("role", "secondaryTool")
        gui.cleanup_btn.clicked.connect(gui._on_system_cleanup)
        gui.cleanup_btn.setToolTip(tr("nav_tip_cleanup"))

        gui.log_btn = QPushButton(tr("log_dir"))
        gui.log_btn.setProperty("role", "secondaryTool")
        gui.log_btn.clicked.connect(gui._on_open_log_dir)
        gui.log_btn.setToolTip(tr("nav_tip_log"))

        gui.version_btn = QPushButton(tr("about_ver"))
        gui.version_btn.setProperty("role", "secondaryTool")
        gui.version_btn.clicked.connect(gui.show_version)
        gui.version_btn.setToolTip(tr("nav_tip_version"))

        vbox.addWidget(gui.cleanup_btn)
        vbox.addWidget(gui.log_btn)
        vbox.addWidget(gui.version_btn)
        return rail

    def on_nav_item_clicked(self, tab_idx: int) -> None:
        gui = self._gui
        if hasattr(gui, "tab_widget") and 0 <= tab_idx < gui.tab_widget.count():
            gui.tab_widget.setCurrentIndex(tab_idx)
        self.sync_nav_selection(tab_idx)

    def sync_nav_selection(self, active_idx: int) -> None:
        for idx, btn in getattr(self._gui, "nav_buttons", []):
            is_active = (idx == active_idx)
            btn.setProperty("active", "true" if is_active else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def toggle_layout_mode(self) -> None:
        """在现代化左导航布局与经典顶部 Tab 布局之间切换（回退机制）。"""
        gui = self._gui
        if getattr(gui, "ui_layout_mode", "modern") == "modern":
            gui.ui_layout_mode = "classic"
            gui.left_nav_rail.setVisible(False)
            gui.sys_config_drawer.setVisible(True)
            gui.tab_widget.tabBar().setVisible(True)
            gui.center_right_splitter.setOrientation(Qt.Horizontal)
            w = max(900, gui.width())
            gui.center_right_splitter.setSizes([int(w * 0.65), int(w * 0.35)])
            if hasattr(gui, "layout_mode_btn"):
                gui.layout_mode_btn.setText(tr("layout_to_modern"))
            if hasattr(gui, "layout_mode_action"):
                gui.layout_mode_action.setText(tr("menu_layout_modern"))
            gui.statusBar().showMessage(tr("status_layout_classic"))
        else:
            gui.ui_layout_mode = "modern"
            gui.left_nav_rail.setVisible(True)
            gui.sys_config_drawer.setVisible(getattr(gui, "_sys_drawer_expanded", False))
            gui.tab_widget.tabBar().setVisible(False)
            gui.center_right_splitter.setOrientation(Qt.Vertical)
            if getattr(gui, "console_expanded", True):
                gui.center_right_splitter.setSizes([540, 220])
            else:
                gui.center_right_splitter.setSizes([720, 38])
            if hasattr(gui, "layout_mode_btn"):
                gui.layout_mode_btn.setText(tr("layout_to_classic"))
            if hasattr(gui, "layout_mode_action"):
                gui.layout_mode_action.setText(tr("menu_layout_classic"))
            gui.statusBar().showMessage(tr("status_layout_modern"))

    def toggle_console_drawer(self) -> None:
        """折叠或展开底部日志终端。"""
        gui = self._gui
        gui.console_expanded = not getattr(gui, "console_expanded", True)
        gui.log_text.setVisible(gui.console_expanded)
        if hasattr(gui, "toggle_console_btn"):
            gui.toggle_console_btn.setText(
                tr("expand_btn") if not gui.console_expanded else tr("collapse_btn")
            )
        if hasattr(gui, "center_right_splitter") and getattr(gui, "ui_layout_mode", "modern") == "modern":
            total_h = max(400, gui.center_right_splitter.height())
            if gui.console_expanded:
                gui.center_right_splitter.setSizes([int(total_h * 0.7), int(total_h * 0.3)])
            else:
                gui.center_right_splitter.setSizes([total_h - 36, 36])

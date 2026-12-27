# -*- coding: utf-8 -*-
"""
导航与布局服务 (NavigationService)
负责左侧垂直导航工作台构建、Tab 索引同步、现代/经典双布局切换、
顶部状态栏响应式自适应以及底部运行终端折叠状态管理。
"""

import re

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QFrame, QLabel, QPushButton, QVBoxLayout

from gui.i18n import tr


class NavigationService:
    """管理主窗口导航栏、徽标格式化、响应式顶栏与布局模式切换。"""

    def __init__(self, gui):
        self._gui = gui

    def format_ver_badge_text(self, compact: bool = False) -> str:
        """格式化顶部栏 GROMACS 内核版本徽标文本。"""
        label = getattr(self._gui, "gmx_version_label", "GROMACS")
        m = re.search(r"20\d{2}\.\d+", label)
        ver = m.group(0) if m else label[:10]
        if compact:
            return f"GMX {ver}"
        simd = "AVX512" if "avx512" in label.lower() else ("AVX2" if "avx2" in label.lower() else "")
        return f"GMX {ver}" + (f" · {simd}" if simd else "")

    def format_gpu_badge_text(self, compact: bool = False) -> str:
        """格式化顶部栏 CPU/GPU 硬件徽标文本。"""
        gpu_info = self._gui.sys_gpu_info
        if gpu_info.get("available") and gpu_info.get("names"):
            name = gpu_info["names"][0].replace("NVIDIA GeForce ", "").replace("NVIDIA ", "")
            if compact:
                short_gpu = name.replace("RTX ", "").split()[0]
                return f"GPU: {short_gpu}"
            return f"GPU: {name}"
        return "CPU" if compact else f"CPU: {self._gui.sys_cpu_cores} 核"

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
        for w in [gui.mdp_editor_btn, gui.monitor_btn, gui.save_config_btn, gui.load_config_btn]:
            if w is not None:
                w.setVisible(show_direct_tools)

        if hasattr(gui, "layout_mode_action"):
            mode_text = (
                "切换为经典双栏视图"
                if getattr(gui, "ui_layout_mode", "modern") == "modern"
                else "切换为现代化工作台"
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
                (0, "nav_part1", "全流程分子动力学、SA溶剂蒸发及退火模拟"),
                (1, "nav_part2", "生成拓扑、盒子编辑、索引制作与结构校验"),
                (2, "nav_part3", "伞形采样、WHAM、元动力学与 ABF 增强采样"),
            ]),
            ("nav_group_ana", [
                (3, "nav_part4", "PBC修复、居中拟合流水线及常规轨迹工具"),
                (4, "nav_part5", "热力学、结构稳定性、片段RDF及科研出图"),
                (5, "nav_part6", "基于 gmx_MMPBSA 的结合自由能计算"),
            ]),
            ("nav_group_script", [
                (6, "nav_part7", "PowerShell / Batch / Shell 自定义批处理脚本"),
            ]),
        ]

        gui.nav_buttons = []
        gui.nav_section_labels = []
        for group_key, items in nav_groups:
            sec_lbl = QLabel(tr(group_key))
            sec_lbl.setProperty("role", "navSectionHeader")
            vbox.addWidget(sec_lbl)
            gui.nav_section_labels.append((group_key, sec_lbl))
            for tab_idx, text_key, tip in items:
                btn = QPushButton(tr(text_key))
                btn.setProperty("role", "navItem")
                btn.setProperty("i18n_key", text_key)
                btn.setProperty("active", "true" if tab_idx == 0 else "false")
                btn.setToolTip(tip)
                btn.setCursor(Qt.PointingHandCursor)
                btn.clicked.connect(lambda checked=False, idx=tab_idx: gui._on_nav_item_clicked(idx))
                vbox.addWidget(btn)
                gui.nav_buttons.append((tab_idx, btn))
            vbox.addSpacing(4)

        vbox.addStretch(1)

        gui.sys_sec_lbl = QLabel(tr("nav_group_sys"))
        gui.sys_sec_lbl.setProperty("role", "navSectionHeader")
        vbox.addWidget(gui.sys_sec_lbl)

        gui.viewport_nav_btn = QPushButton("🧊 3D 实时视口")
        gui.viewport_nav_btn.setProperty("role", "secondaryTool")
        gui.viewport_nav_btn.setToolTip("展开或收起右侧外挂式实时同步 3D 视口插件 (支持 MolNova / NDX 高亮 / SA Z切割面)")
        gui.viewport_nav_btn.clicked.connect(lambda: gui.toggle_viewport_dock())
        vbox.addWidget(gui.viewport_nav_btn)

        gui.cleanup_btn = QPushButton("系统清理")
        gui.cleanup_btn.setProperty("role", "secondaryTool")
        gui.cleanup_btn.clicked.connect(gui._on_system_cleanup)
        gui.cleanup_btn.setToolTip("一键清理缓存、日志和废弃临时文件")

        gui.log_btn = QPushButton("日志目录")
        gui.log_btn.setProperty("role", "secondaryTool")
        gui.log_btn.clicked.connect(gui._on_open_log_dir)
        gui.log_btn.setToolTip("打开分级日志目录")

        gui.version_btn = QPushButton("版本与系统信息")
        gui.version_btn.setProperty("role", "secondaryTool")
        gui.version_btn.clicked.connect(gui.show_version)
        gui.version_btn.setToolTip("查看软件版本和系统信息")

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
            gui.layout_mode_btn.setText("现代布局")
            gui.statusBar().showMessage("已切换至经典布局模式（顶部标签页 + 右侧日志栏）")
        else:
            gui.ui_layout_mode = "modern"
            gui.left_nav_rail.setVisible(True)
            gui.sys_config_drawer.setVisible(gui._sys_drawer_expanded)
            gui.tab_widget.tabBar().setVisible(False)
            gui.center_right_splitter.setOrientation(Qt.Vertical)
            if getattr(gui, "console_expanded", True):
                gui.center_right_splitter.setSizes([540, 220])
            else:
                gui.center_right_splitter.setSizes([720, 38])
            gui.layout_mode_btn.setText("经典布局")
            gui.statusBar().showMessage("已切换至现代化工作台模式（左导航 + 底部可折叠终端）")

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

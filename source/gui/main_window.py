#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
主窗口（GromacsGUI）
薄化应用外壳：负责窗口装配、顶部操作栏、主题/国际化切换、日志视图及各功能页面与服务协调接入。
非视图壳层职责已拆分为独立服务（gui.services）：
  - NavigationService: 左侧导航、双布局切换、响应式顶栏与终端折叠
  - TaskCoordinator: 前置预检、GromacsWorker 调度、后置校验与错误诊断
  - ConfigStateService: 持久化配置、JSON 导入导出、MDP 编辑器与监控面板
  - SystemMaintenanceService: 多版本管理、更新包管理、GPU 诊断与系统清理
"""

from datetime import datetime
import os
import platform
import sys

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QFont, QIcon, QTextCharFormat, QTextCursor
from PyQt5.QtWidgets import (
    QActionGroup, QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog,
    QFrame, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMenu,
    QProgressBar, QPushButton, QSpinBox, QSplitter, QTabWidget, QTextEdit,
    QToolButton, QVBoxLayout, QWidget
)

from core import (
    AppLogger, AuditMechanism, AutoUpdater, ConfigManager,
    CorrectionMechanism, CrashHandler, ErrorHandler, EventBus,
    GromacsService, ResourceMonitor, ReviewMechanism, VersionManager,
    WorkflowEngine
)
from gui.app_context import GMX_EXE, VERSION_CONFIG
from gui.dialogs.error_diagnosis import ErrorDiagnoser
from gui.i18n import set_language as i18n_set_language, tr
from gui.services import (
    ConfigStateService, NavigationService,
    SystemMaintenanceService, TaskCoordinator
)
from gui.tabs.advanced_tab import AdvancedTab
from gui.tabs.analysis_tab import AnalysisTab
from gui.tabs.md_tab import MdTab
from gui.tabs.mmpbsa_tab import MmpbsaTab
from gui.tabs.script_tab import ScriptTab
from gui.tabs.structure_tab import StructureTab
from gui.tabs.trajectory_tab import TrajectoryTab
from gui.themes import build_palette, build_shell_stylesheet, get_theme_tokens, list_themes


# =============================================================================
# 主窗口
# =============================================================================
class GromacsGUI(QMainWindow):
    def __init__(self):
        super().__init__()

        # ========== 核心机制初始化 ==========
        self.config = ConfigManager()
        self.logger = AppLogger("GROMACS_GUI", log_file="gromacs_gui.log")
        self.error_handler = ErrorHandler()
        self.resource_monitor = ResourceMonitor()
        self.event_bus = EventBus()
        self.review_mechanism = ReviewMechanism()
        self.correction_mechanism = CorrectionMechanism()
        self.audit_mechanism = AuditMechanism()
        self.auto_updater = AutoUpdater()
        self.workflow_engine = WorkflowEngine()
        self.gromacs_service = GromacsService()
        self.version_manager = VersionManager()
        self.crash_handler = CrashHandler()

        # ========== 独立服务组件初始化 ==========
        self._navigation_service = NavigationService(self)
        self._task_coordinator = TaskCoordinator(self)
        self._config_service = ConfigStateService(self)
        self._maintenance_service = SystemMaintenanceService(self)

        # 安装全局崩溃捕获
        self.crash_handler.install()
        self.crash_handler.add_listener(self._on_crash_report)

        # 注册事件处理器
        self._register_event_handlers()

        # 记录审计事件
        self.audit_mechanism.log_event(
            "system", "startup", f"GROMACS GUI v{VERSION_CONFIG.get('version_string', '4.5.0')} 启动"
        )

        # ========== 系统资源检测 ==========
        self.sys_cpu_info = self.resource_monitor.get_cpu_info()
        self.sys_cpu_cores = self.sys_cpu_info["cores"]
        self.sys_memory_gb = self.resource_monitor.get_total_memory_gb()
        self.sys_gpu_info = self.resource_monitor.get_gpu_info()

        if not self.sys_gpu_info["available"]:
            os.environ["GMX_DISABLE_GPU_DETECTION"] = "1"
            os.environ["CUDA_VISIBLE_DEVICES"] = ""
            self.logger.info("未检测到NVIDIA GPU，已启用CPU兼容模式 (GMX_DISABLE_GPU_DETECTION=1)")

        # 使用新版VersionManager扫描版本（显示所有版本）
        self.logger.info("正在扫描GROMACS版本（显示所有版本）...")
        self.sys_gmx_versions = self.version_manager.scan_versions(
            filter_invalid=False, deduplicate=False
        )

        version_summary = self.version_manager.get_version_summary()
        self.logger.info(
            f"版本扫描完成: 总计{version_summary['total']}个, "
            f"有效{version_summary['valid']}个, "
            f"重复{version_summary['duplicates']}个, "
            f"无效{version_summary['invalid']}个"
        )

        if self.sys_gmx_versions:
            best_key = self.version_manager.select_best_version()
            if best_key:
                version_info = self.sys_gmx_versions[best_key]
                self.gmx_path = version_info.gmx_exe
                self.gmx_version_label = best_key
                self.version_manager.select_version(best_key)
                self.logger.info(f"自动选择最佳版本: {best_key}")
            else:
                self.gmx_path = GMX_EXE
                self.gmx_version_label = os.path.basename(os.path.dirname(os.path.dirname(GMX_EXE))) if GMX_EXE else "未检测到 GROMACS"
        else:
            self.gmx_path = GMX_EXE
            self.gmx_version_label = os.path.basename(os.path.dirname(os.path.dirname(GMX_EXE))) if GMX_EXE else "未检测到 GROMACS"

        self.worker = None
        self.current_theme = "dark"

        # 错误诊断与编译警告捕获缓存
        self._error_diagnoser = ErrorDiagnoser()
        self._recent_errors = []
        self._current_command = ""
        self._last_diagnoses = []
        self._last_grompp_warnings = []
        self._perf_recommendations = []

        self._check_for_updates()

        self.init_ui()
        self._setup_log_colors()
        self._log_system_info()
        self._load_persistent_config()
        self.global_pre_check("startup")

    # -------------------------------------------------------------------------
    # 事件总线回调
    # -------------------------------------------------------------------------
    def _register_event_handlers(self):
        self.event_bus.subscribe("simulation.*", self._on_simulation_event)
        self.event_bus.subscribe("system.*", self._on_system_event)
        self.event_bus.subscribe("error.*", self._on_error_event)
        self.event_bus.subscribe("audit.*", self._on_audit_event)

    def _on_simulation_event(self, event, data):
        if event == "simulation.started":
            self.audit_mechanism.log_simulation_event("start", data.get("task", "unknown"))
            self.logger.info(f"模拟任务开始: {data.get('task', 'unknown')}")
        elif event == "simulation.completed":
            self.audit_mechanism.log_simulation_event("complete", data.get("task", "unknown"))
            self.logger.info(f"模拟任务完成: {data.get('task', 'unknown')}")
        elif event == "simulation.failed":
            self.audit_mechanism.log_simulation_event("failed", data.get("task", "unknown"))
            self.logger.error(f"模拟任务失败: {data.get('task', 'unknown')}, 错误: {data.get('error', '')}")

    def _on_system_event(self, event, data):
        if event == "system.config_changed":
            self.audit_mechanism.log_config_change(
                data.get("key", ""), data.get("old_value", ""), data.get("new_value", "")
            )
            self.logger.info(f"配置变更: {data.get('key', '')}")

    def _on_error_event(self, event, data):
        error_info = self.error_handler.handle_error(data.get("exception"), data.get("context", {}))
        self._recent_errors.append(error_info)
        if error_info.get("severity") in ("high", "critical"):
            self.logger.error(f"严重错误: {error_info.get('message', '')}")

    def _on_audit_event(self, event, data):
        self.audit_mechanism.log_event(
            data.get("category", "system"), data.get("action", "unknown"), data.get("detail", "")
        )

    # -------------------------------------------------------------------------
    # 系统维护与版本管理委托
    # -------------------------------------------------------------------------
    def _on_crash_report(self, report):
        self._maintenance_service.on_crash_report(report)

    def _switch_gmx_version(self, version_name):
        return self._maintenance_service.switch_gmx_version(version_name)

    def _show_version_manager_dialog(self):
        self._maintenance_service.show_version_manager_dialog()

    def _cleanup_versions(self, parent_dialog=None):
        self._maintenance_service.cleanup_versions(parent_dialog)

    def _check_for_updates(self):
        self._maintenance_service.check_for_updates()

    def _init_log_file(self):
        self.logger.info("GROMACS GUI 启动日志")
        self.logger.info(f"启动时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        self.logger.info(f"Python版本: {sys.version}")
        self.logger.info(f"操作系统: {platform.system()} {platform.release()}")

    def _select_best_gmx_version(self, versions_dict):
        return self._maintenance_service.select_best_gmx_version(versions_dict)

    # -------------------------------------------------------------------------
    # UI 初始化与壳层装配
    # -------------------------------------------------------------------------
    def _get_icon_path(self):
        if getattr(sys, "frozen", False):
            base = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
            base2 = os.path.dirname(sys.executable)
            candidates = [
                os.path.normpath(os.path.join(base, name))
                for name in ("resources/app_icon.ico", "app_icon.ico")
            ] + [
                os.path.normpath(os.path.join(base2, name))
                for name in ("resources/app_icon.ico", "app_icon.ico", "../resources/app_icon.ico")
            ]
        else:
            base = os.path.dirname(os.path.abspath(__file__))
            candidates = [
                os.path.normpath(os.path.join(base, name))
                for name in (
                    "../resources/app_icon.ico",
                    "resources/app_icon.ico",
                    "app_icon.ico",
                    "../../resources/app_icon.ico",
                )
            ]
        for path in candidates:
            if os.path.isfile(path):
                return path
        return None

    def init_ui(self):
        self.setWindowTitle(f"{VERSION_CONFIG['display_name']} {VERSION_CONFIG['full_version']}")
        self.setGeometry(50, 50, 1280, 820)
        self.setMinimumSize(880, 620)
        self.ui_layout_mode = "modern"
        self.console_expanded = True
        self._sys_drawer_expanded = False
        self.nav_buttons = []

        icon_path = self._get_icon_path()
        if icon_path:
            app = QApplication.instance()
            app.setWindowIcon(QIcon(icon_path))
            self.setWindowIcon(QIcon(icon_path))

        app = QApplication.instance()
        base_font = QFont("Microsoft YaHei UI", 10)
        base_font.setStyleStrategy(QFont.PreferAntialias)
        app.setFont(base_font)

        central = QWidget()
        central.setObjectName("rootWidget")
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setSpacing(0)
        main_layout.setContentsMargins(0, 0, 0, 0)

        self.create_top_bar(main_layout)

        self.main_h_splitter = QSplitter(Qt.Horizontal)
        self.main_h_splitter.setHandleWidth(1)
        main_layout.addWidget(self.main_h_splitter, stretch=1)

        self.left_nav_rail = self._create_left_nav_rail()
        self.main_h_splitter.addWidget(self.left_nav_rail)

        self.center_right_splitter = QSplitter(Qt.Vertical)
        self.center_right_splitter.setHandleWidth(1)

        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(6, 6, 6, 6)
        self.tab_widget = QTabWidget()
        self.tab_widget.setObjectName("mainTabWidget")
        self.tab_widget.tabBar().setObjectName("mainTabBar")
        self.md_tab = self.create_md_tab()
        self.tab_widget.addTab(self.md_tab, "Part 1: MD模拟")
        self.struc_tab = self.create_structure_tab()
        self.tab_widget.addTab(self.struc_tab, "Part 2: 结构处理")
        self.advanced_tab = self.create_advanced_tab()
        self.tab_widget.addTab(self.advanced_tab, "Part 3: 高级模拟")
        self.traj_tab = self.create_trajectory_tab()
        self.tab_widget.addTab(self.traj_tab, "Part 4: 轨迹处理")
        self.analysis_tab = self.create_analysis_tab()
        self.tab_widget.addTab(self.analysis_tab, "Part 5: 结果分析")
        self.mmpbsa_tab = self.create_mmpbsa_tab()
        self.tab_widget.addTab(self.mmpbsa_tab, "Part 6: MMPBSA")
        self.script_tab = self.create_script_tab()
        self.tab_widget.addTab(self.script_tab, "Part 7: 自定义脚本")
        self.tab_widget.tabBar().setVisible(False)
        self.tab_widget.currentChanged.connect(self._sync_nav_selection)
        left_layout.addWidget(self.tab_widget)
        self.center_right_splitter.addWidget(left_panel)

        self.right_panel = self.create_right_panel()
        self.center_right_splitter.addWidget(self.right_panel)
        self.center_right_splitter.setStretchFactor(0, 7)
        self.center_right_splitter.setStretchFactor(1, 3)
        self.center_right_splitter.setSizes([540, 220])

        self.main_h_splitter.addWidget(self.center_right_splitter)
        self.main_h_splitter.setStretchFactor(0, 0)
        self.main_h_splitter.setStretchFactor(1, 1)
        self.main_h_splitter.setSizes([228, 1052])
        self.main_h_splitter.setCollapsible(0, False)

        self._apply_dark_theme()
        self._restore_splitter_sizes()
        self._adapt_responsive_topbar(self.width())
        self.statusBar().showMessage("就绪 (现代化工作台模式)")

    def _restore_splitter_sizes(self):
        try:
            h_sizes = self.config.get("ui.main_h_splitter_sizes", None)
            if isinstance(h_sizes, list) and len(h_sizes) == 2 and all(isinstance(x, int) and x > 0 for x in h_sizes):
                self.main_h_splitter.setSizes(h_sizes)
            v_sizes = self.config.get("ui.center_right_splitter_sizes", None)
            if isinstance(v_sizes, list) and len(v_sizes) == 2 and all(isinstance(x, int) and x > 0 for x in v_sizes):
                self.center_right_splitter.setSizes(v_sizes)
        except Exception:
            pass

    def _save_splitter_sizes(self):
        try:
            self.config.set("ui.main_h_splitter_sizes", self.main_h_splitter.sizes(), auto_save=False)
            self.config.set("ui.center_right_splitter_sizes", self.center_right_splitter.sizes(), auto_save=False)
        except Exception:
            pass

    def _adjust_brightness(self, hex_color, factor):
        hex_color = hex_color.lstrip("#")
        r = min(255, max(0, int(int(hex_color[0:2], 16) * factor)))
        g = min(255, max(0, int(int(hex_color[2:4], 16) * factor)))
        b = min(255, max(0, int(int(hex_color[4:6], 16) * factor)))
        return f"#{r:02x}{g:02x}{b:02x}"

    # -------------------------------------------------------------------------
    # 顶部控制栏、导航与双布局委托
    # -------------------------------------------------------------------------
    def _format_ver_badge_text(self, compact: bool = False):
        return self._navigation_service.format_ver_badge_text(compact=compact)

    def _format_gpu_badge_text(self, compact: bool = False):
        return self._navigation_service.format_gpu_badge_text(compact=compact)

    def _toggle_sys_config_drawer(self):
        self._navigation_service.toggle_sys_config_drawer()

    def _adapt_responsive_topbar(self, width: int):
        self._navigation_service.adapt_responsive_topbar(width)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._adapt_responsive_topbar(event.size().width())

    def create_top_bar(self, parent_layout):
        header_frame = QFrame()
        header_frame.setObjectName("topHeaderBar")
        bar1 = QHBoxLayout(header_frame)
        bar1.setContentsMargins(12, 6, 12, 6)
        bar1.setSpacing(6)

        title_icon = QLabel("GMX")
        title_icon.setFixedSize(36, 26)
        title_icon.setAlignment(Qt.AlignCenter)
        title_icon.setStyleSheet("""
            QLabel {
                background-color: #2563EB;
                color: #FFFFFF;
                font-weight: bold;
                font-size: 8.5pt;
                border-radius: 5px;
            }
        """)

        brand_vbox = QVBoxLayout()
        brand_vbox.setSpacing(0)
        title_label = QLabel(f"{VERSION_CONFIG['product_name']} v{VERSION_CONFIG['version_string']}")
        title_label.setObjectName("brandTitle")
        self.brand_sub_label = QLabel(VERSION_CONFIG["display_name"])
        self.brand_sub_label.setObjectName("brandSubtitle")
        brand_vbox.addWidget(title_label)
        brand_vbox.addWidget(self.brand_sub_label)

        bar1.addWidget(title_icon)
        bar1.addLayout(brand_vbox)
        bar1.addStretch(1)

        self.run_all_btn = QPushButton("▶ 一键运行")
        self.run_all_btn.setProperty("role", "primaryRun")
        self.run_all_btn.clicked.connect(self.run_all_md)
        self.run_all_btn.setToolTip("一键执行完整的分子动力学模拟流程")

        self.stop_btn = QPushButton("■ 停止")
        self.stop_btn.setProperty("role", "dangerStop")
        self.stop_btn.clicked.connect(self.stop_run)
        self.stop_btn.setEnabled(False)
        self.stop_btn.setToolTip("停止当前正在运行的任务")

        self.mdp_editor_btn = QPushButton("MDP编辑")
        self.mdp_editor_btn.setProperty("role", "secondaryTool")
        self.mdp_editor_btn.clicked.connect(self.open_mdp_editor)
        self.mdp_editor_btn.setToolTip("打开高级MDP参数可视化编辑器")

        self.monitor_btn = QPushButton("监控")
        self.monitor_btn.setProperty("role", "secondaryTool")
        self.monitor_btn.clicked.connect(self.open_monitor)
        self.monitor_btn.setToolTip("打开实时模拟监控面板（温度/压力/能量曲线）")

        self.save_config_btn = QPushButton("保存")
        self.save_config_btn.setProperty("role", "secondaryTool")
        self.save_config_btn.clicked.connect(self.save_config)
        self.save_config_btn.setToolTip("保存当前所有配置参数到JSON文件")

        self.load_config_btn = QPushButton("加载")
        self.load_config_btn.setProperty("role", "secondaryTool")
        self.load_config_btn.clicked.connect(self.load_config)
        self.load_config_btn.setToolTip("从JSON文件加载配置参数")

        self.theme_btn = QPushButton("☀️ 浅色")
        self.theme_btn.setProperty("role", "secondaryTool")
        self.theme_btn.clicked.connect(self.toggle_theme)
        self.theme_btn.setToolTip("切换深色/浅色主题")

        self.more_tools_btn = QToolButton()
        self.more_tools_btn.setText("更多 ▾")
        self.more_tools_btn.setProperty("role", "secondaryTool")
        self.more_tools_btn.setPopupMode(QToolButton.InstantPopup)
        self.more_tools_btn.setToolTip("查看更多工具、配置及系统操作")

        self.more_tools_menu = QMenu(self)
        self.more_tools_menu.addAction("⚙ 高级 MDP 参数编辑器", self.open_mdp_editor)
        self.more_tools_menu.addAction("📈 实时曲线监控面板", self.open_monitor)
        self.more_tools_menu.addSeparator()
        self.theme_menu = self.more_tools_menu.addMenu(tr("theme_menu_title"))
        self.theme_action_group = QActionGroup(self)
        self.theme_action_group.setExclusive(True)
        self.theme_actions = {}
        for t_key, t_tokens in list_themes():
            act = self.theme_menu.addAction(t_tokens["label_zh"])
            act.setCheckable(True)
            act.setChecked(t_key == getattr(self, "current_theme", "dark"))
            act.triggered.connect(lambda _checked=False, name=t_key: self.apply_theme(name))
            self.theme_action_group.addAction(act)
            self.theme_actions[t_key] = act
        self.more_tools_menu.addSeparator()
        self.more_tools_menu.addAction("💾 保存当前配置到 JSON", self.save_config)
        self.more_tools_menu.addAction("📂 从 JSON 加载配置", self.load_config)
        self.more_tools_menu.addSeparator()
        self.layout_mode_action = self.more_tools_menu.addAction("🔄 切换为经典双栏视图", self.toggle_layout_mode)
        self.more_tools_menu.addSeparator()
        self.more_tools_menu.addAction("🧹 系统缓存清理", self._on_system_cleanup)
        self.more_tools_menu.addAction("📁 打开分级日志目录", self._on_open_log_dir)
        self.more_tools_menu.addAction("ℹ 查看版本与系统信息", self.show_version)
        self.more_tools_btn.setMenu(self.more_tools_menu)

        self.layout_mode_btn = QPushButton("经典布局")
        self.layout_mode_btn.setProperty("role", "secondaryTool")
        self.layout_mode_btn.setToolTip("在现代化左导航工作台与经典双栏视图之间切换")
        self.layout_mode_btn.clicked.connect(self.toggle_layout_mode)

        self.lang_btn = QPushButton(tr("lang_switch_btn"))
        self.lang_btn.setProperty("role", "secondaryTool")
        self.lang_btn.setToolTip(tr("lang_tooltip"))
        self.lang_btn.clicked.connect(self.toggle_language)

        for w in (
            self.run_all_btn, self.stop_btn, self.mdp_editor_btn, self.monitor_btn,
            self.save_config_btn, self.load_config_btn, self.more_tools_btn,
            self.theme_btn, self.layout_mode_btn, self.lang_btn,
        ):
            bar1.addWidget(w)
        parent_layout.addWidget(header_frame)

        workdir_frame = QFrame()
        workdir_frame.setObjectName("workdirBar")
        bar2 = QHBoxLayout(workdir_frame)
        bar2.setContentsMargins(12, 5, 12, 5)
        bar2.setSpacing(8)

        self.lbl_workdir_title = QLabel("工作目录:")
        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText("请选择或输入模拟工作目录路径...")
        self.path_edit.setMinimumWidth(140)
        self.browse_btn = QPushButton("浏览...")
        self.browse_btn.setProperty("role", "secondaryTool")
        self.browse_btn.clicked.connect(self.browse_directory)

        self.ver_badge_btn = QPushButton(self._format_ver_badge_text())
        self.ver_badge_btn.setProperty("role", "envBadge")
        self.ver_badge_btn.setToolTip("点击展开/收起 GROMACS 版本、CPU 线程与 GPU 加速配置")
        self.ver_badge_btn.clicked.connect(self._toggle_sys_config_drawer)

        self.gpu_badge_btn = QPushButton(self._format_gpu_badge_text())
        self.gpu_badge_btn.setProperty("role", "gpuBadge")
        self.gpu_badge_btn.setToolTip("点击展开/收起硬件资源与 GPU 加速配置")
        self.gpu_badge_btn.clicked.connect(self._toggle_sys_config_drawer)

        bar2.addWidget(self.lbl_workdir_title)
        bar2.addWidget(self.path_edit, stretch=1)
        bar2.addWidget(self.browse_btn)
        bar2.addSpacing(8)
        bar2.addWidget(self.ver_badge_btn)
        bar2.addWidget(self.gpu_badge_btn)
        parent_layout.addWidget(workdir_frame)

        # 可展开的系统与硬件配置抽屉
        self.sys_config_drawer = QFrame()
        self.sys_config_drawer.setObjectName("sysConfigDrawer")
        sys_config_vbox = QVBoxLayout(self.sys_config_drawer)
        sys_config_vbox.setContentsMargins(12, 6, 12, 6)
        sys_config_vbox.setSpacing(6)

        ver_row = QHBoxLayout()
        ver_row.setSpacing(6)

        self.ver_combo = QComboBox()
        default_idx = 0
        if self.sys_gmx_versions:
            for idx, label in enumerate(sorted(self.sys_gmx_versions.keys())):
                meta = self.sys_gmx_versions[label]
                self.ver_combo.addItem(label, meta.gmx_exe)
                if label == self.gmx_version_label:
                    default_idx = idx
        else:
            self.ver_combo.addItem(self.gmx_version_label, self.gmx_path)
        self.ver_combo.setCurrentIndex(default_idx)
        self.ver_combo.currentIndexChanged.connect(self._on_version_changed)
        self.ver_combo.setMinimumWidth(180)

        self.gmx_browse_btn = QPushButton("浏览...")
        self.gmx_browse_btn.setProperty("role", "secondaryTool")
        self.gmx_browse_btn.setToolTip("手动选择GROMACS的gmx.exe文件位置")
        self.gmx_browse_btn.clicked.connect(self._browse_gmx_exe)

        self.show_all_versions_cb = QCheckBox("显示全部版本")
        self.show_all_versions_cb.setChecked(True)
        self.show_all_versions_cb.stateChanged.connect(self._on_show_all_versions_changed)

        self.version_mgmt_btn = QPushButton("版本管理")
        self.version_mgmt_btn.setProperty("role", "secondaryTool")
        self.version_mgmt_btn.clicked.connect(self._on_version_management)

        self.open_update_pkg_btn = QPushButton("更新包")
        self.open_update_pkg_btn.setProperty("role", "secondaryTool")
        self.open_update_pkg_btn.clicked.connect(self._on_open_update_packages)

        ver_row.addWidget(QLabel("内核版本:"))
        ver_row.addWidget(self.ver_combo, stretch=1)
        ver_row.addWidget(self.gmx_browse_btn)
        ver_row.addWidget(self.show_all_versions_cb)
        ver_row.addWidget(self.version_mgmt_btn)
        ver_row.addWidget(self.open_update_pkg_btn)
        sys_config_vbox.addLayout(ver_row)

        res_row = QHBoxLayout()
        res_row.setSpacing(6)
        self.cfg_nt = QSpinBox()
        safe_cores = min(8, self.sys_cpu_cores)
        self.cfg_nt.setRange(1, self.sys_cpu_cores)
        self.cfg_nt.setValue(safe_cores)
        self.cfg_nt.setSuffix(" 核")
        self.cfg_mem_label = QLabel(f"总内存:{self.sys_memory_gb}G")
        self.cfg_mem_limit = QCheckBox("内存限制")
        self.cfg_mem_limit.setChecked(False)
        self.cfg_mem_value = QDoubleSpinBox()
        mem_default = min(8.0, float(self.sys_memory_gb))
        self.cfg_mem_value.setRange(0.5, float(self.sys_memory_gb))
        self.cfg_mem_value.setSuffix(" GB")
        self.cfg_mem_value.setValue(mem_default)
        self.cfg_mem_value.setSingleStep(0.5)
        self.cfg_mem_value.setDecimals(1)
        self.cfg_mem_value.setEnabled(False)
        self.cfg_mem_limit.toggled.connect(self.cfg_mem_value.setEnabled)

        res_row.addWidget(QLabel("线程(-nt):"))
        res_row.addWidget(self.cfg_nt)
        res_row.addWidget(self.cfg_mem_label)
        res_row.addWidget(self.cfg_mem_limit)
        res_row.addWidget(self.cfg_mem_value)
        res_row.addSpacing(8)

        self.cfg_gpu = QCheckBox("启用GPU")
        if self.sys_gpu_info["available"]:
            self.cfg_gpu.setChecked(True)
        else:
            self.cfg_gpu.setChecked(False)
            self.cfg_gpu.setEnabled(False)
        res_row.addWidget(self.cfg_gpu)

        self.cfg_gpu_id = QComboBox()
        self.cfg_gpu_id.setEnabled(False)
        if self.sys_gpu_info["available"]:
            for i, name in enumerate(self.sys_gpu_info["names"]):
                self.cfg_gpu_id.addItem(f"GPU {i}: {name}", i)
            self.cfg_gpu_id.setEnabled(True)
        res_row.addWidget(QLabel("ID:"))
        res_row.addWidget(self.cfg_gpu_id, stretch=1)

        self.cfg_gpu_auto = QCheckBox("自动")
        self.cfg_gpu_auto.setChecked(True)
        res_row.addWidget(self.cfg_gpu_auto)

        self.gpu_diagnose_btn = QPushButton("GPU诊断")
        self.gpu_diagnose_btn.setProperty("role", "secondaryTool")
        self.gpu_diagnose_btn.clicked.connect(self._on_gpu_diagnose)
        res_row.addWidget(self.gpu_diagnose_btn)

        sys_config_vbox.addLayout(res_row)

        self.sys_config_drawer.setVisible(False)
        parent_layout.addWidget(self.sys_config_drawer)

    def _create_left_nav_rail(self):
        return self._navigation_service.create_left_nav_rail()

    def _on_nav_item_clicked(self, tab_idx: int):
        self._navigation_service.on_nav_item_clicked(tab_idx)

    def _sync_nav_selection(self, active_idx: int):
        self._navigation_service.sync_nav_selection(active_idx)

    def toggle_layout_mode(self):
        self._navigation_service.toggle_layout_mode()

    # -------------------------------------------------------------------------
    # 七大功能页创建与属性别名绑定
    # -------------------------------------------------------------------------
    def create_md_tab(self):
        tab = MdTab(
            get_work_dir=self._get_work_dir,
            get_gmx_path=lambda: self.gmx_path,
            get_mdrun_extra=lambda is_em=False: self._get_mdrun_extra(is_em=is_em),
            get_sys_cpu_cores=lambda: self.sys_cpu_cores,
            get_sys_gpu_info=lambda: self.sys_gpu_info,
            open_mdp_editor=self.open_mdp_editor,
            get_last_grompp_warnings=lambda: getattr(self, "_last_grompp_warnings", []),
            parent=self,
        )
        tab.run_requested.connect(self.run_command)
        tab.log_requested.connect(self.add_log)

        for attr in (
            "md_ff", "md_water", "md_box_type", "md_box_size_mode",
            "md_box_size", "md_box_a", "md_box_x", "md_box_y", "md_box_z",
            "md_angle_alpha", "md_angle_beta", "md_angle_gamma", "md_princ",
            "md_ion_conc", "md_temp", "md_pressure", "md_dt", "md_nsteps",
            "md_engine", "md_nt", "md_maxwarn", "md_pdb",
            "lbl_ff", "lbl_water", "lbl_box_type", "lbl_box_size", "lbl_box_a",
            "lbl_box_x", "lbl_box_y", "lbl_box_z",
            "lbl_angle_alpha", "lbl_angle_beta", "lbl_angle_gamma",
            "lbl_ion", "lbl_pdb",
            "use_existing_top", "skip_solvate", "skip_genion", "skip_editconf",
            "md_step_btns", "step1_widget", "step1_existing",
            "se_gro_edit", "se_top_edit", "se_run_btn",
            "evap_mode", "evap_gro_edit", "evap_top_edit", "evap_mdp_edit",
            "evap_resname", "evap_atoms_per_mol", "evap_source",
            "evap_label_delete", "evap_delete_num", "evap_label_loops",
            "evap_loops", "evap_prefix", "evap_restart_check",
            "evap_start_loop_label", "evap_start_loop", "evap_run_btn",
            "anneal_gro_edit", "anneal_top_edit", "anneal_prefix",
            "anneal_mode", "anneal_table", "anneal_run_btn",
        ):
            setattr(self, attr, getattr(tab, attr))
        return tab

    def create_advanced_tab(self):
        tab = AdvancedTab(
            get_work_dir=self._get_work_dir,
            get_gmx_path=lambda: self.gmx_path,
            get_mdrun_extra=lambda: self._get_mdrun_extra(),
            parent=self,
        )
        tab.run_requested.connect(self.run_command)
        tab.log_requested.connect(self.add_log)

        for attr in (
            "umb_tpr", "umb_xtc", "umb_pull_coord", "umb_pull_group1",
            "umb_pull_group2", "umb_pull_force", "umb_pull_start",
            "umb_pull_end", "umb_pull_nwindows", "umb_run_btn",
            "wham_files", "wham_temp", "wham_out", "wham_run_btn",
            "meta_tpr", "meta_plumed", "meta_biasfactor", "meta_height",
            "meta_sigma", "meta_gen_btn", "meta_run_btn",
            "abf_tpr", "abf_plumed", "abf_min", "abf_max", "abf_nbins",
            "abf_gen_btn",
        ):
            setattr(self, attr, getattr(tab, attr))
        return tab

    def create_analysis_tab(self):
        tab = AnalysisTab(
            get_work_dir=self._get_work_dir,
            get_gmx_path=lambda: self.gmx_path,
            parent=self,
        )
        tab.run_requested.connect(self.run_command)
        tab.log_requested.connect(self.add_log)

        for attr in (
            "ana_input_xtc", "ana_input_tpr", "ana_input_gro",
            "ana_input_edr", "ana_index", "ana_b", "ana_e", "ana_dt",
            "analysis_widgets", "file_check_btn", "file_status_btn",
            "ndx_gen_type", "ndx_gen_nmol", "ndx_gen_natom", "ndx_gen_offset",
            "ndx_gen_table", "ndx_gen_output",
            "ndx_add_row_btn", "ndx_del_row_btn", "ndx_clear_btn",
            "ndx_load_def_btn", "ndx_gen_btn",
            "rdf_frag_ndx_input", "rdf_frag_ref", "rdf_frag_sel",
            "rdf_frag_seltype", "rdf_frag_bin", "rdf_frag_b", "rdf_frag_e",
            "rdf_frag_outdir", "rdf_frag_run_btn",
            "pairdist_ref", "pairdist_sel", "pairdist_type", "pairdist_out",
            "pairdist_run_btn",
            "plot_input", "plot_type", "plot_xlabel", "plot_ylabel",
            "plot_title", "plot_output", "plot_dpi", "plot_run_btn",
            "ed_terms", "ed_output", "ed_range", "ed_run_btn",
            "batch_table", "batch_flow", "batch_add_btn", "batch_del_btn",
            "batch_clear_btn", "batch_load_dir_btn", "batch_run_btn",
        ):
            setattr(self, attr, getattr(tab, attr))
        return tab

    def create_trajectory_tab(self):
        tab = TrajectoryTab(
            get_work_dir=self._get_work_dir,
            get_gmx_path=lambda: self.gmx_path,
            parent=self,
        )
        tab.run_requested.connect(self.run_command)
        tab.log_requested.connect(self.add_log)

        for attr in (
            "traj_input", "traj_tpr", "traj_index", "prep_pbc", "prep_center",
            "prep_fit", "prep_fit_ref", "prep_b", "prep_e", "prep_dt",
            "prep_output", "prep_run_btn", "traj_widgets",
        ):
            setattr(self, attr, getattr(tab, attr))
        return tab

    def create_structure_tab(self):
        tab = StructureTab(
            get_work_dir=self._get_work_dir,
            get_gmx_path=lambda: self.gmx_path,
            get_md_ff=lambda: self.md_ff.currentText() if hasattr(self, "md_ff") else "",
            parent=self,
        )
        tab.run_requested.connect(self.run_command)
        tab.log_requested.connect(self.add_log)

        self.struc_input = tab.struc_input
        self.struc_index = tab.struc_index
        self.struc_widgets = tab.struc_widgets
        return tab

    def create_mmpbsa_tab(self):
        tab = MmpbsaTab(get_work_dir=self._get_work_dir, parent=self)
        tab.run_requested.connect(self.run_command)
        tab.log_requested.connect(self.add_log)

        for attr in (
            "mmpbsa_tpr", "mmpbsa_xtc", "mmpbsa_index", "mmpbsa_top",
            "mmpbsa_start", "mmpbsa_end", "mmpbsa_interval", "mmpbsa_nt",
            "mmpbsa_fmt", "mmpbsa_width", "mmpbsa_height",
            "mmpbsa_rec_group", "mmpbsa_lig_group", "mmpbsa_traj_dt",
            "mmpbsa_scan_ndx_btn", "mmpbsa_run_btn",
        ):
            setattr(self, attr, getattr(tab, attr))
        return tab

    def create_script_tab(self):
        tab = ScriptTab(
            get_work_dir=self._get_work_dir,
            get_gmx_path=lambda: self.gmx_path,
            parent=self,
        )
        tab.run_requested.connect(self.run_command)
        tab.log_requested.connect(self.add_log)

        for attr in (
            "script_type", "script_edit", "script_save_btn",
            "script_load_btn", "script_clear_btn", "script_run_btn",
            "custom_tmpl_btns",
        ):
            setattr(self, attr, getattr(tab, attr))
        return tab

    # -------------------------------------------------------------------------
    # 底部日志终端、主题与国际化
    # -------------------------------------------------------------------------
    def create_right_panel(self):
        panel = QFrame()
        panel.setObjectName("bottomConsoleDrawer")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QFrame()
        header.setObjectName("consoleHeaderBar")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(12, 4, 12, 4)
        header_layout.setSpacing(8)

        self.console_title_lbl = QLabel(tr("terminal_title"))
        self.console_title_lbl.setStyleSheet("font-weight: bold;")
        header_layout.addWidget(self.console_title_lbl)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setFormat("%p%")
        self.progress_bar.setMinimumWidth(90)
        self.progress_bar.setMaximumHeight(18)
        header_layout.addWidget(self.progress_bar)
        header_layout.addStretch(1)

        self.diagnosis_btn = QPushButton("诊断")
        self.diagnosis_btn.setProperty("role", "secondaryTool")
        self.diagnosis_btn.clicked.connect(self.show_error_diagnosis)
        self.diagnosis_btn.setToolTip("查看最近错误的诊断结果和修复建议")

        self.clear_log_btn = QPushButton("清空")
        self.clear_log_btn.setProperty("role", "secondaryTool")
        self.clear_log_btn.clicked.connect(self.clear_log)

        self.export_log_btn = QPushButton("导出")
        self.export_log_btn.setProperty("role", "secondaryTool")
        self.export_log_btn.clicked.connect(self.export_log)

        self.toggle_console_btn = QPushButton("▼ 折叠")
        self.toggle_console_btn.setProperty("role", "secondaryTool")
        self.toggle_console_btn.setToolTip("折叠或展开底部日志视口，释放中央工作区面积")
        self.toggle_console_btn.clicked.connect(self.toggle_console_drawer)

        for w in (self.diagnosis_btn, self.clear_log_btn, self.export_log_btn, self.toggle_console_btn):
            header_layout.addWidget(w)
        layout.addWidget(header)

        self.log_text = QTextEdit()
        self.log_text.setObjectName("consoleLogView")
        self.log_text.setReadOnly(True)
        self.log_text.setFont(QFont("Consolas", 10))
        self.log_text.setLineWrapMode(QTextEdit.WidgetWidth)
        layout.addWidget(self.log_text, stretch=1)
        self.progress_bar.setVisible(False)
        return panel

    def toggle_console_drawer(self):
        self._navigation_service.toggle_console_drawer()

    def _setup_log_colors(self):
        self._color_info = QColor("#4FC3F7")
        self._color_success = QColor("#69F0AE")
        self._color_warning = QColor("#FFB74D")
        self._color_error = QColor("#EF5350")
        self._color_cmd = QColor("#CE93D8")
        self._color_default = QColor("#E0E0E0")

    def toggle_language(self):
        from gui.i18n import get_language as i18n_get_language
        new_lang = "en" if i18n_get_language() == "zh" else "zh"
        self.set_language(new_lang)

    def set_language(self, lang: str):
        active_lang = i18n_set_language(lang)
        self.current_lang = active_lang
        self.retranslate_ui(active_lang)

    def retranslate_ui(self, lang: str):
        self.brand_sub_label.setText(tr("brand_subtitle", lang=lang))
        self.run_all_btn.setText(tr("run_all", lang=lang))
        self.stop_btn.setText(tr("stop", lang=lang))
        self.mdp_editor_btn.setText(tr("mdp_editor", lang=lang))
        self.monitor_btn.setText(tr("monitor", lang=lang))
        self.save_config_btn.setText(tr("save", lang=lang))
        self.load_config_btn.setText(tr("load", lang=lang))
        self.more_tools_btn.setText(tr("more", lang=lang))
        active_tokens = get_theme_tokens(getattr(self, "current_theme", "dark"))
        if active_tokens.get("is_dark", True):
            self.theme_btn.setText(tr("theme_to_light", lang=lang))
        else:
            self.theme_btn.setText(tr("theme_to_dark", lang=lang))
        if hasattr(self, "theme_menu"):
            self.theme_menu.setTitle(tr("theme_menu_title", lang=lang))
            for t_key, t_tokens in list_themes():
                act = getattr(self, "theme_actions", {}).get(t_key)
                if act:
                    act.setText(t_tokens["label_en"] if lang == "en" else t_tokens["label_zh"])
        if getattr(self, "ui_layout_mode", "modern") == "modern":
            self.layout_mode_btn.setText(tr("layout_to_classic", lang=lang))
        else:
            self.layout_mode_btn.setText(tr("layout_to_modern", lang=lang))
        self.lang_btn.setText(tr("lang_switch_btn", lang=lang))
        self.lang_btn.setToolTip(tr("lang_tooltip", lang=lang))

        self.lbl_workdir_title.setText(tr("workdir_label", lang=lang))
        self.path_edit.setPlaceholderText(tr("workdir_placeholder", lang=lang))
        self.browse_btn.setText(tr("browse", lang=lang))

        self.gmx_browse_btn.setText(tr("browse", lang=lang))
        self.show_all_versions_cb.setText(tr("show_all_versions", lang=lang))
        self.version_mgmt_btn.setText(tr("version_mgmt", lang=lang))
        self.open_update_pkg_btn.setText(tr("update_pkg", lang=lang))
        self.cfg_mem_limit.setText(tr("mem_limit", lang=lang))
        self.cfg_gpu.setText(tr("enable_gpu", lang=lang))
        self.cfg_gpu_auto.setText(tr("auto_mode", lang=lang))
        self.gpu_diagnose_btn.setText(tr("gpu_diag", lang=lang))

        for group_key, sec_lbl in getattr(self, "nav_section_labels", []):
            sec_lbl.setText(tr(group_key, lang=lang))
        for tab_idx, btn in getattr(self, "nav_buttons", []):
            key = btn.property("i18n_key")
            if key:
                btn.setText(tr(key, lang=lang))
            if hasattr(self, "tab_widget") and 0 <= tab_idx < self.tab_widget.count():
                self.tab_widget.setTabText(tab_idx, tr(key, lang=lang).replace(" · ", ": "))

        if hasattr(self, "sys_sec_lbl"):
            self.sys_sec_lbl.setText(tr("nav_group_sys", lang=lang))
        self.cleanup_btn.setText(tr("sys_cleanup", lang=lang))
        self.log_btn.setText(tr("log_dir", lang=lang))
        self.version_btn.setText(tr("about_ver", lang=lang))

        if hasattr(self, "console_title_lbl"):
            self.console_title_lbl.setText(tr("terminal_title", lang=lang))
        self.diagnosis_btn.setText(tr("diag_btn", lang=lang))
        self.clear_log_btn.setText(tr("clear_btn", lang=lang))
        self.export_log_btn.setText(tr("export_btn", lang=lang))
        if hasattr(self, "toggle_console_btn"):
            self.toggle_console_btn.setText(
                tr("collapse_btn", lang=lang) if getattr(self, "console_expanded", True) else tr("expand_btn", lang=lang)
            )
        if getattr(self, "ui_layout_mode", "modern") == "modern":
            self.statusBar().showMessage(tr("status_ready_modern", lang=lang))
        else:
            self.statusBar().showMessage(tr("status_ready_classic", lang=lang))

        for tab_attr in ["md_tab", "struc_tab", "advanced_tab", "traj_tab", "analysis_tab", "mmpbsa_tab", "script_tab"]:
            tab_obj = getattr(self, tab_attr, None)
            if tab_obj and hasattr(tab_obj, "retranslate_ui"):
                tab_obj.retranslate_ui(lang)

        self._adapt_responsive_topbar(self.width())

    def apply_theme(self, theme_name: str):
        tokens = get_theme_tokens(theme_name)
        resolved = tokens["name"]
        self.current_theme = resolved
        if tokens.get("is_dark", True):
            self._last_dark_theme = resolved
            self.theme_btn.setText(tr("theme_to_light"))
        else:
            self._last_light_theme = resolved
            self.theme_btn.setText(tr("theme_to_dark"))
        app = QApplication.instance()
        app.setPalette(build_palette(tokens))
        app.setStyleSheet(build_shell_stylesheet(tokens))
        for t_key, act in getattr(self, "theme_actions", {}).items():
            act.setChecked(t_key == resolved)
        self._repolish_all()

    def toggle_theme(self):
        current_tokens = get_theme_tokens(getattr(self, "current_theme", "dark"))
        if current_tokens.get("is_dark", True):
            self.apply_theme(getattr(self, "_last_light_theme", "light"))
        else:
            self.apply_theme(getattr(self, "_last_dark_theme", "dark"))

    def _apply_dark_theme(self):
        self.apply_theme("dark")

    def _apply_light_theme(self):
        self.apply_theme("light")

    def _update_groupbox_styles_dark(self):
        self._repolish_all()

    def _update_groupbox_styles_light(self):
        self._repolish_all()

    def _repolish_all(self):
        app = QApplication.instance()
        if app:
            style = app.style()
            for w in self.findChildren(QGroupBox) + self.findChildren(QLabel) + self.findChildren(QPushButton):
                style.unpolish(w)
                style.polish(w)

    # -------------------------------------------------------------------------
    # 日志操作与通用文件选择
    # -------------------------------------------------------------------------
    def add_log(self, text, level="info"):
        if not text:
            return

        if level == "error":
            self.logger.error(text)
        elif level == "warning":
            self.logger.warning(text)
        elif level == "success":
            self.logger.info(text)
        elif level == "cmd":
            self.logger.debug(text)
        else:
            self.logger.info(text)

        cursor = self.log_text.textCursor()
        cursor.movePosition(QTextCursor.End)

        fmt = QTextCharFormat()
        if level == "success":
            fmt.setForeground(self._color_success)
        elif level == "warning":
            fmt.setForeground(self._color_warning)
        elif level == "error":
            fmt.setForeground(self._color_error)
        elif level == "cmd":
            fmt.setForeground(self._color_cmd)
        elif level == "diagnosis":
            fmt.setForeground(QColor("#9C27B0"))
            fmt.setFontWeight(QFont.Bold)
        else:
            fmt.setForeground(self._color_info)

        cursor.setCharFormat(fmt)
        display_timestamp = datetime.now().strftime("%H:%M:%S")
        cursor.insertText(f"[{display_timestamp}] {text}\n")
        self.log_text.setTextCursor(cursor)
        self.log_text.ensureCursorVisible()

        if level == "error":
            self._recent_errors.append(text)

    def clear_log(self):
        self.log_text.clear()

    def export_log(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "导出日志", f"gromacs_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
            "Text Files (*.txt);;All Files (*)",
        )
        if path:
            try:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(self.log_text.toPlainText())
                self.add_log(f"日志已导出到: {path}", "success")
            except Exception as e:
                self.add_log(f"导出日志失败: {e}", "error")

    def browse_directory(self):
        directory = QFileDialog.getExistingDirectory(self, "选择工作目录", "")
        if directory:
            self.path_edit.setText(directory)
            self.add_log(f"工作目录已设置为: {directory}", "info")

    def _browse_file(self, line_edit, title="选择文件", file_filter="所有文件 (*.*)"):
        wd = self._get_work_dir() or os.getcwd()
        fname, _ = QFileDialog.getOpenFileName(self, title, wd, file_filter)
        if fname:
            if fname.startswith(wd + os.sep) or fname.startswith(wd + "/"):
                line_edit.setText(os.path.basename(fname))
            else:
                line_edit.setText(fname)

    def _create_file_input(self, placeholder, default="", filter_str="所有文件 (*.*)", dialog_title="选择文件"):
        layout = QHBoxLayout()
        layout.setSpacing(4)
        line_edit = QLineEdit()
        line_edit.setPlaceholderText(placeholder)
        if default:
            line_edit.setText(default)
        btn = QPushButton("浏览")
        btn.setFixedWidth(55)
        btn.setToolTip("浏览文件")
        btn.setStyleSheet("""
            QPushButton {
                background-color: #546E7A;
                color: white;
                padding: 3px 8px;
                border-radius: 4px;
                font-size: 11px;
            }
            QPushButton:hover {
                background-color: #455A64;
            }
        """)
        btn.clicked.connect(lambda: self._browse_file(line_edit, dialog_title, filter_str))
        layout.addWidget(line_edit, stretch=1)
        layout.addWidget(btn)
        return line_edit, layout

    def _get_work_dir(self):
        wd = self.path_edit.text().strip()
        if not wd:
            self.add_log("错误: 请先选择工作目录", "error")
            return None
        if not os.path.isdir(wd):
            self.add_log(f"错误: 工作目录不存在: {wd}", "error")
            return None
        return wd

    def closeEvent(self, event):
        try:
            if getattr(self, "worker", None) is not None and self.worker.isRunning():
                self.worker.stop()
                self.worker.wait(3000)
        except Exception:
            pass
        self._save_persistent_config()
        super().closeEvent(event)

    # -------------------------------------------------------------------------
    # 系统诊断、清理与版本管理委托
    # -------------------------------------------------------------------------
    def _log_system_info(self):
        self._maintenance_service.log_system_info()

    def _on_open_log_dir(self):
        self._maintenance_service.on_open_log_dir()

    def _on_open_update_packages(self):
        self._maintenance_service.on_open_update_packages()

    def _on_version_management(self):
        self._maintenance_service.on_version_management()

    def _refresh_version_list(self):
        self._maintenance_service.refresh_version_list()

    def _on_show_all_versions_changed(self, state):
        self._maintenance_service.on_show_all_versions_changed(state)

    def _on_version_changed(self, index):
        self._maintenance_service.on_version_changed(index)

    def _browse_gmx_exe(self):
        self._maintenance_service.browse_gmx_exe()

    def _on_gpu_diagnose(self):
        self._maintenance_service.on_gpu_diagnose()

    def _on_system_cleanup(self):
        self._maintenance_service.on_system_cleanup()

    def show_version(self):
        self._maintenance_service.show_version()

    # -------------------------------------------------------------------------
    # 配置与弹窗管理委托
    # -------------------------------------------------------------------------
    def _load_persistent_config(self):
        self._config_service.load_persistent_config()

    def _save_persistent_config(self):
        self._config_service.save_persistent_config()

    def open_monitor(self):
        self._config_service.open_monitor()

    def open_mdp_editor(self, mdp_type="md"):
        self._config_service.open_mdp_editor(mdp_type)

    def save_config(self):
        self._config_service.save_config()

    def load_config(self):
        self._config_service.load_config()

    # -------------------------------------------------------------------------
    # 任务调度与安全预检委托
    # -------------------------------------------------------------------------
    def global_pre_check(self, check_type: str = "run") -> bool:
        return self._task_coordinator.global_pre_check(check_type)

    def _get_mdrun_extra(self, is_em=False):
        return self._task_coordinator.get_mdrun_extra(is_em=is_em)

    def _set_running_state(self, running):
        self._task_coordinator.set_running_state(running)

    def run_command(self, cmd, work_dir, step_name="", stdin_input=None):
        self._task_coordinator.run_command(cmd, work_dir, step_name=step_name, stdin_input=stdin_input)

    def on_step_finished(self, step_name, success):
        self._task_coordinator.on_step_finished(step_name, success)

    def on_finished(self, success):
        self._task_coordinator.on_finished(success)

    def _run_error_diagnosis(self):
        self._task_coordinator.run_error_diagnosis()

    def _show_diagnosis_dialog(self):
        self._task_coordinator.show_diagnosis_dialog()

    def show_error_diagnosis(self):
        self._task_coordinator.show_error_diagnosis()

    def stop_run(self):
        self._task_coordinator.stop_run()

    # -------------------------------------------------------------------------
    # 七大功能页面方法兼容转发
    # -------------------------------------------------------------------------
    def _on_box_size_mode_changed(self, text):
        if hasattr(self, "md_tab"):
            self.md_tab._on_box_size_mode_changed(text)

    def _on_box_type_changed(self, text):
        if hasattr(self, "md_tab"):
            self.md_tab._on_box_type_changed(text)

    def _get_box_params(self):
        return self.md_tab._get_box_params() if hasattr(self, "md_tab") else []

    def _on_use_existing_toggled(self, checked):
        if hasattr(self, "md_tab"):
            self.md_tab._on_use_existing_toggled(checked)

    def _on_skip_toggled(self, checked):
        if hasattr(self, "md_tab"):
            self.md_tab._on_skip_toggled(checked)

    def _update_skip_steps_visibility(self):
        if hasattr(self, "md_tab"):
            self.md_tab._update_skip_steps_visibility()

    def run_md_step(self, step_key):
        if hasattr(self, "md_tab"):
            self.md_tab.run_md_step(step_key)

    def run_evap_step(self):
        if hasattr(self, "md_tab"):
            self.md_tab.run_evap_step()

    def _reset_anneal_curve(self):
        if hasattr(self, "md_tab"):
            self.md_tab._reset_anneal_curve()

    def run_anneal_step(self):
        if hasattr(self, "md_tab"):
            self.md_tab.run_anneal_step()

    def run_all_md(self):
        if hasattr(self, "md_tab"):
            self.md_tab.run_all_md()

    def _get_full_mdp_template(self, mdp_type):
        return self.md_tab._get_full_mdp_template(mdp_type) if hasattr(self, "md_tab") else ""

    def generate_mdp_template(self, mdp_type):
        if hasattr(self, "md_tab"):
            self.md_tab.generate_mdp_template(mdp_type)

    def generate_umbrella_mdp(self):
        if hasattr(self, "advanced_tab"):
            self.advanced_tab.generate_umbrella_mdp()

    def run_wham(self):
        if hasattr(self, "advanced_tab"):
            self.advanced_tab.run_wham()

    def generate_plumed_meta(self):
        if hasattr(self, "advanced_tab"):
            self.advanced_tab.generate_plumed_meta()

    def run_metadynamics(self):
        if hasattr(self, "advanced_tab"):
            self.advanced_tab.run_metadynamics()

    def generate_plumed_abf(self):
        if hasattr(self, "advanced_tab"):
            self.advanced_tab.generate_plumed_abf()

    def _run_file_check(self):
        if hasattr(self, "analysis_tab"):
            self.analysis_tab.run_file_check()

    def _check_file_status(self):
        if hasattr(self, "analysis_tab"):
            self.analysis_tab.check_file_status()

    def _run_batch_processing(self):
        if hasattr(self, "analysis_tab"):
            self.analysis_tab.run_batch_processing()

    def _run_energy_decomposition(self):
        if hasattr(self, "analysis_tab"):
            self.analysis_tab.run_energy_decomposition()

    def _generate_fragment_ndx(self):
        if hasattr(self, "analysis_tab"):
            self.analysis_tab.generate_fragment_ndx()

    def _expand_ranges(self, rangestr):
        if hasattr(self, "analysis_tab"):
            return self.analysis_tab._expand_ranges(rangestr)
        atoms = []
        for part in rangestr.split(","):
            part = part.strip()
            if not part:
                continue
            if "-" in part:
                a, b = map(int, part.split("-"))
                atoms.extend(range(a, b + 1))
            else:
                atoms.append(int(part))
        return atoms

    def _run_fragment_rdf_batch(self):
        if hasattr(self, "analysis_tab"):
            self.analysis_tab.run_fragment_rdf_batch()

    def _run_pairdist_analysis(self):
        if hasattr(self, "analysis_tab"):
            self.analysis_tab.run_pairdist_analysis()

    def _generate_plot(self):
        if hasattr(self, "analysis_tab"):
            self.analysis_tab.generate_plot()

    def run_analysis(self, key):
        if hasattr(self, "analysis_tab"):
            self.analysis_tab.run_analysis(key)

    def _run_preprocessing_pipeline(self):
        if hasattr(self, "traj_tab"):
            self.traj_tab.run_preprocessing_pipeline()

    def run_trajectory_tool(self, key):
        if hasattr(self, "traj_tab"):
            self.traj_tab.run_trajectory_tool(key)

    def run_structure_tool(self, key):
        if hasattr(self, "struc_tab"):
            self.struc_tab.run_structure_tool(key)

    def run_mmpbsa(self):
        if hasattr(self, "mmpbsa_tab"):
            self.mmpbsa_tab.run_mmpbsa()

    def _apply_custom_template(self, template):
        if hasattr(self, "script_tab"):
            self.script_tab.apply_custom_template(template)

    def _on_manage_templates(self):
        if hasattr(self, "script_tab"):
            self.script_tab.manage_templates()

    def _load_script_template(self, key):
        if hasattr(self, "script_tab"):
            self.script_tab.load_script_template(key)

    def _save_script(self):
        if hasattr(self, "script_tab"):
            self.script_tab.save_script()

    def _load_script(self):
        if hasattr(self, "script_tab"):
            self.script_tab.load_script()

    def run_script(self):
        if hasattr(self, "script_tab"):
            self.script_tab.run_script()

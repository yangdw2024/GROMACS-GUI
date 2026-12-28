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

from gui.qt_compat import Qt
from gui.qt_compat import QColor, QFont, QIcon, QTextCharFormat, QTextCursor
from gui.qt_compat import (
    QActionGroup, QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog,
    QFrame, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMenu,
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
from gui.i18n import tr
from gui.services import (
    ConfigStateService, NavigationService,
    SystemMaintenanceService, TaskCoordinator
)
from gui.themes import list_themes

from simulation.engine_adapter import (
    ENGINE_DYNAMOL,
    ENGINE_GROMACS,
    probe_dynamol_executable,
)
from gui.services.window_assembly_mixin import WindowAssemblyMixin
from plugins.viewport.viewport_dock import ViewportDockPanel


# =============================================================================
# 主窗口
# =============================================================================
class GromacsGUI(WindowAssemblyMixin, QMainWindow):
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
            "system", "startup", f"GROMACS GUI v{VERSION_CONFIG.get('version_string', '4.4.1')} 启动"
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
        self.work_viewport_splitter = QSplitter(Qt.Horizontal)
        self.work_viewport_splitter.setHandleWidth(2)
        self.work_viewport_splitter.addWidget(self.tab_widget)
        self.viewport_dock = ViewportDockPanel(
            get_work_dir=lambda: self.path_edit.text().strip() if hasattr(self, 'path_edit') else None,
            gui_version=VERSION_CONFIG.get('version_string', '4.4.4'),
            configured_molnova_exe=str(self.config.get('plugins.molnova_exe', '') or ''),
            parent=self,
        )
        self.viewport_dock.setVisible(False)
        self.viewport_dock.log_requested.connect(self.add_log)
        self.viewport_dock.sa_delete_count_synced.connect(self._on_viewport_sa_delete_synced)
        self.work_viewport_splitter.addWidget(self.viewport_dock)
        self.work_viewport_splitter.setStretchFactor(0, 3)
        self.work_viewport_splitter.setStretchFactor(1, 2)
        left_layout.addWidget(self.work_viewport_splitter)
        self._wire_viewport_sa_bindings()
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

    def get_engine_backend(self) -> str:
        if hasattr(self, "engine_backend_combo"):
            return str(self.engine_backend_combo.currentData() or ENGINE_GROMACS)
        return ENGINE_GROMACS

    def get_dynamol_path(self) -> str:
        info = getattr(self, "dynamol_info", None) or {}
        if info.get("available") and info.get("path"):
            return str(info["path"])
        probed = probe_dynamol_executable(work_dir=self._get_work_dir() or None)
        self.dynamol_info = probed
        return str(probed.get("path") or "")

    def _on_engine_backend_changed(self, _index: int = 0) -> None:
        backend = self.get_engine_backend()
        if backend == ENGINE_DYNAMOL:
            self.dynamol_info = probe_dynamol_executable(work_dir=self._get_work_dir() or None)
            if self.dynamol_info.get("available"):
                self.add_log(f"[双引擎] 已切换至 DynaMol: {self.dynamol_info['path']}", "info")
            else:
                self.add_log(f"[双引擎] {self.dynamol_info['detail']}", "warning")
        else:
            self.add_log("[双引擎] 已切换至 GROMACS (gmx)", "info")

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
        title_icon.setObjectName("brandLogoBadge")
        title_icon.setFixedSize(36, 26)
        title_icon.setAlignment(Qt.AlignCenter)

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
        self.viewport_toggle_action = self.more_tools_menu.addAction("🧊 实时 3D 视口插件 (MolNova)", self.toggle_viewport_dock)
        self.viewport_toggle_action.setCheckable(True)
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
        self.more_tools_menu.addAction("📦 导出可复现 HPC 作业包 (Slurm/PBS)", self.export_hpc_bundle)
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
        self.path_edit.textChanged.connect(self._on_workdir_text_changed)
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

        self.dynamol_info = probe_dynamol_executable()
        self.engine_backend_combo = QComboBox()
        self.engine_backend_combo.addItem("GROMACS (gmx)", ENGINE_GROMACS)
        self.engine_backend_combo.addItem("DynaMol (dynamol)", ENGINE_DYNAMOL)
        self.engine_backend_combo.setToolTip(
            "切换底层 MD 引擎：GROMACS (gmx) 或 DynaMol (dynamol CPU/CUDA 原位蒸发)"
        )
        self.engine_backend_combo.currentIndexChanged.connect(self._on_engine_backend_changed)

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

        ver_row.addWidget(QLabel("引擎:"))
        ver_row.addWidget(self.engine_backend_combo)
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
        btn.setProperty("role", "browseBtn")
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
        if hasattr(self, 'viewport_dock'):
            try:
                exe = self.viewport_dock.molnova._configured_exe
                if exe:
                    self.config.set('plugins.molnova_exe', exe, auto_save=False)
                self.viewport_dock.shutdown()
            except Exception:
                pass
        self._save_persistent_config()
        super().closeEvent(event)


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


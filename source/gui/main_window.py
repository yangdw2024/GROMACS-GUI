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
from gui.app_context import GMX_EXE, VERSION_CONFIG, get_gromacs_version_info
from gui.dialogs.error_diagnosis import ErrorDiagnoser
from gui.i18n import get_language as i18n_get_language, tr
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
def _resolve_path_gmx_label(gmx_exe: str, version_text: str = "") -> str:
    """为 PATH 安装的 gmx 生成可读的内核版本标签。

    不能再用 gmx 上级目录名兜底：/usr/bin/gmx 会得到 "usr"，
    顶部徽标随之显示成 "GMX usr"。优先用真实版本号，其次用含
    "gromacs" 的目录名，最后标注为 PATH 安装。
    """
    version_text = (version_text or "").strip()
    if version_text and version_text.lower() not in ("未知", "unknown"):
        return version_text
    if gmx_exe:
        root = os.path.basename(os.path.dirname(os.path.dirname(gmx_exe)))
        if root and "gromacs" in root.lower():
            return root
        return "GROMACS (PATH)"
    return tr("gmx_not_detected_full")


def _tab_label(key: str) -> str:
    """导航键 → 顶部标签页名（"Part 1 · MD 模拟" → "Part 1: MD 模拟"）。"""
    return tr(key).replace(" · ", ": ")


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
        self.sys_cpu_info = self.resource_monitor.get_cpu_info() or {}
        self.sys_cpu_cores = max(1, int(self.sys_cpu_info.get("cores", 1) or 1))
        self.sys_memory_gb = self.resource_monitor.get_total_memory_gb()
        self.sys_gpu_info = self.resource_monitor.get_gpu_info() or {}

        if not self.sys_gpu_info.get("available", False):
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
                self.gmx_version_text = version_info.version or ""
                self.version_manager.select_version(best_key)
                self.logger.info(f"自动选择最佳版本: {best_key}")
            else:
                self.gmx_path = GMX_EXE
                self.gmx_version_text = self._probe_gmx_version_text(GMX_EXE)
                self.gmx_version_label = _resolve_path_gmx_label(GMX_EXE, self.gmx_version_text)
        else:
            self.gmx_path = GMX_EXE
            self.gmx_version_text = self._probe_gmx_version_text(GMX_EXE)
            self.gmx_version_label = _resolve_path_gmx_label(GMX_EXE, self.gmx_version_text)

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

    @staticmethod
    def _normalize_gmx_version_text(version) -> str:
        """把 gmx --version 的原始结果规范成徽标可用的版本号（"未知"/"unknown" 视为未探测到）。"""
        text = (version or "").strip()
        return "" if text.lower() in ("", "未知", "unknown") else text

    def _probe_gmx_version_text(self, gmx_exe: str) -> str:
        """读取 PATH 回退 gmx 的真实版本号（仅在无本地版本目录时于启动期调用一次）。"""
        if not gmx_exe or not os.path.isfile(gmx_exe):
            return ""
        try:
            return self._normalize_gmx_version_text(get_gromacs_version_info(gmx_exe).get("version"))
        except Exception:
            return ""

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

    def _append_recent_error(self, message) -> None:
        text = str(message).strip() if message is not None else ""
        if not text:
            return
        self._recent_errors.append(text)
        if len(self._recent_errors) > 200:
            del self._recent_errors[:-200]

    def _on_error_event(self, event, data):
        payload = data if isinstance(data, dict) else {}
        error_info = self.error_handler.handle_error(payload.get("exception"), payload.get("context", {}))
        err_msg = error_info.get("message") if isinstance(error_info, dict) else error_info
        self._append_recent_error(err_msg or error_info)
        if isinstance(error_info, dict) and error_info.get("severity") in ("high", "critical"):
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
        self.tab_widget.addTab(self.md_tab, _tab_label("nav_part1"))
        self.struc_tab = self.create_structure_tab()
        self.tab_widget.addTab(self.struc_tab, _tab_label("nav_part2"))
        self.advanced_tab = self.create_advanced_tab()
        self.tab_widget.addTab(self.advanced_tab, _tab_label("nav_part3"))
        self.traj_tab = self.create_trajectory_tab()
        self.tab_widget.addTab(self.traj_tab, _tab_label("nav_part4"))
        self.analysis_tab = self.create_analysis_tab()
        self.tab_widget.addTab(self.analysis_tab, _tab_label("nav_part5"))
        self.mmpbsa_tab = self.create_mmpbsa_tab()
        self.tab_widget.addTab(self.mmpbsa_tab, _tab_label("nav_part6"))
        self.script_tab = self.create_script_tab()
        self.tab_widget.addTab(self.script_tab, _tab_label("nav_part7"))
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
        self.statusBar().showMessage(tr("status_ready_modern"))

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
            self.dynamol_info = probe_dynamol_executable(work_dir=self._get_work_dir() or None) or {}
            if self.dynamol_info.get("available"):
                self.add_log(
                    tr("mw_engine_dynamol_ok").format(path=self.dynamol_info.get("path", "")),
                    "info",
                )
            else:
                self.add_log(
                    tr("mw_engine_dynamol_warn").format(detail=self.dynamol_info.get("detail", "")),
                    "warning",
                )
        else:
            self.add_log(tr("mw_engine_gromacs"), "info")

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

        self.run_all_btn = QPushButton(tr("run_all"))
        self.run_all_btn.setProperty("role", "primaryRun")
        self.run_all_btn.clicked.connect(self.run_all_md)
        self.run_all_btn.setToolTip(tr("tip_run_all"))

        self.stop_btn = QPushButton(tr("stop"))
        self.stop_btn.setProperty("role", "dangerStop")
        self.stop_btn.clicked.connect(self.stop_run)
        self.stop_btn.setEnabled(False)
        self.stop_btn.setToolTip(tr("tip_stop"))

        self.mdp_editor_btn = QPushButton(tr("mdp_editor"))
        self.mdp_editor_btn.setProperty("role", "secondaryTool")
        self.mdp_editor_btn.clicked.connect(self.open_mdp_editor)
        self.mdp_editor_btn.setToolTip(tr("tip_mdp_editor"))

        self.monitor_btn = QPushButton(tr("monitor"))
        self.monitor_btn.setProperty("role", "secondaryTool")
        self.monitor_btn.clicked.connect(self.open_monitor)
        self.monitor_btn.setToolTip(tr("tip_monitor"))

        self.save_config_btn = QPushButton(tr("save"))
        self.save_config_btn.setProperty("role", "secondaryTool")
        self.save_config_btn.clicked.connect(self.save_config)
        self.save_config_btn.setToolTip(tr("tip_save"))

        self.load_config_btn = QPushButton(tr("load"))
        self.load_config_btn.setProperty("role", "secondaryTool")
        self.load_config_btn.clicked.connect(self.load_config)
        self.load_config_btn.setToolTip(tr("tip_load"))

        self.theme_btn = QPushButton(tr("theme_to_light"))
        self.theme_btn.setProperty("role", "secondaryTool")
        self.theme_btn.clicked.connect(self.toggle_theme)
        self.theme_btn.setToolTip(tr("tip_theme"))

        self.more_tools_btn = QToolButton()
        self.more_tools_btn.setText(tr("more"))
        self.more_tools_btn.setProperty("role", "secondaryTool")
        self.more_tools_btn.setPopupMode(QToolButton.InstantPopup)
        self.more_tools_btn.setToolTip(tr("tip_more"))

        self.more_tools_menu = QMenu(self)
        # 菜单项以 i18n 键登记，便于 retranslate_ui 动态切换中英文
        self.more_menu_actions = {}
        self.more_menu_actions["menu_adv_mdp"] = self.more_tools_menu.addAction(tr("menu_adv_mdp"), self.open_mdp_editor)
        self.more_menu_actions["menu_monitor"] = self.more_tools_menu.addAction(tr("menu_monitor"), self.open_monitor)
        self.viewport_toggle_action = self.more_tools_menu.addAction(tr("menu_viewport"), self.toggle_viewport_dock)
        self.more_menu_actions["menu_viewport"] = self.viewport_toggle_action
        self.viewport_toggle_action.setCheckable(True)
        self.more_tools_menu.addSeparator()
        self.theme_menu = self.more_tools_menu.addMenu(tr("theme_menu_title"))
        self.theme_menu_key = "theme_menu_title"
        self.theme_action_group = QActionGroup(self)
        self.theme_action_group.setExclusive(True)
        self.theme_actions = {}
        active_lang = i18n_get_language()
        for t_key, t_tokens in list_themes():
            label = t_tokens["label_en"] if active_lang == "en" else t_tokens["label_zh"]
            act = self.theme_menu.addAction(label)
            act.setCheckable(True)
            act.setChecked(t_key == getattr(self, "current_theme", "dark"))
            act.triggered.connect(lambda _checked=False, name=t_key: self.apply_theme(name))
            self.theme_action_group.addAction(act)
            self.theme_actions[t_key] = act
        self.more_tools_menu.addSeparator()
        self.more_menu_actions["menu_export_hpc"] = self.more_tools_menu.addAction(tr("menu_export_hpc"), self.export_hpc_bundle)
        self.more_menu_actions["menu_save_cfg"] = self.more_tools_menu.addAction(tr("menu_save_cfg"), self.save_config)
        self.more_menu_actions["menu_load_cfg"] = self.more_tools_menu.addAction(tr("menu_load_cfg"), self.load_config)
        self.more_tools_menu.addSeparator()
        self.layout_mode_action = self.more_tools_menu.addAction(tr("menu_layout_classic"), self.toggle_layout_mode)
        self.more_tools_menu.addSeparator()
        self.more_menu_actions["menu_cleanup"] = self.more_tools_menu.addAction(tr("menu_cleanup"), self._on_system_cleanup)
        self.more_menu_actions["menu_logdir"] = self.more_tools_menu.addAction(tr("menu_logdir"), self._on_open_log_dir)
        self.more_menu_actions["menu_about"] = self.more_tools_menu.addAction(tr("menu_about"), self.show_version)
        self.more_tools_btn.setMenu(self.more_tools_menu)

        self.layout_mode_btn = QPushButton(tr("layout_to_classic"))
        self.layout_mode_btn.setProperty("role", "secondaryTool")
        self.layout_mode_btn.setToolTip(tr("tip_layout_mode"))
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

        self.lbl_workdir_title = QLabel(tr("workdir_label"))
        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText(tr("workdir_placeholder"))
        self.path_edit.setMinimumWidth(140)
        self.path_edit.textChanged.connect(self._on_workdir_text_changed)
        self.browse_btn = QPushButton(tr("browse"))
        self.browse_btn.setProperty("role", "secondaryTool")
        self.browse_btn.clicked.connect(self.browse_directory)

        self.ver_badge_btn = QPushButton(self._format_ver_badge_text())
        self.ver_badge_btn.setProperty("role", "envBadge")
        self.ver_badge_btn.setToolTip(tr("tip_ver_badge"))
        self.ver_badge_btn.clicked.connect(self._toggle_sys_config_drawer)

        self.gpu_badge_btn = QPushButton(self._format_gpu_badge_text())
        self.gpu_badge_btn.setProperty("role", "gpuBadge")
        self.gpu_badge_btn.setToolTip(tr("tip_gpu_badge"))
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
        self.engine_backend_combo.setToolTip(tr("tip_engine_combo"))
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

        self.gmx_browse_btn = QPushButton(tr("browse"))
        self.gmx_browse_btn.setProperty("role", "secondaryTool")
        self.gmx_browse_btn.setToolTip(tr("tip_gmx_browse"))
        self.gmx_browse_btn.clicked.connect(self._browse_gmx_exe)

        self.show_all_versions_cb = QCheckBox(tr("show_all_versions"))
        self.show_all_versions_cb.setChecked(True)
        self.show_all_versions_cb.stateChanged.connect(self._on_show_all_versions_changed)

        self.version_mgmt_btn = QPushButton(tr("version_mgmt"))
        self.version_mgmt_btn.setProperty("role", "secondaryTool")
        self.version_mgmt_btn.clicked.connect(self._on_version_management)

        self.open_update_pkg_btn = QPushButton(tr("update_pkg"))
        self.open_update_pkg_btn.setProperty("role", "secondaryTool")
        self.open_update_pkg_btn.clicked.connect(self._on_open_update_packages)

        self.lbl_engine_row = QLabel(tr("lbl_engine"))
        ver_row.addWidget(self.lbl_engine_row)
        ver_row.addWidget(self.engine_backend_combo)
        self.lbl_kernel_row = QLabel(tr("kernel_version"))
        ver_row.addWidget(self.lbl_kernel_row)
        ver_row.addWidget(self.ver_combo, stretch=1)
        ver_row.addWidget(self.gmx_browse_btn)
        ver_row.addWidget(self.show_all_versions_cb)
        ver_row.addWidget(self.version_mgmt_btn)
        ver_row.addWidget(self.open_update_pkg_btn)
        sys_config_vbox.addLayout(ver_row)

        res_row = QHBoxLayout()
        res_row.setSpacing(6)
        self.cfg_nt = QSpinBox()
        max_cores = max(1, int(self.sys_cpu_cores or 1))
        safe_cores = min(8, max_cores)
        self.cfg_nt.setRange(1, max_cores)
        self.cfg_nt.setValue(safe_cores)
        self.cfg_nt.setSuffix(" " + tr("unit_cores"))
        self.cfg_mem_label = QLabel(tr("lbl_total_mem").format(gb=self.sys_memory_gb))
        self.cfg_mem_limit = QCheckBox(tr("mem_limit"))
        self.cfg_mem_limit.setChecked(False)
        self.cfg_mem_value = QDoubleSpinBox()
        max_mem = max(0.5, float(self.sys_memory_gb or 8.0))
        mem_default = min(8.0, max_mem)
        self.cfg_mem_value.setRange(0.5, max_mem)
        self.cfg_mem_value.setSuffix(" GB")
        self.cfg_mem_value.setValue(mem_default)
        self.cfg_mem_value.setSingleStep(0.5)
        self.cfg_mem_value.setDecimals(1)
        self.cfg_mem_value.setEnabled(False)
        self.cfg_mem_limit.toggled.connect(self.cfg_mem_value.setEnabled)

        self.lbl_nt_row = QLabel(tr("threads_label"))
        res_row.addWidget(self.lbl_nt_row)
        res_row.addWidget(self.cfg_nt)
        res_row.addWidget(self.cfg_mem_label)
        res_row.addWidget(self.cfg_mem_limit)
        res_row.addWidget(self.cfg_mem_value)
        res_row.addSpacing(8)

        gpu_available = bool((self.sys_gpu_info or {}).get("available", False))
        self.cfg_gpu = QCheckBox(tr("enable_gpu"))
        if gpu_available:
            self.cfg_gpu.setChecked(True)
        else:
            self.cfg_gpu.setChecked(False)
            self.cfg_gpu.setEnabled(False)
        res_row.addWidget(self.cfg_gpu)

        self.cfg_gpu_id = QComboBox()
        self.cfg_gpu_id.setEnabled(False)
        if gpu_available:
            for i, name in enumerate((self.sys_gpu_info or {}).get("names") or []):
                self.cfg_gpu_id.addItem(f"GPU {i}: {name}", i)
            self.cfg_gpu_id.setEnabled(True)
        self.lbl_gpu_id = QLabel(tr("lbl_gpu_id"))
        res_row.addWidget(self.lbl_gpu_id)
        res_row.addWidget(self.cfg_gpu_id, stretch=1)

        self.cfg_gpu_auto = QCheckBox(tr("auto_mode"))
        self.cfg_gpu_auto.setChecked(True)
        res_row.addWidget(self.cfg_gpu_auto)

        self.gpu_diagnose_btn = QPushButton(tr("gpu_diag"))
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

        self.diagnosis_btn = QPushButton(tr("diag_btn"))
        self.diagnosis_btn.setProperty("role", "secondaryTool")
        self.diagnosis_btn.clicked.connect(self.show_error_diagnosis)
        self.diagnosis_btn.setToolTip(tr("tip_diagnosis"))

        self.clear_log_btn = QPushButton(tr("clear_btn"))
        self.clear_log_btn.setProperty("role", "secondaryTool")
        self.clear_log_btn.clicked.connect(self.clear_log)

        self.export_log_btn = QPushButton(tr("export_btn"))
        self.export_log_btn.setProperty("role", "secondaryTool")
        self.export_log_btn.clicked.connect(self.export_log)

        self.toggle_console_btn = QPushButton(tr("collapse_btn"))
        self.toggle_console_btn.setProperty("role", "secondaryTool")
        self.toggle_console_btn.setToolTip(tr("tip_toggle_console"))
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
            self._append_recent_error(text)

    def clear_log(self):
        self.log_text.clear()

    def export_log(self):
        path, _ = QFileDialog.getSaveFileName(
            self, tr("dlg_export_log"), f"gromacs_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
            "Text Files (*.txt);;All Files (*)",
        )
        if path:
            try:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(self.log_text.toPlainText())
                self.add_log(tr("log_exported").format(path=path), "success")
            except Exception as e:
                self.add_log(tr("log_export_failed").format(err=e), "error")

    def browse_directory(self):
        directory = QFileDialog.getExistingDirectory(self, tr("dlg_select_workdir"), "")
        if directory:
            self.path_edit.setText(directory)
            self.add_log(tr("log_workdir_set").format(path=directory), "info")

    def _browse_file(self, line_edit, title=None, file_filter=None):
        wd = self._get_work_dir() or os.getcwd()
        fname, _ = QFileDialog.getOpenFileName(self, title or tr("fd_select_file"), wd, file_filter or tr("fd_all_files"))
        if fname:
            abs_fname = os.path.abspath(fname)
            abs_wd = os.path.abspath(wd)
            try:
                in_wd = os.path.commonpath([os.path.normcase(abs_fname), os.path.normcase(abs_wd)]) == os.path.normcase(abs_wd)
            except ValueError:
                in_wd = False
            if in_wd:
                line_edit.setText(os.path.relpath(abs_fname, abs_wd).replace("\\", "/"))
            else:
                line_edit.setText(abs_fname)

    def _create_file_input(self, placeholder, default="", filter_str=None, dialog_title=None):
        layout = QHBoxLayout()
        layout.setSpacing(4)
        line_edit = QLineEdit()
        line_edit.setPlaceholderText(placeholder)
        if default:
            line_edit.setText(default)
        btn = QPushButton(tr("browse_short"))
        btn.setFixedWidth(55)
        btn.setToolTip(tr("fd_browse_tip"))
        btn.setProperty("role", "browseBtn")
        btn.clicked.connect(lambda: self._browse_file(line_edit, dialog_title or tr("fd_select_file"), filter_str or tr("fd_all_files")))
        layout.addWidget(line_edit, stretch=1)
        layout.addWidget(btn)
        return line_edit, layout

    def _get_work_dir(self):
        wd = self.path_edit.text().strip()
        if not wd:
            self.add_log(tr("log_no_workdir"), "error")
            return None
        if not os.path.isdir(wd):
            self.add_log(tr("log_workdir_missing").format(path=wd), "error")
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
        if event.isAccepted():
            self.deleteLater()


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
        for part in str(rangestr or "").split(","):
            part = part.strip()
            if not part:
                continue
            if "-" in part:
                bounds = [seg.strip() for seg in part.split("-")]
                if len(bounds) != 2:
                    raise ValueError(f"Invalid atom range: {part}")
                a, b = int(bounds[0]), int(bounds[1])
                if a <= 0 or b <= 0 or a > b:
                    raise ValueError(f"Invalid atom range bounds: {part}")
                atoms.extend(range(a, b + 1))
            else:
                atom_idx = int(part)
                if atom_idx <= 0:
                    raise ValueError(f"Invalid atom index: {part}")
                atoms.append(atom_idx)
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


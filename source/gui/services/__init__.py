# -*- coding: utf-8 -*-
"""
主窗口独立服务层 (source/gui/services/)
将主窗口非视图壳层职责抽离为独立服务组件：
- NavigationService: 左侧导航、Tab 同步、布局模式切换、响应式顶栏与终端折叠
- TaskCoordinator: 任务前置预检、GromacsWorker 调度、运行状态锁定、后置自检与错误诊断
- ConfigStateService: 持久化配置、工作区 JSON 配置导入导出、MDP 编辑器与实时监控弹窗
- SystemMaintenanceService: GROMACS 版本管理与优选切换、更新包管理、GPU 诊断、系统清理与崩溃处理
"""

from .config_state_service import ConfigStateService
from .navigation_service import NavigationService
from .system_maintenance_service import SystemMaintenanceService
from .task_coordinator import TaskCoordinator

__all__ = [
    "NavigationService",
    "TaskCoordinator",
    "ConfigStateService",
    "SystemMaintenanceService",
]

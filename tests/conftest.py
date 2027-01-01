# -*- coding: utf-8 -*-
"""pytest 公共 fixture 配置"""
import os
from pathlib import Path
import sys
import tempfile
import pytest

os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault(
    "GROMACS_GUI_CONFIG_FILE",
    str(Path(tempfile.gettempdir()) / f"gromacs_gui_test_cfg_{os.getpid()}.json"),
)

# 将 source 目录加入 Python 路径，使测试可以直接 import core / gromacs_gui 模块
PROJECT_ROOT = Path(__file__).parent.parent
SOURCE_DIR = PROJECT_ROOT / "source"

if str(SOURCE_DIR) not in sys.path:
    sys.path.insert(0, str(SOURCE_DIR))


@pytest.fixture
def project_root():
    """项目根目录路径"""
    return PROJECT_ROOT


@pytest.fixture
def source_dir():
    """source 目录路径"""
    return SOURCE_DIR


@pytest.fixture
def gromacs_base():
    """GROMACS 安装根目录"""
    return PROJECT_ROOT / "gromacs"


@pytest.fixture
def test_dir():
    """测试数据目录（NFA-A 体系）"""
    return PROJECT_ROOT / "test" / "NFA-A_analysis_test"


@pytest.fixture
def simple_test_dir():
    """简单测试数据目录"""
    return PROJECT_ROOT / "test" / "test_simple"


@pytest.fixture(autouse=True)
def _qt_flush_deferred_deletes():
    """释放每个测试关闭的 Qt 顶层窗口，避免 QApplication.setStyleSheet 呈 O(N^2) 退化。"""
    yield
    try:
        import gc
        from gui.qt_compat import QApplication

        app = QApplication.instance()
        if app is not None:
            app.sendPostedEvents(None, 0)
            app.processEvents()
        gc.collect()
    except Exception:
        pass


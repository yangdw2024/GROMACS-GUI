#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
程序启动引导：使用协议、崩溃处理、单实例锁、主循环
"""

from datetime import datetime
import json
import os
import platform
import sys

from gui.app_context import VERSION_CONFIG


from PyQt5.QtWidgets import (
    QApplication, QVBoxLayout, QHBoxLayout, QPushButton, QTextEdit, QMessageBox,
    QDialog
)


from PyQt5.QtCore import Qt, QTimer


from PyQt5.QtGui import QColor, QPalette


from gui.main_window import GromacsGUI


def _get_writable_app_dir():
    """获取可写的配置/日志/锁目录：优先尝试程序所在目录（便携版），只读目录（如 Program Files）则回退至用户目录"""
    if getattr(sys, 'frozen', False):
        candidate = os.path.dirname(sys.executable)
    else:
        candidate = os.path.dirname(os.path.abspath(__file__))

    try:
        test_file = os.path.join(candidate, f"._write_probe_{os.getpid()}")
        with open(test_file, "w") as f:
            f.write("ok")
        os.remove(test_file)
        return candidate
    except OSError:
        if sys.platform == "win32":
            fallback = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "GROMACS-GUI")
        else:
            fallback = os.path.expanduser("~/.gromacs_gui")
        os.makedirs(fallback, exist_ok=True)
        return fallback


def _get_config_path():
    """获取配置文件路径"""
    return os.path.join(_get_writable_app_dir(), 'gromacs_gui_config.json')


def _check_license_agreement():
    """检查用户是否已同意使用协议，未同意则弹出协议窗口"""
    config_path = _get_config_path()
    # 读取配置
    config = {}
    if os.path.isfile(config_path):
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
        except Exception:
            config = {}
    if config.get("license_accepted", False):
        return True
    # 弹出协议窗口
    license_text = f"""GROMACS GUI {VERSION_CONFIG['version_string']} 开源许可与使用声明
（本声明与软件仓库根目录 LICENSE 文件所载 MIT License 保持一致）

Copyright (c) 2024-2026 YangDewu (阳德武, yangdw2024)

1. 开源许可与授权范围 (MIT License)
   本软件（GROMACS-GUI）自身源代码采用 MIT License 开源授权。在保留版权声明
   与许可协议文本的前提下，允许任何个人或机构自由使用、复制、修改、合并、
   发布与分发本软件源代码。

2. 科研严谨性与免责声明 (AS IS)
   本软件按"现状 (AS IS)"提供，不提供任何明示或暗示的担保。作者不对因使用
   本软件而产生的任何直接或间接损失承担责任。用户应自行对所有力场参数、
   体系构建、系综设置、物理合理性与科研模拟结果进行独立验证。

3. 第三方开源组件合规声明 (Third-Party Notices)
   - GROMACS 分子动力学引擎遵循 GNU Lesser General Public License (LGPL v2.1+)。
     本软件不修改 GROMACS 源代码，也不在发布包中捆绑重分发 GROMACS 二进制程序，
     仅作为独立图形化工作台调用用户本地或远端已安装的 GROMACS。
   - 本软件桌面图形界面依赖 PyQt5（Riverbank Computing, GNU GPL v3.0）。
     GROMACS-GUI 自身源码遵循与 GPL-3.0 兼容的 MIT 协议；包含 PyQt5 运行时库
     的预编译独立二进制分发包（如 PyInstaller 便携版）整体遵循 GPL-3.0 条款。

点击"我同意"表示您已知悉并同意以上开源许可与科研免责声明。"""

    dialog = QDialog()
    dialog.setWindowTitle(f"GROMACS GUI {VERSION_CONFIG['version_string']} - 开源许可与使用声明")
    dialog.resize(620, 520)
    dialog.setMinimumSize(460, 360)
    layout = QVBoxLayout(dialog)

    text_edit = QTextEdit()
    text_edit.setReadOnly(True)
    text_edit.setPlainText(license_text)
    text_edit.setStyleSheet("font-size: 13px; font-family: 'Microsoft YaHei';")
    layout.addWidget(text_edit)

    btn_layout = QHBoxLayout()
    agree_btn = QPushButton("我同意")
    agree_btn.setMinimumHeight(36)
    agree_btn.setStyleSheet("background-color: #4CAF50; color: white; font-size: 14px; font-weight: bold; border-radius: 4px;")
    refuse_btn = QPushButton("不同意")
    refuse_btn.setMinimumHeight(36)
    refuse_btn.setStyleSheet("background-color: #f44336; color: white; font-size: 14px; border-radius: 4px;")
    btn_layout.addWidget(refuse_btn)
    btn_layout.addWidget(agree_btn)
    layout.addLayout(btn_layout)

    agree_btn.clicked.connect(lambda: dialog.done(1))
    refuse_btn.clicked.connect(lambda: dialog.done(0))

    result = dialog.exec_() == 1
    if result:
        config["license_accepted"] = True
        config["license_accepted_date"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        try:
            with open(config_path, 'w', encoding='utf-8') as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
        except Exception:
            pass
    return result


def _setup_exception_handler():
    import traceback
    import datetime
    
    def handler(exc_type, exc_value, exc_tb):
        if getattr(sys, 'frozen', False):
            base = os.path.dirname(sys.executable)
        else:
            base = os.path.dirname(os.path.abspath(__file__))
        crash_dir = os.path.join(base, "logs")
        os.makedirs(crash_dir, exist_ok=True)
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        crash_path = os.path.join(crash_dir, f"crash_{timestamp}.log")
        
        try:
            with open(crash_path, "w", encoding="utf-8") as f:
                f.write("=" * 80 + "\n")
                f.write("GROMACS GUI 崩溃日志\n")
                f.write("=" * 80 + "\n")
                f.write(f"崩溃时间: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"Python版本: {sys.version}\n")
                f.write(f"操作系统: {platform.system()} {platform.release()}\n")
                f.write("\n" + "=" * 80 + "\n")
                f.write("异常类型: " + str(exc_type) + "\n")
                f.write("异常值: " + str(exc_value) + "\n")
                f.write("\n堆栈跟踪:\n")
                traceback.print_exception(exc_type, exc_value, exc_tb, file=f)
                f.write("\n" + "=" * 80 + "\n")
            
            print(f"程序崩溃，详细日志已保存到: {crash_path}")
        except Exception as e:
            print(f"无法保存崩溃日志: {e}")
            traceback.print_exception(exc_type, exc_value, exc_tb)
    
    sys.excepthook = handler

_instance_lock = None

def _check_single_instance():
    global _instance_lock
    base = _get_writable_app_dir()
    lock_file = os.path.join(base, "gromacs_gui.lock")
    
    try:
        if sys.platform == "win32":
            import msvcrt
            _instance_lock = open(lock_file, 'w')
            try:
                msvcrt.locking(_instance_lock.fileno(), msvcrt.LK_LOCK, 1)
            except IOError:
                _instance_lock.close()
                _instance_lock = None
                return False
        else:
            import fcntl
            _instance_lock = open(lock_file, 'w')
            try:
                fcntl.flock(_instance_lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except IOError:
                _instance_lock.close()
                _instance_lock = None
                return False
        return True
    except Exception:
        return True


def run_main():
        _setup_exception_handler()
        is_smoke_test = ("--smoke-test" in sys.argv)
        if is_smoke_test:
            os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

        for stream in (sys.stdout, sys.stderr):
            if stream is not None and hasattr(stream, "reconfigure"):
                try:
                    stream.reconfigure(encoding="utf-8", errors="replace")
                except Exception:
                    pass

        app = QApplication(sys.argv)
        app.setStyle("Fusion")

        if is_smoke_test:
            try:
                window = GromacsGUI()
                window.setAttribute(Qt.WA_DontShowOnScreen, True)
                assert window.tab_widget.count() == 7
                print(f"SMOKE_TEST_OK version={VERSION_CONFIG.get('version_string')} tabs={window.tab_widget.count()}", flush=True)
                window.close()
                return 0
            except Exception as exc:
                print(f"SMOKE_TEST_FAILED: {exc}", flush=True)
                return 1
            finally:
                app.quit()

        if not _check_single_instance():
            msg = QMessageBox()
            msg.setIcon(QMessageBox.Warning)
            msg.setWindowTitle("程序已运行")
            msg.setText("GROMACS GUI 已经在运行中！\n\n请先关闭已有的实例，再重新启动。")
            msg.exec_()
            sys.exit(0)

        # 检查使用协议
        if not _check_license_agreement():
            sys.exit(0)

        palette = QPalette()
        palette.setColor(QPalette.Window, QColor(53, 53, 53))
        palette.setColor(QPalette.WindowText, Qt.white)
        palette.setColor(QPalette.Base, QColor(35, 35, 35))
        palette.setColor(QPalette.AlternateBase, QColor(53, 53, 53))
        palette.setColor(QPalette.ToolTipBase, Qt.white)
        palette.setColor(QPalette.ToolTipText, Qt.white)
        palette.setColor(QPalette.Text, Qt.white)
        palette.setColor(QPalette.Button, QColor(53, 53, 53))
        palette.setColor(QPalette.ButtonText, Qt.white)
        palette.setColor(QPalette.BrightText, Qt.red)
        palette.setColor(QPalette.Highlight, QColor(42, 130, 218))
        palette.setColor(QPalette.HighlightedText, Qt.black)
        app.setPalette(palette)

        try:
            window = GromacsGUI()
            QTimer.singleShot(100, window.show)
            sys.exit(app.exec_())
        except Exception as e:
            import traceback
            print(f"程序启动失败: {e}")
            traceback.print_exc()



if __name__ == "__main__":
    run_main()

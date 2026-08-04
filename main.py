"""桌宠入口

用法:
    python main.py           正常启动
    python main.py --selftest  无界面自检（不弹窗）

启动时会在用户数据目录写日志（DesktopPet.log），遇到问题可查看日志排查。
"""

import sys
import traceback

from PySide6.QtWidgets import QApplication, QMessageBox

from pet.config import Config
from pet.pet_window import PetWindow

LOG_NAME = "DesktopPet.log"


def _log(msg):
    try:
        from pet.app_paths import user_data_dir
        path = user_data_dir() / LOG_NAME
        with open(path, "a", encoding="utf-8") as f:
            f.write(msg + "\n")
    except Exception:
        pass


def main():
    _log("=== DesktopPet 启动 ===")
    try:
        app = QApplication(sys.argv)
        _setup_macos_menu(app)
        cfg = Config()
        if not cfg.path.exists():
            cfg.save()
        win = PetWindow(cfg)
        win.show()
        _log("启动成功，进入事件循环")
        sys.exit(app.exec())
    except Exception:
        _log("启动失败:\n" + traceback.format_exc())
        # 弹窗提示（打包后控制台不可见，必须有可见的错误提示）
        try:
            from pet.app_paths import user_data_dir
            log_path = user_data_dir() / LOG_NAME
            QMessageBox.critical(None, "桌面宠物启动失败",
                                 "启动时遇到错误，请查看日志文件：\n"
                                 f"{log_path}\n\n"
                                 + traceback.format_exc()[-500:])
        except Exception:
            pass
        sys.exit(1)


def _setup_macos_menu(app):
    """Mac 上应用需要菜单栏才能 Cmd+Q 退出（否则只能右键退出）"""
    if sys.platform != "darwin":
        return
    from PySide6.QtGui import QAction, QKeySequence
    from PySide6.QtWidgets import QMenu, QMenuBar
    bar = QMenuBar()
    quit_menu = QMenu("应用", bar)
    quit_act = QAction("退出", app)
    quit_act.setShortcut(QKeySequence.Quit)
    quit_act.triggered.connect(app.quit)
    quit_menu.addAction(quit_act)
    bar.addMenu(quit_menu)
    app.setMenuBar(bar)


def selftest():
    from PySide6.QtCore import QTimer
    app = QApplication(sys.argv)
    cfg = Config()
    win = PetWindow(cfg)
    QTimer.singleShot(300, app.quit)
    app.exec()
    print("selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    else:
        main()

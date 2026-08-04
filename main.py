"""桌宠入口

用法:
    python main.py           正常启动
    python main.py --selftest  无界面自检（不弹窗）
"""

import sys

from PySide6.QtWidgets import QApplication

from pet.config import Config
from pet.pet_window import PetWindow


def main():
    app = QApplication(sys.argv)
    _setup_macos_menu(app)
    cfg = Config()
    if not cfg.path.exists():
        cfg.save()

    win = PetWindow(cfg)
    win.show()
    sys.exit(app.exec())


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

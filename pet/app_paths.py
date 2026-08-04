"""打包感知的路径处理（跨平台）

源码运行时：直接在项目目录读写 assets/ 和 config.json
打包运行时：assets 从内置解压到用户数据目录，config.json 也在该目录
    Windows: %LOCALAPPDATA%/DesktopPet
    macOS:   ~/Library/Application Support/DesktopPet
"""

import os
import shutil
import sys
from pathlib import Path

APP_DIR_NAME = "DesktopPet"


def is_frozen():
    return getattr(sys, "frozen", False)


def _is_macos():
    return sys.platform == "darwin"


def user_data_dir():
    if _is_macos():
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("LOCALAPPDATA", str(Path.home())))
    d = base / APP_DIR_NAME
    d.mkdir(parents=True, exist_ok=True)
    return d


def assets_dir():
    """返回可用的素材目录；打包时首次运行从内置解压"""
    if not is_frozen():
        return Path("assets")
    target = user_data_dir() / "assets"
    _ensure_assets(target)
    return target


def config_path():
    if not is_frozen():
        return Path("config.json")
    return user_data_dir() / "config.json"


def _ensure_assets(target):
    """首次运行把打包内置的 assets 解压到用户目录"""
    if target.exists() and any(target.iterdir()):
        return
    internal = _internal_assets()
    if internal is None:
        return
    target.mkdir(parents=True, exist_ok=True)
    shutil.copytree(internal, target, dirs_exist_ok=True)


def _internal_assets():
    """PyInstaller --add-data 内置的 assets 路径"""
    base = Path(getattr(sys, "_MEIPASS", ""))
    candidate = base / "assets"
    return candidate if candidate.is_dir() else None

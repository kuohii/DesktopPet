"""打包感知的路径处理（跨平台）

源码运行时：直接在项目目录读写 assets/ 和 config.json
onedir 打包（推荐）：素材直接读程序目录内的 assets/，config.json 放用户数据目录
    Windows: %LOCALAPPDATA%/DesktopPet
    macOS:   ~/Library/Application Support/DesktopPet
"""

import os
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
    """返回素材目录（可读）
    onedir 打包时素材就在程序目录内，直接读取；源码运行时读项目 assets/
    """
    if is_frozen():
        # onedir: _MEIPASS 指向程序目录本身（非临时目录）
        base = Path(getattr(sys, "_MEIPASS", ""))
        candidate = base / "assets"
        if candidate.is_dir():
            return candidate
    return Path("assets")


def config_path():
    """配置写用户数据目录（可写，位置可记忆）"""
    if not is_frozen():
        return Path("config.json")
    return user_data_dir() / "config.json"

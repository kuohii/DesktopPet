# -*- mode: python ; coding: utf-8 -*-
# PyInstaller 打包配置（Windows + macOS 通用）
#   Windows: python -m PyInstaller pet.spec          → dist/DesktopPet.exe（单文件）
#   macOS:   python -m PyInstaller pet.spec --windowed → dist/DesktopPet.app（目录模式）
# 注意：onefile 与 .app 冲突，Mac 必须用 onedir

import sys

is_mac = sys.platform == "darwin"

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[('assets', 'assets'),    # 把 assets 整个目录打进包内置
           ('config.json', '.')],   # 把 config.json 打进包内置
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

if is_mac:
    # macOS: onedir 模式，避免 onefile 与 .app 的兼容问题
    exe = EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.datas,
        [],
        name='DesktopPet',
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=True,
        console=False,
        disable_windowed_traceback=False,
        icon=None,
    )
    app = BUNDLE(
        exe,
        name='DesktopPet.app',
        icon=None,
        bundle_identifier='com.desktop.pet',
    )
else:
    # Windows: 单文件 exe
    exe = EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.datas,
        [],
        name='DesktopPet',
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=True,
        console=False,
        disable_windowed_traceback=False,
        icon=None,
    )

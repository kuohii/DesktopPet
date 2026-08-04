# -*- mode: python ; coding: utf-8 -*-
# PyInstaller 打包配置（Windows + macOS 通用，onedir 模式）
#   Windows: python -m PyInstaller pet.spec → dist/DesktopPet/DesktopPet.exe
#   macOS:   python -m PyInstaller pet.spec → dist/DesktopPet/DesktopPet.app
# onedir 模式：不用自解压，避开 onefile 的"解压失败"问题和杀软干扰

import sys

is_mac = sys.platform == "darwin"

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[('assets', 'assets'),    # 素材打进包内，运行时直接读取
           ('config.json', '.')],   # 默认配置打进包内
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

# onedir 标准写法：EXE 只含脚本+pyz，binaries/datas 由 COLLECT 收集
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='DesktopPet',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,              # 关闭 UPX，避免杀软误报
    console=False,
    disable_windowed_traceback=False,
    icon=None,
)

if is_mac:
    coll = COLLECT(
        exe,
        a.binaries,
        a.datas,
        strip=False,
        upx=False,
        name='DesktopPet',
    )
    app = BUNDLE(
        coll,
        name='DesktopPet.app',
        icon=None,
        bundle_identifier='com.desktop.pet',
    )
else:
    coll = COLLECT(
        exe,
        a.binaries,
        a.datas,
        strip=False,
        upx=False,
        name='DesktopPet',
    )

# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for FIELDVIEW.

Build on Windows after installing dependencies:
    pyinstaller fieldview.spec

The resulting executable is in dist/FieldView/.
This spec has not been executed in this repository; test the build on a real Windows machine.
"""
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None

a = Analysis(
    ['main.py'],
    pathex=['src'],
    binaries=[],
    datas=[],
    hiddenimports=[
        'fieldview',
        'fieldview.app',
        'fieldview.vision',
        'fieldview.overlay',
        'fieldview.config',
        'ultralytics',
        'cv2',
        'dxcam',
        'rapidocr_onnxruntime',
        'psutil',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='FieldView',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='FieldView',
)

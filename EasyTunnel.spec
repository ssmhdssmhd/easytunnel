# -*- mode: python ; coding: utf-8 -*-
"""
EasyTunnel PyInstaller 配置文件
使用方法: pyinstaller EasyTunnel.spec
"""

import os
import sys

block_cipher = None

project_root = os.path.abspath(os.path.dirname(SPEC))

a = Analysis(
    ['main.py'],
    pathex=[project_root],
    binaries=[],
    datas=[
        (os.path.join(project_root, 'README.md'), '.'),
        (os.path.join(project_root, 'CHANGELOG.md'), '.'),
        (os.path.join(project_root, 'USAGE.md'), '.'),
        (os.path.join(project_root, 'version.json'), '.'),
    ],
    hiddenimports=[
        'tkinter',
        'tkinter.ttk',
        'tkinter.messagebox',
        'tkinter.scrolledtext',
        'urllib.request',
        'urllib.parse',
        'urllib.error',
        'http.server',
        'socketserver',
        'socket',
        'threading',
        'select',
        'struct',
        'json',
        're',
        'time',
        'datetime',
        'logging',
        'webbrowser',
        'updater',
        'ip_monitor',
        'ddns_client',
        'cf_tunnel',
        'hmac',
        'hashlib',
        'base64',
        'platform',
        'subprocess',
        'tempfile',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'matplotlib',
        'numpy',
        'pandas',
        'scipy',
        'PIL',
        'PyQt5',
        'PyQt6',
        'PySide2',
        'PySide6',
        'wx',
        'django',
        'flask',
        'requests',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='EasyTunnel',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)

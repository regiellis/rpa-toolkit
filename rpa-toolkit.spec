# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec file for rpa-toolkit."""

block_cipher = None

a = Analysis(
    ['src/rpatool/cli.py'],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=[
        'rpatool',
        'rpatool.archive',
        'rpatool.rpyc',
        'rpatool.decompiler',
        'rpatool.decompiler.renpycompat',
        'rpatool.decompiler.magic',
        'rpatool.decompiler.util',
        'rpatool.decompiler.atldecompiler',
        'rpatool.decompiler.sl2decompiler',
        'rpatool.decompiler.testcasedecompiler',
        'rpatool.decompiler.astdump',
        'rpatool.decompiler.translate',
        'rpatool.deobfuscate',
        'typer',
        'rich',
        'click',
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
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='rpa-toolkit',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

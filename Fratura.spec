# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['OMNEA.py'],
    pathex=[],
    binaries=[],
    datas=[('cia_white.png', '.'), ('eye_white.png', '.'), ('Glitch - Sound Effect (HD).mp3', '.'), ('dados/usuarios.json', 'dados')],
    hiddenimports=['ficha_criacao'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='Fratura',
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
    icon=['eye.ico'],
)

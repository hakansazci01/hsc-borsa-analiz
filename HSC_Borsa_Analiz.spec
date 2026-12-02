# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['C:/Users/hakan/OneDrive/Desktop/al sat boto/desktop_launcher.py'],
    pathex=[],
    binaries=[],
    datas=[('C:/Users/hakan/OneDrive/Desktop/al sat boto/streamlit_app.py', '.'), ('C:/Users/hakan/OneDrive/Desktop/al sat boto/app_pages', 'app_pages'), ('C:/Users/hakan/OneDrive/Desktop/al sat boto/ui', 'ui'), ('C:/Users/hakan/OneDrive/Desktop/al sat boto/borsa_bot', 'borsa_bot'), ('C:/Users/hakan/OneDrive/Desktop/al sat boto/config.yaml', '.'), ('C:/Users/hakan/OneDrive/Desktop/al sat boto/KULLANIM_KILAVUZU.md', '.')],
    hiddenimports=['streamlit', 'pandas', 'numpy', 'yaml', 'plotly', 'segno'],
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
    name='HSC_Borsa_Analiz',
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
)

# -*- mode: python ; coding: utf-8 -*-
"""HSC Borsa Analiz — projeksiyon PyInstaller spec.

Repo `build_windows_exe.ps1` bu dosyayı yeniden kullanır; PyInstaller
CLI otomatik spec oluşturmasına izin verilmez.
"""
from PyInstaller.utils.hooks import collect_all, collect_submodules, copy_metadata

ROOT = r"C:\Users\hakan\OneDrive\Desktop\al sat boto"

_streamlit_datas, _streamlit_binaries, _streamlit_hidden = collect_all("streamlit")

datas = [
    (ROOT + r"\streamlit_app.py", "."),
    (ROOT + r"\app_pages", "app_pages"),
    (ROOT + r"\ui", "ui"),
    (ROOT + r"\borsa_bot", "borsa_bot"),
    (ROOT + r"\assets", "assets"),          # "/assets", "assets"
    (ROOT + r"\static", "static"),          # PWA + app static serving
    (ROOT + r"\.streamlit", ".streamlit"),
    (ROOT + r"\config.yaml", "."),
    (ROOT + r"\KULLANIM_KILAVUZU.md", "."),
] + _streamlit_datas

binaries = list(_streamlit_binaries)

hiddenimports = [
    "streamlit", "pandas", "numpy", "yaml", "plotly", "segno", "altair",
    "borsapy", "croniter", "dotenv", "jsonschema", "matplotlib", "psutil",
    "requests", "websocket", "yfinance",
] + list(_streamlit_hidden) + collect_submodules("streamlit")

# Paketleme/versiyon metadata
for _pkg in (
    "streamlit", "altair", "pandas", "numpy", "plotly", "yfinance",
    "borsapy", "croniter", "segno", "jsonschema", "psutil", "matplotlib",
    "requests", "websocket-client",
):
    try:
        datas += copy_metadata(_pkg)
    except Exception:
        pass

a = Analysis(
    [ROOT + r"\desktop_launcher.py"],
    pathex=[ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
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
    name="HSC_Borsa_Analiz",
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

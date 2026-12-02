"""::DEV74 — Windows EXE ana giriş dosyasını gömülü taşımalı."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_build_script_embeds_main_entry():
    script = (ROOT / "build_windows_exe.ps1").read_text(encoding="utf-8")
    assert "--add-data" in script
    assert "streamlit_app.py" in script
    assert "app_pages" in script
    assert "ui" in script


def test_launcher_resolves_bundled_entry():
    launcher = (ROOT / "desktop_launcher.py").read_text(encoding="utf-8")
    assert 'resource_path("streamlit_app.py")' in launcher
    assert "--server.port" in launcher

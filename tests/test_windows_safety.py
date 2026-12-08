"""Meta ::DEV64 / F0 — Windows güvenlik şeridi: metin TEK DOĞRULUK MOTORUNDAN."""
from __future__ import annotations

import py_compile
from pathlib import Path

import ui.truth_engine as te
from ui import windows_safety

ROOT = Path(__file__).resolve().parent.parent
PAGES = sorted((ROOT / "app_pages").glob("*.py"))


def test_safety_strip_only_on_main_entry():
    """::DEV83 — kullanıcı talebi: şerit yalnızca ana sayfada görünür."""
    assert len(PAGES) >= 25
    for p in PAGES:
        text = p.read_text(encoding="utf-8")
        assert "windows_safety" not in text, f"{p.name}: şerit hâlâ var"
        assert "_safety()" not in text, f"{p.name}: çağrı hâlâ var"
    main = (ROOT / "streamlit_app.py").read_text(encoding="utf-8")
    assert "windows_safety" in main and "_safety()" in main


def test_all_pages_compile():
    for p in PAGES:
        py_compile.compile(str(p), doraise=True)


def test_text_contract_paper_mode(monkeypatch):
    """PAPER modunda şerit eski sabit metniyle aynı kontratı korur."""
    monkeypatch.setattr(te, "snapshot", lambda: {
        "mode": "PAPER", "paper_only": True, "edge_go": False,
        "remaining_orders": 0, "remaining_try": 0.0,
        "expires_at": "—", "kill_reason": "",
        "reasons": [], "active_users": [], "user": "",
        "code_version": "test", "generated_at": "2026-12-04T00:00:00"})
    text = te.banner_text()
    assert "PAPER-ONLY" in text
    assert "GERÇEK ALIM-SATIM EMRİ GÖNDERİLMEZ" in text
    assert "NO-GO" in text
    # Arayüz bileşeni aynı motoru kullanmalı (sabit TEXT yok artık).
    src = windows_safety.__file__ and Path(windows_safety.__file__).read_text(
        encoding="utf-8")
    assert "truth_engine" in src
    assert "TEXT =" not in src


def test_consent_mode_no_false_paper_claim(monkeypatch):
    """F0 — mod AÇIKKEN 'gerçek emir yok' ifadesi şeritten kalkar."""
    monkeypatch.setattr(te, "snapshot", lambda: {
        "mode": "LIVE_CONSENT_AUTO", "paper_only": False, "edge_go": False,
        "remaining_orders": 3, "remaining_try": 250.0,
        "expires_at": "06.12 13:00", "kill_reason": "",
        "reasons": ["kullanıcı onayı: u"], "active_users": ["u"],
        "user": "u", "code_version": "test",
        "generated_at": "2026-12-04T00:00:00"})
    text = te.banner_text()
    assert "ONAYLI GERÇEK MOD AÇIK" in text
    assert "GERÇEK ALIM-SATIM EMRİ GÖNDERİLMEZ" not in text

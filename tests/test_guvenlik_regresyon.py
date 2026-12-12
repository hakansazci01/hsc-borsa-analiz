"""Güvenlik değişmezleri regresyon testi.

Bu testler daha önce bulunup düzeltilen gerçek açıkların sessizce geri
gelmemesini sağlar. Kaynak metnini denetler; çalışma zamanı ayarlarını
değiştirmez.
"""
from __future__ import annotations

import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _oku(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8", errors="replace")


def test_bnb_arka_plan_onay_uretemez():
    t = _oku("ui/bnb_try_donusum.py")
    assert "_insan_oturumu()" in t
    assert "İnsan oturumu yok" in t


def test_guard_token_yoksa_fail_closed():
    t = _oku("ui/order_gate.py")
    assert "ONAY TOKENI YOK (fail-closed)" in t
    assert 'config["allow_real_orders"] is True' in t


def test_cors_joker_degil():
    t = _oku("backend/app/core/config.py")
    assert '["*"]' not in t


def test_cors_etkin_ayar_joker_degil():
    """Gerçekten yürürlükteki ayar: YAML joker yazarsa test kırılır."""
    from backend.app.core.config import settings

    assert "*" not in settings.server.cors_origins
    y = _oku("backend/config.yaml")
    assert 'cors_origins: ["*"]' not in y


def test_cors_yabanci_origin_yansitilmaz():
    """Kötü bir site kendi origin'ini geri alamamalı (credentials=True)."""
    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        r = c.options("/portfolio", headers={
            "Origin": "http://kotu-site.example",
            "Access-Control-Request-Method": "GET"})
        iyi = c.options("/portfolio", headers={
            "Origin": "http://127.0.0.1:8501",
            "Access-Control-Request-Method": "GET"})
    assert r.headers.get("access-control-allow-origin") != \
        "http://kotu-site.example"
    assert iyi.headers.get("access-control-allow-origin") == \
        "http://127.0.0.1:8501"


def test_log_rotation_jsonl_de_denetler():
    t = _oku("ui/log_rotation.py")
    assert 'adir.glob("*.jsonl")' in t


def test_ws_uzak_erisim_kimligi():
    t = _oku("backend/app/main.py")
    assert "_ws_kimlik" in t
    assert "x-forwarded-for" in t.lower()


def test_defter_zinciri_dogrulanabilir():
    t = _oku("ui/olasilik_motor.py")
    assert "def zincir_dogrula()" in t
    assert '"zincir": zincir_dogrula()' in t


def test_users_gitignore():
    t = _oku(".gitignore")
    assert "users/" in t


def test_runtime_kodunda_shell_true_yok():
    import re

    kotu: list[str] = []
    for p in list((ROOT / "ui").glob("*.py")) + list(
            (ROOT / "backend").rglob("*.py")):
        if re.search(r"shell\s*=\s*True",
                     p.read_text(encoding="utf-8", errors="replace")):
            kotu.append(str(p.relative_to(ROOT)))
    assert kotu == []

"""Güvenlik eşikleri — ölçüm ve fail-closed davranışı.

Eşikler gerçek dosyalardan ölçülür; testler hiçbir dosyayı değiştirmez.
Karar (NO-GO) ve emir kuralları bu modülle değişmez.
"""
from __future__ import annotations

import pathlib

from ui import guvenlik_esikleri as gve

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_dokuz_esik_olculur():
    a = gve.audit()
    assert a["toplam"] == len(gve.ESIK_ADLARI) == 9
    assert [s["ad"] for s in a["esikler"]] == list(gve.ESIK_ADLARI)


def test_gercek_depoda_tum_esikler_gecer():
    a = gve.audit()
    eksik = [s for s in a["esikler"] if not s["gecer"]]
    assert eksik == []
    assert a["skor"] == 100.0
    assert a["gecen"] == a["toplam"]


def test_karar_ve_emir_degismez():
    a = gve.audit()
    assert a["go"] is False
    assert a["live_allowed"] is False
    assert a["verdict"] == "NO-GO"


def test_gercek_emir_aciksa_esik_duser_ve_go_yok(monkeypatch):
    def sahte(rel: str) -> str:
        if rel == "config.yaml":
            return "security:\n  allow_real_orders: true\n  live: true\n"
        return (ROOT / rel).read_text(encoding="utf-8", errors="replace")

    monkeypatch.setattr(gve, "_oku", sahte)
    a = gve.audit()
    assert a["skor"] < 100.0
    assert "gercek_emir_kapali" in a["eksik"]
    assert "canli_bayrak_kapali" in a["eksik"]
    # eşik düşse bile GO/emir izni üretilmez
    assert a["go"] is False
    assert a["live_allowed"] is False
    assert a["verdict"] == "İNCELENECEK"


def test_config_okunamazsa_guvensiz_sayilir(monkeypatch):
    monkeypatch.setattr(gve, "_config", lambda: {})
    a = gve.audit()
    assert "gercek_emir_kapali" in a["eksik"]


def test_ozet_skoru_ve_eksigi_yazar(monkeypatch):
    monkeypatch.setattr(gve, "_config", lambda: {})
    metin = gve.ozet()
    assert "Güvenlik eşikleri %" in metin
    assert "eksik:" in metin


def test_uzak_uclarda_dokuman_kapali():
    metin = (ROOT / "backend/app/main.py").read_text(
        encoding="utf-8", errors="replace")
    assert gve._serbest_uclar()
    for yol in ('"/docs"', '"/openapi.json"', '"/redoc"'):
        assert yol not in gve._serbest_uclar()


def test_kurulum_sayfasinda_csp_var():
    metin = (ROOT / "backend/app/main.py").read_text(
        encoding="utf-8", errors="replace")
    assert "Content-Security-Policy" in metin
    assert "frame-ancestors 'none'" in metin


def test_modul_dosyaya_yazmaz():
    metin = (ROOT / "ui/guvenlik_esikleri.py").read_text(
        encoding="utf-8", errors="replace")
    for yasak in ("write_text", "open(", "os.replace", "mkstemp"):
        assert yasak not in metin

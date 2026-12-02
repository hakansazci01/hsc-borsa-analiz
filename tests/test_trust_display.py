"""Güven gösterimi testleri — N/A, gecikme, bağlantı rozeti. Canlı YOK."""
from __future__ import annotations

from ui import trust_display as td


def test_missing_never_zero():
    assert td.format_value(None) == "N/A"
    assert td.format_value(float("nan")) == "N/A"
    assert td.format_value("x") == "N/A"
    assert td.format_value(12.5, " ₺") == "12.50 ₺"
    assert td.format_value(0) == "0.00"  # gerçek sıfır korunur


def test_freshness_and_market_status():
    assert "TAZE" in td.freshness_label(5, market_status="SEANS AÇIK")
    assert "GECİKMELİ" in td.freshness_label(20)
    assert "BAYAT" in td.freshness_label(40)
    assert td.freshness_label(None) == "N/A · veri yok"


def test_device_badge_identity():
    m = td.device_badge("MOBİL", controlling="MASAÜSTÜ")
    assert "MOBİL" in m and "MASAÜSTÜ" in m and "kontrol" in m
    d = td.device_badge("masaustu")
    assert "MASAÜSTÜ" in d and "karşı: MOBİL" in d


def test_connection_badge_fail_closed():
    assert td.connection_badge(connected=True).startswith("🟢")
    assert "KOPTU" in td.connection_badge(connected=False)
    assert "salt okunur" in td.connection_badge(connected=True, reconnecting=True)
    assert "fallback polling" in td.connection_badge(
        connected=False, fallback_polling=True)
    assert td.audit()["verdict"] == "NO-GO"

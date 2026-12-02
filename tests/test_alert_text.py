# -*- coding: utf-8 -*-
"""::DEV112 — alarm metinleri kullanıcıya sade Türkçe, teknik veri denetimde."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_message_is_plain_turkish():
    from ui import alert_text as at

    above = at.message({"symbol": "BTC_TRY", "direction": "above",
                        "threshold": 100})
    below = at.message({"symbol": "ETH_TRY", "direction": "below",
                        "threshold": 10.5})
    assert "Bitcoin fiyatı 100 ₺ üstüne çıktı" in above
    assert "Ethereum fiyatı 10,5 ₺ altına indi" in below
    assert "above" not in above and "below" not in below
    assert "işlem yok" in above and "haber bildirimi" in below
    fired = at.message({"symbol": "BTC_TRY", "direction": "above",
                        "threshold": 100, "fired_price": 101.5})
    assert "gerçekleşen: 101,5 ₺" in fired
    huge = at.message({"symbol": "BTC_TRY", "direction": "above",
                       "threshold": 100, "fired_price": 3117933.0})
    assert "3.117.933 ₺" in huge and "e+" not in huge  # ::DEV142
    stock = at.message({"symbol": "THYAO.IS", "direction": "above",
                        "threshold": 300, "fired_price": 311.5})
    assert "günlük kapanış" in stock  # ::DEV157 şeffaf gecikme
    assert "günlük kapanış" not in huge  # kripto anlık kaynak


def test_table_has_turkish_columns():
    from ui import alert_text as at

    rows = at.table([
        {"symbol": "BTC_TRY", "direction": "above", "threshold": 100,
         "triggered": True, "fired_at": "2026-11-27T04:00:00",
         "fired_price": 101.5},
        {"symbol": "SOL_TRY", "direction": "below", "threshold": 5,
         "triggered": False, "created": "2026-11-27T03:00:00"},
    ])
    assert list(rows[0]) == ["Varlık", "Koşul", "Eşik", "Durum",
                             "Gerçekleşen fiyat", "Tarih"]
    assert rows[0]["Gerçekleşen fiyat"] == 101.5
    assert rows[0]["Varlık"] == "Bitcoin" and rows[0]["Durum"] == "Gerçekleşti"
    assert rows[1]["Durum"] == "Bekliyor" and rows[1]["Varlık"] == "Solana"
    assert not any(k in rows[0] for k in ("symbol", "direction", "triggered"))


def test_wiring():
    entry = (ROOT / "streamlit_app.py").read_text(encoding="utf-8")
    assert "_at.message(_a)" in entry
    panel = (ROOT / "app_pages" / "ana_panel.py").read_text(encoding="utf-8")
    assert "alert_text.table(" in panel
    assert "alert_text.message(" in panel

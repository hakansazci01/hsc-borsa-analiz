"""Quote para birimi soyutlaması testleri (ağ yok)."""
from __future__ import annotations

import pytest

from ui import quote_currency as qc


def test_ayristir_bicimleri():
    a = qc.ayristir("BTC_TRY")
    assert a["base"] == "BTC" and a["quote"] == "TRY"
    assert a["kanonik"] == "BTC/TRY" and a["borsa"] == "binance_tr"
    b = qc.ayristir("btc/usdt")
    assert b["kanonik"] == "BTC/USDT" and b["borsa"] == "binance_global"
    assert qc.ayristir("ETHFDUSD")["quote"] == "FDUSD"
    assert qc.ayristir("SOLUSDC")["quote"] == "USDC"
    # uzun sonek önce: USDT, TRY'den önce gelmeli
    assert qc.ayristir("XRPUSDT")["quote"] == "USDT"


def test_ayristir_bilinmeyen():
    a = qc.ayristir("XYZ")
    assert a["quote"] == "" and a["kanonik"] == "XYZ" and a["borsa"] == ""
    assert qc.ayristir("")["kanonik"] == ""
    assert qc.ayristir(None)["base"] == ""


def test_cevir_usdtry():
    r = qc.cevir(100, "USDT", "TRY", usdtry=50.0)
    assert r["ok"] is True and r["miktar"] == pytest.approx(5000.0)
    ters = qc.cevir(5000, "TRY", "USDT", usdtry=50.0)
    assert ters["ok"] is True and ters["miktar"] == pytest.approx(100.0)


def test_cevir_sinirlari():
    assert qc.cevir(7, "TRY", "TRY")["miktar"] == 7
    assert qc.cevir(10, "USDT", "TRY")["reason"] == "kur_yok"
    assert qc.cevir(10, "USDT", "USDC", usdtry=50)["ok"] is False
    assert qc.cevir("x", "USDT", "TRY", usdtry=50)["ok"] is False


def test_borsa_sembolu():
    assert qc.borsa_sembolu("btc/try", "binance_tr") == "BTC_TRY"
    assert qc.borsa_sembolu("BTCUSDT", "binance_global") == "BTCUSDT"
    assert qc.borsa_sembolu("BTC_TRY", "binance_global") == ""  # TRY globalde yok
    assert qc.borsa_sembolu("BTCUSDT", "binance_tr") == ""     # USDT TR'de yok
    assert qc.borsa_sembolu("XYZ", "binance_global") == ""


def test_usdtry_gercek_kaynak(monkeypatch):
    from ui import bnb_public_data

    monkeypatch.setattr(bnb_public_data, "usdtry", lambda: 42.5)
    assert qc.usdtry_kaynaktan() == 42.5
    monkeypatch.setattr(bnb_public_data, "usdtry", lambda: 0)
    assert qc.usdtry_kaynaktan() is None

    def patla():
        raise OSError("ağ yok")

    monkeypatch.setattr(bnb_public_data, "usdtry", patla)
    assert qc.usdtry_kaynaktan() is None


def test_goster_ve_analiz():
    assert qc.goster("btc_try") == "BTC/TRY"
    assert qc.goster("") == "?"
    a = qc.analiz()
    assert a["live_allowed"] is False and a["canli_emir"] is False
    assert a["verdict"] == "NO-GO"

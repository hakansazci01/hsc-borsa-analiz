"""Anlık veri ekolayzırı — gerçek kaynak, uydurma yok."""

from __future__ import annotations

import pytest

from ui import equalizer as eq


def _kaynaklar(**over):
    temel = {
        "btc_rsi": lambda: 5.0,
        "eth_rsi": lambda: 55.0,
        "kanit": lambda: 0.11,
        "kapi": lambda: False,
        "paper": lambda: -322.0,
        "maker": lambda: (9, 10),
        "telegram": lambda: 20.0,
        "risk": lambda: False,
        "motor": lambda: 30.0,
        "pozisyon": lambda: 2,
    }
    temel.update(over)
    return temel


def test_gercek_veri_barlari_ve_durumlar():
    rows = eq.satirlar(_kaynaklar())
    k = {r["ad"]: r for r in rows}
    assert len(rows) == 10
    assert k["BTC RSI2"]["durum"] == "iyi" and k["BTC RSI2"]["oran"] == pytest.approx(0.05)
    assert k["BTC RSI2"]["esikler"] == [0.10, 0.70]
    assert k["ETH RSI2"]["durum"] == "orta"
    assert k["Kanıt"]["deger"] == "%11"
    assert k["Kapı"]["deger"] == "KAPALI" and k["Kapı"]["durum"] == "orta"
    assert k["Kâğıt net"]["durum"] == "kotu" and k["Kâğıt net"]["oran"] == 0.0
    assert k["Maker dolum"]["oran"] == pytest.approx(0.9)
    assert k["Telegram"]["durum"] == "iyi"
    assert k["Risk freni"]["durum"] == "iyi"
    assert k["Motor nabız"]["durum"] == "iyi"
    assert k["Açık pozisyon"]["deger"] == "2"
    assert all(r["aciklama"] for r in rows)  # her bar ne işe yaradığını söyler


def test_risk_ihlali_kirmizi():
    rows = eq.satirlar(_kaynaklar(risk=lambda: True))
    r = {x["ad"]: x for x in rows}["Risk freni"]
    assert r["durum"] == "kotu" and r["deger"] == "İHLAL" and r["oran"] == 0.0


def test_hata_fail_closed_ve_digerleri_devam():
    def patla():
        raise RuntimeError("ag yok")

    rows = eq.satirlar(_kaynaklar(btc_rsi=patla))
    assert len(rows) == 10
    btc = rows[0]
    assert btc["deger"] == "okunamadı" and btc["durum"] == "kotu" and btc["oran"] == 0.0
    assert rows[1]["ad"] == "ETH RSI2"  # diğerleri devam eder


def test_render_html_kacis_ve_yapi():
    rows = eq.satirlar(_kaynaklar())
    rows[0]["ad"] = '<script>alert(1)</script>'
    out = eq.render_html(rows)
    assert "<script>alert(1)</script>" not in out
    assert "&lt;script&gt;" in out
    assert out.count('class="hsc-eq-col"') == 10
    assert "hsc-eq-bar iyi" in out and "hsc-eq-bar kotu" in out
    assert out.count('style="height:') == 10  # her bar için bir yükseklik
    # hedef eşik çizgileri: RSI×2 ikişer, diğer 8 birer = 12
    assert out.count('class="hsc-eq-esik"') == 12
    assert "title=" in out  # üzerine gelince açıklama
    # her çubukta doluluk yüzdesi de yazılı
    assert out.count('class="hsc-eq-yuzde"') == 10
    assert ">%5<" in out  # BTC RSI2 oran 0,05 → %5


def test_canli_ekolayzer_calisir():
    rows = eq.satirlar()
    assert len(rows) == 10
    assert all({"ad", "deger", "oran", "durum", "aciklama", "esikler"} <= set(r)
               for r in rows)
    assert all(0.0 <= r["oran"] <= 1.0 for r in rows)

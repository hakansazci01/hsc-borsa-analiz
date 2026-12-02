# -*- coding: utf-8 -*-
"""::DEV — istatistiksel kâr olasılığı: dip dönüşü / momentum, look-ahead yok."""
from __future__ import annotations

import math
from pathlib import Path

from ui import statistiksel_edge as se


def _seri(low_then_up: bool = True) -> list[list]:
    # 120 kapalı mum; ilk yarı düşüş, ikinci yarı yükseliş.
    out = []
    ts = 1_700_000_000_000
    for i in range(120):
        px = 100 - i * 0.5 if (low_then_up and i < 60) else 70 + (i - 60) * 1.0
        out.append([ts + i * 3_600_000, px, px * 1.01, px * 0.99, px,
                    100.0, ts + (i + 1) * 3_600_000 - 1])
    return out


def test_istatistik_ve_look_ahead(monkeypatch):
    monkeypatch.setattr(se.bnb_public_data, "usdtry", lambda: 50.0)
    monkeypatch.setattr(se.public_klines, "fetch", lambda *a, **k: _seri())
    monkeypatch.setattr(se.fee_guard, "live_fees", lambda: {
        "ok": True, "maker_pct": 0.001, "taker_pct": 0.002})
    r = se.analiz("XRPUSDT")
    assert r["izin"] is True
    assert r["dip_olay"] >= se.MIN_EVENTS
    # Son 6 mum ileri getiri hesabına girmez: olay sayısı <= n-14-6.
    assert r["dip_olay"] <= 120 - 14 - se.FORWARD_BARS


def test_veri_yoksa_fail_closed(monkeypatch):
    monkeypatch.setattr(se.bnb_public_data, "usdtry", lambda: 50.0)
    monkeypatch.setattr(se.public_klines, "fetch", lambda *a, **k: [])
    r = se.analiz("XRPUSDT")
    assert r["izin"] is False and "yetersiz" in r["neden"]


def test_momentum_p_degeri_kendi_olaylarindan(monkeypatch):
    # ::DEV — dip istatistiği negatif, momentum pozitif. Eski kod momentum
    # kararında dip p-değerini kullanır ve coin'i haksız red ederdi.
    monkeypatch.setattr(se.bnb_public_data, "usdtry", lambda: 50.0)
    monkeypatch.setattr(se.fee_guard, "live_fees", lambda: {
        "ok": True, "maker_pct": 0.001, "taker_pct": 0.002})
    monkeypatch.setattr(se, "_z", lambda v, i, n=20: -2.0)  # her mum 'dip'
    vals = [100 - i * 0.2 for i in range(120)] + [76 + i * 1.5 for i in range(80)]
    ts = 1_700_000_000_000

    def _seri(*a, **k):
        return [[ts + i * 3_600_000, v, v * 1.01, v * 0.99, v, 100.0,
                 ts + (i + 1) * 3_600_000 - 1] for i, v in enumerate(vals)]

    monkeypatch.setattr(se.public_klines, "fetch", _seri)
    r = se.analiz("XRPUSDT")
    assert r["dip_olay"] > 0 and r["dip_ort_pct"] < 0   # dip kanıtı yok
    assert r["mom_olay"] >= se.MIN_EVENTS and r["mom_ort_pct"] > 0
    assert r["tur"] == "momentum" and r["izin"] is True
    assert r["p_value"] < 0.05   # dip p'si kullanılsaydı ~1.0 çıkardı


def test_dip_edge_sadece_gercek_dipte_izin_verir(monkeypatch):
    # ::DEV — geçmiş dip istatistiği iyi olsa bile şu an dip değilse dip
    # dönüşü izni verilmemeli (edge uygulanmadan alım yapılıyordu).
    monkeypatch.setattr(se.bnb_public_data, "usdtry", lambda: 50.0)
    monkeypatch.setattr(se.fee_guard, "live_fees", lambda: {
        "ok": True, "maker_pct": 0.001, "taker_pct": 0.002})
    # Son bar yükselişte → RSI yüksek, z pozitif; momentum kapalı tutulur.
    vals = [100 - i * 0.3 for i in range(60)] + [82 + i * 0.01 for i in range(60)]
    ts = 1_700_000_000_000

    def _seri(*a, **k):
        return [[ts + i * 3_600_000, v, v * 1.01, v * 0.99, v, 100.0,
                 ts + (i + 1) * 3_600_000 - 1] for i, v in enumerate(vals)]

    monkeypatch.setattr(se.public_klines, "fetch", _seri)
    r = se.analiz("XRPUSDT")
    assert r["dip_sinyal"] is False
    assert r["tur"] != "dip_donusu"


def test_bar_bazli_purge_embargo():
    # ::DEV — 9 olayın ilk 6'sı eğitim; son eğitim olayı idx=20, getiri
    # penceresi 20..26. Bu aralıktaki idx=24 teste girmemeli; 28 ve 32 temiz.
    olaylar = [(i, 1.0) for i in (2, 5, 10, 14, 16, 20, 24, 28, 32)]
    r = se._istatistik(olaylar, embargo=6)
    assert r["n"] == 9 and r["egitim_n"] == 6
    assert r["test_n"] == 2                     # 24 purged
    assert r["test_ort"] == 1.0


def test_motor_baglantisi():
    root = Path(__file__).resolve().parent.parent
    m = (root / "ui" / "olasilik_motor.py").read_text(encoding="utf-8")
    assert "statistiksel_edge as _se" in m and "_se.analiz(" in m
    assert "_edge_tur" in m and "_stat.get(\"izin\")" in m

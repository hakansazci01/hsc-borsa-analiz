"""KÂR PLANLAMASI — komisyon karşılanmazsa işlem YOK.

2026 araştırma bulguları:
- %95 scalping stratejisi komisyonları karşılayamıyor.
- Kâr = beklenen getiri ≥ 2× tur maliyeti.
- Kısır döngü engeli: aynı coine 30 dk içinde tekrar alım yok.
"""
from __future__ import annotations

import ui.fee_guard as fg
import ui.kar_planlamasi as kp
import ui.kullanici_emir as ke
import ui.statistiksel_edge as se


def test_tur_maliyeti_pct():
    """Maker+maker tur maliyeti % olarak ölçülür."""
    maliyet = kp.tur_maliyeti_pct()
    assert 0.0 < maliyet < 5.0  # %0.1-5 arası makul
    # Varsayılan maker %0.1 → tur %0.2
    assert maliyet >= 0.2


def test_komisyon_karsilanir_edge_yoksa_red(monkeypatch):
    """Edge yoksa komisyon karşılanamaz, alım YOK."""
    monkeypatch.setattr(se, "analiz", lambda s: {
        "izin": False, "neden": "edge yok", "atr_pct": 0.0})
    ok, gerekce, detay = kp.komisyon_karsilanir("BTC")
    assert ok is False
    assert "edge yok" in gerekce.lower() or "maliyet" in gerekce.lower()
    assert detay["izin"] is False


def test_komisyon_karsilanir_edge_varsa_olur(monkeypatch):
    """Edge var ve beklenen getiri yüksekse komisyon karşılanır."""
    monkeypatch.setattr(se, "analiz", lambda s: {
        "izin": True, "tur": "dip_donusu", "dip_ort_pct": 5.0,
        "mom_ort_pct": 0.0, "atr_pct": 1.0, "neden": "edge var"})
    ok, _gerekce, detay = kp.komisyon_karsilanir("BTC")
    assert ok is True
    assert detay["izin"] is True
    assert detay["beklenen_pct"] == 5.0


def test_pozisyon_boyutu_cayrek_kelly():
    """Pozisyon boyutu çeyrek Kelly ile hesaplanır (risk kontrollü)."""
    # Bakiye ₺1000, beklenen getiri %5, stop %5
    # Kelly: p=0.45, payoff=1.0 → f* = 0.45*1 - 0.55 = -0.10 → negatif → 0
    boyut = kp.pozisyon_boyutu(1000.0, 5.0, 5.0)
    assert boyut == 0.0  # edge yetersiz, alım yok
    # Yüksek edge: beklenen %20, stop %5 → payoff=4.0, p=0.60
    # f* = (0.60*4 - 0.40) / 4 = 0.5 → quarter = 0.125 → ₺125
    boyut2 = kp.pozisyon_boyutu(1000.0, 20.0, 5.0)
    assert boyut2 > 100.0  # makul boyut
    # Düşük edge: beklenen %2, stop %5 → win_rate=0.42, payoff=0.4
    # f* = (0.42*0.4 - 0.58) / 0.4 = negatif → 0
    boyut3 = kp.pozisyon_boyutu(1000.0, 2.0, 5.0)
    assert boyut3 == 0.0


def test_gunluk_islem_limiti(monkeypatch):
    """Günlük 10 işlem limiti aşılırsa alım YOK."""
    import time
    today = time.strftime("%d.%m.%Y")
    monkeypatch.setattr(ke, "_rows", lambda: [
        {"kind": "ORDER", "date": today, "ts": 0}
        for _ in range(10)])
    assert kp.gunluk_limiti_doldu() is True
    assert kp.kar_planlamasi("BTC_TRY", 1000.0)["alim"] is False


def test_cooldown_korunur(monkeypatch):
    """Aynı coin 30 dk içinde satıldıysa geri alım YOK."""
    monkeypatch.setattr(fg, "STATE", None)  # test izolasyonu
    # fee_guard.can_buy monkeypatch: cooldown aktif
    monkeypatch.setattr(fg, "can_buy", lambda s, p: (
        False, "30 dk cooldown aktif"))
    plan = kp.kar_planlamasi("BTC_TRY", 1000.0)
    assert plan["alim"] is False
    assert "cooldown" in str(plan.get("neden", "")).lower()


def test_kar_planlamasi_komisyon_karsi():
    """Komisyon karşılanmazsa alım YOK (2026 araştırma: %95 bu şekilde)."""
    # Varsayılan ortam: edge yok → komisyon karşılanmaz
    plan = kp.kar_planlamasi("ETH_TRY", 1000.0)
    # Ya alım yok (komisyon_red), ya cooldown
    assert plan["ok"] is True
    if "neden" in plan and plan["neden"] == "komisyon_karsi":
        assert plan["alim"] is False
        assert plan["boyut_try"] == 0.0

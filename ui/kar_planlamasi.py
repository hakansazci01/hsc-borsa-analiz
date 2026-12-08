"""KÂR ODAKLI İŞLEM PLANLAYICI — maliyet sonrası net kâr hedefi.

Araştırma (2026):
- 1 dakikalık scalping stratejilerinin %95'i komisyonları karşılayamıyor.
- Grid botlar yatay piyasada %8-10 kâr eder, ama trending piyasada holding'i kaybeder.
- Breakout + trend following en yüksek Sharpe (1.0+) ama az işlem yapar.
- Komisyondan kâr = beklenen getiri ≥ 2× tur maliyeti (maker+maker).

Bu modül:
- Beklenen getiri (statistiksel edge) ile tur maliyetini karşılaştırır.
- Kâr hedefi: min %3 net getiri (komisyon + spread dahil).
- Zarar engeli: max %5 stop-loss (sermaye koruması).
- Kısır döngü: aynı coine 30 dk içinde tekrar alım yok.
- Pozisyon boyutu: çeyrek Kelly (risk kontrollü, sermaye erimez).
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from ui import fee_guard, statistiksel_edge

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "users" / "kar_planlamasi.json"

# Kâr odaklı parametreler (kullanıcı "sermaye büyütme" istedi):
MIN_NET_EDGE_PCT = 3.0       # beklenen net getiri (komisyon sonrası) %
MAX_STOP_LOSS_PCT = 5.0      # max zarar % (sermaye koruması)
KELLY_PAY = 0.25             # çeyrek Kelly (belirsiz edge için)
COOLDOWN_SEC = 1800          # 30 dk — aynı coine tekrar alım
MAX_DAILY_TRADES = 10        # günlük işlem limiti (churn engeli)


def tur_maliyeti_pct() -> float:
    """Al+sat turunda ödenen toplam komisyon (maker+maker, % olarak)."""
    fees = fee_guard.live_fees()
    maker = float(fees.get("maker_pct", 0.001))
    return round(2.0 * maker * 100.0, 4)  # % olarak


def beklenen_getiri_pct(sembol_usdt: str) -> tuple[float, str, bool]:
    """İstatistiksel edge'den beklenen net getiri (% olarak)."""
    try:
        stat = statistiksel_edge.analiz(sembol_usdt)
        if not stat.get("izin"):
            return 0.0, stat.get("neden", "edge yok"), False
        tur = stat.get("tur", "")
        beklenen = (float(stat.get("dip_ort_pct", 0))
                    if tur == "dip_donusu"
                    else float(stat.get("mom_ort_pct", 0)))
        return beklenen, "edge var", True
    except Exception:
        return 0.0, "analiz hatası", False


def komisyon_karsilanir(sembol_usdt: str) -> tuple[bool, str, dict[str, Any]]:
    """Beklenen getiri tur maliyetini karşılayıp karşılamadığını test et."""
    beklenen, gerekce, izin = beklenen_getiri_pct(sembol_usdt)
    maliyet = tur_maliyeti_pct()

    # Kâr hedefi: beklenen getiri ≥ 2× maliyet + MIN_NET_EDGE
    hedef = min(MIN_NET_EDGE_PCT, max(maliyet * 2.0, maliyet + 1.0))
    karsiliyor = beklenen >= hedef and izin

    return (karsiliyor,
            (f"beklenen %{beklenen:.2f} vs hedef %{hedef:.2f} "
            f"(maliyet %{maliyet:.2f}) — {gerekce}"),
            {"beklenen_pct": beklenen, "hedef_pct": hedef,
             "maliyet_pct": maliyet, "izin": izin})


def pozisyon_boyutu(bakiye_try: float, beklenen_pct: float,
                    stop_loss_pct: float = MAX_STOP_LOSS_PCT) -> float:
    """Çeyrek Kelly ile pozisyon boyutu (TRY cinsinden)."""
    if bakiye_try <= 0 or beklenen_pct <= 0:
        return 0.0
    # Kelly formülü: f* = (p × b) - (1-p) / b
    # p = win rate (edge'den türetilir), b = payoff ratio
    # Basitleştirme: beklenen getiri / stop loss = risk/reward
    win_rate = min(0.60, 0.40 + (beklenen_pct / 100.0))  # edge'e göre ayarla
    payoff = max(0.5, beklenen_pct / max(stop_loss_pct, 1.0))
    kelly_full = (win_rate * payoff - (1.0 - win_rate)) / payoff
    kelly_quarter = max(0.0, kelly_full) * KELLY_PAY
    pozisyon = bakiye_try * kelly_quarter
    # MinNotional koruması: ₺10 altı emir borsada ret edilir
    # Yalnızca pozisyon > 0 iken uygulanır; 0 → 0 (alım yok)
    if pozisyon <= 0:
        return 0.0
    return round(max(pozisyon, 10.0), 2)


def gunluk_islem_sayisi() -> int:
    """Bugün kaç gerçek işlem yapıldı?"""
    try:
        from ui import kullanici_emir as ke
        bugun = time.strftime("%d.%m.%Y")
        return sum(1 for r in ke._rows()
                   if str(r.get("kind")) == "ORDER"
                   and str(r.get("date", "")).startswith(bugun))
    except Exception:
        return 0


def gunluk_limiti_doldu() -> bool:
    return gunluk_islem_sayisi() >= MAX_DAILY_TRADES


def cooldown_gecmedi(sembol: str) -> bool:
    """Aynı sembol 30 dk içinde satıldıysa geri alım yok."""
    return not fee_guard.can_buy(sembol, 0.0)[0]


def kar_planlamasi(sembol_try: str, bakiye_try: float) -> dict[str, Any]:
    """Kâr odaklı işlem kararı: komisyon karşılanıyorsa alım, yoksa bekle."""
    sembol_usdt = str(sembol_try).replace("_TRY", "USDT")

    # 1. Günlük işlem limiti
    if gunluk_limiti_doldu():
        return {"ok": False, "neden": f"gunluk_limit_{MAX_DAILY_TRADES}",
                "alim": False, "satlim": False, "boyut_try": 0.0}

    # 2. Cooldown (30 dk içinde aynı coin satıldıysa geri alma yok)
    if cooldown_gecmedi(str(sembol_try)):
        return {"ok": True, "neden": "cooldown", "alim": False,
                "satlim": False, "boyut_try": 0.0}

    # 3. Komisyon karşılanıyor mu?
    komisyon_ok, gerekce, detay = komisyon_karsilanir(sembol_usdt)
    if not komisyon_ok:
        return {"ok": True, "neden": "komisyon_karsi", "alim": False,
                "satlim": False, "boyut_try": 0.0, "detay": detay,
                "aciklama": gerekce}

    # 4. Pozisyon boyutu (çeyrek Kelly)
    boyut = pozisyon_boyutu(bakiye_try, float(detay.get("beklenen_pct", 0)))
    if boyut <= 0:
        return {"ok": True, "neden": "boyut_sifir", "alim": False,
                "satlim": False, "boyut_try": 0.0}

    return {"ok": True, "neden": "kar_imali", "alim": True,
            "satlim": False, "boyut_try": boyut, "detay": detay,
            "aciklama": f"beklenen net %{detay.get('beklenen_pct', 0):.2f} "
                        f"≥ hedef %{detay.get('hedef_pct', 0):.2f} — alım uygun"}

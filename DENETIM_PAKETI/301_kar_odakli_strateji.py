"""KÂR ODAKLI TAKTİK — kullanıcının stratejisi, tek kaynak, denetlenebilir.

"Sabit yere kalmayalım; piyasada olup akıllı kâr ettirecek coinleri
değerlendirelim. Komisyon ve zarar işleriyle uğraşmayalım. Kârı alalım;
sıkıntı varsa çıkıp başka yere geçelim. Gün sonunda komisyon ve
harcamalar düşüldükten sonra net kâr olsun."

Bu modül yalnızca KARAR VERİR; emir göndermez, GO açmaz, NO-GO korunur.
"""
from __future__ import annotations

import math
from typing import Any

from ui import firsat_avcilari as fa
from ui import kullanici_emir as ke
from ui import rotasyon as rz

# Tur maliyeti: hesabın gerçek taker oranı × 2 + güvenlik marjı.
VARSAYILAN_TUR_MALIYET_PCT = 0.25
BELIRSIZLIK_MARJI = 0.01

# ::DEV — kullanıcı "bir yere sabit kalmayalım" dedi ama komisyon da
# yiyip durmamalıyız. Aynı coinde üst üste alım yapılmaz; 2. alım,
# 1. alımın maliyetinden en az bu kadar düşük olmalı (çekme ortalama).
AYNI_COIN_ORTALESTIRMESI = 0.010

TAKTIK: dict[str, str] = {
    "evren": ("Binance TR'de işlem gören tüm gerçek TRY çiftleri; "
              "sabit 5 coin'e bağlı kalınmaz."),
    "secim": ("Likidite, spread, maliyet ve istatistiksel edge (FDR + holdout) "
              "birlikte değerlendirilir; kanıt yoksa işlem yok."),
    "giris": ("Kanıtlı adaya küçük parçalı giriş; aynı coin açıkken tekrar "
              "alınmaz; sermaye tek coine yığılmaz."),
    "ortalestirme": ("Aynı coin açıkken ikinci alım, mevcut ortalama maliyetin "
                     "en az %1 altına ancak düşerse yapılır; aksi halde sermaye "
                     "boşa dağıtılmaz."),
    "kar": ("+1R'de stop başabaşa, +1.5R'de tepe-2ATR trailing, "
            "+2R'de kâr kilidi (en az 1R garanti)."),
    "zarar": ("1.5 ATR başlangıç stop'u, trend bozulması veya zaman aşımı; "
              "stop kaldırılmaz, zarar edene ekleme yapılmaz."),
    "rotasyon": ("Yeni adayın net avantajı, çıkış+ giriş maliyeti ve "
                 "belirsizlik marjını aşmadan geçiş yapılmaz."),
    "komisyon": ("Satış sonrası 30 dk geri alım yasağı; günlük en fazla 3 "
                 "rotasyon; kısır döngü engelli."),
    "hedef": ("Gün sonunda komisyon ve harcamalar düşüldükten sonra net kâr; "
              "kanıt zayıfsa nakitte kalmak kâr disiplinidir."),
}


def ayni_coin_ortalama_izinli(symbol: str, fiyat: float,
                              giris_cap_pct: float = 0.0) -> tuple[bool, str]:
    """Aynı coin açıkken yeni alım, mevcut ortalama maliyeti düşürüyor mu?

    ::DEV — OPG ve XRP'lerde ölçülen churn: her 5 dakikada aynı fiyata
    tekrar alım yapmak komisyonu yiyor. Yalnızca ortalama maliyetin
    AYNI_COIN_ORTALESTIRMESI altındaki girişler izinli; aksi halde
    "açık pozisyonda bekleyin".

    giris_cap_pct > 0 ise aynı coin zaten açık olduğundan yeniden giriş
    tamamen yasaklanır (DAĞILIM kuralı).
    """
    try:
        from ui import kullanici_emir as _ke

        pos = _ke.real_positions().get(symbol)
        if not isinstance(pos, dict):
            pos = {}
    except Exception:
        pos = {}
    entry = float(pos.get("entry", 0) or 0)
    if entry <= 0 or fiyat <= 0:
        # Pozisyon yoksa yeni girişe izin ver; fiyat/maliyet geçersizse alım yok.
        if entry <= 0 and fiyat > 0 and giris_cap_pct <= 0:
            return True, "yeni giriş"
        return False, "fiyat/maliyet okunamadı — aynı coine alım yok"
    if giris_cap_pct > 0:
        return False, (f"{symbol} zaten açık — aynı coine yeniden giriş yok")
    if fiyat >= entry * (1.0 - AYNI_COIN_ORTALESTIRMESI):
        return False, (f"{symbol} açık (ortalama {entry:.4f}); {fiyat:.4f} "
                       "giriş ortalama maliyeti düşürmüyor — bekleyin")
    return True, (f"{symbol} {fiyat:.4f} giriş mevcut ortalama {entry:.4f} "
                  "altı — çekme ortalama uygun")


def kar_kilidi(entry: float, peak: float, px: float, atr_pct: float) -> float:
    """+2R sonrası stop'u en az +1R seviyesine kilitler (kârı korur)."""
    if entry <= 0 or not math.isfinite(entry):
        return 0.0
    try:
        atr = max(0.0, float(atr_pct))
    except (TypeError, ValueError):
        atr = 0.0
    r = max(entry * 0.005, atr / 100.0 * entry * 1.5)
    if px >= entry + 2.0 * r:
        return entry + r
    return 0.0


def rotasyon_gerekli(p_mevcut: float, p_aday: float,
                     tur_maliyeti_pct: float = VARSAYILAN_TUR_MALIYET_PCT,
                     marj: float = BELIRSIZLIK_MARJI) -> tuple[bool, str]:
    """Adayın net avantajı maliyet+marjı aşıyor mu? (karar, gerekçe)."""
    try:
        mevcut, aday = float(p_mevcut), float(p_aday)
        cost, margin = float(tur_maliyeti_pct), float(marj)
    except (TypeError, ValueError):
        return False, "olasılık/maliyet okunamadı — rotasyon YOK (fail-closed)"
    if not all(math.isfinite(x) for x in (mevcut, aday, cost, margin)):
        return False, "geçersiz sayı — rotasyon YOK"
    fark = (aday - mevcut) * 100.0
    esik = cost + margin * 100.0
    if fark <= esik:
        return False, (f"avantaj %{fark:.2f} ≤ maliyet+marj %{esik:.2f} "
                       "— gereksiz rotasyon yok")
    return True, (f"avantaj %{fark:.2f} > maliyet+marj %{esik:.2f} "
                  "— rotasyon uygun")


def gunluk_ozet() -> dict[str, Any]:
    """Taktiğin bugünkü uygulaması — salt okunur kanıt."""
    d = fa._yukle()
    return {
        "ok": True,
        "taktik": TAKTIK,
        "taranan": d.get("taranan") or 0,
        "uygun": d.get("uygun") or 0,
        "onayli": d.get("izinli") or [],
        "acik_pozisyonlar": list(ke.real_positions().keys()),
        "bugunku_rotasyon": rz.gunluk_switch_sayisi(),
        "rotasyon_limiti": rz.MAX_SWITCH_GUNLUK,
        "karar": ("kanıtlı aday yok — nakitte kal ve açık pozisyonları yönet"
                  if not (d.get("izinli") or []) else
                  "kanıtlı aday var — parçalı giriş değerlendirilir"),
        "go": False, "verdict": "NO-GO", "live_allowed": False,
    }

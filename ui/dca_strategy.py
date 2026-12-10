"""DCA (kademeli alım) kuralı — SALT ÖNERİ, emir yok.

Araştırma: `scripts/dca_varyant.py` (6 blok, %0,5 maliyet) DCA'nın RSI2'den
belirgin kötü olduğunu gösterdi; yine de opsiyonel strateji olarak tutulur.
Bu modül yalnızca saf kuralı tanımlar; gerçek emir üretmez.
"""
from __future__ import annotations

from typing import Any

VARSAYILAN_HER = 6      # her N barda bir alım
VARSAYILAN_HEDEF = 3.0  # ortalama maliyetin %3 üstünde kâr al
VARSAYILAN_MAX_BAR = 12


def giris_gerekli(bar: int, her: int = VARSAYILAN_HER) -> bool:
    """Her `her` barda bir alım yapılır (0 veya negatifse alım yok)."""
    try:
        return int(her) > 0 and int(bar) >= 0 and int(bar) % int(her) == 0
    except (TypeError, ValueError):
        return False


def ortalama_maliyet(adet: float, maliyet: float, yeni_adet: float,
                     yeni_fiyat: float) -> float:
    """Mevcut pozisyonla yeni alımın ağırlıklı ortalama maliyeti."""
    try:
        toplam = float(adet) + float(yeni_adet)
        if toplam <= 0:
            return 0.0
        return (float(adet) * float(maliyet)
                + float(yeni_adet) * float(yeni_fiyat)) / toplam
    except (TypeError, ValueError):
        return 0.0


def cikis_karari(ortalama: float, fiyat: float, bar_sayisi: int,
                 hedef_pct: float = VARSAYILAN_HEDEF,
                 max_bar: int = VARSAYILAN_MAX_BAR) -> tuple[bool, str]:
    """Hedef kâr ya da azami bar süresi dolunca çık."""
    try:
        ort, f = float(ortalama), float(fiyat)
        if ort <= 0 or f <= 0:
            return False, ""
        if f >= ort * (1 + float(hedef_pct) / 100.0):
            return True, f"hedef %{float(hedef_pct):.1f}"
        if int(bar_sayisi) >= int(max_bar):
            return True, f"{int(max_bar)} bar süre doldu"
        return False, ""
    except (TypeError, ValueError):
        return False, ""


def motor_turu_detay(dca_state: dict[str, Any], *,
               semboller: tuple[str, ...] = ("BTCUSDT", "ETHUSDT"),
               her: int = VARSAYILAN_HER,
               hedef_pct: float = VARSAYILAN_HEDEF,
               max_bar: int = VARSAYILAN_MAX_BAR,
               bar_getter: Any = None) -> tuple[list[str], list[dict[str, Any]]]:
    """Bir DCA turu: 4h bar başına kademeli alım, hedef/sürede kapanış.

    `dca_state`: sembol -> {"adet","maliyet_toplam","ortalama","bar",
    "son_bar_ts","son_alim_bar"} (kalıcı sözlük; çağıran saklar).
    `bar_getter`: test için enjekte edilebilir (varsayılan gerçek 4h barlar).
    Dönen: (eylem metinleri, kapanış kayıtları). Emir göndermez.
    """
    eylem: list[str] = []
    kapanan: list[dict[str, Any]] = []
    alimlar: list[dict[str, Any]] = []
    if bar_getter is None:
        from ui import rsi2_rev as _r

        bar_getter = _r.dort_saatlik_barlar
    for sym in semboller:
        try:
            bars = bar_getter(sym)
        except Exception:
            bars = []
        if not bars:
            continue
        try:
            son_ts = float(bars[-1][0]) / 1000.0
            fiyat = float(bars[-1][4])
        except (TypeError, ValueError, IndexError):
            continue
        if fiyat <= 0:
            continue
        pos = dca_state.get(sym)
        if not pos:
            pos = {"adet": 0.0, "maliyet_toplam": 0.0, "ortalama": 0.0,
                   "bar": 0, "son_bar_ts": son_ts, "son_alim_bar": -1}
            dca_state[sym] = pos
        if son_ts != float(pos.get("son_bar_ts") or 0):
            pos["bar"] = int(pos.get("bar") or 0) + 1
            pos["son_bar_ts"] = son_ts
        if float(pos.get("adet") or 0) > 0:
            ort = float(pos.get("ortalama") or 0)
            if ort > 0:
                getiri = (fiyat / ort - 1.0) * 100
                pos["mae"] = min(float(pos.get("mae", 0.0)), getiri)
                pos["mfe"] = max(float(pos.get("mfe", 0.0)), getiri)
            cik, neden = cikis_karari(float(pos.get("ortalama") or 0), fiyat,
                                     int(pos.get("bar") or 0), hedef_pct,
                                     max_bar)
            if cik:
                ort = float(pos.get("ortalama") or 0)
                net = (fiyat / ort - 1.0) * 100 if ort > 0 else 0.0
                kapanan.append({"symbol": sym, "reason": "dca:" + neden,
                                "net_pct": round(net, 4), "entry": ort,
                                "exit": fiyat, "adet": pos.get("adet"),
                                "bar": pos.get("bar"),
                                "mae_pct": round(float(pos.get("mae", 0.0)), 4),
                                "mfe_pct": round(float(pos.get("mfe", 0.0)), 4)})
                del dca_state[sym]
                eylem.append(f"DCA SAT {sym} net %{net:.3f} ({neden})")
                continue
        bar = int(pos.get("bar") or 0)
        son_alim = pos.get("son_alim_bar")
        son_alim = -1 if son_alim is None else int(son_alim)
        if giris_gerekli(bar, her) and son_alim != bar:
            pos["adet"] = float(pos.get("adet") or 0) + 1.0
            pos["maliyet_toplam"] = float(pos.get("maliyet_toplam") or 0) + fiyat
            pos["ortalama"] = ortalama_maliyet(
                float(pos["adet"]) - 1.0, float(pos.get("ortalama") or 0),
                1.0, fiyat)
            pos["son_alim_bar"] = bar
            alimlar.append({"symbol": sym, "price": fiyat, "bar": bar,
                            "ortalama": round(float(pos["ortalama"]), 8)})
            eylem.append(f"DCA AL {sym} @{fiyat:.4f} (bar {bar})")
    return {"eylem": eylem, "alimlar": alimlar, "kapanan": kapanan}


def motor_turu(dca_state: dict[str, Any], **kw: Any) -> tuple[
        list[str], list[dict[str, Any]]]:
    """Geriye uyumlu sarmalayıcı: (eylem, kapanan)."""
    d = motor_turu_detay(dca_state, **kw)
    return d["eylem"], d["kapanan"]


def analiz() -> dict[str, Any]:
    return {"strateji": "dca", "her": VARSAYILAN_HER,
            "hedef_pct": VARSAYILAN_HEDEF, "max_bar": VARSAYILAN_MAX_BAR,
            "paper_only": True, "live_allowed": False, "verdict": "ONERI",
            "not": "kural katmanı; gerçek emir üretmez"}

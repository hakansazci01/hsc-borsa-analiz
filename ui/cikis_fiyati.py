"""P0-40 — çıkış fiyatı / mae doğrulama yardımcıları.

Çıkış fiyatı en kötü seviyeden (mae) daha kötü olmamalı; mae her turda
güncellenmeli; maliyet yalnızca bir kez düşülmeli.
"""
from __future__ import annotations

from typing import Any


def net_hesapla(gross_pct: Any, cost_pct: Any) -> float:
    """net = gross - cost (tek kez)."""
    return round(float(gross_pct) - float(cost_pct), 6)


net_yuzde = net_hesapla
net_pct = net_hesapla


def mae_guncelle(mae: Any, acc: Any) -> float:
    """Her turda mae = min(mae, acc). Başlangıç 0.0."""
    m = 0.0 if mae is None else float(mae)
    a = 0.0 if acc is None else float(acc)
    return min(m, a)


mae_guncelle_turn = mae_guncelle
mae_min = mae_guncelle


def mfe_guncelle(mfe: Any, acc: Any) -> float:
    m = 0.0 if mfe is None else float(mfe)
    a = 0.0 if acc is None else float(acc)
    return max(m, a)


mfe_guncelle_turn = mfe_guncelle
mfe_max = mfe_guncelle


def cikis_fiyati_guncel(price: Any, last: Any = None) -> float:
    """Çıkış fiyatı bayat (last) değil, güncel price olmalı."""
    try:
        p = float(price)
        if p == p:  # not nan
            return p
    except (TypeError, ValueError):
        pass
    if last is None:
        return 0.0
    try:
        return float(last)
    except (TypeError, ValueError):
        return 0.0


cikis_fiyati = cikis_fiyati_guncel
guncel_fiyat = cikis_fiyati_guncel


def maliyet_tek_kez(net: Any, cost: Any, *, zaten_dusuldu: bool = True) -> float:
    """Maliyet zaten düşülmüşse tekrar düşme."""
    n = float(net)
    if zaten_dusuldu:
        return n
    return n - float(cost)


maliyet_cikar = maliyet_tek_kez
tek_maliyet = maliyet_tek_kez


def satir_dogrula(row: dict[str, Any]) -> tuple[bool, str]:
    """Ledger SAT satırı tutarlı mı?"""
    try:
        gross = float(row.get("gross_pct"))
        net = float(row.get("net_pct"))
        cost = float(row.get("cost_pct"))
        mae = float(row.get("mae_pct", 0.0))
    except (TypeError, ValueError, KeyError):
        return False, "eksik alan"
    if abs(net - (gross - cost)) > 1e-6:
        return False, "maliyet birden cok/eksik"
    if mae > gross + 1e-9:
        return False, "cikis maeden kotu"
    return True, "ok"


def eski_kayit_mi(row: dict[str, Any]) -> bool:
    """mae_pct/mfe_pct alanları yoksa eski kayıt."""
    return "mae_pct" not in row or "mfe_pct" not in row


# aliases
eski_kayit = eski_kayit_mi
is_eski = eski_kayit_mi

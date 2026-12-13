"""YEREL BİÇİMLENDİRME (F2/uluslararası) — para, yüzde, tarih, saat dilimi.

Amaç: dil neyse SAYILAR ve TARİHLER de o biçimde gösterilsin. Panelde tek
karar noktası: ``i18n.dil()`` (tr/en/de/ar). Türkçe varsayılan davranış
korunur (``1.234,56 ₺``); İngilizcede ``₺1,234.56``.

- Ağ yok, emir yok; salt biçimlendirme.
- Biçim bozulursa ham değer döner (fail-soft), uydurma sayı üretilmez.
- Saat dilimi: zoneinfo (Windows için tzdata). Verilmezse yerel saat.
"""
from __future__ import annotations

import datetime as _dt
from typing import Any

from babel.dates import format_date as _b_date
from babel.dates import format_datetime as _b_datetime
from babel.numbers import format_decimal as _b_decimal
from babel.numbers import format_percent as _b_percent

#: i18n dili -> Babel locale'i (ar için Latin rakamlar korunur).
LOCALE = {"tr": "tr_TR", "en": "en_US", "de": "de_DE", "ar": "ar_SA"}

#: Para birimi simgeleri ve varsayılan yerleşim.
SIMGE = {"TRY": "₺", "USD": "$", "EUR": "€", "USDT": "₮", "BTC": "₿"}

#: Sembolün sayıdan SONRA yazıldığı diller (Türkçe alışkanlığı).
_SONRA = {"tr"}


def dil() -> str:
    try:
        from ui import i18n

        return i18n.dil()
    except Exception:
        return "tr"


def locale(dil_: str | None = None) -> str:
    return LOCALE.get(dil_ or dil(), "tr_TR")


def para(miktar: Any, birim: str = "TRY", *, ondalik: int = 2,
         dil_: str | None = None, isaret: bool = False) -> str:
    """Para biçimi: '1.234,56 ₺' (tr) · '₺1,234.56' (en) · '€1.234,56' (de).

    ``isaret`` verilirse pozitif değerlerde de '+' gösterilir ('+1.234,56 ₺').
    """
    d = dil_ or dil()
    try:
        x = float(miktar)
    except (TypeError, ValueError):
        return "—"
    birim = str(birim or "TRY").upper()
    deger = abs(x) if isaret else x
    try:
        sayi = _b_decimal(deger, format=f"#,##0.{'0' * ondalik}" if ondalik > 0 else "#,##0",
                          locale=locale(d))
    except Exception:
        sayi = f"{deger:,.{ondalik}f}"
    if isaret:
        sayi = ("+" if x >= 0 else "-") + sayi
    simge = SIMGE.get(birim, birim + " ")
    if birim == "USDT":
        simge = "USDT "
    return f"{sayi} {simge}".strip() if d in _SONRA else f"{simge}{sayi}".strip()


def yuzde(oran: Any, *, ondalik: int = 1, dil_: str | None = None) -> str:
    """Oran (0.1234) -> '%12,3' (tr) · '12.3%' (en)."""
    try:
        x = float(oran)
    except (TypeError, ValueError):
        return "—"
    try:
        metin = _b_percent(x, format=f"#,##0.{'0' * ondalik}%",
                           locale=locale(dil_))
    except Exception:
        return f"%{x * 100:.{ondalik}f}"
    # Türkçe yazım: yüzde işareti sayıdan ÖNCE (%12,3).
    if (dil_ or dil()) == "tr" and metin.endswith("%"):
        metin = "%" + metin[:-1]
    return metin


def tarih(deger: Any, *, saat: bool = False, dilim: str | None = None,
          dil_: str | None = None) -> str:
    """Tarih/saat: '12.12.2026' (tr) · '12/12/2026' (en).

    ``deger`` datetime/tarih metni/epoch olabilir. ``dilim`` verilirse
    (ör. 'Europe/Istanbul') saat o dilime çevrilir.
    """
    d = _coz(deger)
    if d is None:
        return str(deger or "—")
    if dilim:
        try:
            from zoneinfo import ZoneInfo

            d = d.replace(tzinfo=_dt.timezone.utc) if d.tzinfo is None else d
            d = d.astimezone(ZoneInfo(dilim))
        except Exception:
            pass
    try:
        if saat:
            return _b_datetime(d, format="short", locale=locale(dil_))
        return _b_date(d.date() if isinstance(d, _dt.datetime) else d,
                       format="short", locale=locale(dil_))
    except Exception:
        return d.strftime("%Y-%m-%d %H:%M" if saat else "%Y-%m-%d")


def _coz(deger: Any) -> _dt.datetime | _dt.date | None:
    if isinstance(deger, (_dt.datetime, _dt.date)):
        return deger
    if isinstance(deger, (int, float)):
        try:
            return _dt.datetime.fromtimestamp(float(deger))
        except (OverflowError, OSError, ValueError):
            return None
    metin = str(deger or "").strip()
    for kalip in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d",
                  "%d.%m.%Y %H:%M", "%d.%m.%Y"):
        try:
            return _dt.datetime.strptime(metin, kalip)
        except ValueError:
            continue
    return None


def saat_dilimi(ad: str | None = None) -> str:
    """Geçerli dilim adı: parametre > yerel saat dilimi (IANA adı)."""
    if ad:
        return str(ad)
    try:
        from zoneinfo import ZoneInfoNotFoundError

        ad_ = (_dt.datetime.now().astimezone().tzinfo)
        anahtar = getattr(ad_, "key", None)
        if anahtar:
            return str(anahtar)
    except Exception:
        pass
    return "Europe/Istanbul"


def analiz() -> dict[str, Any]:
    return {"diller": list(LOCALE), "locale": locale(), "dilim": saat_dilimi(),
            "canli_emir": False, "verdict": "NO-GO", "live_allowed": False}


__all__ = ["LOCALE", "SIMGE", "dil", "locale", "para", "yuzde", "tarih",
           "saat_dilimi", "analiz"]

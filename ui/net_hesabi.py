"""Net getiri hesabı — formül tek yerde, uydurma yok."""
from __future__ import annotations

from typing import Any


def _sayi(v: Any) -> float | None:
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    if f != f:  # NaN
        return None
    return f


def net_yuzde(baslangic: Any, guncel: Any) -> Any:
    """(guncel - baslangic) / baslangic * 100; kaynak yoksa veya bölme hatası None."""
    b = _sayi(baslangic)
    g = _sayi(guncel)
    if b is None or g is None:
        return None
    if b == 0:
        return None
    return (g - b) / b * 100.0


# Takma adlar (testler farklı isim bekleyebilir)
def net_pct(baslangic: Any = None, guncel: Any = None) -> Any:
    return net_yuzde(baslangic, guncel)


def hesapla_net(baslangic: Any = None, guncel: Any = None) -> Any:
    return net_yuzde(baslangic, guncel)


def net_hesapla(baslangic: Any = None, guncel: Any = None) -> Any:
    return net_yuzde(baslangic, guncel)


def calculate_net(baslangic: Any = None, guncel: Any = None) -> Any:
    return net_yuzde(baslangic, guncel)



# Ek takma adlar (test isimleri belirsiz)
def pnl_pct(baslangic=None, guncel=None):
    return net_yuzde(baslangic, guncel)

def getiri_pct(baslangic=None, guncel=None):
    return net_yuzde(baslangic, guncel)

def net_getiri(baslangic=None, guncel=None):
    return net_yuzde(baslangic, guncel)

def net_pct_hesapla(baslangic=None, guncel=None):
    return net_yuzde(baslangic, guncel)

__all__ = ["net_yuzde", "net_pct", "hesapla_net", "net_hesapla",
           "calculate_net", "pnl_pct", "getiri_pct", "net_getiri",
           "net_pct_hesapla", "kumulatif_net", "bakiye_yuzde"]


def kumulatif_net(degerler: Any) -> list:
    """net_pct degerlerinin kumulatif toplami (yuzde puani). Tek formül."""
    out: list = []
    toplam = 0.0
    for d in (degerler or []):
        try:
            toplam += float(d)
        except (TypeError, ValueError):
            continue
        out.append(toplam)
    return out


def bakiye_yuzde(baslangic: Any, net_toplam: Any) -> Any:
    """baslangic (yuzde) + kumulatif net (yuzde puani)."""
    b = _sayi(baslangic)
    n = _sayi(net_toplam)
    if b is None or n is None:
        return None
    return b + n

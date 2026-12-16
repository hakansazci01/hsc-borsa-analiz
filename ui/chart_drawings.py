"""Grafik çizim yardımcıları: yatay seviye, trend, fibonacci (saf hesap).

Panel sayfası bu fonksiyonları Plotly şekillerine çevirir; testler burada.
Gerçek emir üretmez: NO-GO.
"""
from __future__ import annotations

FIB_ORANLARI = (0.0, 0.236, 0.382, 0.5, 0.618, 0.786, 1.0)


def fib_seviyeleri(bas: float, son: float) -> list[dict]:
    """bas→son aralığı için geri çekilme seviyeleri (0=bas, 1=son)."""
    bas, son = float(bas), float(son)
    if bas <= 0 or son <= 0:
        raise ValueError("gecersiz_fiyat")
    fark = son - bas
    return [{"oran": r, "fiyat": round(bas + fark * r, 4)} for r in FIB_ORANLARI]


def seviye_ekle(seviyeler: list[dict], fiyat: float,
                etiket: str = "") -> list[dict]:
    """Yatay seviye ekler; liste fiyata göre sıralı döner."""
    fiyat = float(fiyat)
    if fiyat <= 0:
        raise ValueError("gecersiz_fiyat")
    yeni = list(seviyeler) + [{"fiyat": fiyat, "etiket": str(etiket or "").strip()}]
    return sorted(yeni, key=lambda s: s["fiyat"])


def seviye_sil(seviyeler: list[dict], indeks: int) -> list[dict]:
    """Verilen indeksteki seviyeyi siler (aralık dışıysa aynen döner)."""
    liste = list(seviyeler)
    if 0 <= int(indeks) < len(liste):
        del liste[int(indeks)]
    return liste


def trend_gecerli(x1, y1, x2, y2) -> bool:
    """İki nokta aynı değilse ve fiyatlar pozitifse trend geçerlidir."""
    try:
        f1, f2 = float(y1), float(y2)
    except (TypeError, ValueError):
        return False
    ayni_nokta = (x1 == x2) and (f1 == f2)
    return not ayni_nokta and f1 > 0 and f2 > 0

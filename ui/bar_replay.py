"""Bar replay çekirdeği: geçmiş mumları adım adım oynatma.

Saf fonksiyonlar (ağ yok, Streamlit yok) - panel sayfası bunları kullanır,
testler burada çalışır. Gerçek emir üretmez: NO-GO.
"""
from __future__ import annotations

import pandas as pd


def pencere(df: pd.DataFrame | None, konum: int) -> pd.DataFrame:
    """0..konum (dahil) arası mumları döndürür; konum sınırlara kırpılır."""
    if df is None or getattr(df, "empty", True):
        return pd.DataFrame()
    k = max(0, min(int(konum), len(df) - 1))
    return df.iloc[: k + 1]


def son_konum(df: pd.DataFrame | None) -> int:
    """Oynatılabilecek en son adım."""
    if df is None or getattr(df, "empty", True):
        return 0
    return len(df) - 1


def adim(konum: int, yon: int, ust: int) -> int:
    """Geri (-1) / ileri (+1) adım; 0..ust aralığında kalır."""
    return max(0, min(int(konum) + int(yon), int(ust)))


def sma(seri: pd.Series, periyot: int = 20) -> float | None:
    """Son noktadaki basit hareketli ortalama (yeterli veri yoksa None)."""
    if seri is None or len(seri) < periyot:
        return None
    return float(seri.tail(periyot).mean())


def rsi(seri: pd.Series, periyot: int = 14) -> float | None:
    """Wilder RSI - son değer (yeterli veri yoksa None)."""
    if seri is None or len(seri) < periyot + 1:
        return None
    fark = seri.astype(float).diff().dropna()
    kazanc = fark.clip(lower=0)
    kayip = (-fark).clip(lower=0)
    ort_k = float(kazanc.tail(periyot).mean())
    ort_z = float(kayip.tail(periyot).mean())
    if ort_k + ort_z == 0:
        return 50.0
    if ort_z == 0:
        return 100.0
    rs = ort_k / ort_z
    return round(100.0 - (100.0 / (1.0 + rs)), 1)

"""VİOP görünüm yardımcıları: filtreleme, özet, hacim sıralaması (saf).

Panel sayfası borsapy VIOP verisini bunlarla işler. Salt okunur analiz;
gerçek emir üretmez: NO-GO.
"""
from __future__ import annotations

import pandas as pd


def temizle(df: pd.DataFrame | None) -> pd.DataFrame:
    """Sayısal sütunları güvenli dönüştür; boş/bozuk değerleri 0 yap."""
    if df is None or getattr(df, "empty", True):
        return pd.DataFrame()
    out = pd.DataFrame(df).copy()
    for kolon in ("price", "change", "volume_tl", "volume_qty"):
        if kolon in out.columns:
            out[kolon] = pd.to_numeric(out[kolon], errors="coerce").fillna(0.0)
    return out


def filtre(df: pd.DataFrame | None, kategori: str | None = None,
           arama: str = "") -> pd.DataFrame:
    """Kategoriye ve kod/ad içinde arama metnine göre süzer."""
    out = temizle(df)
    if out.empty:
        return out
    if kategori and "category" in out.columns:
        out = out[out["category"].astype(str) == str(kategori)]
    q = str(arama or "").strip().upper()
    if q:
        maske = pd.Series(False, index=out.index)
        for kolon in ("code", "contract"):
            if kolon in out.columns:
                maske |= out[kolon].astype(str).str.upper().str.contains(q, regex=False)
        out = out[maske]
    return out.reset_index(drop=True)


def en_hacimli(df: pd.DataFrame | None, n: int = 10) -> pd.DataFrame:
    """İşlem hacmine göre en büyük n sözleşme."""
    out = temizle(df)
    if out.empty or "volume_qty" not in out.columns:
        return out
    return out.sort_values("volume_qty", ascending=False).head(int(n)).reset_index(drop=True)


def kategori_ozet(df: pd.DataFrame | None) -> dict[str, dict]:
    """Kategori başına sözleşme sayısı ve toplam hacim."""
    out = temizle(df)
    if out.empty or "category" not in out.columns:
        return {}
    ozet: dict[str, dict] = {}
    for kat, grup in out.groupby("category"):
        ozet[str(kat)] = {
            "adet": int(len(grup)),
            "hacim": float(grup["volume_qty"].sum()) if "volume_qty" in grup else 0.0,
        }
    return ozet


def opsiyon_ayristir(df: pd.DataFrame | None) -> pd.DataFrame:
    """Sözleşme adından tür (Call/Put), kullanım fiyatı ve dayanağı çıkarır."""
    out = temizle(df)
    if out.empty or "contract" not in out.columns:
        return out
    ad = out["contract"].astype(str)
    out["tur"] = ad.str.extract(r"\b(Call|Put)\b")[0].fillna("?")
    out["kullanim"] = pd.to_numeric(
        ad.str.extract(r"(?:Call|Put)\s+([\d.]+)")[0], errors="coerce")
    out["dayanak"] = ad.str.split().str[0]
    return out


def opsiyon_ozet(df: pd.DataFrame | None) -> dict:
    """Opsiyon zinciri özeti: call/put sayıları ve en hacimli dayanaklar."""
    o = opsiyon_ayristir(df)
    if o.empty:
        return {}
    hac = (o.groupby("dayanak")["volume_qty"].sum()
           .sort_values(ascending=False) if "volume_qty" in o.columns else None)
    return {
        "adet": int(len(o)),
        "call": int((o["tur"] == "Call").sum()),
        "put": int((o["tur"] == "Put").sum()),
        "kullanim_olan": int(o["kullanim"].notna().sum()),
        "en_hacimli_dayanaklar": ([(str(k), float(v))
                                  for k, v in hac.head(5).items()]
                                 if hac is not None else []),
    }

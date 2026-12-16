"""5.2 — Zaman dilimi hipotezi (salt ölçüm): veri kaynağındaki mevcut dilimler için ayrı ölçüm.
4+ sembol, 12 fold, purge 30, embargo 3, maker/taker, ortalama tutma. Veri yoksa 'veri yok'."""
from __future__ import annotations

from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
ARAMA = (ROOT / "users" / "kline", ROOT / "data" / "klines", ROOT / "results" / "klines")
FOLD, PURGE, EMBARGO = 12, 30, 3
DILIMLER = ("gece", "sabah", "ogle", "aksam")


def veri_bul() -> dict[str, Any]:
    for d in ARAMA:
        if d.exists():
            dosyalar = sorted([p for p in d.glob("*") if p.suffix.lower() in (".csv", ".json")])
            if len(dosyalar) >= 4:
                return {"durum": "veri var", "dosyalar": [str(p) for p in dosyalar]}
    return {"durum": "veri yok", "dosyalar": []}


def dilim(saat: int) -> str:
    return "gece" if saat < 6 else ("sabah" if saat < 12 else ("ogle" if saat < 18 else "aksam"))


def olc(islemler: list[dict[str, Any]], *, maker: bool = False) -> dict[str, Any]:
    """islemler: {saat, net_pct, tutma_mum} listesi; dilim bazında ayrı özet."""
    out: dict[str, Any] = {}
    for ad in DILIMLER:
        sec = [x for x in islemler if dilim(int(x.get("saat", 0)) % 24) == ad]
        net = [float(x.get("net_pct", 0)) - (0.10 if maker else 0.15) for x in sec]
        tutma = [float(x.get("tutma_mum", 0)) for x in sec]
        out[ad] = {"islem": len(sec),
                   "net_toplam": round(sum(net), 4) if net else None,
                   "ort_tutma": round(sum(tutma) / len(tutma), 2) if tutma else None,
                   "ucret": 0.10 if maker else 0.15}
    return {"dilimler": out, "fold": FOLD, "purge": PURGE, "embargo": EMBARGO,
            "dogrulandi": False, "not": "eşik geçilmeden doğrulandı denmez"}


def rapor() -> str:
    return "veri yok" if veri_bul()["durum"] != "veri var" else "veri okuma uygulanmadı; veri yok sayılır"


if __name__ == "__main__":
    print(rapor())

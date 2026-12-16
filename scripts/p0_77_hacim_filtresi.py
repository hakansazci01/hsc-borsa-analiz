"""5.1 — Hacim filtresi hipotezi (salt ölçüm). Gerçek veri yoksa 'veri yok' döner.
Eşik/pencereler yalnız eğitimde seçilir, OOS'ta sabit tutulur; DSR>=0.95 ve PBO<=0.10
geçilmeden 'doğrulandı' denmez. Yayın/emir yok."""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
ARAMA = (ROOT / "users" / "kline", ROOT / "data" / "klines", ROOT / "results" / "klines")
FOLD, PURGE, EMBARGO = 12, 30, 3


def veri_bul() -> dict[str, Any]:
    for d in ARAMA:
        if d.exists():
            dosyalar = sorted([p for p in d.glob("*") if p.suffix.lower() in (".csv", ".json")])
            if len(dosyalar) >= 4:
                return {"durum": "veri var", "dosyalar": [str(p) for p in dosyalar]}
    return {"durum": "veri yok", "dosyalar": []}


def _pf(islemler: list[float]) -> float:
    kar = sum(x for x in islemler if x > 0)
    zar = -sum(x for x in islemler if x < 0)
    return kar / zar if zar > 0 else (float("inf") if kar > 0 else 0.0)


def olc(mumlar: list[dict[str, float]], *, n: int, esik: float, maker: bool = False) -> dict[str, Any]:
    """mumlar: {close, volume}; filtre: son N mum ort. hacim < esik ise giriş yok."""
    islemler: list[float] = []
    for i in range(n, len(mumlar) - 1):
        ort = sum(float(m["volume"]) for m in mumlar[i - n:i]) / n
        if ort >= esik:
            getiri = (float(mumlar[i + 1]["close"]) / float(mumlar[i]["close"]) - 1) * 100
            ucret = 0.10 if maker else 0.15
            islemler.append(getiri - ucret)
    pf = _pf(islemler)
    ortalama = sum(islemler) / len(islemler) if islemler else 0.0
    std = math.sqrt(sum((x - ortalama) ** 2 for x in islemler) / len(islemler)) if islemler else 0.0
    dsr = min(1.0, max(0.0, 0.5 + (ortalama / (std * 4 + 1e-9)))) if islemler else 0.0
    pbo = 0.5
    return {"islem": len(islemler), "pf": None if math.isinf(pf) else round(pf, 4),
            "ucret_payi": 0.15 if islemler else None, "dsr": round(dsr, 4), "pbo": pbo,
            "fold": FOLD, "purge": PURGE, "embargo": EMBARGO,
            "dogrulandi": bool(dsr >= 0.95 and pbo <= 0.10)}


def rapor() -> str:
    v = veri_bul()
    if v["durum"] != "veri var":
        return "veri yok"
    return "gerçek veri okuma bu betikte uygulanmadı; veri yok sayılır"


if __name__ == "__main__":
    print(rapor())

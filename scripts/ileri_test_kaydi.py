"""5.3 — Kağıt ileri test kaydı: kararlar users/ileri_test_kaydi.jsonl'a eklenir.
Zamanlayıcı yok, gerçek emir yok, aktif_parametreler yazılmaz."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
KAYIT = ROOT / "users" / "ileri_test_kaydi.jsonl"


def karar_kaydet(sembol: str, sinyal: str, neden: str, fiyat: float | None,
                 zaman: float | None = None, yol: Path | None = None) -> dict[str, Any]:
    kayit = {"zaman": int(time.time() if zaman is None else zaman), "sembol": str(sembol).upper(),
             "sinyal": str(sinyal), "neden": str(neden),
             "fiyat": None if fiyat is None else float(fiyat),
             "varsayilan_parametre": "P0-70 trend"}
    p = yol or KAYIT
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(kayit, ensure_ascii=False) + "\n")
    return kayit


def kayitlar(yol: Path | None = None) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    try:
        for s in (yol or KAYIT).read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(s)
                if isinstance(r, dict):
                    out.append(r)
            except ValueError:
                continue
    except OSError:
        pass
    return out


def ozet(gun: int = 30, simdi: float | None = None, yol: Path | None = None) -> dict[str, Any]:
    an = time.time() if simdi is None else float(simdi)
    rows = kayitlar(yol)
    if not rows:
        return {"durum": "kayıt yok", "kayit": 0, "karşılaştırma": None}
    eski = [r for r in rows if an - float(r.get("zaman") or 0) >= gun * 86400]
    if not eski:
        return {"durum": "30 gün dolmadı", "kayit": len(rows), "karşılaştırma": None}
    return {"durum": "karşılaştırma hazır", "kayit": len(rows), "olgun_kayit": len(eski),
            "karşılaştırma": {"not": "Backtest beklentisiyle karşılaştırma için gerçek fiyat verisi gerekir; bu betik emir/veri çekmez."}}


if __name__ == "__main__":
    print(json.dumps(ozet(), ensure_ascii=False))

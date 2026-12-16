"""B.5 — Kağıt emir yönetimi: açık emir listesi, kısmi dolum, onaylı iptal,
tekrar iptal reddi. Gerçek emir göndermez; yalnız yerel JSON defteri."""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from ui import state_store

ROOT = Path(__file__).resolve().parent.parent
DOSYA = ROOT / "users" / "kagit_emirler.json"
DURUMLAR = ("acik", "kismi", "doldu", "iptal")


def _oku(yol: Path | str | None) -> dict[str, dict[str, Any]]:
    p = Path(yol) if yol is not None else DOSYA
    d = state_store.read_json(p, {})
    if not isinstance(d, dict):
        return {}
    return {str(k): v for k, v in d.items() if isinstance(v, dict)}


def _yaz(veri: dict[str, dict[str, Any]], yol: Path | str | None) -> None:
    state_store.atomic_write_json(Path(yol) if yol is not None else DOSYA, veri)


def emir_ekle(oid: str, symbol: str, side: str, qty: float, price: float,
              yol: Path | str | None = None) -> dict[str, Any]:
    if qty <= 0 or price <= 0:
        return {"ok": False, "reason": "gecersiz_miktar_veya_fiyat"}
    emirler = _oku(yol)
    if str(oid) in emirler:
        return {"ok": False, "reason": "zaten_var"}
    emirler[str(oid)] = {
        "oid": str(oid), "symbol": str(symbol).upper(), "side": str(side).upper(),
        "qty": float(qty), "filled_qty": 0.0, "price": float(price),
        "durum": "acik", "at": time.time(),
    }
    _yaz(emirler, yol)
    return {"ok": True, "emir": emirler[str(oid)]}


def acik_emirler(yol: Path | str | None = None) -> list[dict[str, Any]]:
    return [e for e in _oku(yol).values() if e.get("durum") in ("acik", "kismi")]


def kismi_dolum(oid: str, miktar: float, yol: Path | str | None = None) -> dict[str, Any]:
    emirler = _oku(yol)
    e = emirler.get(str(oid))
    if e is None:
        return {"ok": False, "reason": "emir_yok"}
    if e.get("durum") not in ("acik", "kismi"):
        return {"ok": False, "reason": "emir_kapali"}
    try:
        m = float(miktar)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "gecersiz_miktar"}
    if m <= 0 or e["filled_qty"] + m > e["qty"] + 1e-12:
        return {"ok": False, "reason": "fazla_dolum"}
    e["filled_qty"] = round(e["filled_qty"] + m, 12)
    e["durum"] = "doldu" if abs(e["filled_qty"] - e["qty"]) < 1e-12 else "kismi"
    _yaz(emirler, yol)
    return {"ok": True, "emir": e}


def onayli_iptal(oid: str, onay: bool = False,
                 yol: Path | str | None = None) -> dict[str, Any]:
    if not onay:
        return {"ok": False, "reason": "onay_yok"}
    emirler = _oku(yol)
    e = emirler.get(str(oid))
    if e is None:
        return {"ok": False, "reason": "emir_yok"}
    if e.get("durum") == "iptal":
        return {"ok": False, "reason": "zaten_iptal"}
    if e.get("durum") == "doldu":
        return {"ok": False, "reason": "emir_doldu"}
    e["durum"] = "iptal"
    e["iptal_at"] = time.time()
    _yaz(emirler, yol)
    return {"ok": True, "emir": e}


def ozet(yol: Path | str | None = None) -> dict[str, Any]:
    emirler = list(_oku(yol).values())
    return {"toplam": len(emirler),
            "acik": sum(1 for e in emirler if e.get("durum") in ("acik", "kismi")),
            "doldu": sum(1 for e in emirler if e.get("durum") == "doldu"),
            "iptal": sum(1 for e in emirler if e.get("durum") == "iptal")}

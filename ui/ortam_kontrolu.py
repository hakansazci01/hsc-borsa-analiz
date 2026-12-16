"""Ortam ön kontrolü: Python sürümü, boş disk, saat sapması.

Saat sapması ölçülemiyorsa "ölçülemedi" denir (uydurma yok). Panel kartı bu
modülden beslenir; sonuç sır içermez.
"""
from __future__ import annotations

import shutil
import sys
import time
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent
MIN_PY = (3, 10)
DISK_ESIK_ORAN = 0.05
SAPMA_ESIK_SN = 30.0


def python_kontrol(surum: Any = None) -> dict[str, Any]:
    s = surum or sys.version_info
    ok = (int(s[0]), int(s[1])) >= MIN_PY
    return {"ad": "python", "ok": bool(ok), "deger": f"{s[0]}.{s[1]}",
            "beklenen": ">=3.10",
            "mesaj": "" if ok else "Python sürümü eski (>=3.10 gerekir)."}


def disk_kontrol(yol: Path | str | None = None,
                 esik: float = DISK_ESIK_ORAN) -> dict[str, Any]:
    try:
        k = shutil.disk_usage(Path(yol) if yol is not None else ROOT)
    except OSError as exc:
        return {"ad": "disk", "ok": False, "deger": None,
                "mesaj": f"Disk okunamadı: {type(exc).__name__}"}
    oran = (k.free / k.total) if k.total else 0.0
    ok = oran >= float(esik)
    return {"ad": "disk", "ok": bool(ok), "deger": round(oran, 4),
            "esik": float(esik),
            "mesaj": "" if ok else f"Disk alanı az: %{oran * 100:.1f} (eşik %{float(esik) * 100:.0f})."}


def saat_kontrol(kaynak_fn: Callable[[], float] | None = None,
                 simdi_fn: Callable[[], float] = time.time,
                 esik: float = SAPMA_ESIK_SN) -> dict[str, Any]:
    if kaynak_fn is None:
        return {"ad": "saat", "ok": False, "olculemedi": True, "deger": None,
                "esik": float(esik), "mesaj": "Zaman kaynağı yok — ölçülemedi."}
    try:
        fark = abs(float(kaynak_fn()) - float(simdi_fn()))
    except Exception:  # noqa: BLE001
        return {"ad": "saat", "ok": False, "olculemedi": True, "deger": None,
                "esik": float(esik), "mesaj": "Zaman kaynağı okunamadı — ölçülemedi."}
    ok = fark <= float(esik)
    return {"ad": "saat", "ok": bool(ok), "olculemedi": False,
            "deger": round(fark, 3), "esik": float(esik),
            "mesaj": "" if ok else (f"Saat sapması {fark:.0f} sn > "
                                    f"{float(esik):.0f} sn eşiği.")}


def kontrol(kaynak_fn: Callable[[], float] | None = None,
            disk_yol: Path | str | None = None,
            surum: Any = None) -> dict[str, Any]:
    kartlar = [python_kontrol(surum), disk_kontrol(disk_yol),
               saat_kontrol(kaynak_fn)]
    return {"ok": all(k["ok"] for k in kartlar), "kartlar": kartlar,
            "kritik": [k for k in kartlar
                       if k["ad"] == "saat" and not k["ok"]]}

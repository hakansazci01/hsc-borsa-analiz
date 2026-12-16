"""Bildirim tercihleri ve sessiz saat filtresi (saf karar fonksiyonu).

Tercih: ``users/bildirim_tercihleri.json``. Önem eşiği, kaynak bazlı aç/kapa,
sessiz saat aralığı. Sessiz saatte KRİTİK olaylar yine gösterilir. Bozuk dosya
güvenli varsayılana döner (kritikler açık).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
FILE = ROOT / "users" / "bildirim_tercihleri.json"
VARSAYILAN = {"onem_esigi": "bilgi", "kaynaklar": {},
              "sessiz_bas": "23:00", "sessiz_bit": "08:00"}
ONEM_SIRA = {"bilgi": 0, "uyari": 1, "kritik": 2}


def _normalize(d: Any) -> dict[str, Any]:
    out: dict[str, Any] = {**VARSAYILAN, "kaynaklar": {}}
    if not isinstance(d, dict):
        return out
    if d.get("onem_esigi") in ONEM_SIRA:
        out["onem_esigi"] = d["onem_esigi"]
    if isinstance(d.get("kaynaklar"), dict):
        out["kaynaklar"] = {str(k): bool(v) for k, v in d["kaynaklar"].items()}
    for k in ("sessiz_bas", "sessiz_bit"):
        if isinstance(d.get(k), str):
            out[k] = d[k]
    return out


def yukle(yol: Path | str | None = None) -> dict[str, Any]:
    try:
        veri = json.loads(Path(yol if yol is not None else FILE).read_text(
            encoding="utf-8"))
    except (OSError, ValueError):
        return _normalize(VARSAYILAN)
    return _normalize(veri)


def _dk(metin: str) -> int | None:
    try:
        s, d = str(metin).split(":")
        h, m = int(s), int(d)
    except (TypeError, ValueError):
        return None
    return h * 60 + m if 0 <= h < 24 and 0 <= m < 60 else None


def sessiz_mi(an_dk: int, bas: str, bit: str) -> bool:
    """Gün içi dakika (0-1439) aralıkta mı; gece yarısını aşan aralık desteklenir."""
    b, e = _dk(bas), _dk(bit)
    if b is None or e is None or b == e:
        return False
    an = int(an_dk) % 1440
    return (b <= an < e) if b < e else (an >= b or an < e)


def gosterilsin_mi(kayit: dict[str, Any], tercih: dict[str, Any] | None = None,
                   *, an_dk: int | None = None) -> bool:
    """Kayıt kullanıcıya gösterilsin mi? (önem + kaynak + sessiz saat)"""
    t = _normalize(tercih) if isinstance(tercih, dict) else yukle()
    onem = str(kayit.get("onem") or "bilgi")
    if ONEM_SIRA.get(onem, 0) < ONEM_SIRA.get(t["onem_esigi"], 0):
        return False
    kaynak = str(kayit.get("kaynak") or "")
    if t["kaynaklar"].get(kaynak) is False:
        return False
    if an_dk is not None and sessiz_mi(an_dk, t["sessiz_bas"], t["sessiz_bit"]):
        return onem == "kritik"      # kritikler sessiz saatte de görünür
    return True

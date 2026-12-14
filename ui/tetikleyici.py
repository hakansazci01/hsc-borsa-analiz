"""TETİKLEYİCİLER (triggers) — kullanıcı tanımlı koşul → GÜVENLİ eylem.

Cryptohopper benzeri "trigger" özelliği: fiyat/portföy koşulu sağlanınca
bildirim üretir veya yeni girişleri duraklatır. **Emir göndermez**;
"duraklat" yalnızca yeni alımı engeller (koruma serbest kalır).

Kurallar ``users/tetikleyiciler.json`` içinde tutulur (git dışı).
Aynı kural ``bekleme_sec`` içinde ikinci kez tetiklenmez.
"""
from __future__ import annotations

import json
import pathlib
import time
from typing import Any

from ui import auth

KOSULLAR = ("fiyat_ustu", "fiyat_alti", "zarar_pct", "kar_pct", "isi_pct")
EYLEMLER = ("bildir", "duraklat")
BEKLEME_SEC = 3600.0


def _yol() -> pathlib.Path:
    return pathlib.Path(auth.USERS_DIR) / "tetikleyiciler.json"


def kurallar() -> list[dict[str, Any]]:
    try:
        d = json.loads(_yol().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [r for r in d if isinstance(r, dict)] if isinstance(d, list) else []


def kaydet(rows: list[dict[str, Any]]) -> dict[str, Any]:
    y = _yol()
    y.parent.mkdir(parents=True, exist_ok=True)
    y.write_text(json.dumps([r for r in rows if isinstance(r, dict)],
                            ensure_ascii=False, indent=1), encoding="utf-8")
    return {"ok": True, "adet": len(rows), "live_allowed": False}


def _dogrula(k: dict[str, Any]) -> dict[str, Any] | None:
    if not isinstance(k, dict):
        return None
    ko = k.get("kosul") if isinstance(k.get("kosul"), dict) else {}
    ey = k.get("eylem") if isinstance(k.get("eylem"), dict) else {}
    tip = str(ko.get("tip") or "")
    if tip not in KOSULLAR or str(ey.get("tip") or "") not in EYLEMLER:
        return None
    try:
        deger = float(ko.get("deger"))
    except (TypeError, ValueError):
        return None
    sembol = str(ko.get("sembol") or "").upper()
    if tip.startswith("fiyat") and not sembol:
        return None
    return {"id": str(k.get("id") or f"t{int(time.time() * 1000)}"),
            "kosul": {"tip": tip, "sembol": sembol, "deger": deger},
            "eylem": {"tip": str(ey["tip"]),
                      "mesaj": str(ey.get("mesaj") or "")[:160]},
            "aktif": bool(k.get("aktif", True)),
            "son_tetik": float(k.get("son_tetik") or 0.0)}


def ekle(kural: dict[str, Any]) -> dict[str, Any]:
    temiz = _dogrula(kural)
    if temiz is None:
        return {"ok": False, "reason": "gecersiz_kural", "live_allowed": False}
    rows = kurallar()
    rows = [r for r in rows if str(r.get("id")) != temiz["id"]] + [temiz]
    kaydet(rows)
    return {"ok": True, "kural": temiz, "adet": len(rows),
            "live_allowed": False, "go": False}


def sil(kural_id: str) -> dict[str, Any]:
    rows = kurallar()
    kalan = [r for r in rows if str(r.get("id")) != str(kural_id)]
    kaydet(kalan)
    return {"ok": len(kalan) < len(rows), "adet": len(kalan),
            "live_allowed": False}


def _kontrol(kosul: dict[str, Any], durum: dict[str, Any]) -> bool:
    tip = str(kosul.get("tip"))
    deger = float(kosul.get("deger") or 0)
    if tip in ("fiyat_ustu", "fiyat_alti"):
        f = (durum.get("fiyatlar") or {}).get(str(kosul.get("sembol")))
        try:
            f = float(f)
        except (TypeError, ValueError):
            return False
        return f >= deger if tip == "fiyat_ustu" else f <= deger
    try:
        anlik = float(durum.get({"zarar_pct": "net_pct", "kar_pct": "net_pct",
                                 "isi_pct": "isi_pct"}[tip]) or 0)
    except (KeyError, TypeError, ValueError):
        return False
    if tip == "zarar_pct":
        return anlik <= -abs(deger)
    if tip == "kar_pct":
        return anlik >= abs(deger)
    return anlik >= abs(deger)


def degerlendir(durum: dict[str, Any], *, simdi: float | None = None,
                bekleme_sec: float = BEKLEME_SEC) -> dict[str, Any]:
    """Kuralları değerlendir; tetiklenenleri kaydet (aynı kural spam'lenmez)."""
    an = float(simdi if simdi is not None else time.time())
    rows = kurallar()
    tetiklenen: list[dict[str, Any]] = []
    mesajlar: list[str] = []
    duraklat = False
    for r in rows:
        if not r.get("aktif", True):
            continue
        if an - float(r.get("son_tetik") or 0) < float(bekleme_sec):
            continue
        if not _kontrol(r.get("kosul") or {}, durum or {}):
            continue
        r["son_tetik"] = an
        eylem = r.get("eylem") or {}
        mesaj = str(eylem.get("mesaj") or "")
        tetiklenen.append({"id": r.get("id"), "kosul": r.get("kosul"),
                           "eylem": eylem, "mesaj": mesaj})
        if eylem.get("tip") == "duraklat":
            duraklat = True
            mesajlar.append("TETİKLEYİCİ: yeni girişler duraklatıldı" +
                            (f" ({mesaj})" if mesaj else ""))
        elif mesaj:
            mesajlar.append(f"TETİKLEYİCİ: {mesaj}")
    if tetiklenen:
        kaydet(rows)
    return {"ok": True, "tetiklenen": tetiklenen, "adet": len(tetiklenen),
            "duraklat": duraklat, "mesajlar": mesajlar,
            "live_allowed": False, "go": False}


def analiz() -> dict[str, Any]:
    return {"kosullar": list(KOSULLAR), "eylemler": list(EYLEMLER),
            "kural": len(kurallar()), "verdict": "NO-GO", "live_allowed": False}


__all__ = ["KOSULLAR", "EYLEMLER", "BEKLEME_SEC", "kurallar", "kaydet", "ekle",
           "sil", "degerlendir", "analiz"]

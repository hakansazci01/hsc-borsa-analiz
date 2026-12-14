"""SİNYAL MARKETİ (yerel, kâğıt) — yayınla · abone ol · takip et.

Amaç: bir sağlayıcının yayınladığı sinyalleri başka kullanıcılar abone olup
kâğıt olarak takip edebilsin. Gerçek emir YOK, kaldıraç YOK, kısa YOK;
takip ``copy_trading.kopyala`` ile komisyonlu ölçülür.

Depolama (git dışı, users/):
- ``sinyal_market.jsonl`` : append-only sinyal yayınları
- ``sinyal_abonelik.json``: kullanıcı -> abone olduğu sağlayıcılar

Emir göndermez; verdict her zaman NO-GO.
"""
from __future__ import annotations

import json
import pathlib
import time
from typing import Any

from ui import auth

YONLER = ("AL", "SAT", "BUY", "SELL", "LONG", "SHORT")


def _yol() -> pathlib.Path:
    return pathlib.Path(auth.USERS_DIR) / "sinyal_market.jsonl"


def _abone_yolu() -> pathlib.Path:
    return pathlib.Path(auth.USERS_DIR) / "sinyal_abonelik.json"


def _oku() -> list[dict[str, Any]]:
    try:
        satirlar = _yol().read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for s in satirlar:
        try:
            r = json.loads(s)
        except ValueError:
            continue
        if isinstance(r, dict):
            out.append(r)
    return out


def _abonelikler() -> dict[str, list[str]]:
    try:
        d = json.loads(_abone_yolu().read_text(encoding="utf-8"))
        return {str(k): [str(x) for x in v] for k, v in d.items()
                if isinstance(v, list)} if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _abonelik_yaz(d: dict[str, list[str]]) -> None:
    y = _abone_yolu()
    y.parent.mkdir(parents=True, exist_ok=True)
    y.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")


def _temiz_sinyal(s: Any) -> dict[str, Any] | None:
    if not isinstance(s, dict):
        return None
    sym = str(s.get("symbol") or "").strip().upper()
    yon = str(s.get("side") or "").strip().upper()
    try:
        fiyat = float(s.get("price") or 0)
    except (TypeError, ValueError):
        return None
    if not sym or yon not in YONLER or fiyat <= 0:
        return None
    return {"symbol": sym, "side": yon, "price": round(fiyat, 8)}


def yayinla(saglayici: str, sinyaller: list[Any], *, baslik: str = "") -> dict[str, Any]:
    """Sinyalleri market defterine yaz (append-only)."""
    ad = str(saglayici or "").strip()
    if not ad:
        return {"ok": False, "reason": "saglayici_yok", "live_allowed": False}
    temiz = [x for x in (_temiz_sinyal(s) for s in (sinyaller or [])) if x]
    if not temiz:
        return {"ok": False, "reason": "gecerli_sinyal_yok", "live_allowed": False}
    kayit = {"saglayici": ad, "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
             "ts": time.time(), "baslik": str(baslik)[:120], "sinyaller": temiz,
             "verdict": "NO-GO", "live_allowed": False}
    yol = _yol()
    yol.parent.mkdir(parents=True, exist_ok=True)
    with yol.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(kayit, ensure_ascii=False) + "\n")
    return {"ok": True, "kayit": kayit, "sinyal_sayisi": len(temiz),
            "verdict": "NO-GO", "live_allowed": False, "go": False}


def liste(limit: int = 100) -> dict[str, Any]:
    """Sağlayıcı bazında son sinyaller (en yeni önce)."""
    kayitlar = _oku()
    saglayicilar: dict[str, dict[str, Any]] = {}
    for r in kayitlar:
        ad = str(r.get("saglayici") or "?")
        s = saglayicilar.setdefault(ad, {"saglayici": ad, "yayin": 0,
                                        "sinyal": 0, "son_at": None,
                                        "son_sinyaller": []})
        s["yayin"] += 1
        s["sinyal"] += len(r.get("sinyaller") or [])
        s["son_at"] = r.get("at")
        s["son_sinyaller"] = (r.get("sinyaller") or [])[-3:]
    sirali = sorted(saglayicilar.values(), key=lambda x: str(x["son_at"] or ""),
                    reverse=True)
    return {"ok": True, "saglayici_sayisi": len(sirali),
            "toplam_sinyal": sum(s["sinyal"] for s in sirali),
            "saglayicilar": sirali[:max(int(limit), 1)],
            "verdict": "NO-GO", "live_allowed": False}


def abone_ol(kullanici: str, saglayici: str, *, takip: bool = True) -> dict[str, Any]:
    """Bir sağlayıcıya abone ol (veya takibi bırak)."""
    ad = str(kullanici or "").strip()
    sg = str(saglayici or "").strip()
    if not ad or not sg or ad == sg:
        return {"ok": False, "reason": "gecersiz", "live_allowed": False}
    d = _abonelikler()
    liste_ = d.setdefault(ad, [])
    if takip and sg not in liste_:
        liste_.append(sg)
    elif not takip and sg in liste_:
        liste_.remove(sg)
    if not liste_:
        d.pop(ad, None)
    _abonelik_yaz(d)
    return {"ok": True, "kullanici": ad, "abonelikler": d.get(ad, []),
            "live_allowed": False, "go": False}


def abonelikler(kullanici: str) -> dict[str, Any]:
    return {"ok": True, "kullanici": str(kullanici),
            "abonelikler": _abonelikler().get(str(kullanici), []),
            "live_allowed": False}


def takip_et(kullanici: str, sermaye: float, *,
             kopya_orani: float = 0.10, max_pozisyon: int = 2,
             komisyon_pct: float = 0.0010) -> dict[str, Any]:
    """Abone olunan sağlayıcıların TÜM sinyallerini kâğıt olarak taklit et."""
    from ui import copy_trading

    ab = _abonelikler().get(str(kullanici), [])
    if not ab:
        return {"ok": False, "reason": "abonelik_yok", "live_allowed": False}
    sinyaller: list[dict[str, Any]] = []
    for r in _oku():
        if str(r.get("saglayici")) in ab:
            sinyaller.extend(r.get("sinyaller") or [])
    sonuc = copy_trading.kopyala(sinyaller, sermaye, kopya_orani=kopya_orani,
                                max_pozisyon=max_pozisyon,
                                komisyon_pct=komisyon_pct)
    return {**sonuc, "kullanici": str(kullanici), "abonelikler": ab}


def analiz() -> dict[str, Any]:
    return {"model": "yerel sinyal marketi + kagit takip",
            "defter": str(_yol()),
            "verdict": "NO-GO", "live_allowed": False}


__all__ = ["YONLER", "yayinla", "liste", "abone_ol", "abonelikler",
           "takip_et", "analiz"]

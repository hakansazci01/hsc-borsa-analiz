# -*- coding: utf-8 -*-
"""::DEV236 — KULLANICI KOŞULLU ALIM/SATIM KURALLARI.

Kullanıcı: "şu kadar olursa al, böyle olursa bekle, öngörü neyi
gösteriyorsa ona sat, limit belirtmeler, hatırlatmalar" istiyor.

Bu modül kullanıcının kendi kurallarını kaydeder, gerçek fiyat ve
olasılık/öngörü ile değerlendirir ve tetiklenen sinyalleri deftere yazar.
Kurallar OTOMATİK GERÇEK EMİR GÖNDERMEZ; yalnızca hatırlatma/sinyal
üretir. Gerçek emir için mevcut kullanıcı onaylı emir yolu kullanılır.
"""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Any

from ui import auth, order_gate

ROOT = Path(__file__).resolve().parent.parent
KOŞUL_TIPLERI = ("price_below", "price_above", "prob_above",
                 "prob_below", "forecast")
AKSİYONLAR = ("AL", "SAT", "BEKLE", "HATIRLAT")


def _klasor(user: Any) -> Path:
    try:
        return Path(auth.user_dir(user))
    except Exception:
        return ROOT / "users" / "kurallar"


def _dosya(user: Any) -> Path:
    return _klasor(user) / "kullanici_kurallari.json"


def _sinyal(user: Any) -> Path:
    return _klasor(user) / "kural_sinyalleri.jsonl"


def _oku(path: Path, default: Any) -> Any:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, type(default)) else default
    except (OSError, ValueError):
        return default


def listele(user: Any) -> list[dict[str, Any]]:
    data = _oku(_dosya(user), {})
    return list(data.get("rules", []))


def _kaydet(user: Any, rules: list[dict[str, Any]]) -> None:
    p = _dosya(user)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"rules": rules}, ensure_ascii=False, indent=2),
                 encoding="utf-8")


def ekle(user: Any, *, symbol: str, condition_type: str, value: float,
         action: str, limit_pct: float = 0.0, qty: float = 0.0,
         one_shot: bool = True, notify: bool = True) -> dict[str, Any]:
    if condition_type not in KOŞUL_TIPLERI:
        return {"ok": False, "reason": "Geçersiz koşul tipi"}
    if action not in AKSİYONLAR:
        return {"ok": False, "reason": "Geçersiz aksiyon"}
    if float(value) < 0:
        return {"ok": False, "reason": "Eşik negatif olamaz"}
    rules = listele(user)
    kural = {
        "id": uuid.uuid4().hex[:8], "symbol": str(symbol).upper(),
        "condition": {"type": condition_type, "value": float(value)},
        "action": action, "limit_pct": float(limit_pct),
        "qty": float(qty), "one_shot": bool(one_shot),
        "notify": bool(notify), "enabled": True,
        "created": time.time(), "last_triggered": None, "trigger_count": 0,
    }
    rules.append(kural)
    _kaydet(user, rules)
    return {"ok": True, "rule": kural}


def guncelle(user: Any, rule_id: str, **changes: Any) -> dict[str, Any]:
    rules = listele(user)
    for r in rules:
        if r.get("id") == rule_id:
            for k, v in changes.items():
                if k in ("enabled", "one_shot", "notify"):
                    r[k] = bool(v)
            _kaydet(user, rules)
            return {"ok": True, "rule": r}
    return {"ok": False, "reason": "Kural bulunamadı"}


def sil(user: Any, rule_id: str) -> dict[str, Any]:
    rules = [r for r in listele(user) if r.get("id") != rule_id]
    _kaydet(user, rules)
    return {"ok": True}


def _esik_saglandi(kural: dict[str, Any], fiyat: float,
                   olasilik: float | None, ongoru: str | None) -> bool:
    c = kural.get("condition") or {}
    tip = c.get("type")
    hedef = float(c.get("value", 0))
    if tip == "price_below":
        return fiyat <= hedef if hedef > 0 else False
    if tip == "price_above":
        return fiyat >= hedef
    if tip == "prob_above":
        return olasilik is not None and olasilik * 100.0 >= hedef
    if tip == "prob_below":
        return olasilik is not None and olasilik * 100.0 <= hedef
    if tip == "forecast":
        return ongoru is not None and ongoru.upper() == (
            "AL" if hedef >= 50 else "SAT" if hedef <= 49 else "BEKLE")
    return False


def degerlendir(user: Any, *, prices: dict[str, float],
                probabilities: dict[str, float] | None = None,
                forecasts: dict[str, str] | None = None,
                bildir: bool = False) -> list[dict[str, Any]]:
    """Koşulları değerlendir; tetiklenenleri deftere yaz, emir GÖNDERMEZ."""
    gate = order_gate.status()
    if not gate.get("paper_only") or gate.get("live_allowed"):
        return []
    probs = probabilities or {}
    fcs = forecasts or {}
    rules = listele(user)
    tetiklenen: list[dict[str, Any]] = []
    degisti = False
    for r in rules:
        if not r.get("enabled"):
            continue
        sym = str(r.get("symbol", ""))
        if sym not in prices:
            continue
        if r.get("one_shot") and r.get("last_triggered"):
            continue
        fiyat = float(prices[sym])
        if not _esik_saglandi(r, fiyat, probs.get(sym), fcs.get(sym)):
            continue
        sinyal = {
            "ts": time.time(), "rule_id": r.get("id"), "symbol": sym,
            "action": r.get("action"), "price": fiyat,
            "probability": probs.get(sym), "forecast": fcs.get(sym),
            "limit_pct": r.get("limit_pct", 0.0), "qty": r.get("qty", 0.0),
            "order_sent": False, "verdict": "NO-GO",
        }
        p = _sinyal(user)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(sinyal, ensure_ascii=False, sort_keys=True) + "\n")
        r["last_triggered"] = sinyal["ts"]
        r["trigger_count"] = int(r.get("trigger_count", 0)) + 1
        degisti = True
        tetiklenen.append(sinyal)
        if bildir and r.get("notify"):
            try:
                from ui import notify

                notify.send_notification(
                    f"{sym} kural tetiklendi: {r.get('action')} @ {fiyat:.4f}")
            except Exception:
                pass
    if degisti:
        _kaydet(user, rules)
    return tetiklenen


def degerlendir_hepsi(*, prices: dict[str, float],
                     probabilities: dict[str, float] | None = None,
                     forecasts: dict[str, str] | None = None,
                     bildir: bool = True) -> list[dict[str, Any]]:
    """Tüm kullanıcıların kurallarını arka plan turunda değerlendir."""
    cikti: list[dict[str, Any]] = []
    kok = ROOT / "users"
    try:
        adlar = [p for p in kok.iterdir() if p.is_dir()
                 and (p / "kullanici_kurallari.json").exists()]
    except OSError:
        adlar = []
    for p in adlar:
        try:
            cikti += degerlendir(p.name, prices=prices,
                                 probabilities=probabilities,
                                 forecasts=forecasts, bildir=bildir)
        except Exception:
            continue
    return cikti


def gecmis(user: Any, limit: int = 30) -> list[dict[str, Any]]:
    try:
        lines = _sinyal(user).read_text(encoding="utf-8").splitlines()
        return [json.loads(x) for x in lines[-limit:] if x.strip()]
    except (OSError, ValueError):
        return []

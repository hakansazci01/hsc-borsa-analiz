"""META 6. PARTİ — kağıt çalışma, uyarı, kurtarma, temizlik, mobil (salt okunur).

1) Gecikmeli gerçek veriyle kağıt çalışma, her karar loglu.
2) DURAKLAT/KAPAT geçişinde sessiz kalmayan neden kaydı.
3) Çökme sonrası son kontrol noktasından geri yükleme, çift emir YOK.
4) Ölü kod/modül taraması + kanıt raporu (silme YOK — güvenli).
5) Mobil ana ekran: sadece DURAKLAT, net kâr, neden.

HARD RULES: emir YOK, ağ YOK, yazma YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import math
from typing import Any


def _finite(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


# G1 --------------------------------------------------------------------------
def paper_run(decisions: Any, *, age_min: Any, max_age_min: float = 15.0) -> dict[str, Any]:
    if not isinstance(decisions, (list, tuple)):
        return {"ok": False, "reason": "paper:girdi_yok", "live_allowed": False}
    age = _finite(age_min)
    if age is None or age > max_age_min:
        return {"ok": False, "reason": "paper:gecikmeli_veri", "live_allowed": False}
    logged, skipped = [], 0
    for i, d in enumerate(decisions):
        if not isinstance(d, dict):
            skipped += 1
            continue
        item = dict(d)
        item.setdefault("decision_id", f"paper|{i}")
        item.setdefault("net_only", True)
        item["paper"] = True
        logged.append(item)
    return {"ok": True, "logged": logged, "count": len(logged),
            "skipped": skipped, "orders_placed": 0, "live_allowed": False}


# G2 --------------------------------------------------------------------------
def transition_notice(previous: str, new: str, reason: Any) -> dict[str, Any]:
    old, cur = str(previous or "").strip().upper(), str(new or "").strip().upper()
    if old == cur or cur not in ("DURAKLAT", "KAPAT"):
        return {"ok": True, "notice_required": False, "live_allowed": False}
    text = str(reason or "").strip()
    return {
        "ok": True, "notice_required": True, "level": "KAPAT" if cur == "KAPAT" else "UYARI",
        "message": f"{old} -> {cur}: {text or 'neden belirtilmedi'}",
        "silent": False, "live_allowed": False,
    }


# G3 --------------------------------------------------------------------------
def recovery_plan(last_checkpoint: Any, known_order_ids: Any) -> dict[str, Any]:
    cp = last_checkpoint if isinstance(last_checkpoint, dict) else {}
    known = set(known_order_ids or []) if isinstance(known_order_ids, (list, tuple, set)) else set()
    pending = str(cp.get("order_id", "")) if cp.get("order_id") else ""
    duplicate = bool(pending and pending in known)
    return {
        "ok": True,
        "restore_from": str(cp.get("id", "checkpoint"))[:60],
        "state": str(cp.get("state", "DURAKLAT"))[:20],
        "pending_order_id": pending or None,
        "resend_required": bool(pending and not duplicate),
        "duplicate": duplicate,
        "reason": "recovery:zaten_gonderildi" if duplicate else "",
        "live_allowed": False,
    }


# G4 --------------------------------------------------------------------------
def dead_code_report(modules: Any, referenced: Any) -> dict[str, Any]:
    mods = set(modules or []) if isinstance(modules, (list, tuple, set)) else set()
    refs = set(referenced or []) if isinstance(referenced, (list, tuple, set)) else set()
    dead = sorted(m for m in mods if m not in refs)
    return {
        "ok": True, "scanned": len(mods), "dead_count": len(dead),
        "dead": dead[:40],
        "action": "RAPORLANDI — silme yapilmadi (dinamik import riski)",
        "live_allowed": False,
    }


# G5 --------------------------------------------------------------------------
def mobile_screen(durum: str, net_pct: Any, neden: Any) -> dict[str, Any]:
    state = str(durum or "").strip().upper()
    if state not in ("DEVAM", "DURAKLAT", "KAPAT"):
        state = "DURAKLAT"
    net = _finite(net_pct)
    return {
        "durum": state,
        "net_kar": f"{net:.4f}%" if net is not None else "—",
        "neden": str(neden or "—")[:120],
        "fields": 3,
        "live_allowed": False,
    }

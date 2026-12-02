# -*- coding: utf-8 -*-
"""NO-GO İZLEME + OTOMATİK UYARI + GÜNLÜK RAPOR — Meta ::HATIRLAT8.

Sistem izlemede ama kontroller elle bakılıyordu; GO koşulu değişirse fark
edilmezdi. Bu modül durum anlık görüntüsü alır, değişimleri tespit eder ve
append-only uyarı defterine yazar. Ağ çağrısı YOK (bildirim mevcut ui.notify
katmanına bırakılır), emir YOK.

HARD RULES: emir YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Any

from ui import auth

ALERT_FILENAME = "go_alerts.jsonl"
ALERT_PATH: Path | None = None

WATCHED = ("edge_go", "paper_only", "live", "armed", "verdict", "cost_regime_ok")


def _path() -> Path:
    return Path(ALERT_PATH) if ALERT_PATH is not None else Path(auth.USERS_DIR) / ALERT_FILENAME


def snapshot(*, edge_go: bool = False, paper_only: bool = True,
             live: bool = False, armed: bool = False,
             verdict: str = "NO-GO", cost_regime_ok: bool = True) -> dict[str, Any]:
    """Durum anlık görüntüsü — tüm alanlar fail-closed varsayılan."""
    return {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "ts": time.time(),
            "edge_go": bool(edge_go), "paper_only": bool(paper_only),
            "live": bool(live), "armed": bool(armed),
            "verdict": str(verdict), "cost_regime_ok": bool(cost_regime_ok),
            "live_allowed": False}


def compare(previous: Any, current: Any) -> dict[str, Any]:
    """İzlenen alanlardaki değişimleri bul; risk artışını KRİTİK işaretle."""
    if not isinstance(previous, dict) or not isinstance(current, dict):
        return {"ok": False, "reason": "karsilastirma:veri_yok", "live_allowed": False}
    changes = []
    for key in WATCHED:
        old, new = previous.get(key), current.get(key)
        if old == new:
            continue
        critical = key in ("edge_go", "live", "armed", "paper_only") and bool(new) in (True,)
        if key == "paper_only" and new is False:
            critical = True
        if key == "verdict" and str(new).upper() not in ("NO-GO", "NO_GO"):
            critical = True
        changes.append({"field": key, "from": old, "to": new,
                        "severity": "KRITIK" if critical else "BILGI"})
    return {"ok": True, "changes": changes, "changed": bool(changes),
            "critical": any(c["severity"] == "KRITIK" for c in changes),
            "live_allowed": False}


def record(changes: Any, *, path: str | Path | None = None) -> dict[str, Any]:
    """Değişimleri append-only deftere yaz (uyarı = kayıt, emir değil)."""
    items = changes if isinstance(changes, list) else [changes]
    p = Path(path) if path is not None else _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    written = 0
    with p.open("a", encoding="utf-8") as fh:
        for c in items:
            if not isinstance(c, dict) or not c.get("field"):
                continue
            rec = {"id": uuid.uuid4().hex[:12], "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                   "ts": time.time(), "field": c.get("field"),
                   "from": c.get("from"), "to": c.get("to"),
                   "severity": c.get("severity", "BILGI"),
                   "paper_only": True, "live_allowed": False}
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            written += 1
    return {"ok": True, "written": written, "live_allowed": False}


def read_alerts(limit: int = 50, *, path: str | Path | None = None) -> list[dict[str, Any]]:
    p = Path(path) if path is not None else _path()
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(obj, dict):
            out.append(obj)
    return out[-int(limit):]


def daily_report(*, alerts: Any = None, current: Any = None) -> dict[str, Any]:
    """Günlük izleme raporu (salt okunur metin)."""
    ev = list(alerts if alerts is not None else read_alerts(50))
    cur = current if isinstance(current, dict) else snapshot()
    crit = [a for a in ev if a.get("severity") == "KRITIK"]
    text = (
        "# NO-GO İZLEME — GÜNLÜK RAPOR\n\n"
        f"- Anlık karar: **{cur.get('verdict', 'NO-GO')}**\n"
        f"- edge_go: {cur.get('edge_go')} · paper_only: {cur.get('paper_only')} · "
        f"live: {cur.get('live')} · armed: {cur.get('armed')}\n"
        f"- Son 50 uyarıda KRİTİK değişim: {len(crit)}\n"
        f"- Uyarı defteri: `{ALERT_FILENAME}` (append-only)\n\n"
        "Bu rapor emir vermez; yalnızca izleme sağlar.\n"
    )
    return {"ok": True, "text": text, "critical_count": len(crit),
            "live_allowed": False}


def audit(*, previous: Any = None, current: Any = None) -> dict[str, Any]:
    """İzleme altyapısı denetimi — GO üretmez."""
    p = previous if isinstance(previous, dict) else snapshot()
    c = current if isinstance(current, dict) else snapshot()
    diff = compare(p, c)
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "changed": diff.get("changed", False) if diff["ok"] else False,
            "critical": diff.get("critical", False) if diff["ok"] else False,
            "reason": ("uyarı sistemi yalnızca NO-GO koşullarını izler; "
                       "GO kararı 4 kapı ve paper kanıtı gerektirir"),
            "live_allowed": False}

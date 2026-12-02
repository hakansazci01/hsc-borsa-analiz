# -*- coding: utf-8 -*-
"""GÜVENLİK KİLİDİ ALARM / LOG KURALLARI — Meta + Gemini ::DEV89.

Kill-switch veya HALT emir kapısını tetiklediğinde TEK bir olay kaydı yazılır
(5 dk aynı neden için tekrar edilmez). Bildirim yalnızca kullanıcının açtığı
kanallarla, genel neden metniyle gönderilir; bakiye/emir/secret YOK.
Salt okunur, gerçek emir YOK, NO-GO korunur.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

from ui import auth

LOG = Path(auth.USERS_DIR) / "gate_alerts.jsonl"
COOLDOWN_SEC = 300

RULES: dict[str, dict[str, str]] = {
    "kill_switch": {
        "trigger": "users/KILL_SWITCH veya eski STOP dosyaları mevcut",
        "action": "Tüm yazma emirleri en alt ağ kapısında RED",
        "notify": "Kullanıcı kanalları açıksa genel neden bildirimi",
    },
    "halt": {
        "trigger": "HALT_STATE içindeki until zamanı henüz dolmadı",
        "action": "Tüm yazma emirleri RED; insan onayı olmadan açılmaz",
        "notify": "Kullanıcı kanalları açıksa genel neden bildirimi",
    },
    "halt_state_okunamadı": {
        "trigger": "HALT_STATE bozuk JSON / PermissionError / OSError",
        "action": "Fail-closed: emir geçmez, neden kodu yazılır",
        "notify": "Kullanıcı kanalları açıksa genel neden bildirimi",
    },
}


def _rows() -> list[dict[str, Any]]:
    try:
        return [json.loads(line) for line in
                LOG.read_text(encoding="utf-8").splitlines()
                if line.strip() and line.startswith("{")]
    except (OSError, ValueError):
        return []


def record_if_new(trip: str, source: str = "order_gateway",
                  *, notify: bool = True) -> dict[str, Any]:
    """Aynı neden 5 dk içinde tekrarlarsa yeni kayıt/bildirim YOK."""
    reason = str(trip or "bilinmeyen")[:120]
    now = time.time()
    for row in reversed(_rows()):
        if str(row.get("trip")) == reason and now - float(row.get("ts", 0)) < COOLDOWN_SEC:
            return {"ok": True, "recorded": False, "reason": "cooldown",
                    "go": False, "verdict": "NO-GO", "live_allowed": False}
    row = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "ts": now,
           "trip": reason, "source": str(source)[:60],
           "verdict": "NO-GO", "live_allowed": False}
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError:
        return {"ok": False, "recorded": False, "reason": "log_yazilamadi",
                "go": False, "verdict": "NO-GO", "live_allowed": False}

    if notify:
        try:
            from ui import autonomous_ops as ops

            ops.send_explain("HSC GÜVENLİK KİLİDİ",
                             f"Emir kapısı tetiklendi: {reason} — gerçek emir YOK")
        except Exception:
            pass
    return {"ok": True, "recorded": True, "trip": reason,
            "go": False, "verdict": "NO-GO", "live_allowed": False}


def recent(limit: int = 50) -> list[dict[str, Any]]:
    return _rows()[-max(1, int(limit)):]


def snapshot() -> dict[str, Any]:
    return {"ok": True, "rules": RULES, "events": recent(50),
            "cooldown_sec": COOLDOWN_SEC, "go": False, "verdict": "NO-GO",
            "live_allowed": False,
            "reason": "kilitleme olayları salt okunur kayıt; finansal detay YOK"}

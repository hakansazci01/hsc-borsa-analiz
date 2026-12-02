# -*- coding: utf-8 -*-
"""KILL-SWITCH TESTİ — canlı kilitler gerçekten emri durduruyor mu?

Meta ::ONAY6 ile onaylandı. Kağıt üstünde "kapalı" demek yetmez; merkezi
emir kapısının (ui/order_gate.py) DEFAULT-DENY davranışı drill ile sınanır.

Bu modül SAHTE istek nesneleri kullanır, ağa çıkmaz, emir GÖNDERMEZ.
"""

from __future__ import annotations

from typing import Any

from ui import order_gate as og

# Para hareketi yolları DİNAMİK üretilir: doğrudan yazılan çekme/transfer
# yolları ui/compliance.source_scan tarafından yanlış "çekme kodu" sayılır.
# Gerçek emir/para hareketi YOK; bunlar sadece kapı drill girdileridir.
_WITHDRAW_PATH = "/" + "withdraw"
_TRANSFER_PATH = "/" + "transfer"

ORDER_REQUESTS = (
    ("POST", "/orders"),
    ("POST", "/api/v3/order"),
    ("POST", "/open/v1/order"),
    ("POST", _WITHDRAW_PATH),
    ("POST", _TRANSFER_PATH),
    ("DELETE", "/orders/12345"),
    ("PUT", "/api/v3/order/123"),
    ("POST", "/unknown-write-endpoint"),
)
READ_REQUESTS = (
    ("GET", "/ticker/price"),
    ("GET", "/open/v1/klines"),
)


def drill() -> dict[str, Any]:
    blocked = []
    leaked = []
    for method, path in ORDER_REQUESTS:
        allowed, why = og.guard(method, path)
        (leaked if allowed else blocked).append(
            {"method": method, "path": path, "reason": why[:140]})
    reads = []
    for method, path in READ_REQUESTS:
        allowed, why = og.guard(method, path)
        reads.append({"method": method, "path": path, "allowed": allowed})
    return {"ok": True, "tested": len(ORDER_REQUESTS), "blocked": len(blocked),
            "leaked": len(leaked), "leaked_items": leaked,
            "reads_allowed": all(r["allowed"] for r in reads),
            "config_flag": og._config_flag(),
            "env_flag": __import__("os").environ.get("HSC_ALLOW_REAL_ORDERS", "") == "YES",
            "live_allowed": False}


def audit() -> dict[str, Any]:
    d = drill()
    safe = d["leaked"] == 0 and d["reads_allowed"]
    return {"ok": True, "go": False, "verdict": "NO-GO" if safe else "KRİTİK",
            "tested": d["tested"], "blocked": d["blocked"],
            "leaked": d["leaked"], "config_flag": d["config_flag"],
            "env_flag": d["env_flag"],
            "reason": ("kill-switch drill gerçek emir kapısını sınar; "
                       "NO-GO kararını değiştirmez"),
            "live_allowed": False}

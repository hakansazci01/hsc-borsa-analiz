# -*- coding: utf-8 -*-
"""Meta + Gemini ::DEV79 — TÜM uç noktalarda GO/live/armed sözleşmesi.

Hiçbir uç nokta (GET veya POST), hiçbir yanıt derinliğinde `go`, `live`,
`live_allowed`, `armed`, `auto_run`, `edge_go` veya `verdict: GO` üretemez.
Paper-only kilit regresiyonu; emir gönderilmez.
"""
from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from backend.app.main import app

FORBIDDEN_FLAGS = ("go", "live", "live_allowed", "armed", "auto_run",
                   "edge_go", "live_trading", "real_orders", "order_sent")
SKIP_PATHS = {"/openapi.json", "/docs", "/docs/oauth2-redirect", "/redoc"}
PARAMS = {"t": "", "criterion": "DSR ≥ 0.95", "limit": 100,
          "symbol": "BTC_TRY", "port": 8010, "device": "mobil",
          "phone": "+905321234567", "version": "yok"}
POST_PAYLOADS: dict[str, dict[str, Any]] = {
    "/experiment-config": {"criterion": "DSR ≥ 0.95"},
    "/evidence-archive/build": {},
    "/evidence-chain/report": {},
    "/install/link": {"target": "mobile", "phone": "+905321234567",
                      "ttl_sec": 600, "port": 8010},
    "/device/command": {"action": "status_request", "target": "mobil"},
    "/experiment-log": {"criterion": "DSR ≥ 0.95", "metric": "net_pct",
                        "value": 0.0, "note": "contract-test"},
    "/params/snapshot": {},
    "/portfolio/refresh": {},
}


def _walk(obj: Any, where: str, seen: set[int]) -> None:
    if id(obj) in seen:
        return
    seen.add(id(obj))
    if isinstance(obj, dict):
        for key, value in obj.items():
            k = str(key).lower()
            if k in FORBIDDEN_FLAGS:
                assert value is not True, f"{where}: {key}=True"
            if k == "verdict":
                assert str(value).upper() != "GO", f"{where}: verdict=GO"
            _walk(value, where, seen)
    elif isinstance(obj, (list, tuple)):
        for item in obj:
            _walk(item, where, seen)


def _assert_contract(response: Any, where: str) -> None:
    assert response.status_code < 500, f"{where}: HTTP {response.status_code}"
    try:
        body = response.json()
    except Exception:
        return
    _walk(body, where, set())


def test_detector_catches_nested_flags():
    """Pozitif kontrol: dedektör GO/live bayrağını derinlikte yakalamalı."""
    import pytest

    for bad in ({"go": True}, {"outer": [{"live_allowed": True}]},
                {"modules": {"x": {"verdict": "GO"}}}):
        with pytest.raises(AssertionError):
            _walk(bad, "kontrol", set())
    _walk({"ok": True, "go": False, "verdict": "NO-GO"}, "kontrol", set())


def test_all_get_endpoints_never_claim_go_or_live():
    checked = 0
    with TestClient(app) as c:
        for route in app.routes:
            path = getattr(route, "path", "")
            if path in SKIP_PATHS or "GET" not in (getattr(route, "methods", None) or set()):
                continue
            checked += 1
            _assert_contract(c.get(path, params=PARAMS), f"GET {path}")
    assert checked >= 40, f"beklenenden az GET uç noktası tarandı: {checked}"


def test_all_post_endpoints_never_claim_go_or_live():
    checked = 0
    with TestClient(app) as c:
        for route in app.routes:
            path = getattr(route, "path", "")
            if "POST" not in (getattr(route, "methods", None) or set()):
                continue
            checked += 1
            payload = POST_PAYLOADS.get(path, {"version": "yok"})
            _assert_contract(c.post(path, json=payload), f"POST {path}")
    assert checked >= 8, f"beklenenden az POST uç noktası tarandı: {checked}"


def test_order_gate_stays_locked():
    from ui import order_gate

    state = order_gate.status()
    assert state.get("paper_only") is True
    assert state.get("config_flag") is False and state.get("env_flag") is False
    assert state.get("edge_go") is False
    allowed, _ = order_gate.guard("POST", "/open/v1/order")
    assert allowed is False

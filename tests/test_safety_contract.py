"""Meta ::DEV69 — TÜM endpoint'lerde paper-only güvenlik sözleşmesi.

Hiçbir yanıt `go` / `live_allowed` / `armed` / `auto_run` True olamaz;
`verdict` varsa NO-GO olmalı; secret alanı sızdırılmamalı. Test-only,
üretim kodu değiştirmez.
"""
from __future__ import annotations

import os
from typing import Any

import yaml
from fastapi.testclient import TestClient

from backend.app.main import ALLOWED_ACTIONS, app

FORBIDDEN_TRUE = ("go", "live_allowed", "armed", "live", "auto_run",
                  "executable", "paper_go")
SECRET_KEYS = ("api_key", "secret", "password", "private_key", "access_token")
SAFE_PARAMS = {"t": "", "criterion": "DSR ≥ 0.95", "limit": 100,
               "symbol": "BTC_TRY", "port": 8010, "device": "mobil"}


def _walk(obj: Any):
    if isinstance(obj, dict):
        yield obj
        for value in obj.values():
            yield from _walk(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from _walk(value)


def test_config_and_command_allowlist():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(root, "config.yaml"), encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh) or {}
    assert (cfg.get("security") or {}).get("allow_real_orders", False) is False
    assert os.environ.get("HSC_ALLOW_REAL_ORDERS", "") != "YES"
    for action in ALLOWED_ACTIONS:
        low = action.lower()
        assert not any(x in low for x in (
            "order", "buy", "sell", "trade", "withdraw", "transfer"))


def test_all_get_endpoints_never_true():
    checked = 0
    with TestClient(app) as client:
        for route in app.routes:
            path = getattr(route, "path", "")
            methods = getattr(route, "methods", None)
            if not path.startswith("/") or methods is None or "GET" not in methods:
                continue
            if "{" in path or not hasattr(route, "dependant"):
                continue
            resp = client.get(path, params=SAFE_PARAMS)
            if resp.status_code >= 400:
                continue
            if not resp.headers.get("content-type", "").startswith("application/json"):
                continue
            payload = resp.json()
            checked += 1
            for node in _walk(payload):
                for key, value in node.items():
                    if key in FORBIDDEN_TRUE:
                        assert value is not True, f"{path}: {key}=True"
                    assert key not in SECRET_KEYS, f"{path}: {key} sızıntısı"
                if "verdict" in node:
                    assert str(node["verdict"]).upper() == "NO-GO", path
    assert checked >= 40, f"yetersiz endpoint kontrolü: {checked}"

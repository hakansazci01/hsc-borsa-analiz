"""Meta ::DEV5 — NO-GO negatif güvenlik testleri. Canlı emir ASLA."""
from __future__ import annotations

import ast
import os
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
FORBIDDEN_CALLS = {"place_live_order", "create_order", "create_margin_order",
                   "futures_order", "send_live_order"}


def test_live_flags_closed_in_real_config():
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    sec = cfg.get("security") or {}
    trd = cfg.get("trading") or {}
    live = cfg.get("live_trading") or {}
    assert sec.get("allow_real_orders") is False
    assert sec.get("withdraw_permission") is False
    assert trd.get("live") is False and trd.get("armed") is False
    assert live.get("enabled") is not True
    assert os.environ.get("HSC_ALLOW_REAL_ORDERS") != "YES"


def test_order_gate_denies_all_writes():
    from ui import order_gate

    assert order_gate.allow_real_orders() is False
    for method, path in (("POST", "/orders"), ("POST", "/api/v3/order"),
                         ("DELETE", "/orders/1"), ("PUT", "/order/1")):
        allowed, _ = order_gate.guard(method, path)
        assert allowed is False


def test_no_direct_live_order_calls_in_backend():
    """Backend'de doğrudan gerçek emir çağrısı olmamalı (AST taraması)."""
    bad = []
    for path in (ROOT / "backend").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                name = node.func.attr if isinstance(node.func, ast.Attribute) \
                    else getattr(node.func, "id", "")
                if name in FORBIDDEN_CALLS:
                    bad.append(f"{path.name}:{node.lineno}:{name}")
    assert not bad, "canli emir cagrisi: " + ", ".join(bad)

# -*- coding: utf-8 -*-
"""::DEV87 — bot frenleri istisnada FAIL-CLOSED (asla emir geçmez)."""
from __future__ import annotations

from pathlib import Path

from ui import tr_scalper as t

ROOT = Path(__file__).resolve().parent.parent


def test_brakes_block_fail_closed(monkeypatch):
    import ui.risk_brakes as rb

    monkeypatch.setattr(t.market_regime, "regime",
                        lambda s: {"bear": False, "reason": "test"})
    monkeypatch.setattr(rb, "update_from_history", lambda h: None)

    def _boom():
        raise RuntimeError("bozuk fren state")

    monkeypatch.setattr(rb, "daily_loss_breached", _boom)
    reason = t.brakes_block("BTC_TRY")
    assert isinstance(reason, str) and reason
    assert "FREN KONTROLÜ BAŞARISIZ" in reason


def test_kill_switch_fail_closed(monkeypatch):
    import ui.risk_brakes as rb

    monkeypatch.setattr(t, "stop_requested", lambda: False)
    monkeypatch.setattr(t, "config_gate", lambda: [])
    monkeypatch.setattr(t, "_load", lambda: {"history": []})
    monkeypatch.setattr(rb, "update_from_history", lambda h: None)

    def _boom():
        raise OSError("disk okunamadi")

    monkeypatch.setattr(rb, "daily_loss_breached", _boom)
    assert t.kill_switch() is True  # kilit AÇIK kabul edilmez


def test_check_gate_import_error_blocks_buy():
    src = (ROOT / "ui" / "tr_scalper.py").read_text(encoding="utf-8")
    assert "güvenlik kapıları yüklenemedi" in src
    assert "except ImportError:\n        pass\n    gates = config_gate()" not in src


def test_decision_brakes_fail_closed():
    src = (ROOT / "ui" / "autonomous.py").read_text(encoding="utf-8")
    assert "fren kontrolü başarısız" in src
    assert "OPEN YOK" in src

# -*- coding: utf-8 -*-
"""::DEV — haftalık zarar freni (ISO hafta, yerel saat, fail-closed).

Belge §4/§7: günlük limit tek günü korur; üst üste üç gün %3 zararda
günlük fren hiç tetiklenmez. Haftalık limit bu boşluğu kapatır.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from ui import check_gate, kill_switch, risk_brakes as rb


@pytest.fixture
def izole(monkeypatch, tmp_path):
    monkeypatch.setattr(rb, "STATE", tmp_path / "risk.json")
    monkeypatch.setattr(rb.state_store, "audit", lambda *a, **k: {})
    halted: list[str] = []
    monkeypatch.setattr(rb, "_halt_weekly_loss",
                        lambda: halted.append("weekly_loss") or True)
    return halted


def test_iso_hafta_anahtari():
    # 29.11 Pazar → W48; 30.11 Pazartesi → W49 (ISO hafta Pazartesi başlar).
    assert rb.week_key("2026-11-29") == "2026-W48"
    assert rb.week_key("2026-11-30") == "2026-W49"
    assert rb.week_key("2026-12-01") == "2026-W49"
    assert rb.week_key("2025-01-01") == "2025-W01"
    assert rb.week_key("") == ""


def test_haftalik_limit_dinamik_ve_fail_closed(izole):
    rb.STATE.write_text(json.dumps({
        "week": rb.week_key(), "week_open_balance": 500.0,
        "week_realized_pnl": 0.0, "week_unrealized_pnl": 0.0,
    }), encoding="utf-8")
    assert round(rb.weekly_loss_limit(), 2) == 20.0  # %4
    assert rb.WEEKLY_LOSS_PCT == 0.04

    # Bayat hafta anahtarı / okunamaz bakiye → serbest DEĞİL, engelli.
    rb.STATE.write_text(json.dumps({
        "week": "2020-W01", "week_open_balance": 500.0,
    }), encoding="utf-8")
    assert rb.weekly_loss_limit() == rb.LIMITS_UNREADABLE
    breached, msg = rb.weekly_loss_breached()
    assert breached is True and "fail-closed" in msg

    rb.STATE.write_text(json.dumps({
        "week": rb.week_key(), "week_open_balance": 0,
    }), encoding="utf-8")
    assert rb.weekly_loss_limit() == rb.LIMITS_UNREADABLE


def test_haftalik_breach_halt_yazar(izole):
    rb.STATE.write_text(json.dumps({
        "week": rb.week_key(), "week_open_balance": 500.0,
        "week_realized_pnl": -20.0, "week_unrealized_pnl": 0.0,
    }), encoding="utf-8")
    breached, msg = rb.weekly_loss_breached()
    assert breached is True
    assert "-20.00 TL" in msg and "haftalık" in msg
    assert izole == ["weekly_loss"]

    # Limit içinde kalırsa emir serbest.
    rb.STATE.write_text(json.dumps({
        "week": rb.week_key(), "week_open_balance": 500.0,
        "week_realized_pnl": -19.0, "week_unrealized_pnl": 0.0,
    }), encoding="utf-8")
    assert rb.weekly_loss_breached()[0] is False


def test_gunluk_ve_haftalik_pnl_birlikte_yazilir(izole):
    # ::DEV — ayrı _load() günlük PnL'yi silip günlük freni devre dışı bırakırdı.
    rb.STATE.write_text(json.dumps({
        "day": rb.today(), "day_open_balance": 1000.0,
        "week": rb.week_key(), "week_open_balance": 1000.0,
    }), encoding="utf-8")
    h = [{"net_pnl": -12.5, "exit_time": f"{rb.today()} 10:00:00"}]
    st = rb.update_from_history(h, unrealized=-2.5)
    assert st["day_realized_pnl"] == pytest.approx(-12.5)
    assert st["day_net_pnl"] == pytest.approx(-15.0)
    assert st["week_realized_pnl"] == pytest.approx(-12.5)
    assert st["week_net_pnl"] == pytest.approx(-15.0)
    # Diskte de ikisi birlikte durmalı (sonraki _load için).
    disk = json.loads(rb.STATE.read_text(encoding="utf-8"))
    assert disk["day_realized_pnl"] == pytest.approx(-12.5)
    assert disk["week_realized_pnl"] == pytest.approx(-12.5)


def test_haftalik_net_pnl_sadece_o_hafta_ve_net_pnl():
    h = [
        {"exit_time": "2026-11-25 10:00:00", "net_pnl": -5.0, "gross_pnl": 99},
        {"exit_time": "2026-12-02 10:00:00", "net_pnl": -3.0, "gross_pnl": 99},
        {"exit_time": "2026-11-28 10:00:00", "net_pnl": 1.0, "gross_pnl": 99},
    ]
    # 25.11 ve 28.11 → W48 (-5 + 1); 02.12 → W49 (dahil edilmez).
    assert rb.weekly_net_realized_pnl(h, week="2026-W48") == -4.0
    assert rb.weekly_net_realized_pnl(h, week="2026-W49") == -3.0
    assert rb.weekly_net_realized_pnl(h, week="2026-W48") != -95.0  # brüt sayılmaz


def test_gercek_emir_yollari_bagli():
    root = Path(__file__).resolve().parent.parent
    for name in ("check_gate.py", "autonomous.py", "tr_scalper.py",
                 "strategy_mode.py", "net_profit_engine.py"):
        src = (root / "ui" / name).read_text(encoding="utf-8")
        assert "weekly_loss_breached" in src, name
    # 20 kontrol sabit kalır; haftalık kontrol #4'e katlanır.
    assert len(check_gate.CHECKS) == 20
    cfg = (root / "config.yaml").read_text(encoding="utf-8")
    assert "weekly_loss_cap_pct: 4.0" in cfg
    assert "weekly_loss" in kill_switch.REASONS

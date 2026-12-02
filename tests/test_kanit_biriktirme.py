# -*- coding: utf-8 -*-
"""::DEV193 — gerçek geçmiş fiyatla kanıt biriktirme, emir YOK."""
from __future__ import annotations

import pandas as pd
import pytest

from ui import auth, kanit_biriktirme as kb
from ui import order_gate


def test_record_writes_jsonl_and_never_goes(tmp_path, monkeypatch):
    monkeypatch.setattr(auth, "USERS_DIR", tmp_path)
    frame = pd.DataFrame({"Close": [100.0 + i * 0.5 for i in range(40)]})
    src = lambda *_a, **_k: frame

    out = kb.record(symbols=["BTC_TRY"], sessions=3, price_source=src)
    assert out["ok"] is True and out["verdict"] == "NO-GO"
    assert out["live_allowed"] is False and out["ready"] is False
    assert out["sessions"] == 3
    assert (tmp_path / "kanit_gozlemleri.jsonl").exists()


def test_summary_reads_own_ledger(tmp_path, monkeypatch):
    monkeypatch.setattr(auth, "USERS_DIR", tmp_path)
    frame = pd.DataFrame({"Close": [100.0 - i * 0.4 for i in range(30)]})
    kb.record(symbols=["BTC_TRY"], sessions=2, price_source=lambda *_a, **_k: frame)
    s = kb.summary()
    assert s["sessions"] == 2
    assert s["trades"] >= 0
    assert s["go"] is False and s["live_allowed"] is False


def test_no_session_when_real_orders_allowed(monkeypatch):
    monkeypatch.setattr(order_gate, "status",
                        lambda: {"paper_only": False, "live_allowed": True})
    r = kb.session("BTC_TRY")
    assert r["ran"] is False and r["live_allowed"] is False

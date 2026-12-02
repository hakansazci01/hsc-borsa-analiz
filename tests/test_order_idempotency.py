"""Sipariş tekilliği testleri — emir YOK, canlı YOK."""

from __future__ import annotations

from ui import order_idempotency as oi


def test_client_id_deterministic():
    a = oi.client_order_id("BTC_TRY", "AL", 0.01, 50000, "n1")
    b = oi.client_order_id("BTC_TRY", "AL", 0.01, 50000, "n1")
    assert a == b and a.startswith("HSC-")
    assert a != oi.client_order_id("BTC_TRY", "SAT", 0.01, 50000, "n1")


def test_submit_duplicate_rejected(tmp_path):
    p = tmp_path / "idem.jsonl"
    oid = "HSC-TEST123"
    req = {"id": oid, "symbol": "BTC_TRY", "side": "AL"}
    r1 = oi.submit(req, path=p)
    r2 = oi.submit(req, path=p)
    assert r1["accepted"] is True and r1["duplicate"] is False
    assert r2["accepted"] is False and r2["duplicate"] is True
    assert oi.submit({}, path=p)["ok"] is False


def test_audit():
    a = oi.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False

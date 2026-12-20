"""İş 3/2 — Mutabakat: iki ardışık fark yeni girişi kilitler, tek fark kilitlemez.

Tüm yollar tmp_path; canlı users/ dosyalarına dokunulmaz.
"""
from __future__ import annotations

import json
import time

import pytest

from ui import bildirimler
from ui import reconciliation as rec
from ui import risk_brakes as rb

PHRASE = "CANLI-EMIR-ONAYLIYORUM"
FILTERS = {"minQty": 0.001, "stepSize": 0.001, "tickSize": 0.01,
           "minNotional": 10.0}
DRIFT = {"decisions": [{"id": "d1", "ts": 1}],
         "paper": [{"id": "p1", "ts": 2}],
         "observations": [{"id": "o1", "ts": 1}]}
CLEAN = {"decisions": [], "paper": [], "observations": []}


@pytest.fixture(autouse=True)
def _izole(monkeypatch, tmp_path):
    monkeypatch.setattr(rec, "STATE", tmp_path / "rec_gate.json")
    monkeypatch.setattr(bildirimler, "FILE", tmp_path / "bildirim.jsonl")
    return tmp_path


def test_tek_fark_kilitlemez_ve_uyari_uretmez(_izole):
    r1 = rec.check_and_record(**DRIFT)
    assert r1["clean"] is False and r1["strikes"] == 1
    assert r1["blocked"] is False and r1["bildirim"] is False
    assert rec.entry_gate() == (True, "ok")
    assert not (_izole / "bildirim.jsonl").exists()


def test_iki_ardisik_fark_kilitler_uyari_ve_gecince_acilir(_izole):
    rec.check_and_record(**DRIFT)
    r2 = rec.check_and_record(**DRIFT)
    assert r2["strikes"] == 2 and r2["blocked"] is True
    assert r2["bildirim"] is True
    ok, why = rec.entry_gate()
    assert ok is False and why == "reconciliation_drift"
    rows = bildirimler.liste(10)
    assert len(rows) == 1
    assert rows[0]["kaynak"] == "mutabakat" and rows[0]["onem"] == "kritik"
    assert rows[0]["anahtar"] == "reconciliation_drift"

    # Idempotent: üçüncü fark yeni kayıt açmaz, aynı kaydın sayacını artırır.
    r3 = rec.check_and_record(**DRIFT)
    assert r3["blocked"] is True
    rows2 = bildirimler.liste(10)
    assert len(rows2) == 1 and rows2[0]["sayi"] == 2

    # Fark geçince kilit açılır.
    r4 = rec.check_and_record(**CLEAN)
    assert r4["clean"] is True and r4["strikes"] == 0 and r4["blocked"] is False
    assert rec.entry_gate() == (True, "ok")
    durum = json.loads((_izole / "rec_gate.json").read_text(encoding="utf-8"))
    assert durum["strikes"] == 0 and durum["blocked"] is False


def test_tek_fark_sonrasi_temiz_fark_sayacini_sifirlar(_izole):
    rec.check_and_record(**DRIFT)
    rec.check_and_record(**CLEAN)
    r = rec.check_and_record(**DRIFT)
    assert r["strikes"] == 1 and r["blocked"] is False
    assert rec.entry_gate()[0] is True


def test_bozuk_durum_fail_closed_kilitler(_izole):
    (_izole / "rec_gate.json").write_text("{bozuk", encoding="utf-8")
    ok, why = rec.entry_gate()
    assert ok is False and why == "reconciliation_state_unreadable"


def _limits():
    return {"live": True, "armed": True, "symbol_whitelist": ["BTC_TRY"],
            "max_order_try": 50.0, "max_notional_try": 50.0, "max_qty": 1000000,
            "price_collar_pct": 1.0, "max_orders_per_minute": 5,
            "min_seconds_between_orders": 1, "session_start": "00:00",
            "session_end": "23:59", "data_max_age_sec": 10,
            "approval_phrase": PHRASE, "max_open_positions": 5,
            "max_exposure_pct": 20}


def test_order_gateway_yeni_girisi_kilitler_satis_muaf(monkeypatch, tmp_path):
    from ui import kill_switch as ks
    from ui import order_gateway as og
    from ui import order_integrity as oi

    monkeypatch.setattr(og, "limits", _limits)
    monkeypatch.setenv("BOT_LIVE_CONFIRM", "1")
    monkeypatch.setenv("BOT_LIVE_ARM", "1")
    monkeypatch.setattr(ks, "FILE", tmp_path / "KILL_SWITCH")
    monkeypatch.setattr(ks, "HALT_FILE", tmp_path / "HALT_STATE")
    monkeypatch.setattr(ks, "LOG", tmp_path / "kill_switch.log")
    monkeypatch.setattr(ks, "LEGACY_PATHS", (tmp_path / "STOP",))
    monkeypatch.setattr(oi, "RECON_STATE", tmp_path / "oi_recon.json")
    monkeypatch.setattr(oi, "LEDGER", tmp_path / "intents.jsonl")
    monkeypatch.setattr(og, "_state", lambda: {"arrivals": []})
    monkeypatch.setattr(og, "_save_state", lambda d: None)
    monkeypatch.setattr(og, "_audit", lambda *a, **k: None)
    monkeypatch.setattr(rb, "portfolio_balance", lambda: 1000.0)
    monkeypatch.setattr(rb, "STATE", tmp_path / "rb.json")
    rb.STATE.write_text(json.dumps({
        "day": rb.today(), "day_open_balance": 1000.0,
        "day_peak_balance": 1000.0, "day_realized_pnl": 0.0,
        "day_unrealized_pnl": 0.0}), encoding="utf-8")
    oi.mark_reconciled({"qty": 0.0, "open_orders": 0},
                       {"qty": 0.0, "open_orders": 0})

    def order(side="BUY"):
        return og.guard_order(
            symbol="BTC_TRY", side=side, qty=0.4, price=100.0,
            reference_price=100.0, reference_age_sec=1,
            session_armed=True, phrase=PHRASE, filters=FILTERS)

    # Tek fark: giriş hâlâ serbest.
    rec.check_and_record(**DRIFT)
    assert order("BUY")[1] == "gateway_ok"
    # İkinci ardışık fark: yeni giriş durur, satış (yönetim) sürer.
    rec.check_and_record(**DRIFT)
    ok, code, det = order("BUY")
    assert ok is False and code == "reconciliation_drift"
    assert det["reason"] == "reconciliation_drift"
    assert order("SELL")[1] == "gateway_ok"
    # Fark geçince giriş yeniden açılır.
    rec.check_and_record(**CLEAN)
    assert order("BUY")[1] == "gateway_ok"

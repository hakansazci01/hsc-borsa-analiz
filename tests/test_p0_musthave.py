"""
MUST-HAVE P0 KABUL TESTLERİ — OTONOM-ALSAT-OLMADAN-ASLA.md Bölüm 1-5.

Her test gerçek ağ kullanmaz; emir çağrısı monkeypatch ile engellenir.
HARD RULES: gerçek emir YOK, secret okunmaz, finansal bilgi loglanmaz.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------- 1) TEK KAPI
def test_p0_1_single_order_gateway_literal() -> None:
    """'open/v1/orders' literal yalnızca gateway dosyasında olmalı."""
    hits: list[str] = []
    for p in (ROOT / "ui").glob("*.py"):
        if p.name == "order_gateway.py":
            continue
        for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if "open/v1/orders" in line:
                hits.append(f"{p.name}:{i}")
    assert not hits, f"gateway dışı emir yolu: {hits}"


def test_p0_1_gateway_rejects_when_not_armed(monkeypatch) -> None:
    """LIVE=false iken her yoldan emir denemesi RED, ağ çağrısı YOK."""
    from ui import binance_tr_bot as b
    from ui import order_gateway as og

    def boom(*a, **k):
        raise AssertionError("AĞA EMİR GİTTİ!")

    monkeypatch.setattr(b, "_request", boom)
    res = og.submit("BTC_TRY", 0, 1.0, price=50000.0, strategy="test")
    assert res["ok"] is False
    assert res["reason_code"] == "not_armed"
    assert "intent_id" in res


# ---------------------------------------------------------- 2) PRE-TRADE LIMIT
def _armed(monkeypatch, tmp_path) -> None:
    """Test için iki kilit + insan onayı TAKLİT EDİLİR (yalnızca tmp state)."""
    from ui import kill_switch as ks
    from ui import order_gateway as og
    from ui import order_integrity as oi

    monkeypatch.setattr(og, "limits", lambda: {
        "live": True, "armed": True,
        "symbol_whitelist": ["BTC_TRY", "USDT_TRY"],
        "max_order_try": 50.0, "max_notional_try": 50.0, "max_qty": 1000000,
        "max_daily_orders": 20, "max_open_positions": 1, "max_exposure_pct": 20,
        "price_collar_pct": 1.0, "max_orders_per_minute": 5,
        "min_seconds_between_orders": 1, "session_start": "00:00",
        "session_end": "23:59", "data_max_age_sec": 10,
        "approval_phrase": "CANLI-EMIR-ONAYLIYORUM",
    })
    monkeypatch.setenv("BOT_LIVE_CONFIRM", "1")
    monkeypatch.setenv("BOT_LIVE_ARM", "1")
    monkeypatch.setattr(ks, "FILE", tmp_path / "KILL_SWITCH")
    monkeypatch.setattr(ks, "HALT_FILE", tmp_path / "HALT_STATE")
    monkeypatch.setattr(og, "_state", lambda: {"arrivals": []})
    monkeypatch.setattr(og, "_save_state", lambda d: None)
    monkeypatch.setattr(og, "_audit", lambda *a, **k: None)
    # Kapı 5: test için mutabakat tamam sayılır (gerçek borsa çağrısı YOK).
    monkeypatch.setattr(oi, "require_reconciliation", lambda: (True, ""))


def test_p0_2_pretrade_reason_codes(monkeypatch, tmp_path) -> None:
    """Whitelist / tutar / collar / referans / sayı / pozisyon / hız RED kodları."""
    from ui import order_gateway as og

    _armed(monkeypatch, tmp_path)
    base = {"symbol": "BTC_TRY", "side": "BUY", "qty": 0.4,
                "price": 100.0, "reference_price": 100.0, "reference_age_sec": 1,
                "session_armed": True, "phrase": "CANLI-EMIR-ONAYLIYORUM",
                "filters": {"minQty": 0.001, "step": 0.001,
                         "tick": 0.01, "minNotional": 5.0}}
    ok, code, _ = og.guard_order(**base)
    assert (ok, code) == (True, "gateway_ok")

    cases = [
        ({"symbol": "BTC_USDT"}, "symbol_not_allowed"),
        ({"qty": 1.0}, "notional_limit"),
        ({"reference_price": None}, "no_reference_price"),
        ({"reference_age_sec": 999}, "stale_data"),
        ({"price": 120.0}, "price_collar"),
        ({"qty": float("nan")}, "invalid_number"),
        ({"open_positions": 1}, "position_limit"),
        ({"exposure_pct": 50}, "exposure_limit"),
        ({"phrase": "YANLIS"}, "no_human_approval"),
    ]
    for override, expected in cases:
        kw = {**base, **override}
        ok2, code2, _ = og.guard_order(**kw)
        assert (ok2, code2) == (False, expected), f"{override} → {code2}"


# ---------------------------------------------------------- 3) İNSAN ONAYI
def test_p0_3_two_step_human_approval(monkeypatch, tmp_path) -> None:
    """Otomatik onay yok; 2 adım olmadan kill-switch kaldırılamaz."""
    from ui import kill_switch as ks

    monkeypatch.setattr(ks, "FILE", tmp_path / "KILL_SWITCH")
    monkeypatch.setattr(ks, "LOG", tmp_path / "kill_switch.log")
    ks.engage("manual", actor="test")
    assert ks.is_active() is True

    bad = ks.disengage("CANLI-EMIR-ONAYLIYORUM", env_confirm="0")
    assert bad["ok"] is False and bad["reason"] == "two_step_approval_required"
    assert ks.is_active() is True

    good = ks.disengage("canli-emir-onayliyorum", env_confirm="1", actor="test")
    assert good["ok"] is True and ks.is_active() is False
    assert not ks.FILE.exists(), "kill-switch dosyası kaldırıldı"
    assert "auto_confirm" not in (ROOT / "ui" / "tr_scalper.py").read_text(encoding="utf-8")


# ------------------------------------------------ 4) KILL-SWITCH + DEVRE KESİCİ
def test_p0_4_kill_switch_and_breakers(monkeypatch, tmp_path) -> None:
    """Kill-switch 5 sn içinde etkili; devre kesiciler neden kodu üretir."""
    from ui import autonomous_ops as ops
    from ui import check_gate
    from ui import kill_switch as ks

    monkeypatch.setattr(ks, "FILE", tmp_path / "KILL_SWITCH")
    monkeypatch.setattr(ks, "HALT_FILE", tmp_path / "HALT_STATE")
    monkeypatch.setattr(ks, "LOG", tmp_path / "kill_switch.log")

    started: list[str] = []
    monkeypatch.setattr(ops, "_start_module", lambda m: started.append(m) or 123)
    ks.engage("manual", actor="test")
    out = ops.watchdog_once()
    assert not any("tr_runner" in m for m in started), "kill-switch varken motor başlatıldı"
    # Watchdog, başlatmama kararını da action listesine bilgi amaçlı yazar;
    # önemli olan hiçbir `başlatıldı` aksiyonu olmaması.
    assert not any("başlatıldı" in a for a in out["actions"]), out["actions"]
    gate = check_gate.run("BTC_TRY", price=100.0)
    assert gate["ok"] is False
    assert any(r["no"] == 3 and r["ok"] is False for r in gate["results"]), \
        "kill-switch check #3 RED dönmeli"

    ks.FILE.unlink()
    assert ks.is_active() is False  # yalnızca test temizliği; üretimde insan yapar

    halted, reason = ks.check_breakers({"daily_loss_pct": 3.0})
    assert (halted, reason) == (True, "daily_loss")
    halted2, reason2 = ks.check_breakers({"consecutive_stops": 3})
    assert (halted2, reason2) == (True, "loss_streak")
    halted3, reason3 = ks.check_breakers({"data_age_sec": 999})
    assert (halted3, reason3) == (True, "data_outage")
    ok, empty = ks.check_breakers({"daily_loss_pct": 0.5, "data_age_sec": 1})
    assert ok is False and empty == ""


# -------------------------------------------------- 5) EMİR BÜTÜNLÜĞÜ
def test_p0_5_order_integrity() -> None:
    """intent_id deterministik, durum makinesi, dolum ve mutabakat."""

    from ui import order_integrity as oi

    a = oi.intent_id("s", "BTC_TRY", "2026-11-24 10:00", "BUY", "acct")
    b = oi.intent_id("s", "BTC_TRY", "2026-11-24 10:00", "BUY", "acct")
    assert a == b and len(a) == 32
    assert oi.client_order_id(a) == a[:32]
    assert oi.is_valid_transition("SENT", "UNKNOWN") is True
    assert oi.is_valid_transition("FILLED", "SENT") is False
    assert oi.transition("INTENT", "FILLED")[0] is False
    assert oi.filled_qty({"data": {"executedQty": "0.5"}}) == 0.5
    assert oi.filled_qty({"data": {}}) == 0.0
    assert 0 < oi.backoff(3) <= 8.5
    drift = oi.reconcile({"qty": 2.0, "open_orders": 1},
                         {"qty": 1.5, "open_orders": 0})
    assert drift["drift"] is True and drift["corrected"]["qty"] == 1.5
    clean = oi.reconcile({"qty": 1.0, "open_orders": 0},
                         {"qty": 1.0, "open_orders": 0})
    assert clean["drift"] is False

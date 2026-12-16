"""Kapı 3 (pre-trade limitler) + Kapı 5 (pozisyon mutabakatı) — ÇEVRİMDIŞI testler.

HARD RULES: gerçek emir YOK, ağ çağrısı YOK, secret YOK.
Tüm yazılabilir yollar (kill-switch, HALT, mutabakat, ledger) tmp_path'e
yönlendirilir; canlı users/ dosyalarına dokunulmaz.
"""

from __future__ import annotations

import pytest

PHRASE = "CANLI-EMIR-ONAYLIYORUM"
FILTERS = {
    "minQty": 0.001,
    "stepSize": 0.001,
    "tickSize": 0.01,
    "minNotional": 10.0,
}


def _limits(**overrides):
    cfg = {
        "live": True, "armed": True,
        "symbol_whitelist": ["BTC_TRY", "ETH_TRY"],
        "max_order_try": 50.0, "max_notional_try": 50.0, "max_qty": 1000000,
        "price_collar_pct": 1.0, "max_orders_per_minute": 5,
        "min_seconds_between_orders": 1, "session_start": "00:00",
        "session_end": "23:59", "data_max_age_sec": 10,
        "approval_phrase": PHRASE, "max_open_positions": 1,
        "max_exposure_pct": 20,
    }
    cfg.update(overrides)
    return cfg


@pytest.fixture
def armed(monkeypatch, tmp_path):
    """LIVE+ARMED+insan onayı taklidi — hiçbir ağ çağrısı yapılmaz."""
    from ui import kill_switch as ks
    from ui import order_gateway as og
    from ui import order_integrity as oi

    monkeypatch.setattr(og, "limits", _limits)
    monkeypatch.setenv("BOT_LIVE_CONFIRM", "1")
    monkeypatch.setenv("BOT_LIVE_ARM", "1")
    monkeypatch.setattr(ks, "FILE", tmp_path / "KILL_SWITCH")
    monkeypatch.setattr(ks, "HALT_FILE", tmp_path / "HALT_STATE")
    monkeypatch.setattr(ks, "LOG", tmp_path / "kill_switch.log")
    monkeypatch.setattr(ks, "LEGACY_PATHS",
                        (tmp_path / "STOP", tmp_path / "TR_SCALPER_STOP"))
    monkeypatch.setattr(oi, "RECON_STATE", tmp_path / "reconciliation_state.json")
    monkeypatch.setattr(oi, "LEDGER", tmp_path / "order_intents.jsonl")
    monkeypatch.setattr(og, "_state", lambda: {"arrivals": []})
    monkeypatch.setattr(og, "_save_state", lambda d: None)
    monkeypatch.setattr(og, "_audit", lambda *a, **k: None)
    _mark_clean(oi)
    return tmp_path


def _mark_clean(oi) -> None:
    oi.mark_reconciled({"qty": 0.0, "open_orders": 0},
                       {"qty": 0.0, "open_orders": 0})


def _order(**overrides):
    base = {"symbol": "BTC_TRY", "side": "BUY", "qty": 0.4, "price": 100.0,
                "reference_price": 100.0, "reference_age_sec": 1,
                "session_armed": True, "phrase": PHRASE, "filters": FILTERS}
    base.update(overrides)
    return base


def _guard(overrides=None, **kw):
    from ui import order_gateway as og

    return og.guard_order(**(_order(**(overrides or {}), **kw)))


# ------------------------------------------------------------------- 1) Kodlar
def test_reason_codes_include_new_kapi_codes() -> None:
    from ui import order_gateway as og

    for code in ("filters_missing", "duplicate_order", "reconciliation_missing"):
        assert code in og.REASON_CODES
    # Mevcut kodlar korunur.
    for code in ("not_armed", "kill_switch", "halted", "notional_limit",
                 "qty_limit", "invalid_number", "gateway_ok"):
        assert code in og.REASON_CODES


# ------------------------------------------------------ 2) TR sembol doğrulama
def test_tr_symbol_btc_try_accepted(armed) -> None:
    assert _guard() == (True, "gateway_ok", {"symbol": "BTC_TRY", "source": ""})


def test_tr_symbol_btcusdt_rejected(armed) -> None:
    ok, code, _ = _guard({"symbol": "BTCUSDT"})
    assert (ok, code) == (False, "symbol_not_allowed")


def test_tr_symbol_btc_usdt_rejected_even_if_whitelisted(armed, monkeypatch) -> None:
    from ui import order_gateway as og

    monkeypatch.setattr(og, "limits",
                        lambda: _limits(symbol_whitelist=["BTC_TRY", "BTC_USDT"]))
    ok, code, _ = _guard({"symbol": "BTC_USDT"})
    assert (ok, code) == (False, "symbol_not_allowed")


def test_tr_symbol_multiple_underscores_rejected(armed) -> None:
    ok, code, _ = _guard({"symbol": "BTC_TRY_TRY"})
    assert (ok, code) == (False, "symbol_not_allowed")


def test_held_small_coin_sell_allowed_but_buy_rejected(armed, monkeypatch) -> None:
    """::DEV — tarama izni düşmüş küçük coin pozisyonu KİLİTLENMEMELİ.

    Gerçekte HEI/NIGHT/PENGU/SENT/ACT için tekrar tekrar
    `symbol_not_allowed` dönüyordu; açık pozisyon satılamıyordu. Satış,
    yalnızca sistemin kayıtlı pozisyonuysa whitelist muafiyeti alır; alım
    taraması filtresi BUY için aynen geçerlidir.
    """
    from ui import firsat_avcilari as fa
    from ui import kullanici_emir as ke
    from ui import order_gateway as og

    monkeypatch.setattr(og, "limits", lambda: _limits(
        symbol_whitelist=["BTC_TRY"], max_notional_try=200.0))
    monkeypatch.setattr(fa, "izinli", lambda s: False)
    monkeypatch.setattr(ke, "real_positions", lambda u=None: {
        "HEI_TRY": {"user": "hakancabuk", "qty": 23.8}})
    sat = _guard({"symbol": "HEI_TRY", "side": "SELL", "qty": 23.8,
                  "price": 4.11, "reference_price": 4.11})
    assert sat[1] == "gateway_ok", sat
    al = _guard({"symbol": "HEI_TRY", "side": "BUY"})
    assert (al[0], al[1]) == (False, "symbol_not_allowed")


def test_kademe_c_alim_whitelist_muafiyeti(armed, monkeypatch) -> None:
    """::DEV — Kademe C yetkisi geçerliyken FDR izni olmayan aday ALINABİLİR;
    yetki düşünce muafiyet anında kalkar."""
    from ui import firsat_avcilari as fa
    from ui import order_gateway as og
    from ui import otonom_yetki as oy

    monkeypatch.setattr(og, "limits", lambda: _limits(
        symbol_whitelist=[], max_notional_try=200.0))
    monkeypatch.setattr(fa, "izinli", lambda s: False)
    import time as _t

    from ui import yetki_sign

    sha = "test_sha"
    # P0-46: izin artık imzalı yetki ister; imzasız durum geçersizdir.
    state = yetki_sign.imzala({
        "armed": True, "verdict": "GO", "kademe": "C",
        "sembol": "VANA_TRY", "expires": _t.time() + 1800,
        "code_version": "", "edge_sha256": sha,
        "arm_yolu": "insan_kilidi", "arm_proof": "test"})
    monkeypatch.setattr(oy, "_durum_oku", lambda: state)
    monkeypatch.setattr(oy, "edge_sha256", lambda: sha)
    ok, code, _ = _guard({"symbol": "VANA_TRY", "side": "BUY",
                          "qty": 3.0, "price": 4.0, "reference_price": 4.0})
    assert code == "gateway_ok", (ok, code)

    state["expires"] = _t.time() - 1
    ok, code, _ = _guard({"symbol": "VANA_TRY", "side": "BUY",
                          "qty": 3.0, "price": 4.0, "reference_price": 4.0})
    assert (ok, code) == (False, "symbol_not_allowed")


def test_unheld_small_coin_sell_still_rejected(armed, monkeypatch) -> None:
    """Muafiyet yalnızca GERÇEK kayıtlı pozisyon içindir — dış varlık satılmaz."""
    from ui import firsat_avcilari as fa
    from ui import kullanici_emir as ke
    from ui import order_gateway as og

    monkeypatch.setattr(og, "limits", lambda: _limits(symbol_whitelist=["BTC_TRY"]))
    monkeypatch.setattr(fa, "izinli", lambda s: False)
    monkeypatch.setattr(ke, "real_positions", lambda u=None: {})
    ok, code, _ = _guard({"symbol": "HEI_TRY", "side": "SELL"})
    assert (ok, code) == (False, "symbol_not_allowed")


# --------------------------------------------------------- 3) Borsa filtreleri
def test_min_notional_breach_rejected(armed) -> None:
    strict = dict(FILTERS, minNotional=50.0)  # 0.4 * 100 = 40 < 50
    ok, code, _ = _guard({"filters": strict})
    assert (ok, code) == (False, "notional_limit")


def test_min_qty_breach_rejected(armed) -> None:
    ok, code, _ = _guard({"qty": 0.0005})
    assert (ok, code) == (False, "qty_limit")


def test_qty_step_mismatch_rejected(armed) -> None:
    ok, code, _ = _guard({"qty": 0.4005})
    assert (ok, code) == (False, "qty_limit")


def test_price_tick_mismatch_rejected(armed) -> None:
    ok, code, _ = _guard({"price": 100.005})
    assert (ok, code) == (False, "invalid_number")


def test_filters_missing_is_fail_closed_in_live(armed) -> None:
    ok, code, _ = og_guard_without_filters()
    assert (ok, code) == (False, "filters_missing")


def og_guard_without_filters():
    from ui import order_gateway as og

    kw = _order()
    kw.pop("filters")
    return og.guard_order(**kw)


def test_nested_exchange_info_filters_supported(armed) -> None:
    nested = {"filters": [
        {"filterType": "LOT_SIZE", "minQty": "0.001", "stepSize": "0.001"},
        {"filterType": "PRICE_FILTER", "tickSize": "0.01"},
        {"filterType": "NOTIONAL", "minNotional": "10"},
    ]}
    assert _guard({"filters": nested})[1] == "gateway_ok"


# ------------------------------------------------------------- 4) Fat-finger
@pytest.mark.parametrize("overrides", [
    {"qty": 0.0}, {"qty": -1.0}, {"qty": float("nan")},
    {"price": 0.0}, {"price": -5.0}, {"price": float("inf")},
])
def test_fat_finger_numbers_rejected(armed, overrides) -> None:
    ok, code, _ = _guard(overrides)
    assert (ok, code) == (False, "invalid_number")


# ---------------------------------------------------------- 5) Çift emir (Kapı 3)
def test_duplicate_same_symbol_order_rejected(armed) -> None:
    ok, code, _ = _guard({"open_orders": [{"symbol": "BTC_TRY", "side": "SELL"}]})
    assert (ok, code) == (False, "duplicate_order")


def test_open_order_other_symbol_allowed(armed) -> None:
    ok, code, _ = _guard({"open_orders": [{"symbol": "ETH_TRY", "side": "BUY"}]})
    assert (ok, code) == (True, "gateway_ok")


def test_terminal_order_not_counted_as_open(armed) -> None:
    ok, code, _ = _guard({"open_orders": [
        {"symbol": "BTC_TRY", "status": "FILLED"},
        {"symbol": "BTC_TRY", "status": "CANCELLED"},
    ]})
    assert (ok, code) == (True, "gateway_ok")


# ------------------------------------------------------- 6) Mutabakat (Kapı 5)
def test_reconciliation_missing_blocks_order(armed) -> None:
    from ui import order_integrity as oi

    oi.RECON_STATE.unlink(missing_ok=True)
    assert oi.require_reconciliation()[0] is False
    ok, code, _ = _guard()
    assert (ok, code) == (False, "reconciliation_missing")


def test_mark_reconciled_allows_order(armed) -> None:
    from ui import order_integrity as oi

    state = oi.mark_reconciled({"qty": 0.0, "open_orders": 0},
                               {"qty": 0.0, "open_orders": 0})
    assert state["status"] == "RECONCILED" and state["drift"] is False
    assert oi.require_reconciliation() == (True, "reconciled")
    assert _guard()[1] == "gateway_ok"


def test_drift_unresolved_blocks_order(armed) -> None:
    from ui import order_integrity as oi

    state = oi.mark_reconciled({"qty": 1.0, "open_orders": 1},
                               {"qty": 0.0, "open_orders": 0})
    assert state["status"] == "DRIFT_UNRESOLVED" and state["drift"] is True
    assert oi.require_reconciliation()[0] is False
    ok, code, _ = _guard()
    assert (ok, code) == (False, "reconciliation_missing")


def test_reconciliation_state_file_not_quantities(armed) -> None:
    import json

    from ui import order_integrity as oi

    oi.mark_reconciled({"qty": 12345.0, "open_orders": 7},
                       {"qty": 1.0, "open_orders": 0})
    raw = oi.RECON_STATE.read_text(encoding="utf-8")
    assert "12345" not in raw and "qty_exchange" not in raw
    assert json.loads(raw)["drift"] is True


# -------------------------------------------------------------- 7) Paper mod
def test_paper_mode_not_armed_precedes_all_new_gates(armed, monkeypatch) -> None:
    from ui import order_gateway as og
    from ui import order_integrity as oi

    monkeypatch.setattr(og, "limits", lambda: _limits(live=False, armed=False))
    monkeypatch.setenv("BOT_LIVE_CONFIRM", "0")
    monkeypatch.setenv("BOT_LIVE_ARM", "0")
    oi.RECON_STATE.unlink(missing_ok=True)
    kw = _order()
    kw.pop("filters")  # filtre de yok, mutabakat da yok
    ok, code, _ = og.guard_order(**kw)
    assert (ok, code) == (False, "not_armed")


# ------------------------------------------------- 8) send_payload geçişi
def test_send_payload_forwards_filters_and_open_orders(armed, monkeypatch) -> None:
    from ui import order_gateway as og
    from ui import order_integrity as oi

    seen: list[dict] = []

    def fake_guard(*args, **kwargs):
        seen.append(kwargs)
        return False, "sentinel", {"symbol": "BTC_TRY"}

    monkeypatch.setattr(og, "guard_order", fake_guard)
    monkeypatch.setattr(og, "_audit", lambda *a, **k: None)
    monkeypatch.setattr(oi, "record", lambda *a, **k: None)
    ok, result = og.send_payload(
        {"symbol": "BTC_TRY", "side": 0, "quantity": "0.4", "price": "100"},
        path=og.ORDER_PATH, request_fn=lambda *a, **k: (True, {}),
        strategy="test", reference_price=100.0, reference_age_sec=1,
        filters=FILTERS, open_orders=[{"symbol": "ETH_TRY"}],
    )
    assert ok is False and result["msg"] == "sentinel"
    assert seen[0]["filters"] == FILTERS
    assert seen[0]["open_orders"] == [{"symbol": "ETH_TRY"}]


# --------------------------------------------- 9) tr_runner başlangıç kontrolü
def test_tr_runner_paper_startup_records_not_required(armed, monkeypatch) -> None:
    from ui import order_integrity as oi
    from ui import tr_runner

    logs: list[str] = []
    monkeypatch.setattr(tr_runner, "_log", logs.append)
    monkeypatch.setattr(tr_runner, "_live_requested", lambda: False)
    oi.RECON_STATE.unlink(missing_ok=True)

    tr_runner._startup_reconciliation()

    assert oi.reconciliation_state()["status"] == "NOT_REQUIRED"
    assert oi.require_reconciliation() == (True, "not_required")
    assert any("NOT_REQUIRED" in line and "ağ çağrısı YOK" in line for line in logs)


def test_tr_runner_live_startup_never_calls_network(armed, monkeypatch) -> None:
    from ui import order_integrity as oi
    from ui import tr_runner

    def boom(*args, **kwargs):
        raise AssertionError("AĞ ÇAĞRISI YAPILDI")

    monkeypatch.setattr("urllib.request.urlopen", boom)
    monkeypatch.setattr(tr_runner, "_live_requested", lambda: True)
    monkeypatch.setattr(tr_runner, "_log", lambda msg: None)
    oi.RECON_STATE.unlink(missing_ok=True)

    tr_runner._startup_reconciliation()

    # Borsaya bağlanılmadı; durum "mutabakat yok" olarak kaldı ve kapı RED.
    assert oi.require_reconciliation()[0] is False
    assert _guard()[1] == "reconciliation_missing"

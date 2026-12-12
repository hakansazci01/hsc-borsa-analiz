"""MUST-HAVE Bölüm 12 — OPERASYONEL SAĞLIK / FAILURE DRILL KABUL TESTLERİ.

6 drill tamamen çevrimdışı, monkeypatch ile simüle edilir:
  1) kill-switch → gateway RED + watchdog başlatmaz
  2) veri kesintisi → data_freshness False → alım engelli
  3) 429 / 5xx → HALT + retry yok
  4) timeout / UNKNOWN → yeni emir yok, reconciliation gerekir
  5) yeniden başlatma → açık emir/state doğrulanmadan emir yok
  6) aşırı büyük emir → gateway notional_limit RED

HARD RULES: gerçek emir YOK, ağ emir çağrısı YOK, secret YOK.
Tüm state yolları tmp_path'e yönlendirilir; conftest zaten canlı state'i
izole eder ve dış I/O'yu taklit eder. `_request` her testte patlatılır veya
taklit edilir; hiçbir borsa isteği çıkmaz.
"""

from __future__ import annotations

import io
import json
import urllib.error
from typing import Any

CONFIRM = "CANLI-EMIR-ONAYLIYORUM"
FILTERS = {"minQty": 0.001, "step": 0.001, "tick": 0.01, "minNotional": 5.0}


def _http_error(code: int, body: bytes = b"", headers: dict[str, str] | None = None):
    """Ağ kullanmayan HTTP hatası taklidi."""
    return urllib.error.HTTPError(
        "https://www.binance.tr/open/v1/test", code, "HTTP error",
        headers or {}, io.BytesIO(body),
    )


def _armed_gateway(monkeypatch, tmp_path) -> list[tuple[tuple[Any, ...], dict[str, Any]]]:
    """LIVE+ARMED+insan onayı TAKLİT — yalnızca tmp state, ağ asla çıkmaz.

    Dönen liste, `_request` çağrılarını kaydeder; boş kalması "emir yok" kanıtıdır.
    """
    from ui import binance_tr_bot as b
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
        "approval_phrase": CONFIRM,
    })
    monkeypatch.setenv("BOT_LIVE_CONFIRM", "1")
    monkeypatch.setenv("BOT_LIVE_ARM", "1")

    # Tüm yazılabilir state geçici dizinde — canlı users/ dosyalarına dokunma yok.
    monkeypatch.setattr(ks, "FILE", tmp_path / "KILL_SWITCH")
    monkeypatch.setattr(ks, "HALT_FILE", tmp_path / "HALT_STATE")
    monkeypatch.setattr(ks, "LOG", tmp_path / "kill_switch.log")
    monkeypatch.setattr(ks, "LEGACY_PATHS", (tmp_path / "STOP", tmp_path / "TR_SCALPER_STOP"))
    monkeypatch.setattr(oi, "LEDGER", tmp_path / "order_intents.jsonl")
    # Kapı 5: drill için mutabakat tamam (gerçek borsa çağrısı YOK).
    monkeypatch.setattr(oi, "require_reconciliation", lambda: (True, ""))
    monkeypatch.setattr(og, "_state", lambda: {"arrivals": []})
    monkeypatch.setattr(og, "_save_state", lambda d: None)
    monkeypatch.setattr(og, "_audit", lambda *a, **k: None)

    calls: list[tuple[tuple[Any, ...], dict[str, Any]]] = []

    def no_network(*args, **kwargs):
        calls.append((args, kwargs))
        raise AssertionError("AĞA EMİR GİTTİ! (drill çevrimdışı olmalı)")

    monkeypatch.setattr(b, "_request", no_network)
    return calls


def _base_order(**overrides) -> dict[str, Any]:
    """Guard için geçerli temel emir girdileri."""
    base: dict[str, Any] = {
        "symbol": "BTC_TRY", "side": "BUY", "qty": 0.4,
        "price": 100.0, "reference_price": 100.0, "reference_age_sec": 1,
        "session_armed": True, "phrase": CONFIRM,
    }
    base.update(overrides)
    return base


# ------------------------------------------------------------------ DRILL 1
def test_drill_1_kill_switch_gateway_red_watchdog_idle(monkeypatch, tmp_path) -> None:
    """engage → gateway RED, check #3 RED, watchdog hiçbir modülü başlatmaz."""
    from ui import autonomous_ops as ops
    from ui import check_gate
    from ui import kill_switch as ks
    from ui import order_gateway as og

    calls = _armed_gateway(monkeypatch, tmp_path)
    started: list[str] = []
    monkeypatch.setattr(ops, "_start_module", lambda m: started.append(m) or 999)

    assert ks.engage("manual", actor="drill")["active"] is True
    assert ks.status()["kill_switch"] is True

    ok, code, _ = og.guard_order(**_base_order())
    assert (ok, code) == (False, "kill_switch")
    assert calls == [], "kill-switch varken ağ çağrısı YOK"

    gate = check_gate.run("BTC_TRY", price=100.0)
    assert gate["ok"] is False
    assert any(r["no"] == 3 and r["ok"] is False for r in gate["results"])

    out = ops.watchdog_once()
    assert started == [], "kill-switch varken watchdog motor/scheduler başlattı"
    assert not any("başlatıldı" in a or "BAŞLATILDI" in a for a in out["actions"])

    # Kapatma 2 adım ister; tek adım RED ve dosya kalır.
    bad = ks.disengage(CONFIRM, env_confirm="0", actor="drill")
    assert bad["ok"] is False and bad["reason"] == "two_step_approval_required"
    assert ks.is_active() is True
    good = ks.disengage(CONFIRM.lower(), env_confirm="1", actor="drill")
    assert good["ok"] is True and ks.is_active() is False  # test temizliği


# ------------------------------------------------------------------ DRILL 2
def test_drill_2_data_outage_blocks_entry(monkeypatch, tmp_path) -> None:
    """data_freshness False → alım engelli (stale_data) + data_outage HALT."""
    from ui import binance_tr_bot as b
    from ui import kill_switch as ks
    from ui import order_gateway as og

    calls = _armed_gateway(monkeypatch, tmp_path)
    monkeypatch.setattr(b, "data_freshness", lambda value: False)

    assert b.require_fresh(1) is False  # require_fresh → data_freshness
    assert b.require_fresh(None) is False

    res = og.submit("BTC_TRY", 0, 0.4, price=100.0, reference_price=100.0,
                    reference_age_sec=999, session_armed=True, phrase=CONFIRM,
                    strategy="drill2")
    assert res["ok"] is False
    assert res["reason_code"] == "stale_data"
    assert calls == [], "bayat veri ile ağa emir gitmemeli"

    halted, reason = ks.check_breakers({"data_age_sec": 999})
    assert (halted, reason) == (True, "data_outage")


# ------------------------------------------------------------------ DRILL 3
def test_drill_3_http_429_5xx_halt_no_retry(monkeypatch, tmp_path) -> None:
    """429 → HALT(reject_burst) + retry YOK; 5xx → BELİRSİZ, retry YOK."""
    import urllib.request

    from ui import binance_tr_bot as b
    from ui import kill_switch as ks
    from ui import order_gate

    values = {"data_max_age_sec": 10.0, "halt_on_429": True}
    monkeypatch.setattr(b, "_trading_value", lambda key, default: values.get(key, default))
    monkeypatch.setattr(b, "_CLOCK_BLOCKED", False)
    monkeypatch.setattr(order_gate, "guard", lambda method, path: (True, ""))
    slept: list[float] = []
    monkeypatch.setattr(b.time, "sleep", lambda sec: slept.append(float(sec)))

    halted: list[str] = []
    monkeypatch.setattr(ks, "halt", lambda reason, **kw: halted.append(reason) or {"halted": True})

    requests: list[str] = []

    def fake_urlopen(req, timeout=None):
        requests.append(str(req))
        raise _http_error(429, headers={"Retry-After": "7"})

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    ok, msg = b._request("/open/v1/test", method="GET")
    assert ok is False
    assert halted == ["reject_burst"]
    assert len(requests) == 1, "429 sonrası ASLA retry yapılmamalı"
    # Yalnız bu isteğin uyuduğu süreler önemlidir: Retry-After (7 sn) uygulanmamalı.
    # Arka plan iş parçacıklarının kısa uykuları (ör. 0.2 sn) sayaca karışabilir.
    assert 7.0 not in slept, f"429 sonrası Retry-After uygulandı: {slept}"
    assert "429" in str(msg) and "HALT" in str(msg) and "retry YOK" in str(msg)

    # 5xx — durum BELİRSİZ, clientId ile sorgu gerekir, otomatik retry yok.
    def fake_5xx(req, timeout=None):
        requests.append(str(req))
        body = json.dumps({"code": -1000, "msg": "server error"}).encode()
        raise _http_error(503, body=body)

    monkeypatch.setattr(urllib.request, "urlopen", fake_5xx)
    ok2, msg2 = b._request("/open/v1/test", method="GET")
    assert ok2 is False
    assert len(requests) == 2, "5xx sonrası da tek çağrı (retry yok)"
    assert "BELİRSİZ" in str(msg2) and "sorgula" in str(msg2)
    assert halted == ["reject_burst"], "5xx yeni HALT tetiklememeli"


# ------------------------------------------------------------------ DRILL 4
def test_drill_4_timeout_unknown_no_new_order_reconciliation(monkeypatch, tmp_path) -> None:
    """UNKNOWN sonrası yeni emir yok; aynı intent + reconciliation şart."""
    from ui import binance_tr_bot as b
    from ui import kill_switch as ks
    from ui import order_gateway as og
    from ui import order_integrity as oi

    _armed_gateway(monkeypatch, tmp_path)
    sent: list[Any] = []

    def timeout(*args, **kwargs):
        sent.append(args)
        return False, "Bağlantı hatası (TimeoutError)"

    monkeypatch.setattr(b, "_request", timeout)

    res = og.submit("BTC_TRY", 0, 0.4, price=100.0, reference_price=100.0,
                    reference_age_sec=1, filters=FILTERS, session_armed=True, phrase=CONFIRM,
                    strategy="drill4", bar_time="2026-11-24 10:00")
    assert res["status"] == "UNKNOWN"
    assert res["reason_code"] == "unknown_result"
    assert res["client_order_id"] == oi.client_order_id(res["intent_id"])

    # UNKNOWN = belirsiz; kör retry YOK, durum makinesi UNKNOWN→SENT'i reddeder.
    assert len(sent) == 1, "UNKNOWN sonrası ikinci emir gönderildi"
    assert oi.is_valid_transition("SENT", "UNKNOWN") is True
    assert oi.is_valid_transition("UNKNOWN", "SENT") is False

    # Sapma tespiti ve HALT — temizlenene dek yeni emir yok.
    drift = oi.reconcile({"qty": 0, "open_orders": 0},
                         {"qty": 0.4, "open_orders": 1})
    assert drift["drift"] is True and drift["corrected"]["qty"] == 0.4
    ks.halt("position_drift")
    ok, code, _ = og.guard_order(**_base_order())
    assert (ok, code) == (False, "halted")
    assert len(sent) == 1


# ------------------------------------------------------------------ DRILL 5
def test_drill_5_restart_requires_open_order_and_state_verification(monkeypatch, tmp_path) -> None:
    """Yeniden başlatma: state doğrulanmadan emir yok, aynı intent korunur."""
    from ui import kill_switch as ks
    from ui import order_gateway as og
    from ui import order_integrity as oi

    calls = _armed_gateway(monkeypatch, tmp_path)

    # Çökme öncesi/sonrası aynı niyet kimliği (deterministik, saat yok).
    a = oi.intent_id("tr_scalper", "BTC_TRY", "2026-11-24 10:00", "BUY")
    c = oi.intent_id("tr_scalper", "BTC_TRY", "2026-11-24 10:00", "BUY")
    assert a == c and oi.client_order_id(a) == a[:32]

    # Yerel state ile borsa uyuşmuyor → borsa doğru, drift=True.
    local = {"qty": 0.5, "open_orders": 1}
    exchange = {"qty": 1.0, "open_orders": 1}
    rec = oi.reconcile(local, exchange)
    assert rec["drift"] is True
    assert rec["corrected"] == {"qty": 1.0, "open_orders": 1}

    halted, reason = ks.check_breakers({"position_drift": True, "data_age_sec": 1})
    assert (halted, reason) == (True, "position_drift")
    ks.halt(reason)

    res = og.submit("BTC_TRY", 0, 0.5, price=100.0, reference_price=100.0,
                    reference_age_sec=1, filters=FILTERS, session_armed=True, phrase=CONFIRM,
                    strategy="drill5", bar_time="2026-11-24 10:00")
    assert res["ok"] is False and res["reason_code"] == "halted"
    assert calls == [], "doğrulanmamış state ile ağa emir gitmemeli"

    # Açık pozisyon limiti de ayrıca engeller.
    ok, code, _ = og.guard_order(**_base_order(open_positions=1))
    assert (ok, code) == (False, "halted")  # HALT önce gelir


# ------------------------------------------------------------------ DRILL 6
def test_drill_6_oversized_order_notional_limit_red(monkeypatch, tmp_path) -> None:
    """Aşırı büyük emir kapıda notional_limit RED, ağ çağrısı yok."""
    from ui import order_gateway as og

    calls = _armed_gateway(monkeypatch, tmp_path)

    huge = _base_order(qty=1000.0)  # 1000 * 100 TRY = 100.000 > 50 TRY limit
    ok, code, _ = og.guard_order(**huge)
    assert (ok, code) == (False, "notional_limit")

    res = og.submit("BTC_TRY", 0, 1000.0, price=100.0, reference_price=100.0,
                    reference_age_sec=1, filters=FILTERS, session_armed=True, phrase=CONFIRM,
                    strategy="drill6")
    assert res["ok"] is False
    assert res["status"] == "REJECTED"
    assert res["reason_code"] == "notional_limit"
    assert calls == [], "limit ihlalinde ağa emir gitmemeli"

    # Komşu neden kodları da bozulmadı.
    assert og.guard_order(**_base_order(qty=1.0))[1] == "notional_limit"
    assert og.guard_order(**_base_order(qty=0.4, price=120.0))[1] == "price_collar"
    assert og.guard_order(**_base_order(qty=float("nan")))[1] == "invalid_number"

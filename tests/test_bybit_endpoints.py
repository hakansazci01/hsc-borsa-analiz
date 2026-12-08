"""P0-7 - BYBIT ADAPTORUNUN KALAN UCLARI DA BYBIT v5.

Once: bakiye/hesap `/open/v1/account/spot` (Binance TR), kline + ticker
`tr_candles` (TR verisi), enstrumanlar `/exchangeInfo` (TR), derinlik
api.binance.me, ws adresi stream.binance.tr, 10002 ozel islenmiyordu.
Sonra: hepsi Bybit v5; Bybit semasina gore ayristirma; 10002 tek retry.
"""

from __future__ import annotations

import io
import json
import urllib.error
import urllib.request
from decimal import Decimal
from typing import Any

import pytest

TR_HINTS = ("binance", "open/v1", "api/v3", "stream.binance")


def _req_url(req: Any) -> str:
    """urlopen bazen Request, bazen STR URL alir (saat senkronu string gonderir)."""
    return req.full_url if hasattr(req, "full_url") else str(req)


def _body(payload: Any) -> io.BytesIO:
    return io.BytesIO(json.dumps(payload).encode())


def _exchange():
    from borsa_bot.config import Config
    from borsa_bot.exchanges.bybit import BybitExchange

    ex = BybitExchange(Config(), api_key="testkey", api_secret="testsecret")
    ex._get_credentials = lambda: ("testkey", "testsecret")  # sirlar okunmaz
    ex._configured = lambda: True
    ex._clock_blocked = False
    return ex


@pytest.fixture()
def net(monkeypatch):
    """Ag sahte; her path icin Bybit v5 zarfi doner."""
    calls: list[dict[str, Any]] = []

    def fake_urlopen(req, timeout=None):
        url = _req_url(req)
        calls.append({"url": url,
                      "body": (req.data or b"").decode() if req.data else "",
                      "headers": {str(k).lower(): v for k, v in dict(req.headers).items()}})
        if "/v5/account/wallet-balance" in url:
            return _body({"retCode": 0, "retMsg": "OK", "result": {"list": [
                {"accountType": "UNIFIED", "totalEquity": "1234.5", "coin": [
                    {"coin": "BTC", "walletBalance": "0.5", "locked": "0.1",
                     "availableToWithdraw": "0.4"},
                    {"coin": "TRY", "walletBalance": "100", "locked": "0",
                     "availableToWithdraw": "100"},
                ]},
            ]}})
        if "/v5/market/kline" in url:
            return _body({"retCode": 0, "retMsg": "OK", "result": {"list": [
                ["1700000120000", "101", "102", "100", "101.5", "12", "1200"],
                ["1700000060000", "100", "101", "99", "101", "10", "1000"],
            ]}})
        if "/v5/market/instruments-info" in url:
            return _body({"retCode": 0, "retMsg": "OK",
                          "result": {"list": [{"symbol": "BTCUSDT"}]}})
        if "/v5/market/tickers" in url:
            return _body({"retCode": 0, "retMsg": "OK", "result": {"list": [
                {"symbol": "BTCUSDT", "lastPrice": "50000", "bid1Price": "49999",
                 "ask1Price": "50001", "bid1Size": "1", "ask1Size": "2",
                 "time": "1700000000000"},
            ]}})
        if "/v5/market/orderbook" in url:
            return _body({"retCode": 0, "retMsg": "OK", "result": {
                "b": [["49999", "1"]], "a": [["50001", "2"]]}})
        if "/v5/market/time" in url:
            return _body({"retCode": 0, "retMsg": "OK",
                          "result": {"timeSecond": "1700000000", "timeNano": "0"}})
        if "/v5/order/create" in url or "/v5/order/cancel" in url:
            return _body({"retCode": 0, "retMsg": "OK", "result": {"orderId": "1"}})
        return _body({"retCode": 0, "retMsg": "OK", "result": {}})

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    return calls


def _urls(calls: list[dict[str, Any]]) -> list[str]:
    return [c["url"] for c in calls]


# (a) Bakiye istegi Bybit v5 wallet-balance ucuna gider, Bybit semasi ayrilir.
def test_balances_use_bybit_v5(net) -> None:
    import asyncio

    ex = _exchange()
    balances = asyncio.run(ex.get_balances())

    assert len(net) == 1
    assert net[0]["url"].startswith(
        "https://api.bybit.com/v5/account/wallet-balance?")
    assert "accountType=UNIFIED" in net[0]["url"]
    assert "x-bapi-sign" in net[0]["headers"]
    by_asset = {b.asset: b for b in balances}
    assert set(by_asset) == {"BTC", "TRY"}
    assert by_asset["BTC"].free == Decimal("0.4")
    assert by_asset["BTC"].locked == Decimal("0.1")
    assert all("binance" not in u for u in _urls(net))


def test_account_info_keeps_contract(net) -> None:
    import asyncio

    ex = _exchange()
    info = asyncio.run(ex.get_account_info())

    assert info["ok"] is True
    assert set(info) == {"ok", "balances", "can_trade", "can_withdraw", "fields"}
    assert info["balances"][0]["asset"] == "BTC"
    assert "accountType" in info["fields"]


# (b) Kline + enstruman istekleri Bybit v5; Bybit satirlari eskiden yeniye.
def test_klines_use_bybit_v5_and_bybit_rows(net) -> None:
    import asyncio

    ex = _exchange()
    klines = asyncio.run(ex.get_klines("BTCUSDT", "15m", limit=2))

    assert len(net) == 1
    url = net[0]["url"]
    assert url.startswith("https://api.bybit.com/v5/market/kline?")
    assert "interval=15" in url and "symbol=BTCUSDT" in url
    assert [k.close for k in klines] == [Decimal("101"), Decimal("101.5")]
    assert klines[0].quote_volume == Decimal("1000")
    assert klines[-1].source == "api.bybit.com/v5"


def test_exchange_info_uses_instruments_info(net) -> None:
    import asyncio

    ex = _exchange()
    info = asyncio.run(ex.get_exchange_info())

    assert net[0]["url"].startswith(
        "https://api.bybit.com/v5/market/instruments-info?")
    assert info["result"]["list"][0]["symbol"] == "BTCUSDT"


def test_ticker_and_orderbook_use_bybit_v5(net) -> None:
    import asyncio

    ex = _exchange()
    ticker = asyncio.run(ex.get_ticker("BTCUSDT"))
    book = asyncio.run(ex.get_order_book("BTCUSDT", depth=5))

    urls = _urls(net)
    assert any("/v5/market/tickers?" in u for u in urls)
    assert any("/v5/market/orderbook?" in u for u in urls)
    assert ticker.price == Decimal("50000") and ticker.bid == Decimal("49999")
    assert book.bids[0].price == Decimal("49999")
    assert book.asks[0].quantity == Decimal("2")


# (c) WS adresi Bybit; TR adresi kalmadi.
def test_ws_url_is_bybit() -> None:
    ex = _exchange()
    info = ex.exchange_info
    assert info.ws_url == "wss://stream.bybit.com/v5/public/spot"
    assert all(h not in info.ws_url for h in TR_HINTS)


# (d) 10002: TEK saat senkronu + TEK retry (duzeltilmis timestamp ile).
def test_10002_single_clock_retry(monkeypatch) -> None:
    import asyncio

    calls: list[dict[str, Any]] = []
    state = {"n": 0}

    def fake_urlopen(req, timeout=None):
        calls.append({"url": _req_url(req),
                      "headers": {str(k).lower(): v for k, v in dict(getattr(req, "headers", {}) or {}).items()}})
        if "/v5/market/time" in _req_url(req):
            return _body({"retCode": 0, "result": {"timeSecond": "1700000000"}})
        state["n"] += 1
        if state["n"] == 1:
            return _body({"retCode": 10002, "retMsg": "timestamp outside recvWindow"})
        return _body({"retCode": 0, "result": {"list": []}})

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    ex = _exchange()
    ok, _data = ex._request(ex.WALLET_PATH, {"accountType": "UNIFIED"},
                            signed=True, method="GET")

    assert ok is True
    urls = [c["url"] for c in calls]
    assert sum("/v5/market/time" in u for u in urls) == 1, "tek saat senkronu"
    wallet_calls = [c for c in calls if "/v5/account/wallet-balance" in c["url"]]
    assert len(wallet_calls) == 2, "ilk deneme + 1 retry"
    assert wallet_calls[0]["headers"]["x-bapi-timestamp"] != \
        wallet_calls[1]["headers"]["x-bapi-timestamp"], "retry duzeltilmis timestamp kullanmali"


def test_10002_retry_budget_exhausted_blocks(monkeypatch) -> None:
    calls: list[str] = []

    def fake_urlopen(req, timeout=None):
        calls.append(_req_url(req))
        if "/v5/market/time" in _req_url(req):
            return _body({"retCode": 0, "result": {"timeSecond": "1700000000"}})
        return _body({"retCode": 10002, "retMsg": "timestamp outside recvWindow"})

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    ex = _exchange()
    ok, data = ex._request(ex.WALLET_PATH, {"accountType": "UNIFIED"},
                           signed=True, method="GET")

    assert ok is False
    assert sum("/v5/market/time" in u for u in calls) == 1
    assert ex._clock_blocked is True
    assert data["code"] == 10002


def test_other_error_no_retry(monkeypatch) -> None:
    calls: list[str] = []

    def fake_urlopen(req, timeout=None):
        calls.append(_req_url(req))
        return _body({"retCode": 10001, "retMsg": "params error"})

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    ex = _exchange()
    ok, data = ex._request(ex.WALLET_PATH, {}, signed=True, method="GET")

    assert ok is False and data["retCode"] == 10001
    assert len(calls) == 1, "10002 disi hatada retry YOK"


def test_429_no_retry(monkeypatch) -> None:
    calls: list[str] = []

    def fake_urlopen(req, timeout=None):
        calls.append(_req_url(req))
        raise urllib.error.HTTPError("https://api.bybit.com/x", 429, "rate",
                                     {"Retry-After": "3"}, io.BytesIO(b""))

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    ex = _exchange()
    ok, data = ex._request(ex.WALLET_PATH, {}, signed=True, method="GET")

    assert ok is False and "429" in str(data)
    assert len(calls) == 1, "429'da retry YOK"


# (e) Hicbir istek TR ucuna gitmiyor: tum uclar Bybit v5.
def test_no_request_reaches_binance_tr(net, monkeypatch) -> None:
    import asyncio

    from borsa_bot.exchange_base import Order, OrderSide, OrderType
    from ui import order_gateway as og
    from ui import order_integrity as oi

    monkeypatch.setattr(og, "guard_order", lambda *a, **k: (True, "gateway_ok", {}))
    monkeypatch.setattr(og, "_audit", lambda *a, **k: None)
    monkeypatch.setattr(oi, "record", lambda *a, **k: None)
    monkeypatch.setattr(oi, "intent_id", lambda *a, **k: "i")
    monkeypatch.setattr(oi, "client_order_id", lambda intent: "c")
    monkeypatch.setattr(og, "_mark_arrival", lambda: None)  # sayaç kirlenmesin
    from ui import binance_tr_bot as tr

    monkeypatch.setattr(tr, "_request",
                        lambda *a, **k: (_ for _ in ()).throw(
                            AssertionError("Binance TR _request cagrildi")))

    ex = _exchange()
    asyncio.run(ex.get_balances())
    asyncio.run(ex.get_account_info())
    asyncio.run(ex.get_klines("BTCUSDT", "1h", limit=1))
    asyncio.run(ex.get_exchange_info())
    asyncio.run(ex.get_ticker("BTCUSDT"))
    asyncio.run(ex.get_order_book("BTCUSDT"))
    asyncio.run(ex.cancel_order("BTCUSDT", "1"))
    asyncio.run(ex.place_order(Order(symbol="BTCUSDT", side=OrderSide.BUY,
                                     type=OrderType.MARKET,
                                     quantity=Decimal("0.001"))))

    assert net, "en az bir istek beklenirdi"
    for url in _urls(net):
        assert url.startswith("https://api.bybit.com/"), url
        assert all(h not in url for h in TR_HINTS), url


def test_bybit_source_has_no_tr_venue_leftovers() -> None:
    from pathlib import Path

    src = Path(__file__).resolve().parent.parent.joinpath(
        "borsa_bot", "exchanges", "bybit.py").read_text(encoding="utf-8")
    for hint in ("/open/v1", "api/v3", "stream.binance.tr", "tr_candles",
                 "api.binance.me"):
        assert hint not in src, f"TR kalintisi: {hint}"

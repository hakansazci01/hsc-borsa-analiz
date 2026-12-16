"""P0-6 - BYBIT EMRI BINANCE TR UCUNA GITMESIN.

Once: bybit adapteri `send_payload(payload, strategy=...)` cagiriyordu; path
verilmedigi icin gateway varsayilani (`/open/v1/orders`) ve
`binance_tr_bot._request` kullaniliyordu -> emir YANLIS borsaya gidiyordu.
Sonra: gateway'de path/request_fn ZORUNLU (`adapter_misconfigured`), Bybit
adapteri kendi base URL'ini, kendi v5 path'lerini ve kendi v5 imzasini kullanir.
"""

from __future__ import annotations

import json
import urllib.request
from decimal import Decimal
from typing import Any

import pytest

from borsa_bot.exchange_base import Order, OrderSide, OrderType, TimeInForce

BYBIT_ORDER_URL = "https://api.bybit.com/v5/order/create"
BYBIT_CANCEL_URL = "https://api.bybit.com/v5/order/cancel"


def _response(payload: Any):
    import io

    return io.BytesIO(json.dumps(payload).encode())


@pytest.fixture()
def net(monkeypatch, tmp_path):
    """Ag sahte; sirlar dosyadan OKUNMAZ; gateway guard serbest."""
    from ui import binance_tr_bot as tr
    from ui import emir_defteri as ed
    from ui import order_gateway as og
    from ui import order_integrity as oi

    # P0-49 — niyet defteri testin tmp dizininde; niyet kovası sabit.
    monkeypatch.setattr(ed, "PENDING_ORDERS", tmp_path / "pending_orders.jsonl")
    monkeypatch.setattr(ed, "zaman_bucket", lambda *a, **k: "p0_6_sabit")
    monkeypatch.setattr(og, "guard_order", lambda *a, **k: (True, "gateway_ok", {}))
    monkeypatch.setattr(og, "_audit", lambda *a, **k: None)
    monkeypatch.setattr(oi, "record", lambda *a, **k: None)
    monkeypatch.setattr(oi, "intent_id", lambda *a, **k: "intent-x")
    monkeypatch.setattr(oi, "client_order_id", lambda intent: "cid-x")
    # Test yan etkisi olmasın: gerçek hız-limiti sayacı (gateway_state.json)
    # oturum boyunca kalıcıdır ve sonraki testleri rate_limit'e düşürür.
    monkeypatch.setattr(og, "_mark_arrival", lambda: None)

    def _tr_forbidden(*a, **k):
        raise AssertionError("Binance TR _request'i Bybit yolundan cagrilmamali")

    monkeypatch.setattr(tr, "_request", _tr_forbidden)

    calls: list[dict[str, Any]] = []

    def fake_urlopen(req, timeout=None):
        calls.append({
            "url": req.full_url,
            "body": (req.data or b"").decode() if req.data else "",
            "headers": {str(k).lower(): v for k, v in dict(req.headers).items()},
            "method": req.get_method(),
        })
        if "/order/create" in req.full_url:
            return _response({"retCode": 0, "retMsg": "OK",
                              "result": {"orderId": "b-1"}})
        return _response({"retCode": 0, "retMsg": "OK", "result": {}})

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    return calls


def _exchange():
    from borsa_bot.config import Config
    from borsa_bot.exchanges.bybit import BybitExchange

    ex = BybitExchange(Config(), api_key="testkey", api_secret="testsecret")
    ex._get_credentials = lambda: ("testkey", "testsecret")  # sirlar okunmaz
    ex._configured = lambda: True
    ex._clock_blocked = False
    return ex


def _order(**kw) -> Order:
    base = dict(symbol="BTCUSDT", side=OrderSide.BUY, type=OrderType.LIMIT,
                quantity=Decimal("0.001"), price=Decimal("50000"),
                time_in_force=TimeInForce.GTC)
    base.update(kw)
    return Order(**base)


# (a) Bybit emri Bybit ucuna/path'ine gider; Binance TR'ye SIFIR istek.
def test_bybit_order_goes_to_bybit_not_binance_tr(net) -> None:
    import asyncio

    ex = _exchange()
    res = asyncio.run(ex.place_order(_order()))

    assert res.success is True
    assert len(net) == 1, f"tek istek beklenirdi: {net}"
    assert net[0]["url"] == BYBIT_ORDER_URL
    assert net[0]["method"] == "POST"
    assert "binance" not in net[0]["url"]
    body = json.loads(net[0]["body"])
    # P0-49 — istemci kimliği defterin deterministik orderLinkId'si olarak gider.
    from ui import emir_defteri as ped

    beklenen_cid = ped.client_order_id(ped.niyet_anahtari(
        "BTCUSDT", "BUY", 0.001, 50000.0, "bybit_adapter", "p0_6_sabit"))
    assert body.pop("orderLinkId") == beklenen_cid
    assert body == {
        "category": "spot", "symbol": "BTCUSDT", "side": "Buy",
        "orderType": "Limit", "qty": "0.001", "price": "50000",
        "timeInForce": "GTC",
    }
    assert "X-mbx-apikey" not in net[0]["headers"]


# (a2) Market emrinde price/timeInForce yuku Bybit semasina uygun kurulur.
def test_bybit_market_order_payload(net) -> None:
    import asyncio

    ex = _exchange()
    res = asyncio.run(ex.place_order(_order(price=None)))

    assert res.success is True
    body = json.loads(net[0]["body"])
    assert body["orderType"] == "Market" and "price" not in body
    assert "timeInForce" not in body


# (b) path/request_fn vermeyen adapter `adapter_misconfigured` ile reddedilir.
def test_send_payload_requires_explicit_venue(net, monkeypatch) -> None:
    from ui import order_gateway as og

    gates: list[str] = []
    monkeypatch.setattr(og, "_audit", lambda code, *a, **k: gates.append(code))

    ok, data = og.send_payload({"symbol": "BTCUSDT", "side": 0,
                                "quantity": "0.001"}, strategy="orphan")

    assert ok is False
    assert data["msg"] == "adapter_misconfigured"
    assert data["sent"] is False
    assert net == [], "venue belirsizken aga cikilmamali"
    assert "adapter_misconfigured" in og.REASON_CODES
    assert gates == ["adapter_misconfigured"], "denetim kaydi yazilmali"


# (b2) Yalniz path verilmesi de yetmez (istek fonksiyonu zorunlu).
def test_send_payload_requires_request_fn(net) -> None:
    from ui import order_gateway as og

    ok, data = og.send_payload({"symbol": "BTCUSDT"},
                               path=og.ORDER_PATH, strategy="orphan")
    assert ok is False and data["msg"] == "adapter_misconfigured"
    assert net == []


# (c) v5 imza: deterministik vektor + basliklarin gercekten uretilmesi.
def test_bybit_v5_signature_vector() -> None:
    from borsa_bot.exchanges.bybit import sign_v5

    assert sign_v5("secret", "1700000000000", "key", "5000",
                   '{"category":"spot"}') == (
        "c446015edd3b8668e682c2c079fc88baed42c83b97af66d87d1d70f9e097118f")


def test_bybit_signature_header_matches_body(net, monkeypatch) -> None:
    import asyncio

    from borsa_bot.exchanges import bybit as mod
    from borsa_bot.exchanges.bybit import sign_v5

    monkeypatch.setattr(mod.time, "time", lambda: 1700000000.0)
    ex = _exchange()
    asyncio.run(ex.place_order(_order()))

    hdrs = net[0]["headers"]
    expected = sign_v5("testsecret", "1700000000000", "testkey", "5000",
                       net[0]["body"])
    assert hdrs["x-bapi-api-key"] == "testkey"
    assert hdrs["x-bapi-timestamp"] == "1700000000000"
    assert hdrs["x-bapi-recv-window"] == "5000"
    assert hdrs["x-bapi-sign"] == expected


# (d) Iptal de Bybit ucuna gider (Binance TR'ye sifir istek).
def test_bybit_cancel_goes_to_bybit(net) -> None:
    import asyncio

    ex = _exchange()
    res = asyncio.run(ex.cancel_order("BTCUSDT", "12345"))

    assert res.success is True
    assert len(net) == 1
    assert net[0]["url"] == BYBIT_CANCEL_URL
    body = json.loads(net[0]["body"])
    assert body == {"category": "spot", "symbol": "BTCUSDT", "orderId": "12345"}
    assert "x-bapi-sign" in net[0]["headers"]


# (d2) Registry: "binancetr" anahtari Bybit adapterine bagli OLMAMALI.
def test_binance_tr_registry_not_bybit() -> None:
    from borsa_bot.exchange_base import ExchangeRegistry
    from borsa_bot.exchanges import bybit as bybit_mod

    assert ExchangeRegistry.get_class("bybit") is bybit_mod.BybitExchange
    assert ExchangeRegistry.get_class("binancetr") is not bybit_mod.BybitExchange

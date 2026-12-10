"""MUST-HAVE Bölüm 8 — Veri kaynağı (tek doğru kaynak, fail-closed) KABUL TESTLERİ.

Tüm testler çevrimdışıdır: ``urlopen`` monkeypatch edilir, gerçek emir/HALT
yazılmaz, secret okunmaz. Konfigürasyon okumaları kontrol altındadır.
"""

from __future__ import annotations

import io
import json
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parent.parent

# Yalnızca bu worker'ın sahip olduğu üretim dosyaları (diğer worker'lar
# tr_scalper.py / risk_brakes.py / config.yaml dosyalarını yönetir).
PROD_FILES = (
    "ui/binance_tr_bot.py",
    "ui/quant_lab.py",
    "ui/micro_engine.py",
    "ui/order_flow.py",
    "ui/live_feed.py",
    "ui/ws_feed.py",
)


@pytest.fixture
def isolated_config(monkeypatch):
    """trading.* değerleri sabit; ağ/sleep gerçekleşmez; clock kilidi sıfır."""
    from ui import binance_tr_bot as b
    from ui import order_gate

    values: dict[str, Any] = {
        "data_max_age_sec": 10.0,
        "halt_on_429": True,
        "require_clock_sync": True,
    }
    monkeypatch.setattr(b, "_trading_value", lambda key, default: values.get(key, default))
    monkeypatch.setattr(b, "_CLOCK_BLOCKED", False)
    monkeypatch.setattr(order_gate, "guard", lambda method, path: (True, ""))
    slept: list[float] = []
    monkeypatch.setattr(b.time, "sleep", lambda sec: slept.append(float(sec)))
    return values, slept


def _http_error(code: int, body: bytes = b"", headers: dict[str, str] | None = None):
    return urllib.error.HTTPError(
        "https://www.binance.tr/open/v1/test", code, "HTTP error",
        headers or {}, io.BytesIO(body),
    )


def _ok_response(payload: Any) -> io.BytesIO:
    return io.BytesIO(json.dumps(payload).encode())


# ------------------------------------------------ 1) TEK DOĞRU KAYNAK (URL)
def test_p1_no_global_binance_market_url() -> None:
    """Üretim dosyalarında global Binance piyasa URL'si kalmasın."""
    hits: list[str] = []
    for rel in PROD_FILES:
        for i, line in enumerate((ROOT / rel).read_text(encoding="utf-8").splitlines(), 1):
            # api.binance.me Binance TR'nin RESMİTR piyasa (depth) endpointidir;
            # yalnızca DEPTH_BASE sabitinde bulunmasına izin verilir.
            if "api.binance.com" in line or ("api.binance.me" in line
                  and not line.strip().startswith("DEPTH_BASE")
                  and not line.strip().startswith("#")):
                hits.append(f"{rel}:{i}")
    assert not hits, f"global Binance URL kaldı: {hits}"

    from ui import binance_tr_bot as b

    assert b.KLINES_BASE == "https://www.binance.tr/open/v1"
    assert b.MARKET_BASE == b.KLINES_BASE
    assert b.BASE == "https://www.binance.tr"
    assert b.DEPTH_BASE == "https://api.binance.me/api/v3"


def test_p1_all_data_modules_use_single_base(monkeypatch, isolated_config) -> None:
    """quant_lab/micro_engine/order_flow aynı KLINES_BASE'i kullansın."""
    import importlib

    from ui import binance_tr_bot as b
    from ui import micro_engine as me

    # conftest.in offline_fakes bu iki fonksiyonu taklit eder; gerçek gövdeyi
    # doğrulamak için modülleri yeniden yükleriz (monkeypatch teardown geri alır).
    ql = importlib.reload(importlib.import_module("ui.quant_lab"))
    of = importlib.reload(importlib.import_module("ui.order_flow"))
    # tr_candles artık tek veri kaynağı: testi gerçek ağ/TTL cache'e bağlama.
    from tests import offline_fakes as fakes
    from ui import tr_candles
    def _offline_fetch(symbol, tf=None, limit=1000, interval=None, **_):
        f = fakes.fake_fetch(symbol, interval or tf or "15m", limit)
        return f.tail(max(1, int(limit)))

    monkeypatch.setattr(tr_candles, "fetch", _offline_fetch)

    seen: list[str] = []

    def fake_urlopen(url: Any, timeout: int | None = None):
        seen.append(url if isinstance(url, str) else str(url))
        if "/klines" in seen[-1]:
            return _ok_response([[0, "1", "2", "0.5", "1.5", "10"]])
        if "/aggTrades" in seen[-1]:
            return _ok_response([{"q": 1.0, "m": False}])
        return _ok_response({"bids": [["99.9", "10"]], "asks": [["100.1", "10"]]})

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    frame = ql.fetch("BTC_TRY", "15m", limit=1)
    assert list(frame.columns) == ["Open", "High", "Low", "Close", "Volume"]
    assert len(frame) == 1  # public API korundu: aynı DataFrame

    cvd = me.fetch_cvd("BTC_TRY", limit=1)
    assert cvd["ok"] is True and cvd["delta"] == 1.0

    depth = of.check("BTC_TRY")
    assert depth["ok"] is True

    # depth hariç tüm veri tek kaynaktan; depth Binance TR api.binance.me üzerinden.
    assert seen and all(u.startswith((b.KLINES_BASE, b.DEPTH_BASE))
                        for u in seen), seen


# ------------------------------------------------ 2) TAZELİK (fail-closed)
def test_p1_data_freshness_blocks_missing_and_stale(isolated_config) -> None:
    """Eksik / bozuk / eski veri asla taze sayılmaz."""
    from ui import binance_tr_bot as b

    assert b.data_freshness(None) is False
    assert b.data_freshness("") is False
    assert b.data_freshness(object()) is False
    assert b.data_freshness(float("nan")) is False
    assert b.data_freshness(-5) is False

    now = time.time()
    assert b.data_freshness(1) is True              # yaş (sn)
    assert b.data_freshness(999) is False           # eski yaş
    assert b.data_freshness(now) is True            # epoch sn
    assert b.data_freshness(now - 999) is False
    # Gerçek borsa zaman damgaları TAMSAYI ms'dir; float now*1000 bazen
    # milisaniyelik ileri sapma üretip fail-closed yaş kontrolünü (age>=0)
    # gereksiz yere düşürüyordu. 1 ms geçmişe çek, tamsayı kullan.
    assert b.data_freshness(int(now * 1000) - 1) is True   # epoch ms

    assert b.require_fresh(None) is False
    assert b.require_fresh(999) is False
    assert b.require_fresh(2) is True


def test_p1_data_freshness_uses_config_limit(monkeypatch, isolated_config) -> None:
    """Eşik config.yaml trading.data_max_age_sec değerinden okunur."""
    from ui import binance_tr_bot as b

    values, _ = isolated_config
    values["data_max_age_sec"] = 1.0
    assert b.data_freshness(0.5) is True
    assert b.data_freshness(5) is False

    values["data_max_age_sec"] = 60.0
    assert b.data_freshness(30) is True


# ------------------------------------------------ 3) 429 -> HALT, RETRY YOK
def test_p1_429_halts_and_never_retries(monkeypatch, isolated_config) -> None:
    """429 gelince kill_switch.halt('reject_burst') çağrılır, retry YOK."""
    from ui import binance_tr_bot as b
    from ui import kill_switch

    calls: list[Any] = []

    def fake_urlopen(req: Any, timeout: int | None = None):
        calls.append(req)
        raise _http_error(429, headers={"Retry-After": "7"})

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    halted: list[str] = []
    monkeypatch.setattr(
        kill_switch, "halt",
        lambda reason, **kw: halted.append(reason) or {"halted": True},
    )

    ok, msg = b._request("/open/v1/test", method="GET")
    assert ok is False
    assert halted == ["reject_burst"]
    assert len(calls) == 1, "429 sonrası ASLA retry yapılmamalı"
    assert "429" in str(msg) and "HALT" in str(msg)


def test_p1_429_retry_after_respected_when_halt_disabled(monkeypatch, isolated_config) -> None:
    """halt_on_429=false iken Retry-After başlığına uyulur (tek retry)."""
    from ui import binance_tr_bot as b

    values, slept = isolated_config
    values["halt_on_429"] = False
    calls: list[Any] = []

    def fake_urlopen(req: Any, timeout: int | None = None):
        calls.append(req)
        if len(calls) == 1:
            raise _http_error(429, headers={"Retry-After": "3"})
        return _ok_response({"code": 0, "data": {}})

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    ok, data = b._request("/open/v1/test", method="GET")
    assert ok is True and data == {"code": 0, "data": {}}
    assert len(calls) == 2  # tek retry
    # İlk bekleme Retry-After'dan (3 sn) gelir; sonrasındaki pacing uykuları
    # paylaşılan hız sınırlayıcı durumuna bağlıdır (tam listeye kilitlenme testi
    # kırılgan yapıyordu). Sözleşme: Retry-After ilk uyku olarak uygulanır.
    assert slept and slept[0] == 3.0, f"Retry-After dikkate alınmadı: {slept}"


# ------------------------------------------------ 4) -1021 CLOCK SENKRONİZASYONU
def test_p1_1021_without_clock_sync_blocks(monkeypatch, isolated_config) -> None:
    """Saat doğrulanamazsa -1021 retry YOK ve sonraki emirler bloke."""
    from ui import binance_tr_bot as b

    calls: list[Any] = []
    body = json.dumps({"code": -1021, "msg": "timestamp ahead"}).encode()

    def fake_urlopen(req: Any, timeout: int | None = None):
        calls.append(req)
        raise _http_error(400, body=body)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(b, "clock_synced", lambda: False)

    ok, msg = b._request("/open/v1/account/spot", method="GET")
    assert ok is False
    assert "-1021" in str(msg)
    assert len(calls) == 1, "clock sync olmadan retry YOK"
    assert b.clock_blocked() is True

    calls.clear()
    ok2, msg2 = b._request("/open/v1/orders", method="POST")
    assert ok2 is False
    assert "bloke" in str(msg2)
    assert calls == [], "bloke sonrası emir ağa çıkmamalı"


def test_p1_1021_with_confirmed_clock_retries_once(monkeypatch, isolated_config) -> None:
    """clock_synced() doğrularsa tek retry yapılır ve timestamp düzeltilir."""
    from ui import binance_tr_bot as b

    calls: list[Any] = []
    body = json.dumps({"code": -1021, "msg": "timestamp ahead"}).encode()

    def fake_urlopen(req: Any, timeout: int | None = None):
        calls.append(req)
        if len(calls) == 1:
            raise _http_error(400, body=body)
        return _ok_response({"code": 0, "data": {}})

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(b, "clock_synced", lambda: True)
    monkeypatch.setattr(b, "clock_offset_ms", lambda: -1200)

    ok, data = b._request("/open/v1/test", method="GET")
    assert ok is True and data == {"code": 0, "data": {}}
    assert len(calls) == 2
    assert b.clock_blocked() is False


def test_p1_clock_synced_tolerance(monkeypatch) -> None:
    """5000 ms tolerans: sapma sınır içindeyse True, dışındaysa False."""
    from ui import binance_tr_bot as b

    def offset(ms: int):
        return lambda: ms

    monkeypatch.setattr(b, "clock_offset_ms", offset(4000))
    assert b.clock_synced() is True
    monkeypatch.setattr(b, "clock_offset_ms", offset(-5001))
    assert b.clock_synced() is False
    monkeypatch.setattr(b, "clock_offset_ms", lambda: None)
    assert b.clock_synced() is False


# ------------------------------------------------ 5) FEED TAZELİĞİ (is_fresh)
def test_p1_feeds_expose_is_fresh_and_report_stale(
    monkeypatch, tmp_path, isolated_config
) -> None:
    """WS kopunca feed stale; status()/is_fresh() callers'a görünür.

    Not: durum tamamen bellektedir (dosya I/O race'i yok); gerçek _load/_save
    davranışı ayrı testlerde doğrulanır. Bu test karar mantığını sınar.
    """
    from ui import binance_tr_bot as b
    from ui import live_feed, ws_feed

    NOW = 1_800_000_000.0
    monkeypatch.setattr(
        b, "data_freshness",
        lambda ts: isinstance(ts, (int, float)) and (NOW - float(ts)) <= 1000.0,
    )

    state: dict[str, Any] = {"live": {}, "ws": {}}
    monkeypatch.setattr(live_feed, "_load", lambda: dict(state["live"]))
    monkeypatch.setattr(live_feed, "_save", lambda d: state.__setitem__("live", dict(d)))
    monkeypatch.setattr(ws_feed, "_load", lambda: dict(state["ws"]))
    monkeypatch.setattr(ws_feed, "_save", lambda d: state.__setitem__("ws", dict(d)))

    live_feed.update(connected=True, price=100.0)
    state["live"]["price_at"] = NOW
    assert live_feed.is_fresh() is True
    assert live_feed.status()["fresh"] is True

    live_feed.update(connected=False)
    assert live_feed.is_fresh() is False
    st = live_feed.status()
    assert st["fresh"] is False and st["stale"] is True

    live_feed.update(connected=True, price=100.0)
    state["live"]["price_at"] = NOW - 200000
    assert live_feed.is_fresh() is False

    ws_feed._update_state(connected=True, stale=False, event_at=NOW)
    assert ws_feed.is_fresh() is True
    assert ws_feed.status()["fresh"] is True

    ws_feed._update_state(connected=False, stale=True)
    assert ws_feed.is_fresh() is False
    ws = ws_feed.status()
    assert ws["fresh"] is False and ws["stale"] is True

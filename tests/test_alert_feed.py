"""::DEV106 — çok sembollü, zaman bütçeli, tek seferlik alarm kanıtları."""
from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def clean_state(monkeypatch):
    from ui import alert_feed as af

    monkeypatch.setattr(af, "_failures", {})
    monkeypatch.setattr(af, "_price_cache", {})
    monkeypatch.setattr(af, "_stats", {})  # ::DEV164 kullanıcı bazlı sayaçlar
    monkeypatch.setattr(af, "_now", lambda: 0.0)
    yield


@pytest.fixture
def store(monkeypatch, tmp_path):
    from ui import watch_alerts as wa

    monkeypatch.setattr(wa, "STATE_FILE", tmp_path / "watch.json")
    return wa


def test_pending_symbols_dedupe_cap_and_isolation(store):
    from ui import alert_feed as af

    for sym in ("BTC_TRY", "BTC_TRY", "ETH_TRY", "XRP_TRY"):
        store.add_alert("ahmet", sym, "above", 100)
    store.evaluate("ahmet", {"BTC_TRY": 101})  # biri tetiklendi
    store.add_alert("biri", "DOGE_TRY", "above", 1)

    pending = af.pending_symbols("ahmet")
    assert "BTC_TRY" not in pending  # tetiklenen çıkarıldı
    assert set(pending) == {"ETH_TRY", "XRP_TRY"}
    assert af.pending_symbols("ahmet", 1) == ["ETH_TRY"]
    assert af.pending_symbols("biri") == ["DOGE_TRY"]


def test_price_map_fail_closed_and_budget(monkeypatch, store):
    from ui import alert_feed as af
    from ui import binance_tr_bot

    store.add_alert("ahmet", "BTC_TRY", "above", 100)
    store.add_alert("ahmet", "ETH_TRY", "above", 100)
    store.add_alert("ahmet", "XRP_TRY", "above", 100)
    calls: list[str] = []

    def fake_price(sym):
        calls.append(sym)
        return {"BTC_TRY": 101.5, "ETH_TRY": None, "XRP_TRY": 3.0}[sym]

    monkeypatch.setattr(binance_tr_bot, "ticker_price", fake_price)
    assert af.price_map("ahmet", max_symbols=2) == {"BTC_TRY": 101.5}  # None atlanır

    # Zaman bütçesi: ilk çağrı saati 10 sn ilerletir, ikinci sembol sorgulanmaz.
    af._failures.clear()  # önceki None sonucunun soğumasını izole et
    af._price_cache.clear()
    clock = [0.0]
    monkeypatch.setattr(af, "_now", lambda: clock[0])

    def slow_price(sym):
        calls.append(sym)
        clock[0] += 10.0
        return 101.5

    calls.clear()
    monkeypatch.setattr(binance_tr_bot, "ticker_price", slow_price)
    result = af.price_map("ahmet", budget_sec=9)
    assert result == {"BTC_TRY": 101.5}
    assert calls == ["BTC_TRY"]  # bütçe aşılınca kalan sembollere çıkılmaz


def test_stock_symbol_uses_daily_close(monkeypatch, store):
    import pandas as pd

    from borsa_bot import data as stock_data
    from ui import alert_feed as af

    store.add_alert("ahmet", "THYAO.IS", "above", 100)
    calls: list[str] = []

    def fake_fetch(sym, cfg=None, **kwargs):
        assert cfg is not None  # zorunlu Config argümanı GERÇEKten geçiliyor
        calls.append(sym)
        if sym == "GARAN":  # yfinance bare sembolü bulamıyor -> .IS yedeği
            return None
        return pd.DataFrame({"Close": [280.5]})

    monkeypatch.setattr(stock_data, "fetch", fake_fetch)
    assert af.price_map("ahmet") == {"THYAO.IS": 280.5}
    assert calls == ["THYAO.IS"]

    # Eksik .IS eki otomatik denenir (kullanıcı THYAO yazabilir).
    store.add_alert("ahmet", "GARAN", "above", 100)
    af._price_cache.clear()
    calls.clear()
    assert af.price_map("ahmet") == {"GARAN": 280.5, "THYAO.IS": 280.5}
    assert calls == ["THYAO.IS", "GARAN", "GARAN.IS"]  # önce kayıtlı, sonra .IS yedeği


def test_stock_symbol_borsapy_yedegi(monkeypatch, store):
    """yfinance BIST sembolünü bulamazsa borsapy gerçek verisi denenir."""
    import sys
    import types

    import pandas as pd

    from borsa_bot import data as stock_data
    from ui import alert_feed as af

    store.add_alert("ahmet", "THYAO", "above", 100)
    monkeypatch.setattr(stock_data, "fetch", lambda *a, **k: None)

    mod = types.ModuleType("borsapy")

    class Ticker:
        def __init__(self, symbol):
            assert symbol == "THYAO"

        def history(self, period="5d", interval="1d"):
            return pd.DataFrame({"Close": [331.5]})

    mod.Ticker = Ticker
    monkeypatch.setitem(sys.modules, "borsapy", mod)
    af._price_cache.clear()
    assert af.price_map("ahmet") == {"THYAO": 331.5}


def test_failure_cooldown(monkeypatch, store):
    from ui import alert_feed as af
    from ui import binance_tr_bot

    store.add_alert("ahmet", "BTC_TRY", "above", 100)
    clock = [0.0]
    monkeypatch.setattr(af, "_now", lambda: clock[0])
    monkeypatch.setattr(binance_tr_bot, "ticker_price",
                        lambda sym: (_ for _ in ()).throw(RuntimeError("429")))

    assert af.price_map("ahmet") == {}  # 429 -> sessiz kal
    assert af._failures["BTC_TRY"] == af.FAILURE_COOLDOWN_SEC  # kaynak bazlı global

    calls: list[str] = []

    def good(sym):
        calls.append(sym)
        return 101.5

    monkeypatch.setattr(binance_tr_bot, "ticker_price", good)
    af._price_cache.clear()
    assert af.price_map("ahmet") == {}  # soğuma sürüyor, API zorlanmıyor
    assert calls == []

    clock[0] = af.FAILURE_COOLDOWN_SEC + 1
    af._price_cache.clear()
    assert af.price_map("ahmet") == {"BTC_TRY": 101.5}  # yeniden denenir
    assert calls == ["BTC_TRY"]
    assert af._failures == {}


def test_multi_symbol_evaluate_is_independent(store):
    store.add_alert("ahmet", "BTC_TRY", "above", 100)
    store.add_alert("ahmet", "ETH_TRY", "above", 100)

    fired = store.evaluate("ahmet", {"BTC_TRY": 101, "ETH_TRY": 99})
    assert [a["symbol"] for a in fired] == ["BTC_TRY"]

    fired2 = store.evaluate("ahmet", {"ETH_TRY": 102})
    assert [a["symbol"] for a in fired2] == ["ETH_TRY"]
    assert len(store.history("ahmet")) == 2


def test_price_cache_deduplicates_between_sessions(monkeypatch, store):
    import time as real_time

    from ui import alert_feed as af
    from ui import binance_tr_bot

    store.add_alert("ahmet", "BTC_TRY", "above", 100)
    calls = []
    monkeypatch.setattr(binance_tr_bot, "ticker_price",
                        lambda sym: calls.append(sym) or 101.0)
    af._price_cache.clear()
    assert af.price_map("ahmet") == {"BTC_TRY": 101.0}
    assert af.price_map("ahmet") == {"BTC_TRY": 101.0}
    assert calls == ["BTC_TRY"]  # ikinci sekme aynı fiyatı tekrar çekmedi

    key = "ahmet|BTC_TRY"
    af._price_cache[key] = (real_time.monotonic() - 120, {"BTC_TRY": 101.0})
    assert af.price_map("ahmet") == {"BTC_TRY": 101.0}
    assert calls == ["BTC_TRY", "BTC_TRY"]  # TTL dolunca yeniden çek

    # ::DEV139 — yeni alarm eklenince anahtar değişir, eski cache kullanılmaz.
    store.add_alert("ahmet", "ETH_TRY", "above", 100)
    monkeypatch.setattr(binance_tr_bot, "ticker_price",
                        lambda sym: calls.append(sym) or 101.0)
    af.price_map("ahmet")
    assert "ETH_TRY" in calls


def test_failure_cooldown_is_source_scoped(monkeypatch, store):
    """DEV165 REV: 429 kaynak bazlıdır; soğuma kullanıcılar arası paylaşılır."""
    from ui import alert_feed as af
    from ui import binance_tr_bot

    calls = []
    monkeypatch.setattr(af, "_now", lambda: 1.0)
    monkeypatch.setattr(binance_tr_bot, "ticker_price",
                        lambda sym: calls.append(sym) or None)
    store.add_alert("ahmet", "BTC_TRY", "above", 100)
    store.add_alert("biri", "BTC_TRY", "above", 100)
    af._price_cache.clear()
    af._failures.clear()
    assert af.price_map("ahmet") == {}
    assert af.price_map("biri") == {}  # ikinci kullanıcı API'yi tekrar zorlamıyor
    assert len(calls) == 1


def test_health_is_user_scoped(monkeypatch, store):
    from ui import alert_feed as af
    from ui import binance_tr_bot

    clock = [1.0]  # ilk kullanıcıdaki hata zamanı > 0 olsun
    monkeypatch.setattr(af, "_now", lambda: clock[0])
    store.add_alert("ahmet", "BTC_TRY", "above", 100)
    monkeypatch.setattr(binance_tr_bot, "ticker_price", lambda sym: None)
    af.price_map("ahmet")
    clock[0] = 1.0
    store.add_alert("biri", "ETH_TRY", "above", 100)
    monkeypatch.setattr(binance_tr_bot, "ticker_price", lambda sym: 10.0)
    af.price_map("biri")
    assert af.health("ahmet")["degraded"] is True
    assert af.health("biri")["degraded"] is False  # ::DEV164 izolasyon


def test_health_status_is_honest(monkeypatch, store):
    from ui import alert_feed as af
    from ui import binance_tr_bot

    clock = [0.0]
    monkeypatch.setattr(af, "_now", lambda: clock[0])
    store.add_alert("ahmet", "BTC_TRY", "above", 100)
    assert af.health()["message"] == "Alarm kontrolü henüz çalışmadı."

    monkeypatch.setattr(binance_tr_bot, "ticker_price", lambda sym: 101.0)
    assert af.price_map("ahmet") == {"BTC_TRY": 101.0}
    h = af.health()
    assert h["degraded"] is False and "çalışıyor" in h["message"]
    assert "son kontrol" in h["message"]  # ::DEV158

    af._failures.clear()
    af._price_cache.clear()
    clock[0] = 5.0
    monkeypatch.setattr(binance_tr_bot, "ticker_price", lambda sym: None)
    assert af.price_map("ahmet") == {}
    h2 = af.health()
    assert h2["degraded"] is True and "yanıt vermiyor" in h2["message"]
    assert h2["checked"] == 2 and h2["failed"] == 1


def test_wiring():
    entry = (ROOT / "streamlit_app.py").read_text(encoding="utf-8")
    assert "alert_feed.price_map(" in entry
    assert "_wa.evaluate(" in entry
    assert '_px = (live_feed.status()' not in entry  # yanlış sembol ataması kalktı
    feed = (ROOT / "ui" / "alert_feed.py").read_text(encoding="utf-8")
    assert "MAX_SYMBOLS" in feed and "TIME_BUDGET_SEC" in feed
    assert "FAILURE_COOLDOWN_SEC" in feed
    assert "def health(" in feed
    panel = (ROOT / "app_pages" / "ana_panel.py").read_text(encoding="utf-8")
    assert "alert_feed.health(_user)" in panel and "degraded" in panel
    assert '"Bekleyen alarm"' in panel and '"Kontrol durumu"' in panel  # ::DEV120
    assert "FIYAT_ALARMI_TETIKLENDI" in entry  # ::DEV136 denetim kaydı
    assert 'st.query_params.get("device"' in panel  # ::DEV121 mobil responsif
    assert '"mobil", "mobile", "android", "phone"' in panel

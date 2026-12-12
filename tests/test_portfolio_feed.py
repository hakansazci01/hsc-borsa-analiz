"""Meta ::DEV19 — gerçek sembol verisiyle portföy yenileme testleri.

Ağ YOK (fake fetcher), emir YOK, NO-GO korunur.
"""
from __future__ import annotations

import math

import pandas as pd

from ui import portfolio as pf
from ui import portfolio_feed as feed


def _frame():
    n = 80
    c = [100.0 + math.sin(i / 5.0) * 2 + i * 0.05 for i in range(n)]
    return pd.DataFrame({"Close": c, "High": [v * 1.01 for v in c],
                         "Low": [v * 0.99 for v in c]})


def test_refresh_symbol_with_fake_data(tmp_path, monkeypatch):
    monkeypatch.setattr(pf, "LEDGER_PATH", tmp_path / "p.jsonl")
    r = feed.refresh_symbol("ETH_TRY", fetcher=lambda *_a: _frame())
    assert r["ok"] is True and r["symbol"] == "ETH_TRY"
    assert r["live_allowed"] is False and r["verdict"] == "NO-GO"
    assert r["net"] is not None
    assert pf.aggregate()["by_symbol"][0]["symbol"] == "ETH_TRY"


def test_refresh_all_and_fail_closed(tmp_path, monkeypatch):
    monkeypatch.setattr(pf, "LEDGER_PATH", tmp_path / "p.jsonl")
    r = feed.refresh_all(fetcher=lambda *_a: _frame())
    assert r["ok"] is True and r["verdict"] == "NO-GO"
    assert len(r["rows"]) == 2
    assert all(x["ok"] for x in r["rows"])
    assert r["portfolio"]["symbols"] == 2

    bad = feed.refresh_symbol("ETH_TRY", fetcher=lambda *_a: None)
    assert bad["ok"] is False and bad["reason"] == "feed:veri_yok"

    def boom(*_a):
        raise RuntimeError("network down")

    err = feed.refresh_symbol("BTC_TRY", fetcher=boom)
    assert err["ok"] is False and "feed:hata" in err["reason"]

    unsupported = feed.refresh_symbol("XYZ", fetcher=lambda *_a: _frame())
    assert unsupported["ok"] is False
    assert unsupported["reason"] == "feed:sembol_desteklenmiyor"


def test_btc_eth_disi_sembol_gercek_kaynaktan(tmp_path, monkeypatch):
    """G8: BTC/ETH dışı sembol de gerçek fetcher'dan beslenir; veri yoksa dürüst hata."""
    monkeypatch.setattr(pf, "LEDGER_PATH", tmp_path / "p.jsonl")
    ok = feed.refresh_symbol("DOGE_TRY", fetcher=lambda *_a: _frame())
    assert ok["ok"] is True and ok["symbol"] == "DOGE_TRY"
    assert ok["verdict"] == "NO-GO" and ok["live_allowed"] is False

    yok = feed.refresh_symbol("SOL_TRY", fetcher=lambda *_a: None)
    assert yok["ok"] is False and yok["reason"] == "feed:veri_yok"


def test_refresh_endpoint(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    import ui.portfolio_feed as pfmod
    from backend.app.main import app

    # Endpoint testi GERÇEK portföy defterine yazmasın (DEV9 izolasyon dersi).
    monkeypatch.setattr(pf, "LEDGER_PATH", tmp_path / "p.jsonl")
    monkeypatch.setattr(pfmod.tr_candles, "fetch", lambda *_a: _frame())
    with TestClient(app) as c:
        r = c.post("/portfolio/refresh")
    assert r.status_code == 200 and r.json()["ok"] is True
    assert r.json()["verdict"] == "NO-GO" and r.json()["live_allowed"] is False

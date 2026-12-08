"""Meta ::DEV74 — dünya borsaları iç içe yapı, anahtarsız, emir YOK."""
from __future__ import annotations

from pathlib import Path

from ui import global_markets as gm

ROOT = Path(__file__).resolve().parent.parent


def test_nested_contract():
    s = gm.snapshot()
    assert s["ok"] is True and s["go"] is False and s["verdict"] == "NO-GO"
    assert s["live_allowed"] is False and s["paper_only"] is True
    assert s["exchange_count"] >= 25 and s["symbol_count"] >= 75
    assert len(s["regions"]) >= 5
    for r in s["regions"]:
        assert r["region"] and r["exchanges"]
        for ex in r["exchanges"]:
            assert {"code", "name", "suffix", "symbols", "count"} <= set(ex)
            assert ex["count"] == len(ex["symbols"]) >= 1


def test_symbol_mapping_and_fail_closed():
    assert gm.full_symbol("BIST", "THYAO") == "THYAO.IS"
    assert gm.full_symbol("TSE", "7203") == "7203.T"
    assert gm.full_symbol("LSE", "VOD") == "VOD.L"
    assert gm.full_symbol("YOK", "AAA") is None
    assert gm.full_symbol("BIST", "AAA") is None
    r = gm.fetch("YOK")
    assert r["ok"] is False and r["verdict"] == "NO-GO"
    assert r["live_allowed"] is False


def test_symbol_map_is_clean():
    v = gm.validate()
    assert v["ok"] is True and v["checked"] >= 75
    assert v["unique"] == v["checked"]
    assert v["invalid"] == [] and v["duplicates"] == []
    assert v["go"] is False and v["verdict"] == "NO-GO"


def test_fetch_safe_fail_closed(monkeypatch):
    from ui import data_freshness as fr

    monkeypatch.setattr(fr, "fetch_retry", lambda *a, **k: {
        "ok": False, "reason": "RateLimit", "attempts": 3, "delays": [0.5, 1.0]})
    r = gm.fetch_safe("THYAO.IS")
    assert r["ok"] is False and r["reason"] == "RateLimit"
    assert r["verdict"] == "NO-GO" and r["live_allowed"] is False


def test_endpoints():
    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        g = c.get("/global/markets")
        f = c.get("/global/fetch?symbol=YOK")
        v = c.get("/global/validate")
    assert g.status_code == 200 and g.json()["exchange_count"] >= 25
    assert g.json()["verdict"] == "NO-GO" and g.json()["go"] is False
    assert f.status_code == 200 and f.json()["ok"] is False
    assert v.status_code == 200 and v.json()["ok"] is True
    assert v.json()["invalid"] == [] and v.json()["verdict"] == "NO-GO"


def test_windows_page_renders():
    from streamlit.testing.v1 import AppTest

    page = AppTest.from_file(str(ROOT / "app_pages" / "dunya_borsalari.py"),
                             default_timeout=90)
    page.run()
    assert not page.exception
    assert any("Dünya borsaları" in str(x.value) for x in page.title)

"""Meta ::DEV17 — çoklu sembol paper portföy testleri. NET sonrası, NO-GO."""
from __future__ import annotations

from ui import portfolio as pf


def test_multi_symbol_weighted_net(tmp_path, monkeypatch):
    monkeypatch.setattr(pf, "LEDGER_PATH", tmp_path / "portfolio.jsonl")
    pf.record_symbol("BTC_TRY", net=-100.0, hodl_net=-50.0)
    pf.record_symbol("ETH_TRY", net=-20.0, hodl_net=-30.0)
    pf.record_symbol("BTC_TRY", net=-80.0, hodl_net=-40.0)  # son kayıt kazanır

    a = pf.aggregate()
    assert a["ok"] is True and a["verdict"] == "NO-GO"
    assert a["go"] is False and a["live_allowed"] is False
    assert a["symbols"] == 2
    assert a["net_total"] == -50.0  # (-80 + -20) / 2
    assert a["hodl_total"] == -35.0
    assert a["best_symbol"] == "ETH_TRY" and a["best_net"] == -20.0
    assert [x["symbol"] for x in a["by_symbol"]] == ["ETH_TRY", "BTC_TRY"]
    assert pf.audit()["symbols"] == 2


def test_empty_fail_closed(tmp_path, monkeypatch):
    monkeypatch.setattr(pf, "LEDGER_PATH", tmp_path / "yok.jsonl")
    a = pf.aggregate()
    assert a["ok"] is False and a["reason"] == "portfoy:veri_yok"
    assert a["live_allowed"] is False


def test_portfolio_endpoint(tmp_path, monkeypatch):
    import backend.app.core.portfolio as bp
    from fastapi.testclient import TestClient
    from backend.app.main import app

    ledger = tmp_path / "portfolio.jsonl"
    ledger.write_text(
        '{"symbol":"BTC_TRY","net":-10.0,"hodl_net":-5.0}\n'
        '{"symbol":"ETH_TRY","net":-2.0,"hodl_net":-3.0}\n',
        encoding="utf-8")
    monkeypatch.setenv("HSC_PORTFOLIO_FILE", str(ledger))
    with TestClient(app) as c:
        r = c.get("/portfolio")
    assert r.status_code == 200 and r.json()["ok"] is True
    j = r.json()
    assert j["symbols"] == 2 and j["net_total"] == -6.0
    assert j["verdict"] == "NO-GO" and j["live_allowed"] is False

"""Meta GÖREV1 — işlem logu bütünlüğü testleri (fail-closed, live YOK)."""

from __future__ import annotations

from ui import trade_log_integrity as tli


def _good(**over):
    base = {"symbol": "BTC_TRY", "cost_pct": 0.6, "fill_price": 101.5, "error_code": 0}
    base.update(over)
    return base


def test_good_record_accepted():
    r = tli.validate_trade(_good())
    assert r["ok"] is True and r["missing"] == []
    assert r["net_only"] is True


def test_missing_required_fields_rejected():
    for removed in ("cost_pct", "fill_price", "error_code"):
        rec = _good()
        rec.pop(removed)
        r = tli.validate_trade(rec)
        assert r["ok"] is False and removed in r["missing"]
    assert tli.validate_trade(None)["ok"] is False
    assert tli.validate_trade("x")["ok"] is False


def test_invalid_values_rejected():
    assert "cost_pct" in tli.validate_trade(_good(cost_pct=-1))["missing"]
    assert "fill_price" in tli.validate_trade(_good(fill_price=0))["missing"]
    assert "fill_price" in tli.validate_trade(_good(fill_price="x"))["missing"]


def test_filter_valid_excludes_bad_trades():
    trades = [_good(id=1), _good(id=2, cost_pct=None), _good(id=3, error_code=None)]
    out = tli.filter_valid(trades)
    assert [t["id"] for t in out["valid"]] == [1]
    assert len(out["rejected"]) == 2
    assert out["stats"]["total"] == 3
    assert out["stats"]["reject_rate_pct"] == 66.6667
    assert out["stats"]["live_allowed"] is False
    assert tli.filter_valid(None)["stats"]["total"] == 0


def test_gross_never_counted_as_net():
    assert tli.net_after_cost(1.5, 0.6) == 0.9
    assert tli.net_after_cost(0.5, 0.6) == -0.1
    assert tli.net_after_cost("x", 0.6) is None

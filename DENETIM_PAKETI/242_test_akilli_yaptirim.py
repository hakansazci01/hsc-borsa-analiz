# -*- coding: utf-8 -*-
"""::DEV234 — akıllı yaptırım istatistikleri ve kademeli kararlar."""
from __future__ import annotations

import json

from ui import akilli_yaptirim as ay, order_gate


def _ledger(tmp_path, nets):
    p = tmp_path / "ledger.jsonl"
    rows = [{"side": "SAT", "symbol": "BTCUSDT", "net_pct": n,
             "markout_bps": 1.0} for n in nets]
    p.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    return p


def test_stats_include_net_ci_and_drawdown(tmp_path):
    p = _ledger(tmp_path, [0.5, -0.4, 0.3, -0.2, 0.6, 0.1])
    s = ay.symbol_stats("BTCUSDT", p)
    assert s["trades"] == 6 and s["wins"] == 4
    assert s["ci_low"] is not None and s["ci_high"] is not None
    assert s["max_drawdown_pct"] >= 0
    assert s["avg_markout_bps"] == 1.0


def test_classify_levels(tmp_path):
    cfg = ay.load_config()
    weak = {"trades": 20, "mean_pct": -0.5, "ci_low": -0.9,
            "ci_high": -0.1, "max_drawdown_pct": 1.0, "win_rate": 0.3}
    assert ay.classify(weak, cfg)[0] == "DURDUR"
    sogut = {**weak, "ci_high": 0.2}
    assert ay.classify(sogut, cfg)[0] == "SOGUT"
    kucult = {**sogut, "mean_pct": 0.1, "max_drawdown_pct": 8.0}
    assert ay.classify(kucult, cfg)[0] == "KUCULT"
    az = {**kucult, "max_drawdown_pct": 1.0, "win_rate": 0.2}
    assert ay.classify(az, cfg)[0] == "UYARI"
    assert ay.classify({"trades": 2}, cfg)[0] == "YOK"


def test_filtered_symbols_and_gate(tmp_path, monkeypatch):
    monkeypatch.setattr(ay, "LEDGER", _ledger(tmp_path, [-0.8] * 20))
    monkeypatch.setattr(ay, "CONFIG", tmp_path / "cfg.json")
    ay.save_config(enabled=True, block_on_stop=True)
    assert "BTCUSDT" not in ay.filtered_symbols(["BTCUSDT", "ETHUSDT"])
    ay.save_config(enabled=False)
    assert "BTCUSDT" in ay.filtered_symbols(["BTCUSDT"])
    # Varsayılan: kullanıcı sınır istemediği için yaptırım bilgilendirmedir.
    ay.save_config(enabled=True, block_on_stop=False)
    assert "BTCUSDT" in ay.filtered_symbols(["BTCUSDT"])
    snap = ay.snapshot()
    assert snap["verdict"] == "NO-GO" and snap["live_allowed"] is False


def test_page_registered():
    nav = (ay.ROOT / "streamlit_app.py").read_text(encoding="utf-8")
    assert "app_pages/akilli_yaptirim.py" in nav

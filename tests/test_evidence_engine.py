"""Kanıt tabanlı olasılık ve sürekli araştırma döngüsü testleri (çevrimdışı)."""

from __future__ import annotations

import numpy as np


_RISK = {
    "commission_pct": 0.0015,
    "slippage_pct": 0.0010,
    "spread_pct": 0.0010,
    "position_size_pct": 0.10,
}


def test_trade_evidence_uses_net_trades_and_wilson() -> None:
    from ui.evidence import trade_evidence, wilson_lower

    # 10 işlem, 7 kazanan — net kanıt üretmeli.
    trades = [{"type": "EXIT", "pnl_pct": 3.0} for _ in range(7)]
    trades += [{"type": "EXIT", "pnl_pct": -2.0} for _ in range(3)]
    ev = trade_evidence(trades, _RISK)
    assert ev["available"] is True
    assert ev["n"] == 10 and ev["wins"] == 7
    assert ev["wilson_lower_pct"] < ev["win_rate_pct"] == 70.0
    assert 0 < ev["confidence"] <= 100
    assert ev["basis"].startswith("net trades")
    assert wilson_lower(0, 5) == 0.0  # küçük örnekte alt sınır 0

    # Veri yoksa YÜKSEK güven iddiası üretilmez.
    empty = trade_evidence([], _RISK)
    assert empty["available"] is False
    assert empty["evidence_level"] == "yok"
    assert empty["confidence"] == 50


def test_insights_confidence_is_evidence_driven() -> None:
    from ui.insights import confidence

    info = {"score": 4.5, "details": {"rsi": "RSI 25 → AL", "macd": "kesişim → AL"}}
    strong = {"trades": [{"type": "EXIT", "pnl_pct": 5.0} for _ in range(40)]}
    weak = {"trades": [{"type": "EXIT", "pnl_pct": -3.0} for _ in range(40)]}
    no_data: dict = {}

    c_strong = confidence(info, strong)
    c_weak = confidence(info, weak)
    c_none = confidence(info, no_data)
    assert c_strong > c_weak, "net kanıt güveni düşürmeli"
    assert c_none <= 55, "veri yoksa yüksek güven üretilmemeli"


def test_research_evidence_flags_selection_bias() -> None:
    from ui.evidence import research_evidence

    rows = [{"train_exp": 2.0, "test_exp": 1.5} for _ in range(8)]
    rows += [{"train_exp": -1.0, "test_exp": -2.0} for _ in range(92)]
    ev = research_evidence(rows)
    assert ev["available"] is True
    assert ev["combinations"] == 100
    assert ev["robust_count"] == 8
    assert ev["robust_share"] < 0.2
    assert "seçim yanlılığı" in ev["selection_bias_caveat"]


def test_research_loop_is_continuous_and_records_trials(tmp_path, monkeypatch) -> None:
    """research() gerçek veri akışında kanıt üretip deftere yazıyor mu?"""
    from tests.synthetic_fixture import make_market_frame
    from ui import quant_lab as ql
    from ui import trial_ledger as ledger

    frame = make_market_frame(periods=460)
    monkeypatch.setattr(ql, "SYMBOLS", ("TEST_TRY",))
    monkeypatch.setattr(ql, "TIMEFRAMES", ("1d",))
    monkeypatch.setattr(ql, "fetch", lambda *a, **k: frame.copy())

    def fake_bt(frame_in, kind, p, maxhold=None):
        # İlk %60 eğitimde kârlı, dış örneklemde zararlı — dürüst NO-GO senaryosu.
        n = 24  # CSCV/PBO için minimum eşzamanlı gözlem
        val = 0.02 if len(frame_in) < 300 else -0.01
        return [{"ret": val, "i": i, "net_pnl_pct": val * 100} for i in range(n)]

    monkeypatch.setattr(ql, "backtest", fake_bt)
    recorded: list[dict] = []
    monkeypatch.setattr(ledger, "record", lambda **kw: recorded.append(kw))
    monkeypatch.setattr(ledger, "write_edge_verdict",
                        lambda metrics, **kw: {"go": False, "metrics": metrics})
    monkeypatch.setattr(ql, "_atomic_json", lambda path, payload: None)

    res = ql.research()
    assert res["ok"] is True
    assert res["series"] == 1
    assert res["combinations"] > 0
    assert "evidence" in res and "dsr" in res and "pbo" in res
    assert res["edge_go"] is False
    assert len(recorded) > 0, "hiçbir deneme deftere yazılmadı"

    # Başarısız denemeler de kaydedilmeli (selective reporting engeli).
    statuses = {r.get("status") for r in recorded}
    assert statuses.issubset({"completed", "discarded", "failed"})


def test_ledger_deduplicates_repeated_research_trials(tmp_path) -> None:
    """Aynı deneme her araştırma turunda yeniden yazılmaz (defter şişmesin)."""
    from ui import trial_ledger as ledger

    p = tmp_path / "ledger.jsonl"
    kw = {"strategy": "research:pullback", "params": {"symbol": "AAA_TRY", "p": [50]},
          "data_range": {"rows": 500}, "path": p}
    a = ledger.record(**kw)
    b = ledger.record(**kw)
    assert b.get("duplicate") is True
    assert len(p.read_text(encoding="utf-8").splitlines()) == 1

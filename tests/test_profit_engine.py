"""KÂR ODAKLI GRID + RUNTIME DİSİPLİNİ — tamamen çevrimdışı testler.

HARD RULES: gerçek borsa çağrısı YOK, emir YOK, secret YOK, canlı state'e
yazma YOK. ``klines`` her testte deterministik sentetik OHLCV ile taklit edilir;
bu veri yalnızca MEKANİK doğrulama içindir, üretimde "edge" kanıtı sayılmaz.
"""

from __future__ import annotations

import hashlib
import importlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from borsa_bot import backtest as bt
from ui import binance_tr_bot, order_gate, trial_ledger, weekly_audit
from ui import grid_research as gr
from ui import profit_engine as pe

ROOT = Path(__file__).resolve().parent.parent


# --------------------------------------------------------------------- fixture

def _settings() -> dict:
    """Test boyunca sabit, config.yaml'dan bağımsız maliyet/sermaye ayarları."""
    return {
        "risk": {"commission_pct": 0.0015, "spread_pct": 0.0010,
                 "slippage_pct": 0.0010},
        "trading": {"initial_capital_try": 506.33, "max_exposure_pct": 20.0,
                    "min_order_try": 5.0},
        "strategy": {"single_pair": "BTC_TRY", "max_grid_layers": 3,
                     "martingale": False, "signal_only_entry": False},
        "indicators": {"atr_period": 14},
        "cycle_edge_multiple": 3.0,
    }


def _synth(n: int = 900, seed: int = 7) -> pd.DataFrame:
    """Deterministik salınımlı OHLCV — grid kademelerini gerçekten tetikler."""
    rng = np.random.default_rng(seed)
    i = np.arange(n)
    mid = 100000.0 * (
        1.0 + 0.025 * np.sin(i / 5.0) + 0.006 * np.sin(i / 1.7 + 0.3)
        + rng.normal(0.0, 0.0004, n)
    )
    wick = 0.004 + 0.002 * np.abs(np.sin(i / 2.3))
    return pd.DataFrame({
        "Open": np.concatenate(([mid[0]], mid[:-1])),
        "High": mid * (1.0 + wick),
        "Low": mid * (1.0 - wick),
        "Close": mid,
        "Volume": np.ones(n) * 1e6,
    })


@pytest.fixture
def synth_frame() -> pd.DataFrame:
    return _synth()


def _run_research(tmp_path: Path, frame: pd.DataFrame, **kwargs) -> dict:
    return gr.research(
        settings=_settings(), limit=len(frame), ledger_path=tmp_path / "trials.jsonl",
        write_snapshot=False, fetch_fn=lambda s, t, l: frame, **kwargs
    )


# ---------------------------------------------------------------- 1) import

def test_no_network_on_module_import(monkeypatch) -> None:
    """Modüller import edilirken ne urlopen ne klines çağrılır (lazy import)."""
    def explode(*args, **kwargs):
        raise AssertionError("import sırasında ağ/trade çağrısı YOK")

    monkeypatch.setattr("urllib.request.urlopen", explode, raising=True)
    monkeypatch.setattr(binance_tr_bot, "klines", explode, raising=True)
    module_g = importlib.reload(gr)
    module_p = importlib.reload(pe)
    assert module_g.SYMBOL == "BTC_TRY"
    assert module_p.DEFAULT_CYCLE_MULTIPLE == 3.0


# ---------------------------------------------------------------- 2) sembol

def test_btc_try_only() -> None:
    assert gr.is_btc_try("BTC_TRY")
    assert not gr.is_btc_try("ETH_TRY") and not gr.is_btc_try("btc_usdt")
    with pytest.raises(ValueError, match="BTC_TRY"):
        gr.assert_symbol("ETH_TRY")
    result = gr.research(symbol="ETH_TRY", settings=_settings())
    assert result["ok"] is False and result["edge_found"] is False
    assert any("BTC_TRY" in r for r in result["failed_reasons"])
    with pytest.raises(ValueError):
        gr._fetch_klines("ETH_TRY")


# ---------------------------------------------------------------- 3) veri kaynağı

def test_uses_binance_tr_klines_only(monkeypatch, synth_frame) -> None:
    """Tek veri kaynağı Binance TR klines; global Binance URL kullanılmaz."""
    calls: list[tuple] = []

    def fake_klines(symbol, interval="15m", limit=100):
        calls.append((symbol, interval, limit))
        return synth_frame

    monkeypatch.setattr(binance_tr_bot, "klines", fake_klines, raising=True)
    def no_net(*args, **kwargs):
        raise AssertionError("ağ isteği YOK")
    monkeypatch.setattr("urllib.request.urlopen", no_net, raising=True)

    result = gr.research(settings=_settings(), limit=len(synth_frame),
                         write_snapshot=False, ledger_path=None)
    assert calls == [("BTC_TRY", "15m", len(synth_frame))]
    assert result["ok"] is True
    source = Path(gr.__file__).read_text(encoding="utf-8")
    assert "api.binance.com" not in source
    assert "testnet.binance.vision" not in source


# ---------------------------------------------------------------- 4) maliyetler

def test_costs_applied_in_both_directions() -> None:
    """Taker komisyonu iki yönde; yay iki yarı + kayma iki yönde."""
    costs = gr._costs(_settings())
    assert costs["commission_pct"] == pytest.approx(0.0015)
    assert costs["round_trip_cost_pct"] == pytest.approx(0.006)
    result = gr.cycle_result(100.0, 101.0, costs)
    assert result["buy_fill"] == pytest.approx(100.0 * (1 + 0.0005 + 0.001))
    assert result["sell_fill"] == pytest.approx(101.0 * (1 - 0.0005 - 0.001))
    assert result["net_pct"] < result["gross_pct"]
    # komisyon İKİ kez düşüldüğünü göster: komisyonsuz net daha yüksek
    no_comm = gr.cycle_net_pct(result["buy_fill"], result["sell_fill"],
                               {**costs, "commission_pct": 0.0})
    assert result["net_pct"] < no_comm["net_pct"]


def test_net_winner_definition_strict() -> None:
    """Brüt kazanan NET kazanan değil; sıfır kazanan sayılmaz."""
    assert gr.is_net_win(0.0001)
    assert not gr.is_net_win(0.0)
    assert not gr.is_net_win(-1e-12)
    assert not gr.is_net_win(None) and not gr.is_net_win(float("nan"))
    costs = gr._costs(_settings())
    cheap = gr.cycle_result(100.0, 100.5, costs)  # brüt +%0.5, maliyet ~%0.6
    assert cheap["is_gross_win"] is True
    assert cheap["is_net_win"] is False
    metrics = gr._metrics([0.0, -0.2, 0.0])
    assert metrics["net_wins"] == 0 and metrics["net_expectancy_pct"] < 0


# ---------------------------------------------------------------- 5) walk-forward

def test_walk_forward_non_overlap() -> None:
    """Fold'lar çakışmaz; purge+embargo train/test arasında uygulanır."""
    folds = bt.walk_forward_folds(900, windows=4, purge_bars=10,
                                  embargo_bars=2, min_train=30, min_test=20)
    assert len(folds) >= 2
    for tr_s, tr_e, te_s, te_e in folds:
        assert 0 <= tr_s < tr_e < te_s < te_e
        assert tr_e + 10 + 2 <= te_s
    assert folds[0][3] <= folds[1][0]  # fold'lar birbirini kapsamaz


def test_research_folds_are_non_overlapping(tmp_path, synth_frame) -> None:
    result = _run_research(tmp_path, synth_frame, windows=4,
                           purge_bars=10, embargo_bars=2)
    assert len(result["folds"]) >= 2
    assert all(f["non_overlap"] for f in result["folds"])
    assert result["edge"]["failed_reasons"] or result["edge_found"]


# ---------------------------------------------------------------- 6) defter

def test_trial_ledger_records_every_combo_including_failures(tmp_path, synth_frame) -> None:
    """Başarılı/başarısız HER kombinasyon getiri serisiyle deftere yazılır."""
    result = _run_research(tmp_path, synth_frame)
    trials = trial_ledger.all_trials(path=tmp_path / "trials.jsonl")
    assert len(trials) == result["combination_count"]
    assert {t["status"] for t in trials} <= {"completed", "discarded", "failed"}
    assert all(isinstance(t.get("returns"), list) for t in trials)
    assert all(t["strategy"] == "grid_research:BTC_TRY" for t in trials)
    assert any(t["status"] != "completed" for t in trials)  # seçici raporlama yok

    # Hiç çevrim üretmeyen veri de kaydedilir (failed), sessizce atılmaz.
    flat = pd.DataFrame({
        "Open": np.full(300, 100.0), "High": np.full(300, 100.001),
        "Low": np.full(300, 100.0), "Close": np.full(300, 100.0),
        "Volume": np.full(300, 1000.0),
    })
    gr.research(settings=_settings(), ledger_path=tmp_path / "flat.jsonl",
                fetch_fn=lambda s, t, l: flat, write_snapshot=False,
                purge_bars=5, embargo_bars=1)
    flat_trials = trial_ledger.all_trials(path=tmp_path / "flat.jsonl")
    assert flat_trials and all(t["status"] == "failed" for t in flat_trials)


# ---------------------------------------------------------------- 7) çıktı / edge

def test_research_output_and_no_edge_without_evidence(tmp_path, synth_frame) -> None:
    result = _run_research(tmp_path, synth_frame)
    for key in ("combinations", "best_contract", "train_net_expectancy_pct",
                "test_net_expectancy_pct", "profit_factor", "max_drawdown_pct",
                "dsr", "pbo", "edge_found", "failed_reasons"):
        assert key in result
    assert isinstance(result["dsr"], dict) and isinstance(result["pbo"], dict)
    assert result["max_drawdown_pct"] >= 0
    assert result["edge_found"] is False  # sentetik veri KANIT DEĞİL
    assert result["failed_reasons"]


def test_edge_decision_requires_every_criterion() -> None:
    good = {"test_net_expectancy_pct": 0.4, "dsr": 0.97, "pbo": 0.04,
            "trades": 42, "costs_applied": True, "walk_forward_verified": True}
    assert gr.evaluate_edge(good)["edge_found"] is True
    cases = [
        ("test_net_expectancy_pct", 0.0), ("dsr", 0.94), ("pbo", 0.10),
        ("trades", 29), ("costs_applied", False), ("walk_forward_verified", False),
    ]
    for key, value in cases:
        verdict = gr.evaluate_edge({**good, key: value})
        assert verdict["edge_found"] is False
        assert verdict["failed_reasons"]
    assert gr.evaluate_edge({"dsr": 0.99})["edge_found"] is False  # eksik alanlar


# ---------------------------------------------------------------- 8) canlı kapı

def test_research_never_enables_live_or_sends_orders(monkeypatch, tmp_path, synth_frame) -> None:
    def blocked(*args, **kwargs):
        raise AssertionError("emir gönderimi ASLA çağrılamaz")
    import ui.order_gateway as gateway
    monkeypatch.setattr(gateway, "send_payload", blocked, raising=True)
    monkeypatch.setattr(binance_tr_bot, "klines",
                        lambda s, i="15m", l=100: synth_frame, raising=True)

    before = hashlib.md5((ROOT / "config.yaml").read_bytes()).hexdigest()
    result = gr.research(settings=_settings(), limit=len(synth_frame),
                         write_snapshot=False, ledger_path=tmp_path / "live.jsonl")
    after = hashlib.md5((ROOT / "config.yaml").read_bytes()).hexdigest()
    assert before == after  # config.yaml'a yazma YOK
    assert result["live_enabled"] is False
    assert result["growth_allowed"] is False
    assert order_gate.allow_real_orders() is False


# ---------------------------------------------------------------- 9) kontrat

def test_best_contract_validated_or_none(tmp_path, synth_frame) -> None:
    result = gr.research(settings=_settings(), limit=len(synth_frame),
                         write_snapshot=False, ledger_path=tmp_path / "c.jsonl",
                         fetch_fn=lambda s, t, l: synth_frame)
    contract = result["best_contract"]
    assert contract is not None and contract["validated"] is True
    assert contract["go"] is True and contract["martingale"] is False
    assert contract["gap_pct"] >= contract["gap_floor_pct"]
    assert gr.best_contract({"best_contract": contract})["validated"] is True
    assert gr.best_contract({}) is None
    for bad in (
        {**contract, "symbol": "ETH_TRY"},
        {**contract, "go": False},
        {**contract, "martingale": True},
        {**contract, "auto_widen": True},
        {**contract, "gap_pct": contract["gap_floor_pct"] / 2},
        {**contract, "layers": contract["max_layers"] + 1},
    ):
        assert gr.best_contract({"best_contract": bad}) is None


# ---------------------------------------------------------------- 10) çevrim filtresi

def test_cycle_expectancy_cost_filter() -> None:
    settings = {"trading": {"cycle_edge_multiple": 3.0}}
    cheap = pe.cycle_expectancy(0.5, 0.2, settings=settings)
    assert cheap["worth_it"] is False and cheap["required_pct"] == pytest.approx(0.6)
    rich = pe.cycle_expectancy(0.7, 0.2, settings=settings)
    assert rich["worth_it"] is True and rich["headroom_pct"] == pytest.approx(0.1)
    assert pe.cycle_expectancy(0.6, 0.2, settings=settings)["worth_it"] is False
    # ::DEV183 — tam eşik kayan nokta yüzünden açılmasın (0.6*3 = 1.7999...).
    assert pe.cycle_expectancy(1.8, 0.6, settings=settings)["worth_it"] is False
    assert pe.cycle_expectancy(0.3, 0.1, settings=settings)["worth_it"] is False
    assert pe.cycle_expectancy(None, 0.2, settings=settings)["worth_it"] is False
    assert pe.cycle_expectancy(1.0, float("nan"), settings=settings)["worth_it"] is False
    assert pe.cycle_expectancy(1.0, 0.2, multiple=0, settings=settings)["worth_it"] is False


def test_cycle_expectancy_multiple_is_configurable() -> None:
    strict = pe.cycle_expectancy(0.5, 0.15,
                                 settings={"trading": {"cycle_edge_multiple": 5.0}})
    assert strict["worth_it"] is False and strict["required_pct"] == pytest.approx(0.75)
    loose = pe.cycle_expectancy(0.5, 0.15, multiple=2)
    assert loose["worth_it"] is True and loose["required_pct"] == pytest.approx(0.3)


# ---------------------------------------------------------------- 11) bileşik boyut

def test_compound_size_requires_evidence_and_signed_audit() -> None:
    settings = _settings()
    evidence = {"edge_found": True, "costs_applied": True}
    base = pe.compound_size(1000.0, 0.10, evidence, audit_signed=False, settings=settings)
    assert base == pytest.approx(100.0)
    no_edge = pe.compound_size(1000.0, 0.10, {"edge_found": False},
                               audit_signed=True, settings=settings)
    assert no_edge == pytest.approx(100.0)
    grown = pe.compound_size(1000.0, 0.10, evidence, audit_signed=True, settings=settings)
    assert grown > base
    # kaldıraç YOK: bakiye ve max_exposure_pct asla aşılmaz
    capped = pe.compound_size(100.0, 1.0, evidence, audit_signed=True, settings=settings)
    assert capped <= 100.0 and capped == pytest.approx(20.0)
    assert pe.compound_size(30.0, 0.10, evidence,
                            audit_signed=True, settings=settings) == 0.0


def test_compound_size_reads_weekly_audit_gate(monkeypatch) -> None:
    evidence = {"edge_found": True, "costs_applied": True}
    monkeypatch.setattr(weekly_audit, "go_gate",
                        lambda now=None: (True, "imzalı"), raising=True)
    assert pe.compound_size(1000.0, 0.10, evidence, settings=_settings()) > 100.0
    monkeypatch.setattr(weekly_audit, "go_gate",
                        lambda now=None: (False, "imza yok"), raising=True)
    assert pe.compound_size(1000.0, 0.10, evidence, settings=_settings()) == 100.0


# ---------------------------------------------------------------- 12) durum raporu

def test_profit_status_always_paper_only() -> None:
    snapshot = {"edge_found": True, "test_net_expectancy_pct": 0.4,
                "edge": {"edge_found": True, "measured": {"dsr": 0.97, "pbo": 0.04}}}
    status = pe.profit_status(snapshot=snapshot,
                              paper={"verdict": {"go": True}},
                              edge={"go": True, "reason_codes": []})
    assert status["mode"] == "paper_only"
    assert status["growth_allowed"] is False
    assert status["live_allowed"] is False
    assert status["research_edge_found"] is True
    assert status["paper_go"] is True and status["edge_go"] is True
    assert any("paper-only" in b for b in status["blocked_reasons"])


def test_profit_status_reads_snapshot_and_is_fail_closed(tmp_path) -> None:
    path = Path(pe.SNAPSHOT_FILE)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"edge_found": True, "test_net_expectancy_pct": 0.3,
                                "edge": {"edge_found": True, "measured": {}}}),
                    encoding="utf-8")
    status = pe.profit_status(paper={"verdict": {"go": False, "reason_codes": ["x"]}},
                              edge={"go": False, "reason_codes": ["y"]})
    assert status["research_edge_found"] is True
    assert status["growth_allowed"] is False
    assert any("paper-forward" in b for b in status["blocked_reasons"])
    path.unlink()
    empty = pe.profit_status(paper={}, edge={})
    assert empty["research_edge_found"] is False
    assert empty["growth_allowed"] is False

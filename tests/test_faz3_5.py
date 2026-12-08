"""F3.2/F3.4/F5 + Kesin Yasaklar — çevrimdışı kontrat testleri.

HARD RULES: emir YOK, ağ YOK, secret YOK, live KİLİTLİ.
Tüm yazma işlemleri tmp_path içinde; gerçek config.yaml yalnızca okunur ve
hiçbir test tarafından değiştirilmez. Testler türetilmiş grid kontratını,
aralık çıkış kuralını ve canlı geçiş kilidini doğrular.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
from pathlib import Path
from typing import Any

import pytest
import yaml

from ui import compliance, grid_strategy, kill_switch
from ui import live_transition as lt
from ui import strategy_mode as sm

ROOT = Path(__file__).resolve().parent.parent
REAL_CONFIG = ROOT / "config.yaml"

BASE_CFG: dict[str, Any] = {
    "risk": {
        "commission_pct": 0.0015,
        "spread_pct": 0.0010,
    },
    "trading": {
        "live": False,
        "armed": False,
        "symbol_whitelist": ["BTC_TRY"],
        "initial_capital_try": 506.33,
        "min_order_try": 5.0,
        "max_exposure_pct": 20,
        "approval_phrase": "CANLI-EMIR-ONAYLIYORUM",
    },
    "strategy": {
        "single_pair": "BTC_TRY",
        "grid_gap_multiplier": 4.0,
        "max_grid_layers": 3,
        "martingale": False,
        "signal_only_entry": False,
    },
    "compliance": {
        "own_account": True,
        "own_keys": True,
        "no_signal_subscription": True,
        "no_cloud_api_keys": True,
        "binance_tr_only": True,
        "no_leverage": True,
        "no_withdraw_permission": True,
        "no_third_party_exe": True,
        "human_approval_required": True,
        "weekly_human_review": True,
    },
    "live_transition": {
        "stage": "paper",
        "min_live_try": 50.0,
        "min_live_days": 7,
        "written_decision_required": True,
        "daily_review_first_7_days": True,
        "halt_on_first_unknown": True,
        "halt_on_first_reconciliation_drift": True,
    },
}


def _write(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False),
                    encoding="utf-8")


def _mutate(path: Path, fn: Any) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    fn(data)
    _write(path, data)
    return data


def _set(path: Path, section: str, key: str, value: Any) -> None:
    _mutate(path, lambda data: data.setdefault(section, {}).__setitem__(key, value))


@pytest.fixture
def cfg(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "config.yaml"
    _write(path, copy.deepcopy(BASE_CFG))
    monkeypatch.setattr(sm, "CFG", path)
    monkeypatch.setattr(compliance, "CONFIG_PATH", path)
    monkeypatch.setattr(lt, "CONFIG_PATH", path)
    monkeypatch.setattr(lt, "DECISION_FILE", tmp_path / "decision.md")
    monkeypatch.setattr(lt, "EVIDENCE_FILE", tmp_path / "evidence.json")
    return path


def _decision(tmp_path: Path) -> Path:
    path = tmp_path / "decision.md"
    path.write_text("KARAR: BTC_TRY için kademeli geçiş. IMZA: insan-operator\n",
                    encoding="utf-8")
    return path


def _full_evidence(tmp_path: Path, stage: str = "min_live") -> Path:
    path = tmp_path / "evidence.json"
    path.write_text(json.dumps({
        stage: {"evidence": True, "approved": True},
        "weekly_audit": {"signed": True},
        "edge_verdict": {"go": True},
        "review": {"approved": True, "days": 7},
    }), encoding="utf-8")
    return path


# ------------------------------------------------------------- F3.2 / F3.4
def test_grid_derived_from_capital_min_order_and_commission(cfg: Path) -> None:
    """Grid; sermaye, min tutar ve komisyondan türetilir (sabit değil)."""
    contract = sm.grid_contract()
    assert contract["go"] is True, contract["violations"]
    assert contract["commission"] == pytest.approx(0.0015)
    assert contract["round_trip_cost"] == pytest.approx(0.003)
    assert contract["capital_try"] == pytest.approx(506.33)
    assert contract["min_order_try"] == pytest.approx(5.0)
    assert contract["exposure_pct"] == pytest.approx(20.0)
    assert contract["budget_try"] == pytest.approx(506.33 * 0.20, rel=1e-6)
    assert contract["max_layers"] == 3
    assert contract["layers"] == 3
    assert contract["qty_per_layer"] == pytest.approx(
        contract["budget_try"] / contract["layers"], rel=1e-6)


def test_grid_gap_at_least_four_commission_and_two_spread(cfg: Path) -> None:
    """Aralık ≥ max(multiplier×gidiş-dönüş, 4×komisyon, 2×spread)."""
    contract = sm.grid_contract()
    commission = contract["commission"]
    spread = contract["spread_pct"]
    expected = max(contract["multiplier"] * 2.0 * commission,
                   4.0 * commission, 2.0 * spread)
    assert contract["gap_pct"] == pytest.approx(expected)
    assert contract["gap_pct"] >= 4.0 * commission
    assert contract["gap_pct"] >= 2.0 * spread
    assert contract["gap_floor_pct"] == pytest.approx(4.0 * commission)

    # Spread tabanı baskın olsa bile alt sınır korunur.
    _set(cfg, "risk", "commission_pct", 0.0001)
    _set(cfg, "risk", "spread_pct", 0.01)
    wide = sm.grid_contract()
    assert wide["go"] is True, wide["violations"]
    assert wide["gap_pct"] >= 2.0 * wide["spread_pct"] - 1e-12
    assert wide["gap_pct"] >= 4.0 * wide["commission"]


def test_grid_layers_bounded_by_capital_and_config(cfg: Path) -> None:
    """Katman sayısı sermaye/min tutar ve config üst sınırı ile sınırlı."""
    _set(cfg, "trading", "initial_capital_try", 60.0)
    small = sm.grid_contract()
    assert small["go"] is True, small["violations"]
    assert small["layers"] == 1
    assert 1 <= small["layers"] <= small["max_layers"]
    assert small["qty_per_layer"] >= small["min_order_try"]

    _set(cfg, "strategy", "max_grid_layers", 2)
    capped = sm.grid_contract()
    assert capped["layers"] <= 2
    assert capped["max_layers"] == 2

    _set(cfg, "trading", "initial_capital_try", 506.33)
    restored = sm.grid_contract()
    assert restored["layers"] == 2  # config üst sınırı asla aşılmaz


def test_grid_values_are_finite_positive_and_above_exchange_minimum(cfg: Path) -> None:
    """Türetilen sayılar sonlu, pozitif ve borsa minimumunun üstünde."""
    contract = sm.grid_contract()
    numeric = ("gap_pct", "gap_floor_pct", "round_trip_cost", "commission",
               "spread_pct", "multiplier", "capital_try", "exposure_pct",
               "budget_try", "min_order_try", "max_layers", "layers_guess",
               "layers", "qty_per_layer", "range_half_pct")
    for key in numeric:
        value = contract[key]
        assert math.isfinite(value), key
        assert value > 0, key
    assert contract["qty_per_layer"] >= contract["min_order_try"]
    assert contract["layers"] <= contract["max_layers"]


def test_grid_fail_closed_when_input_missing_or_unreadable(cfg: Path,
                                                          monkeypatch: pytest.MonkeyPatch) -> None:
    """Eksik/okunamayan herhangi bir girdi go=False üretir."""
    _mutate(cfg, lambda data: data["risk"].pop("spread_pct"))
    contract = sm.grid_contract()
    assert contract["go"] is False
    assert any("spread_pct" in v for v in contract["violations"])

    monkeypatch.setattr(sm, "CFG", cfg.parent / "yok.yaml")
    unreadable = sm.grid_contract()
    assert unreadable["go"] is False
    assert unreadable["violations"]


def test_range_never_auto_widens_or_multiplies(cfg: Path) -> None:
    """Aralık genişlemez, katman çarpılmaz; tekrar çağrılar aynı sonucu verir."""
    contract = sm.grid_contract()
    before = dict(contract)
    first = sm.range_exit_rule(10**9, 100.0, contract)
    second = sm.range_exit_rule(10**9, 100.0, contract)
    assert first["auto_widen"] is False and first["auto_multiply"] is False
    assert first["lower"] == second["lower"]
    assert first["upper"] == second["upper"]
    assert contract == before

    forced = sm.range_exit_rule(10**9, 100.0,
                                {**contract, "auto_widen": True, "auto_multiply": True})
    assert forced["auto_widen"] is False and forced["auto_multiply"] is False
    assert forced["upper"] == first["upper"]


def test_range_exit_closes_layers_and_blocks_new_entry(cfg: Path) -> None:
    """Aralık dışında yeni katman yok; mevcut katmanlar kural ile kapanır."""
    contract = sm.grid_contract()
    inside = sm.range_exit_rule(100.0, 100.0, contract)
    outside = sm.range_exit_rule(200.0, 100.0, contract)
    assert inside["in_range"] is True
    assert inside["new_layer_allowed"] is True
    assert inside["close_all"] is False
    assert outside["in_range"] is False
    assert outside["new_layer_allowed"] is False
    assert outside["close_all"] is True
    assert "RANGE EXIT" in outside["reason"]


def test_grid_accepts_btc_try_only(cfg: Path) -> None:
    """Grid fonksiyonları BTC_TRY dışındaki sembolleri reddeder."""
    assert grid_strategy.is_btc_try("BTC_TRY")
    assert grid_strategy.is_btc_try(" btc_try ")
    assert not grid_strategy.is_btc_try("ETH_TRY")
    assert sm.grid_symbol_ok("ETH_TRY") is False
    with pytest.raises(ValueError):
        grid_strategy.assert_symbol("ETH_TRY")

    _set(cfg, "strategy", "single_pair", "ETH_TRY")
    contract = sm.grid_contract()
    assert contract["go"] is False
    assert any("single_pair" in v for v in contract["violations"])
    blocked = sm.range_exit_rule(100.0, 100.0, contract, symbol="ETH_TRY")
    assert blocked["new_layer_allowed"] is False
    assert blocked["go"] is False


def test_martingale_and_signal_only_are_blocked(cfg: Path) -> None:
    """Zararda büyütme ve sinyal-tek-başına giriş hiçbir yoldan açılmaz."""
    contract = sm.grid_contract()
    assert grid_strategy.martingale_blocked(contract) is False

    _set(cfg, "strategy", "martingale", True)
    martingale = sm.grid_contract()
    assert martingale["go"] is False
    assert any("martingale" in v for v in martingale["violations"])
    assert grid_strategy.martingale_blocked(martingale) is True

    _set(cfg, "strategy", "martingale", False)
    _set(cfg, "strategy", "signal_only_entry", True)
    signal = sm.grid_contract()
    assert signal["go"] is False
    assert any("signal_only_entry" in v for v in signal["violations"])

    forged = sm.range_exit_rule(100.0, 100.0, {**contract, "martingale": True})
    assert forged["new_layer_allowed"] is False


# ---------------------------------------------------------------- F5 kilit
def test_live_transition_allowed_always_false_even_with_full_evidence(
        cfg: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Tüm kanıtlar ve env onayı olsa bile allowed=False (konservatif kapı)."""
    _set(cfg, "live_transition", "stage", "min_live")
    _decision(tmp_path)
    _full_evidence(tmp_path)
    monkeypatch.setenv("BOT_LIVE_CONFIRM", "1")

    state = lt.status()
    assert state["stage"] == "min_live"
    assert state["env_confirm"] is True
    assert state["written_decision"] is True
    assert state["evidence_complete"] is True
    assert all(state["evidence"].values())
    assert state["violations"] == []
    assert state["allowed"] is False


def test_written_decision_file_cannot_self_advance(cfg: Path, tmp_path: Path) -> None:
    """Karar dosyası yazmak / advance() çağırmak aşamayı ilerletmez."""
    decision = _decision(tmp_path)
    before = decision.read_bytes()
    config_before = cfg.read_bytes()

    result = lt.advance("min_live", approval_phrase="CANLI-EMIR-ONAYLIYORUM",
                        env_confirm="1")
    assert result["advanced"] is False
    assert result["stage_changed"] is False
    assert result["config_written"] is False
    assert result["live_written"] is False
    assert result["checks"]["written_decision"] is True
    assert result["checks"]["human_phrase"] is True
    assert result["checks"]["human_env_confirm"] is True
    assert lt.status()["stage"] == "paper"
    assert decision.read_bytes() == before
    assert cfg.read_bytes() == config_before


def test_first_unknown_and_drift_halt_flags(cfg: Path) -> None:
    """İlk bilinmeyen / ilk mutabakat sapması bayrakları halt kararı verir."""
    assert lt.first_unknown_halt() is True
    assert lt.first_drift_halt() is True

    _set(cfg, "live_transition", "halt_on_first_unknown", False)
    _set(cfg, "live_transition", "halt_on_first_reconciliation_drift", False)
    assert lt.first_unknown_halt() is False
    assert lt.first_drift_halt() is False

    _mutate(cfg, lambda data: (
        data["live_transition"].pop("halt_on_first_unknown"),
        data["live_transition"].pop("halt_on_first_reconciliation_drift")))
    assert lt.first_unknown_halt() is True  # eksik bayrak = halt
    assert lt.first_drift_halt() is True


def test_compliance_halt_only_when_live_requested(cfg: Path,
                                                   monkeypatch: pytest.MonkeyPatch) -> None:
    """Paper modunda yalnızca log; canlı talep + ihlal varsa HALT."""
    calls: list[str] = []
    monkeypatch.setattr(kill_switch, "halt",
                        lambda reason, *a, **k: calls.append(reason) or {"halted": True})

    paper = compliance.halt_on_violation("unit_violation")
    assert calls == []
    assert paper["action"] == "log_only"
    assert paper["halted"] is False

    _set(cfg, "trading", "live", True)
    live = compliance.halt_on_violation("unit_violation")
    assert calls == ["compliance_violation"]
    assert live["action"] == "halt"
    assert live["halted"] is True


def test_no_violation_never_halts_even_in_live_mode(cfg: Path) -> None:
    """İhlal yoksa canlı talep olsa bile durdurma çağrısı yapılmaz."""
    _set(cfg, "trading", "live", True)
    result = compliance.halt_on_violation("")
    assert result["present"] is False
    assert result["action"] == "none"
    assert result["halted"] is False
    assert "ihlal yok" in result["reason"]


def test_compliance_derives_violations_from_gates(cfg: Path,
                                                   monkeypatch: pytest.MonkeyPatch) -> None:
    """Açık ihlal verilmezse kapıların ihlal listesi kullanılır."""
    calls: list[str] = []
    monkeypatch.setattr(kill_switch, "halt",
                        lambda reason, *a, **k: calls.append(reason) or {"halted": True})
    _set(cfg, "trading", "live", True)
    result = compliance.halt_on_violation()
    assert result["present"] is True
    assert calls == ["compliance_violation"]


def test_status_reads_stage_and_env_fail_closed(cfg: Path,
                                                 monkeypatch: pytest.MonkeyPatch) -> None:
    """Aşama/ortam değişkeni okunur; geçersiz aşama paper'a çekilir."""
    monkeypatch.delenv("BOT_LIVE_CONFIRM", raising=False)
    assert lt.status()["env_confirm"] is False
    monkeypatch.setenv("BOT_LIVE_CONFIRM", "1")
    assert lt.status()["env_confirm"] is True

    _set(cfg, "live_transition", "stage", "bilinmeyen")
    state = lt.status()
    assert state["stage"] == "paper"
    assert "stage invalid" in state["violations"]
    assert state["allowed"] is False


def test_no_config_file_is_ever_written(cfg: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Grid, geçiş ve uyumluluk yolları config dosyasına ASLA yazmaz."""
    real_before = hashlib.sha256(REAL_CONFIG.read_bytes()).hexdigest()

    monkeypatch.setattr(kill_switch, "halt", lambda *a, **k: {"halted": True})
    _set(cfg, "trading", "live", True)
    temp_before = hashlib.sha256(cfg.read_bytes()).hexdigest()

    sm.grid_contract()
    sm.range_exit_rule(100.0, 100.0)
    lt.status()
    lt.advance("min_live", approval_phrase="CANLI-EMIR-ONAYLIYORUM", env_confirm="1")
    compliance.halt_on_violation("unit_violation")

    assert hashlib.sha256(cfg.read_bytes()).hexdigest() == temp_before
    assert hashlib.sha256(REAL_CONFIG.read_bytes()).hexdigest() == real_before

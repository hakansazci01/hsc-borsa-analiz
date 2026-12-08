"""KESİN SİSTEM TANIMI — Bölüm 2 + Bölüm 4 uyumluluk testleri (tamamen OFFLINE).

Emir YOK, ağ YOK, sır OKUNMAZ/BASEMEZ. config.yaml salt okunur; tüm yazma
denemeleri geçici dizinde veya monkeypatch ile izole edilir.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

from ui import compliance
from ui import quick_profit as q
from ui import strategy_mode as sm

ROOT = Path(__file__).resolve().parent.parent
REAL_CONFIG = ROOT / "config.yaml"
FLAG_KEYS = {
    "own_account", "own_keys", "no_signal_subscription", "no_cloud_api_keys",
    "binance_tr_only", "no_leverage", "no_withdraw_permission",
    "no_third_party_exe", "human_approval_required", "weekly_human_review",
}


@pytest.fixture
def real_cfg(monkeypatch: pytest.MonkeyPatch) -> Path:
    """conftest'in boş sandbox config'ini gerçek (salt okunur) config'e çevir."""
    assert REAL_CONFIG.is_file()
    monkeypatch.setattr(sm, "CFG", REAL_CONFIG)
    monkeypatch.setattr(compliance, "CONFIG_PATH", REAL_CONFIG)
    return REAL_CONFIG


def _write_tree(tmp_path: Path, files: dict[str, str]) -> Path:
    for rel, text in files.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return tmp_path


# --------------------------------------------------------------- Bölüm 2
def test_status_all_flags_true_on_repo_config(real_cfg: Path) -> None:
    """config.yaml'in 10 uyumluluk bayrağı da true, ihlal yok."""
    result = compliance.status()
    assert set(result) == FLAG_KEYS | {"all_ok", "violations"}
    for key in FLAG_KEYS:
        assert result[key] is True, key
    assert result["all_ok"] is True
    assert result["violations"] == []


def test_status_fail_closed_when_config_missing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Config okunamazsa hiçbir bayrak 'tamam' dönmez (fail-closed)."""
    monkeypatch.setattr(compliance, "CONFIG_PATH", tmp_path / "yok.yaml")
    result = compliance.status()
    assert all(result[key] is False for key in FLAG_KEYS)
    assert result["all_ok"] is False
    assert len(result["violations"]) == len(FLAG_KEYS)


def test_status_contains_no_secret_values(real_cfg: Path) -> None:
    """status() yalnızca boolean + 'alan=false' etiketleri döndürür; sır yok."""
    result = compliance.status()
    assert all(isinstance(result[key], bool) for key in FLAG_KEYS)
    assert all(re.fullmatch(r"[a-z_]+=false", item) for item in result["violations"])
    dumped = repr(result).lower()

    def _secret_values(node: Any) -> Any:
        if isinstance(node, dict):
            for key, value in node.items():
                if isinstance(value, str) and any(
                        word in str(key).lower() for word in (
                            "token", "secret", "password", "phrase", "topic", "chat_id")):
                    yield value
                yield from _secret_values(value)
        elif isinstance(node, list):
            for value in node:
                yield from _secret_values(value)

    data = yaml.safe_load(REAL_CONFIG.read_text(encoding="utf-8")) or {}
    for value in _secret_values(data):
        assert not value or value.lower() not in dumped


def test_status_cross_checks_contradictory_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Başka blokta çekme izni/global borsa varsa ilgili bayrak düşer."""
    cfg = tmp_path / "config.yaml"
    cfg.write_text(
        "compliance:\n"
        + "".join(f"  {k}: true\n" for k in (
            "own_account", "own_keys", "no_signal_subscription", "no_cloud_api_keys",
            "binance_tr_only", "no_leverage", "no_withdraw_permission",
            "no_third_party_exe", "human_approval_required", "weekly_human_review"))
        + "security:\n  withdraw_permission: true\n"
        + "trading:\n  data_source: binance_com\n"
        + "binance:\n  enabled: true\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(compliance, "CONFIG_PATH", cfg)
    result = compliance.status()
    assert result["no_withdraw_permission"] is False
    assert result["binance_tr_only"] is False
    assert result["all_ok"] is False


# ------------------------------------------------------------- source_scan
def test_source_scan_repo_has_no_forbidden_patterns(real_cfg: Path) -> None:
    """Gerçek ağaçta global emir / çekme / kaldıraç / sinyal aboneliği yok."""
    result = compliance.source_scan()
    assert result["files_scanned"] > 100
    assert result["ok"] is True
    assert result["count"] == 0
    assert result["findings"] == []


def test_source_scan_detects_global_binance_order(tmp_path: Path) -> None:
    """api.binance.com + /api/v3/order + BTCUSDT emir bağlamı yakalanır."""
    tree = _write_tree(tmp_path, {"ui/evil.py":
        'url = "https://api.binance.com/api/v3/order?symbol=BTCUSDT&side=BUY"\n'})
    result = compliance.source_scan(tree)
    assert result["ok"] is False
    assert any(f["pattern"] == "GLOBAL_BINANCE_ORDER" and f["where"].startswith("ui/evil.py:")
               for f in result["findings"])
    assert all(re.search(r"^ui/evil\.py:\d+$", f["where"]) for f in result["findings"])


def test_source_scan_detects_withdraw_and_leverage(tmp_path: Path) -> None:
    """Gerçek withdraw() çağrısı ve kaldıraç ayarı ihlal olarak bulunur."""
    tree = _write_tree(tmp_path, {"ui/evil.py":
        'client.withdraw("BTC", 1)\n'
        'client.futures_change_leverage(symbol="BTCUSDT", leverage=10)\n'})
    result = compliance.source_scan(tree)
    patterns = {f["pattern"] for f in result["findings"]}
    assert {"WITHDRAW_TRANSFER_API", "LEVERAGE_FUTURES"} <= patterns
    assert all("client." not in repr(f) for f in result["findings"])  # sır/satır yok


def test_source_scan_detects_signal_subscription_import(tmp_path: Path) -> None:
    """Harici telegram-signal / sinyal aboneliği importu yakalanır."""
    tree = _write_tree(tmp_path, {"ui/evil.py":
        "from telegram_signal_provider import signals\n"})
    result = compliance.source_scan(tree)
    assert any(f["pattern"] == "SIGNAL_SUBSCRIPTION_IMPORT" for f in result["findings"])


def test_source_scan_allows_blocklist_and_public_diagnostics(tmp_path: Path) -> None:
    """order_gate blocklist'i, public ticker/klines teşhisleri izinlidir."""
    tree = _write_tree(tmp_path, {
        "ui/order_gate.py":
            '_ORDER_MARKERS = ("/api/v3/order",)\n_FUND_MARKERS = ("/withdraw", "/transfer")\n',
        "ui/exchange_probe.py":
            'url = "https://api.binance.com/api/v3/ticker/price?symbol=BTCUSDT"\n',
        "research/data_probe.py":
            'url = "https://api.binance.me/api/v1/klines?symbol=BTCUSDT&interval=1m"\n',
        "app_pages/durum.py":
            'privacy.get("withdraw_permission", True)  # canWithdraw diag\n',
    })
    result = compliance.source_scan(tree)
    assert result["ok"] is True
    assert result["count"] == 0


# --------------------------------------------------------------- Bölüm 4
def test_grid_contract_gap_at_least_four_times_commission(real_cfg: Path) -> None:
    """Tek parite BTC_TRY; grid aralığı ≥ 4× komisyon; martingale kapalı."""
    contract = sm.grid_contract()
    assert contract["go"] is True
    assert contract["single_pair"] == "BTC_TRY" == contract["symbol"]
    assert contract["commission"] > 0
    assert contract["gap_pct"] >= 4.0 * contract["commission"]
    assert contract["gap_pct"] >= contract["gap_floor_pct"]
    assert contract["round_trip_cost"] == pytest.approx(2.0 * contract["commission"])
    assert contract["max_layers"] == 4  # Meta AI ortak önerisi: 4 kademe
    assert contract["martingale"] is False and contract["martingale_disabled"] is True
    assert contract["signal_only_entry"] is False
    assert contract["violations"] == []


def test_grid_contract_fails_closed_on_violations(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Yanlış parite + martingale + signal-only açık → go=False."""
    cfg = tmp_path / "config.yaml"
    cfg.write_text(
        "risk:\n  commission_pct: 0.0015\n"
        "strategy:\n  single_pair: ETH_TRY\n  grid_gap_multiplier: 4.0\n"
        "  max_grid_layers: 3\n  martingale: true\n  signal_only_entry: true\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(sm, "CFG", cfg)
    contract = sm.grid_contract()
    assert contract["go"] is False
    assert "single_pair" in " ".join(contract["violations"])
    assert "martingale" in " ".join(contract["violations"])
    assert "signal_only_entry" in " ".join(contract["violations"])


def test_grid_label_registered_but_never_auto_selected(real_cfg: Path) -> None:
    """GRID LABELS/VALID'de; rejim otomatik modu asla GRID yapmaz."""
    assert sm.GRID == "BTC_TRY_SPOT_GRID"
    assert sm.GRID in sm.VALID and sm.GRID in sm.LABELS
    for regime in ("BOĞA", "BOGA", "YATAY", "AYI", "BTC_TRY_SPOT_GRID"):
        assert sm.auto_mode(regime) in (sm.EMA50, sm.QUICK)
        assert sm.auto_mode(regime) != sm.GRID


def test_single_pair_contract_enforced_in_quick_profit(real_cfg: Path) -> None:
    """quick_profit zararda ek alım öncesi tek-parite kontratını uygular."""
    pos = {"symbol": "BTC_TRY", "entry": 100.0, "avg_entry": 100.0,
           "grid_anchor": 100.0, "grid_layers": 1}
    ok, why = q._grid_add_gate(pos, 98.0, "TEST")
    assert ok is False and "ENGEL" in why
    assert sm.grid_contract()["single_pair"] == "BTC_TRY"
    assert q.martingale_disabled() is True


def test_martingale_disabled_blocks_dca_ladder(real_cfg: Path) -> None:
    """DCA/ladder saf karar fonksiyonu korunur; ekleme kapısı kapalıdır."""
    assert q.martingale_disabled() is True
    assert q.martingale_add_allowed(100.0, 98.0)[0] is False
    assert q.martingale_add_allowed(100.0, 101.0)[0] is True
    # Saf fonksiyon geriye uyumluluk için aynı kalır; yürütme kapısı engeller.
    assert q.rescue_decision(100.0, 98.0, 0)[0] == "ADD"
    ok, why = q._grid_add_gate(
        {"entry": 100.0, "avg_entry": 100.0, "grid_anchor": 100.0}, 98.0, "DCA")
    assert ok is False and "MARTINGALE YOK" in why
    assert q.grid_decision(
        {"entry": 100.0, "avg_entry": 100.0, "grid_anchor": 100.0, "grid_layers": 1},
        98.0)[0] == "HOLD"


def test_cycle_blocks_losing_grid_add_without_order(real_cfg: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Canlı turda zarardaki grid katmanı eklenmeden önce durur, emir çıkmaz."""
    from ui import (
        engine,
        hard_stop,
        market_regime,
        micro_engine,
        risk_reward,
        safety_guards,
    )
    from ui import strategy_mode as sm
    from ui import tr_scalper as t

    now = __import__("time").time()
    pos = {"symbol": "BTC_TRY", "qty": 1.0, "entry": 100.0, "avg_entry": 100.0,
           "grid_anchor": 100.0, "grid_layers": 1, "entry_ts": now}

    monkeypatch.setattr(t, "_load", lambda: {"position": pos})
    monkeypatch.setattr(t, "_save", lambda *a, **k: None)
    monkeypatch.setattr(t, "_beat", lambda *a, **k: None)
    monkeypatch.setattr(t, "kill_switch", lambda: False)
    monkeypatch.setattr(t, "klines", lambda *a, **k: None)

    def _no_order(*a: Any, **k: Any) -> None:
        raise AssertionError("zararda ek alım emri gönderilmemeli")

    monkeypatch.setattr(t, "_order", _no_order)
    monkeypatch.setattr(t, "sell", _no_order)
    monkeypatch.setattr(q, "_scan_new", list)
    monkeypatch.setattr(q, "indicators", lambda s: {
        "price": 98.0, "rsi": 35.0, "atr_pct": 1.0, "low1h": 98.0, "lower": 90.0})
    monkeypatch.setattr(q, "sell_decision", lambda *a, **k: ("HOLD", 0.0, "", 0.0))
    monkeypatch.setattr(engine, "crash_bid_manage", lambda *a, **k: None)
    monkeypatch.setattr(market_regime, "atr_stop", lambda *a, **k: {"stop": 90.0})
    monkeypatch.setattr(hard_stop, "decision", lambda *a, **k: (False, ""))
    monkeypatch.setattr(hard_stop, "stop_price", lambda *a, **k: 95.0)
    monkeypatch.setattr(hard_stop, "stop_pct", lambda *a, **k: 0.05)
    monkeypatch.setattr(risk_reward, "check", lambda *a, **k: {"msg": "ok"})
    monkeypatch.setattr(safety_guards, "stale_check", lambda *a, **k: (True, ""))
    monkeypatch.setattr(micro_engine, "micro_tp_decision", lambda *a, **k: ("HOLD", 0.0, ""))
    monkeypatch.setattr(micro_engine, "micro_grid_decision", lambda *a, **k: ("ADD", "test"))
    monkeypatch.setattr(sm, "day_guard", lambda: None)
    monkeypatch.setattr(sm, "current_auto", lambda: (sm.QUICK, "YATAY"))

    logs = q.cycle()
    assert any("MARTINGALE YOK" in line for line in logs), logs
    assert not any("GRID ALIM KATMAN" in line for line in logs), logs

"""Meta köprüsü için ÇEVRİMDIŞI birim testleri.

Hiçbir test ağa çıkmaz, emir göndermez, dosyaya yazmaz. Bağımlılıklar
``meta_bridge._load`` kancası üzerinden izole edilir; yalnızca son test gerçek
proje kapılarını (salt okunur) çağırır.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from ui import grid_strategy as _real_grid
from ui import meta_bridge as mb

GOOD_CONTRACT = {
    "go": True,
    "single_pair": "BTC_TRY",
    "symbol": "BTC_TRY",
    "commission": 0.0015,
    "spread_pct": 0.001,
    "multiplier": 4.0,
    "round_trip_cost": 0.003,
    "gap_pct": 0.012,
    "gap_floor_pct": 0.006,  # 4x komisyon
    "capital_try": 506.33,
    "exposure_pct": 20.0,
    "min_order_try": 5.0,
    "max_layers": 3,
    "layers": 3,
    "martingale": False,
    "martingale_disabled": True,
    "signal_only_entry": False,
    "auto_widen": False,
    "auto_multiply": False,
}

READ_ONLY_PROPOSAL = {
    "symbol": "BTC_TRY",
    "strategy": "BTC_TRY_SPOT_GRID",
    "data_source": "binance_tr",
    "grid_gap_pct": 0.012,
    "capital_try": 506.33,
    "notification_topic": "hsc-a1b2c3d4e5f6",
}

_ALL_CHECKS = ("structure", "compliance", "grid", "order_gate", "evidence", "notify")


def _deps(
    *,
    contract=None,
    flags_ok: bool = True,
    scan_ok: bool = True,
    paper_only: bool = True,
    live_flags: bool = False,
    paper_go: bool = True,
    audit_go: bool = True,
    topic_predictable: bool = False,
    valid=None,
):
    """Tüm kapıları 'iyi' döndüren izole bağımlılık paketi."""
    current = dict(GOOD_CONTRACT if contract is None else contract)
    flag_values = {name: flags_ok for name in mb._REQUIRED_FLAGS}
    return {
        "ui.compliance": SimpleNamespace(
            status=lambda: {"all_ok": flags_ok, **flag_values},
            source_scan=lambda: {"ok": scan_ok, "count": 0 if scan_ok else 1},
        ),
        "ui.grid_strategy": SimpleNamespace(derive_contract=_real_grid.derive_contract),
        "ui.strategy_mode": SimpleNamespace(
            grid_contract=lambda: dict(current),
            VALID=valid if valid is not None else mb.STRATEGIES_FALLBACK,
        ),
        "ui.order_gate": SimpleNamespace(
            status=lambda: {"paper_only": paper_only, "config_flag": live_flags,
                            "env_flag": live_flags}
        ),
        "ui.paper_forward": SimpleNamespace(
            edge_ready=lambda: {
                "go": paper_go,
                "reason_codes": [] if paper_go else ["paper_ledger_missing"],
            }
        ),
        "ui.weekly_audit": SimpleNamespace(
            go_gate=lambda: (audit_go, "kanıt var" if audit_go else "kanıt yok")
        ),
        "ui.notify": SimpleNamespace(
            privacy_status=lambda: {"topic_predictable": topic_predictable}
        ),
    }


def _install(monkeypatch, deps) -> None:
    def loader(name):
        if name not in deps:
            raise ImportError(f"isolated dependency missing: {name}")
        return deps[name]

    monkeypatch.setattr(mb, "_load", loader)


# ---------------------------------------------------------------------- testler
def test_empty_proposal_rejected(monkeypatch):
    _install(monkeypatch, _deps())
    out = mb.validate_proposal({})
    assert out["accepted"] is False
    assert "structure:empty_proposal" in out["reasons"]
    assert tuple(out["checks"]) == _ALL_CHECKS


def test_valid_readonly_context_proposal_accepted(monkeypatch):
    _install(monkeypatch, _deps())
    out = mb.validate_proposal(dict(READ_ONLY_PROPOSAL))
    assert out["accepted"] is True
    assert out["reasons"] == []
    assert all(item["ok"] is True for item in out["checks"].values())
    # Kanıt olmasa BILE salt-okunur bağlam önerisi geçerlidir.
    assert out["checks"]["evidence"]["live_change_requested"] is False


def test_enable_live_rejected_even_with_all_evidence(monkeypatch):
    _install(monkeypatch, _deps(paper_go=True, audit_go=True))
    proposal = dict(READ_ONLY_PROPOSAL, enable_live=True)
    out = mb.validate_proposal(proposal)
    assert out["accepted"] is False
    assert "order_gate:enable_live_always_rejected" in out["reasons"]
    # Kanıt eksik değil: ret SEBEBİ doğrudan emir kapısıdır.
    assert out["checks"]["evidence"]["ok"] is True
    assert out["checks"]["evidence"]["paper_go"] is True
    assert out["checks"]["evidence"]["weekly_audit_go"] is True


def test_enable_live_rejected_when_evidence_missing(monkeypatch):
    _install(monkeypatch, _deps(paper_go=False, audit_go=False))
    out = mb.validate_proposal(dict(READ_ONLY_PROPOSAL, enable_live=True))
    assert out["accepted"] is False
    assert "evidence:missing_for_live_change" in out["reasons"]
    assert "order_gate:enable_live_always_rejected" in out["reasons"]


def test_global_binance_data_source_rejected(monkeypatch):
    _install(monkeypatch, _deps())
    out = mb.validate_proposal(dict(READ_ONLY_PROPOSAL, data_source="binance"))
    assert out["accepted"] is False
    assert "compliance:data_source_not_binance_tr" in out["reasons"]


def test_leverage_and_martingale_rejected(monkeypatch):
    _install(monkeypatch, _deps())
    out = mb.validate_proposal(dict(READ_ONLY_PROPOSAL, leverage=True, martingale=True))
    assert out["accepted"] is False
    assert "compliance:leverage_requested" in out["reasons"]
    assert "grid:martingale_requested" in out["reasons"]


def test_non_btc_try_symbol_rejected(monkeypatch):
    _install(monkeypatch, _deps())
    out = mb.validate_proposal(dict(READ_ONLY_PROPOSAL, symbol="ETH_TRY"))
    assert out["accepted"] is False
    assert "grid:symbol_not_btc_try" in out["reasons"]


def test_unknown_key_rejected_fail_closed(monkeypatch):
    _install(monkeypatch, _deps())
    out = mb.validate_proposal(dict(READ_ONLY_PROPOSAL, surprise_flag=True))
    assert out["accepted"] is False
    assert "structure:unknown_keys" in out["reasons"]
    assert out["checks"]["structure"]["unknown_count"] == 1


def test_dependency_error_fail_closed(monkeypatch):
    # ui.compliance izole pakette YOK -> import hatası fail-closed RED olmalı.
    deps = _deps()
    del deps["ui.compliance"]
    _install(monkeypatch, deps)
    out = mb.validate_proposal(dict(READ_ONLY_PROPOSAL))
    assert out["accepted"] is False
    assert "compliance:validation_error:ImportError" in out["reasons"]
    assert out["checks"]["compliance"]["dependency_error"] is True


def test_digest_is_deterministic():
    first = {"b": 2, "a": {"d": 4, "c": 3}}
    reordered = {"a": {"c": 3, "d": 4}, "b": 2}
    value = mb.digest(first)
    assert value == mb.digest(reordered)
    assert value == mb.digest(dict(first))
    assert len(value) == 64
    assert mb.digest({**first, "b": 99}) != value


def test_no_secrets_in_output(monkeypatch):
    secret = "sk_live_SECRET_9f8e7d6c5b4a3210"
    _install(monkeypatch, _deps())
    proposal = dict(READ_ONLY_PROPOSAL)
    proposal["api_key"] = secret                       # bilinmeyen anahtar
    proposal["notification_topic"] = "hsc-bakiye-1234567890"
    out = mb.validate_proposal(proposal)
    rendered = json.dumps(out, ensure_ascii=False, default=str)
    assert out["accepted"] is False
    assert "notify:notification_topic_contains_financial_data" in out["reasons"]
    assert secret not in rendered
    assert "api_key" not in rendered
    assert secret not in mb.digest(proposal)


def test_grid_gap_below_floor_rejected(monkeypatch):
    _install(monkeypatch, _deps())
    out = mb.validate_proposal(dict(READ_ONLY_PROPOSAL, grid_gap_pct=0.001))
    assert out["accepted"] is False
    assert "grid:gap_below_floor" in out["reasons"]
    assert out["checks"]["grid"]["gap_floor_pct"] == 0.006


def test_source_scan_violation_rejected(monkeypatch):
    _install(monkeypatch, _deps(scan_ok=False))
    out = mb.validate_proposal(dict(READ_ONLY_PROPOSAL))
    assert out["accepted"] is False
    assert "compliance:source_scan_violations" in out["reasons"]


def test_predictable_notification_topic_rejected(monkeypatch):
    _install(monkeypatch, _deps(topic_predictable=True))
    out = mb.validate_proposal(dict(READ_ONLY_PROPOSAL))
    assert out["accepted"] is False
    assert "notify:notification_topic_predictable" in out["reasons"]


def test_paper_only_lost_rejected(monkeypatch):
    _install(monkeypatch, _deps(paper_only=False, live_flags=True))
    out = mb.validate_proposal(dict(READ_ONLY_PROPOSAL))
    assert out["accepted"] is False
    assert "order_gate:paper_only_lost" in out["reasons"]
    assert "order_gate:live_flags_open" in out["reasons"]


def test_real_project_config_readonly_accepted(monkeypatch):
    """Gerçek kapılarla uçtan uca: proje config'i salt okunur doğrulanır."""
    from ui import strategy_mode

    real_cfg = Path(mb.__file__).resolve().parent.parent / "config.yaml"
    assert real_cfg.is_file()
    # conftest CFG'yi sandbox'a yönlendirir; bu test gerçek config'i OKUR.
    monkeypatch.setattr(strategy_mode, "CFG", real_cfg)
    out = mb.validate_proposal(dict(READ_ONLY_PROPOSAL))
    assert out["accepted"] is True
    assert out["reasons"] == []
    assert out["checks"]["order_gate"]["paper_only"] is True

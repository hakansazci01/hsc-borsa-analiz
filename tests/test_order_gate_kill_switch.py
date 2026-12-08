"""Meta + Gemini ::DEV86 — kill-switch/HALT en alt ağ kapısında da otorite.

Araştırma: başarılı paper-trading sistemlerinde kill switch tek otoritedir;
iki kilit + edge kanıtı açık olsa BİLE tüm yazma emirlerini reddeder.
"""
from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from ui import order_gate as gate


def _imzala(payload: dict) -> dict:
    """P0-10 — kapı imza ister: test kanıtı imzalanarak yazılır."""
    from ui import edge_sign

    return edge_sign.imzala(payload)


def test_status_contract_is_dynamic(unlocked):
    """::DEV170 REV — sabit NO-GO değil, gerçek kapı durumundan türetilir."""
    s = gate.status()
    assert s["live_allowed"] is True and s["go"] is True
    assert s["verdict"] == "GO" and s["paper_only"] is False


def _edge_status_with_time(tmp_path, monkeypatch, measured_at):
    edge = tmp_path / "edge_verdict.json"
    edge.write_text(json.dumps(_imzala({
        "go": True, "dsr": 1.2, "pbo": 0.02, "oos_expectancy": 0.5,
        "trades": 50, "max_drawdown_pct": 5.0,
        "measured_at": measured_at, "code_version": "test",
        "paper_go": True, "human_audit_ok": True, "failed_criteria": [],
    })), encoding="utf-8")
    monkeypatch.setattr(gate, "EDGE_FILE", edge)
    return gate.edge_status()


def test_timezone_aware_evidence_is_readable(tmp_path, monkeypatch):
    """::DEV179 — UTC damgalı kanıt yanlış 'eksik/geçersiz' sayılmasın."""
    st = _edge_status_with_time(tmp_path, monkeypatch,
                                datetime.now(UTC).isoformat())
    assert st["go"] is True and st["reasons"] == []


def test_future_dated_evidence_is_rejected(tmp_path, monkeypatch):
    """::DEV179 — gelecek tarihli kanıt tazelik kontrolünü geçemez."""
    future = (datetime.now(UTC) + timedelta(hours=48)).isoformat()
    st = _edge_status_with_time(tmp_path, monkeypatch, future)
    assert st["go"] is False
    assert any("gelecek tarihli" in r for r in st["reasons"])


def test_go_flag_alone_cannot_open_gate(tmp_path, monkeypatch):
    """::DEV180 — `go:true` tek başına kapıyı açamaz; kanıt alanları şart."""
    edge = tmp_path / "edge_verdict.json"
    base = {
        "go": True, "dsr": 1.2, "pbo": 0.02, "oos_expectancy": 0.5,
        "trades": 50, "max_drawdown_pct": 5.0,
        "measured_at": datetime.now().isoformat(), "code_version": "test",
        "paper_go": True, "human_audit_ok": True, "failed_criteria": [],
    }

    def write(**changes):
        edge.write_text(json.dumps(_imzala({**base, **changes})),
                        encoding="utf-8")
        return gate.edge_status()

    monkeypatch.setattr(gate, "EDGE_FILE", edge)
    assert write()["go"] is True
    assert write(paper_go=False)["go"] is False
    assert write(human_audit_ok=False)["go"] is False
    assert write(failed_criteria=["paper_ledger_missing"])["go"] is False


@pytest.fixture
def unlocked(tmp_path, monkeypatch):
    """İki kilit + edge kanıtı AÇIK — kontrol senaryosu için."""
    cfg = tmp_path / "config.yaml"
    cfg.write_text("security:\n  allow_real_orders: true\n", encoding="utf-8")
    edge = tmp_path / "edge_verdict.json"
    edge.write_text(json.dumps(_imzala({
        "go": True, "dsr": 1.2, "pbo": 0.02, "oos_expectancy": 0.5,
        "trades": 50, "max_drawdown_pct": 5.0,
        "measured_at": datetime.now().isoformat(), "code_version": "test",
        "paper_go": True, "human_audit_ok": True, "failed_criteria": [],
    })), encoding="utf-8")
    monkeypatch.setattr(gate, "CONFIG_FILE", cfg)
    monkeypatch.setattr(gate, "EDGE_FILE", edge)
    monkeypatch.setattr(gate, "KILL_FILE", tmp_path / "KILL_SWITCH")
    monkeypatch.setattr(gate, "LEGACY_KILL_FILES",
                        (tmp_path / "STOP", tmp_path / "TR_SCALPER_STOP"))
    monkeypatch.setattr(gate, "HALT_FILE", tmp_path / "HALT_STATE")
    monkeypatch.setenv("HSC_ALLOW_REAL_ORDERS", "YES")
    return tmp_path


def test_control_unlocked_allows_order(unlocked):
    allowed, why = gate.guard("POST", "/open/v1/order")
    assert allowed is True and why == ""
    assert gate.trip_reason() == ""


def test_kill_switch_blocks_even_when_unlocked(unlocked):
    (unlocked / "KILL_SWITCH").write_text("KILL", encoding="utf-8")
    allowed, why = gate.guard("POST", "/open/v1/order")
    assert allowed is False and "kill_switch" in why
    assert gate.status()["kill_switch"] == "kill_switch"


def test_legacy_kill_path_blocks(unlocked):
    (unlocked / "STOP").write_text("STOP", encoding="utf-8")
    assert gate.guard("POST", "/open/v1/order")[0] is False


def test_active_and_expired_halt(unlocked):
    h = unlocked / "HALT_STATE"
    h.write_text(json.dumps({"until": (datetime.now() + timedelta(hours=1)).timestamp(),
                             "reason": "daily_loss"}), encoding="utf-8")
    allowed, why = gate.guard("POST", "/open/v1/order")
    assert allowed is False and "halt:daily_loss" in why

    h.write_text(json.dumps({"until": (datetime.now() - timedelta(hours=1)).timestamp(),
                             "reason": "eski"}), encoding="utf-8")
    assert gate.guard("POST", "/open/v1/order")[0] is True
    assert gate.trip_reason() == ""


def test_corrupt_halt_is_fail_closed(unlocked):
    (unlocked / "HALT_STATE").write_text("{bozuk", encoding="utf-8")
    allowed, why = gate.guard("POST", "/open/v1/order")
    assert allowed is False and "halt_state" in why


def test_gate_status_endpoint():
    import sys
    from pathlib import Path

    from fastapi.testclient import TestClient

    # Backend kendi dizininden `app.main` olarak çalışır (bkz. backend/start.bat);
    # kökten `backend.app.main` importu, Flutter `app/` paketiyle çakışır.
    _backend_dir = str(Path(__file__).resolve().parent.parent / "backend")
    if _backend_dir not in sys.path:
        sys.path.insert(0, _backend_dir)
    from app.main import app

    # Lifespan yok: uç yalnızca ui.order_gate.status() okur (ağ/servis başlatma yok).
    c = TestClient(app, raise_server_exceptions=False)
    r = c.get("/gate/status")
    assert r.status_code == 200
    j = r.json()
    assert j["paper_only"] is True and j["config_flag"] is False
    assert j["go"] is False and j["verdict"] == "NO-GO"
    assert j["live_allowed"] is False
    assert "kill_switch" in j


def test_readonly_write_still_allowed_when_tripped(unlocked):
    (unlocked / "KILL_SWITCH").write_text("KILL", encoding="utf-8")
    assert gate.guard("POST", "/open/v1/user-stream")[0] is True
    assert gate.guard("POST", "/bilinmeyen-yazma")[0] is False


def test_io_errors_are_fail_closed(unlocked, monkeypatch):
    """Gemini incelemesi #1: OSError/PermissionError varsa yazma RED."""
    halt = unlocked / "HALT_STATE"
    halt.write_text(json.dumps({"until": (datetime.now() + timedelta(hours=1)).timestamp(),
                                 "reason": "okunamadi"}), encoding="utf-8")
    original = Path.read_text

    def _boom(self, *a, **k):
        if self == halt:
            raise PermissionError("dosya kilidi")
        return original(self, *a, **k)

    monkeypatch.setattr(Path, "read_text", _boom)
    allowed, why = gate.guard("POST", "/open/v1/order")
    assert allowed is False and "halt_state" in why


def test_no_cache_and_partial_kill_file(unlocked):
    """Gemini incelemesi #2: her çağrı dosyayı yeniden okur; yarı yazı da bloklar."""
    k = unlocked / "KILL_SWITCH"
    k.write_text("KI", encoding="utf-8")  # yarı yazılmış
    assert gate.guard("POST", "/open/v1/order")[0] is False
    k.unlink()
    assert gate.guard("POST", "/open/v1/order")[0] is True  # önbellek YOK
    k.mkdir()  # dosya yerine dizin — yine tetiklenmeli
    assert gate.guard("POST", "/open/v1/order")[0] is False

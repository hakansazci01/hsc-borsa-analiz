"""P0-1 — EDGE KAPISI MUAFİYETİ KALDIRILDI.

Eski davranış: `go` + `human_audit_ok` + boş `failed_criteria` + `paper_go`
alanlarının dördü doluysa DSR/PBO/OOS/maxDD denetimi tamamen atlanıyordu;
dosyayı elle dolduran biri emir kapısını açabiliyordu.

Yeni davranış: bu dört alan dolu olsa da dört test zorunludur. Eksik/bozuk/
bayat verdict → kapı KAPALI (fail-closed).
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta

from ui import order_gate as gate

# Sadece muafiyet alanları — istatistiksel test sonuçları YOK.
EXEMPT_ONLY = {
    "go": True,
    "human_audit_ok": True,
    "failed_criteria": [],
    "paper_go": True,
    "measured_at": datetime.now().isoformat(),
    "code_version": "test",
}

VALID = {
    **EXEMPT_ONLY,
    "dsr": 1.2,
    "pbo": 0.02,
    "oos_expectancy": 0.5,
    "trades": 50,
    "max_drawdown_pct": 5.0,
}


def _put(tmp_path, monkeypatch, payload) -> None:
    """Kanıtı yaz. P0-10: kapı imza ister → sözlük payload'lar İMZALANIR.

    Doğrulama mantığı değişmedi: imza GEÇERLİ olsa bile DSR/PBO/OOS/DD
    eksikse kapı KAPALI. Bozuk-JSON senaryosu ham metin olarak yazılır.
    """
    from ui import edge_sign

    edge_sign.SECRET_FILE.parent.mkdir(parents=True, exist_ok=True)
    edge_sign.SECRET_FILE.write_bytes(b"t" * 32)
    path = tmp_path / "edge_verdict.json"
    text = (payload if isinstance(payload, str)
            else json.dumps(edge_sign.imzala(payload), ensure_ascii=False))
    path.write_text(text, encoding="utf-8")
    monkeypatch.setattr(gate, "EDGE_FILE", path)


def test_exemption_fields_alone_keep_gate_closed(tmp_path, monkeypatch):
    """(a) Dört muafiyet alanı dolu ama test sonuçları eksik → KAPALI."""
    _put(tmp_path, monkeypatch, EXEMPT_ONLY)
    st = gate.edge_status()
    assert st["go"] is False
    blob = " | ".join(st["reasons"])
    for label in ("DSR", "PBO", "OOS net expectancy", "maks drawdown"):
        assert label in blob, f"{label} gerekçesi yok: {blob}"
    assert gate.edge_gate()[0] is False


def test_exemption_fields_alone_block_order_guard(tmp_path, monkeypatch):
    """(a-devam) Muafiyet alanlarıyla kapı açılmaz; emir yolu RED."""
    _put(tmp_path, monkeypatch, EXEMPT_ONLY)
    cfg = tmp_path / "config.yaml"
    cfg.write_text("security:\n  allow_real_orders: true\n", encoding="utf-8")
    monkeypatch.setattr(gate, "CONFIG_FILE", cfg)
    monkeypatch.setattr(gate, "KILL_FILE", tmp_path / "KILL_SWITCH")
    monkeypatch.setattr(gate, "LEGACY_KILL_FILES",
                        (tmp_path / "STOP", tmp_path / "TR_SCALPER_STOP"))
    monkeypatch.setattr(gate, "HALT_FILE", tmp_path / "HALT_STATE")
    monkeypatch.setenv("HSC_ALLOW_REAL_ORDERS", "YES")

    allowed, why = gate.guard("POST", "/open/v1/order")
    assert allowed is False and "edge kanıtı yok" in why


def test_all_four_tests_passing_opens_gate(tmp_path, monkeypatch):
    """(b) Dört test de geçen geçerli verdict → KAPALI DEĞİL."""
    _put(tmp_path, monkeypatch, VALID)
    st = gate.edge_status()
    assert st["go"] is True and st["reasons"] == []
    assert gate.edge_gate()[0] is True


def test_corrupt_json_keeps_gate_closed(tmp_path, monkeypatch):
    """(c) Bozuk JSON → KAPALI."""
    _put(tmp_path, monkeypatch, "{bozuk json")
    st = gate.edge_status()
    assert st["go"] is False
    assert any("YOK" in r or "geçersiz" in r for r in st["reasons"])


def test_missing_verdict_file_keeps_gate_closed(tmp_path, monkeypatch):
    """(c-devam) Dosya hiç yok → KAPALI."""
    monkeypatch.setattr(gate, "EDGE_FILE", tmp_path / "yok.json")
    st = gate.edge_status()
    assert st["go"] is False
    assert any("YOK" in r for r in st["reasons"])


def test_stale_or_missing_measurement_keeps_gate_closed(tmp_path, monkeypatch):
    """Eksik/bayat measured_at → KAPALI (muafiyet alanları dolu olsa da)."""
    _put(tmp_path, monkeypatch, {k: v for k, v in VALID.items()
                                 if k != "measured_at"})
    assert gate.edge_status()["go"] is False

    old = (datetime.now() - timedelta(days=8)).isoformat()
    _put(tmp_path, monkeypatch, {**VALID, "measured_at": old})
    st = gate.edge_status()
    assert st["go"] is False
    assert any("bayat" in r for r in st["reasons"])

"""
FAZ 2.3 + 2.5 kabul testleri — tamamen çevrimdışı.

Emir YOK, ağ/borsa çağrısı YOK, secret YOK. Tüm yazılan dosyalar conftest'in
``auth.USERS_DIR -> tmp_path/isolated`` sandbox'ındadır; canlı users/ dosyalarına
dokunulmaz.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from ui import auth, equity_report, state_store, weekly_audit
from ui import autonomous_scheduler as sched

ROOT = Path(__file__).resolve().parent.parent


def _audit_event(event: str, day: date) -> None:
    """Yerel denetim izine TARİHİ bir olay ekle (append-only)."""
    state_store.append_jsonl(
        auth.USERS_DIR / state_store.AUDIT_FILE,
        {"at": f"{day.isoformat()}T10:00:00", "event": event, "payload": {}},
    )


def _full_checklist(value: str = "OK") -> dict[str, str]:
    return {item: value for item in weekly_audit.CHECKLIST}


# ---------------------------------------------------------------- F2.3 — günlük rapor


def test_daily_report_writes_dated_local_md_and_json() -> None:
    """Tarihli rapor users/daily_equity altına hem .md hem .json olarak yazılır."""
    result = equity_report.daily_report(
        1000.0,
        [{"symbol": "BTC_TRY", "qty": 0.5, "avg_entry": 100.0}],
        {"BTC_TRY": 120.0},
        [{"net_kar_zarar": 10.0, "komisyon": 2.0}],
        at=date(2026, 11, 24),
    )
    directory = auth.USERS_DIR / "daily_equity"
    md = directory / "2026-11-24.md"
    js = directory / "2026-11-24.json"
    assert md.exists() and js.exists()
    assert result["date"] == "2026-11-24"
    stored = json.loads(js.read_text(encoding="utf-8"))
    assert stored["equity"] == pytest.approx(result["equity"])
    text = md.read_text(encoding="utf-8")
    assert "Gün sonu öz sermaye" in text
    assert "Toplam komisyon" in text and "Ret sayısı" in text
    assert "önceki gün raporu yok" in text  # veri yoksa karşılaştırma uydurulmaz


def test_daily_report_contains_all_required_metrics() -> None:
    """Öz sermaye, net K/Z, komisyon, çevrim, açık değer, DD, ret/HALT raporda."""
    r = equity_report.daily_report(
        1000.0,
        [{"symbol": "BTC_TRY", "qty": 0.5, "avg_entry": 100.0}],
        {"BTC_TRY": 120.0},
        [{"net_kar_zarar": 10.0, "komisyon": 2.0}],
        at=date(2026, 11, 24),
    )
    for key in ("equity", "realized_net_pnl", "total_commission", "completed_cycles",
                "open_position_value", "max_drawdown", "reject_count", "halt_count",
                "comparison"):
        assert key in r, f"eksik rapor alanı: {key}"
    assert r["equity"] == pytest.approx(1060.0)   # 1000 nakit + 60 açık değer
    assert r["open_position_value"] == pytest.approx(60.0)
    assert r["realized_net_pnl"] == pytest.approx(10.0)  # komisyon dahil net
    assert r["total_commission"] == pytest.approx(2.0)
    assert r["completed_cycles"] == 1


def test_daily_report_counts_rejects_and_halts_from_local_audit() -> None:
    """Ret ve HALT sayıları yerel denetim izinden gelir; ağ/order yok."""
    day = date(2026, 11, 24)
    _audit_event("ORDER_REJECTED", day)
    _audit_event("ORDER_REJECTED", day)
    _audit_event("HALT", day)
    _audit_event("ORDER_REJECTED", date(2026, 11, 1))  # eski gün sayılmaz
    r = equity_report.daily_report(1000.0, [], {}, [], at=day)
    assert r["reject_count"] == 2
    assert r["halt_count"] == 1


def test_daily_report_compares_with_previous_mapping() -> None:
    """`previous` sözlük verilirse farklar hesaplanır."""
    previous = {
        "date": "2026-11-23", "equity": 1000.0, "realized_net_pnl": 5.0,
        "total_commission": 1.0, "completed_cycles": 2,
        "open_position_value": 50.0, "max_drawdown": 10.0,
        "reject_count": 1, "halt_count": 0,
    }
    r = equity_report.daily_report(1100.0, [], {}, [], at=date(2026, 11, 24),
                                   previous=previous)
    comparison = r["comparison"]
    assert comparison["available"] is True
    assert comparison["previous_date"] == "2026-11-23"
    assert comparison["deltas"]["equity"] == pytest.approx(100.0)
    assert comparison["deltas"]["total_commission"] == pytest.approx(-1.0)
    assert comparison["deltas"]["reject_count"] == pytest.approx(-1.0)


def test_daily_report_loads_yesterday_json_when_previous_omitted() -> None:
    """`previous=None` ise dünün yerel JSON raporu otomatik okunur."""
    yesterday = auth.USERS_DIR / "daily_equity" / "2026-11-23.json"
    state_store.atomic_write_json(yesterday, {"date": "2026-11-23", "equity": 900.0})
    r = equity_report.daily_report(1000.0, [], {}, [], at=date(2026, 11, 24))
    assert r["comparison"]["available"] is True
    assert r["comparison"]["previous_date"] == "2026-11-23"
    assert r["comparison"]["deltas"]["equity"] == pytest.approx(100.0)


def test_due_daily_is_idempotent_and_persistent() -> None:
    """Aynı gün ikinci çağrı False; ertesi gün True; marker users/ altında kalır."""
    first = datetime(2026, 11, 24, 23, 59, 30)
    assert equity_report.due_daily(now=first) is True
    assert equity_report.due_daily(now=first) is False
    marker = auth.USERS_DIR / "daily_equity_last.json"
    assert marker.exists()
    assert json.loads(marker.read_text(encoding="utf-8"))["last"] == "2026-11-24"
    assert equity_report.due_daily(now=datetime(2026, 11, 25, 23, 59, 30)) is True


def test_due_daily_waits_for_target_hour() -> None:
    """Saat gelmeden tetiklenmez ve marker yazılmaz."""
    assert equity_report.due_daily(now=datetime(2026, 11, 24, 23, 58), hour="23:59") is False
    assert not (auth.USERS_DIR / "daily_equity_last.json").exists()


# ---------------------------------------------------------------- F2.5 — haftalık denetim


def test_checklist_has_all_six_human_checks() -> None:
    """Ret/HALT/UNKNOWN/reconciliation/API değişikliği/anormal DD eksik olamaz."""
    assert set(weekly_audit.CHECKLIST) == {
        "reject_reasons", "halt_reasons", "unknown_count",
        "reconciliation_mismatch", "exchange_api_change", "abnormal_drawdown",
    }
    assert set(weekly_audit.CHECKLIST_LABELS) == set(weekly_audit.CHECKLIST)


def test_missing_audit_makes_go_gate_false() -> None:
    """İmza hiç yoksa GO kapalı (fail-closed) ve gerekçe var."""
    assert weekly_audit.status() is False
    ok, reason = weekly_audit.go_gate()
    assert ok is False
    assert reason and "denetim" in reason


def test_sign_makes_go_gate_true() -> None:
    """İnsan imzası altı maddeyi kapsıyorsa GO açılır."""
    row = weekly_audit.sign("denetci_ali", _full_checklist(), notes="incelendi")
    assert row["signed"] is True
    assert row["actor"] == "denetci_ali"
    assert weekly_audit.status() is True
    ok, reason = weekly_audit.go_gate()
    assert ok is True and "taze" in reason


def test_stale_audit_makes_go_gate_false() -> None:
    """8 gün önce imzalanan denetim bayattır — 7 günlük süre aşıldı."""
    old = date.today() - timedelta(days=8)
    state_store.append_jsonl(auth.USERS_DIR / "weekly_audit.jsonl", {
        "date": old.isoformat(), "at": f"{old.isoformat()}T09:00:00",
        "actor": "denetci", "signed": True, "results": _full_checklist(),
        "notes": "eski",
    })
    assert weekly_audit.status() is False
    ok, reason = weekly_audit.go_gate()
    assert ok is False and "gün" in reason


def test_audit_record_is_append_only() -> None:
    """Yeni imza eski satırı DEĞİŞTİRMEZ; sadece ekler."""
    weekly_audit.sign("ali", _full_checklist("OK"))
    path = auth.USERS_DIR / "weekly_audit.jsonl"
    before = path.read_text(encoding="utf-8")
    weekly_audit.sign("veli", _full_checklist("INC ELDEN"))
    after = path.read_text(encoding="utf-8")
    assert after.startswith(before)
    assert len(after.splitlines()) == 2
    assert json.loads(after.splitlines()[0])["actor"] == "ali"
    assert json.loads(after.splitlines()[1])["actor"] == "veli"


def test_sign_rejects_incomplete_checklist() -> None:
    """Eksik madde varsa imza reddedilir (fail-closed)."""
    with pytest.raises(ValueError, match="eksik denetim"):
        weekly_audit.sign("ali", {"reject_reasons": "OK"})


def test_no_secrets_in_records_or_module_sources() -> None:
    """Gizli değerler imza kaydına yazılmaz; modüller ağ/emir içermez."""
    secret = "sk-abcdef1234567890"
    weekly_audit.sign("ali", _full_checklist(f"not {secret}"),
                      notes=f"api_key={secret} tekrar {secret}")
    raw = (auth.USERS_DIR / "weekly_audit.jsonl").read_text(encoding="utf-8")
    assert secret not in raw
    assert "REDACTED" in raw
    for name in ("equity_report.py", "weekly_audit.py", "autonomous_scheduler.py"):
        source = (ROOT / "ui" / name).read_text(encoding="utf-8")
        for banned in ("requests", "urlopen", "socket", "send_order"):
            assert banned not in source, f"{name} yasaklı içerik: {banned}"


def test_report_exposes_gate_state_for_coordinator() -> None:
    """`report()` koordinatöre kararı bildirir, kendi başına verdict yazmaz."""
    empty = weekly_audit.report()
    assert empty["go"] is False and empty["signed"] is False
    assert set(empty["checklist"]) == set(weekly_audit.CHECKLIST)
    weekly_audit.sign("ali", _full_checklist())
    full = weekly_audit.report()
    assert full["go"] is True and full["fresh"] is True and full["record"]


# ------------------------------------------------- scheduler entegrasyonu


def test_scheduler_logs_reminder_and_never_signs(monkeypatch) -> None:
    """Haftalık görev status() çağırır, hatırlatma loglar, imza ATMAZ."""
    logs: list[str] = []
    monkeypatch.setattr(sched, "_due", lambda key, when: True)
    monkeypatch.setattr(sched.ops, "_log", logs.append)
    monkeypatch.setattr(weekly_audit, "status", lambda *a, **k: False)

    def no_sign(*args, **kwargs):
        pytest.fail("scheduler otomatik imza atmamalı")

    monkeypatch.setattr(weekly_audit, "sign", no_sign)
    assert sched.weekly_audit_due() is True
    assert any("HATIRLATMA" in line for line in logs)


def test_scheduler_silent_when_audit_fresh(monkeypatch) -> None:
    """Taze imza varsa hatırlatma basılmaz."""
    logs: list[str] = []
    monkeypatch.setattr(sched, "_due", lambda *a, **k: True)
    monkeypatch.setattr(sched.ops, "_log", logs.append)
    monkeypatch.setattr(weekly_audit, "status", lambda *a, **k: True)
    assert sched.weekly_audit_due() is False
    assert not any("HATIRLATMA" in line for line in logs)


def test_scheduler_respects_due_window(monkeypatch) -> None:
    """Görev vakti gelmediyse status() bile çağrılmaz."""
    called: list[object] = []
    monkeypatch.setattr(sched, "_due", lambda *a, **k: False)
    monkeypatch.setattr(weekly_audit, "status", lambda *a, **k: called.append(1) or True)
    monkeypatch.setattr(sched.ops, "_log", lambda msg: None)
    assert sched.weekly_audit_due() is False
    assert called == []

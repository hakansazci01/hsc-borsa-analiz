"""
KESİN-OLMALI-SİSTEM-TANIMI — Kapı 8 + Kapı 9 kabul testleri.

Tamamen çevrimdışı: emir YOK, ağ YOK, secret YOK. Tüm yazılan dosyalar
conftest sandbox'ındadır (``auth.USERS_DIR`` -> tmp_path).
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

import pytest

from ui import (
    auth,
    autonomous,
    equity_report,
    notify,
    state_store,
    summary_report,
    tr_journal,
    tr_monitor,
    tr_scalper,
)
from ui import autonomous_ops as ops

ROOT = Path(__file__).resolve().parent.parent

# conftest'in çevrimdışı `_send` taklidinden ÖNCE yakalanan gerçek gönderici;
# bildirim yükünün sanitizer'dan geçtiğini uçtan uca doğrulamak için kullanılır.
_REAL_SEND = ops._send

# --------------------------------------------------------------- Kapı 8 testleri


def test_equity_equals_cash_plus_mark_to_market() -> None:
    """Öz sermaye = nakit + qty * güncel fiyat (sadece bakiye değil)."""
    r = equity_report.daily_equity(
        1000.0,
        [{"symbol": "BTC_TRY", "qty": 0.5, "avg_entry": 100.0}],
        {"BTC_TRY": 120.0},
        [],
    )
    assert r["cash"] == 1000.0
    assert r["market_value"] == 60.0
    assert r["equity"] == 1060.0
    assert r["unrealized_pnl"] == 10.0
    assert r["open_position_count"] == 1
    assert r["valuation_unavailable"] is False


def test_open_loss_is_included_not_hidden() -> None:
    """Açık zarar öz sermayeden düşülür; bakiyede görünmediği için yok sayılmaz."""
    r = equity_report.daily_equity(
        1000.0,
        [{"symbol": "BTC_TRY", "qty": 1.0, "avg_entry": 100.0}],
        {"BTC_TRY": 80.0},
        [],
    )
    assert r["unrealized_pnl"] == -20.0
    assert r["equity"] == 1080.0        # 1000 nakit + 80 piyasa değeri
    assert r["total_net_pnl"] == -20.0  # açık zarar gizlenmedi
    assert r["valuation_unavailable"] is False


def test_missing_mark_price_is_flagged_and_uses_last_entry() -> None:
    """Fiyat gelmezse pozisyon sıfırlanmaz: giriş fiyatı + bayrak."""
    r = equity_report.daily_equity(
        1000.0,
        [{"symbol": "BTC_TRY", "qty": 1.0, "avg_entry": 100.0}],
        {},   # fiyat yok
        [],
    )
    assert r["valuation_unavailable"] is True
    assert r["unvalued_symbols"] == ["BTC_TRY"]
    assert r["market_value"] == 100.0    # sıfır değil
    assert r["equity"] == 1100.0
    assert r["unrealized_pnl"] == 0.0    # mark = entry

    # Ne fiyat ne maliyet bazı varsa sessizce 0 yazılmaz, açıkça işaretlenir.
    r2 = equity_report.daily_equity(
        1000.0, [{"symbol": "XYZ_TRY", "qty": 2.0}], {}, [],
    )
    assert r2["valuation_unavailable"] is True
    assert r2["missing_cost_basis"] == ["XYZ_TRY"]
    assert r2["market_value"] == 0.0


def test_realized_net_pnl_includes_commission() -> None:
    """Net alan zaten komisyonluysa çift düşüm yapılmaz; yoksa komisyon düşülür."""
    r = equity_report.daily_equity(
        500.0, [], {},
        [
            {"net_kar_zarar": 10.0, "komisyon": 1.5},   # 10 (çift düşüm YOK)
            {"gross_pnl": 20.0, "commission": 3.0},     # 20 - 3 = 17
        ],
    )
    assert r["realized_net_pnl"] == 27.0
    assert r["total_net_pnl"] == 27.0
    assert r["equity"] == 500.0


def test_max_drawdown_from_curve_and_trades() -> None:
    """Zirveden dibe maksimum düşüş TL olarak raporlanır."""
    explicit = equity_report.daily_equity(
        1000.0, [], {}, [], equity_curve=[1000, 1100, 900, 950],
    )
    assert explicit["max_drawdown"] == 200.0
    assert explicit["max_drawdown_pct"] == pytest.approx(200 / 1100 * 100, abs=1e-3)

    derived = equity_report.daily_equity(
        1000.0, [], {}, [{"net_kar_zarar": 100.0}, {"net_kar_zarar": -150.0}],
    )
    # başlangıç nakdi 1050 -> 1150 -> 1000 -> 1000; zirve 1150, dip 1000
    assert derived["max_drawdown"] == 150.0


def test_equity_report_helper_is_local_markdown() -> None:
    """`report()` yerel Markdown üretir; ağ/secret içermez."""
    data = equity_report.daily_equity(
        1000.0, [{"symbol": "BTC_TRY", "qty": 1.0, "avg_entry": 100.0}],
        {"BTC_TRY": 80.0}, [],
    )
    text = equity_report.report(data)
    assert "Gün sonu öz sermaye (Kapı 8)" in text
    assert "Öz sermaye" in text and "Maksimum düşüş" in text
    assert "-20.00" in text
    assert equity_report.to_markdown is equity_report.report


def test_equity_module_has_no_network_or_order_calls() -> None:
    """HARD RULES: modül saf hesaptır; emir/ağ/secret kodu yoktur."""
    src = (ROOT / "ui" / "equity_report.py").read_text(encoding="utf-8")
    for banned in ("requests", "socket", "urlopen", "send_order", "broker."):
        assert banned not in src, f"yasaklı çağrı: {banned}"


# --------------------------------------------------------------- Kapı 9 testleri


def test_weekly_metrics_keys_and_values() -> None:
    """Haftalık ölçüm: işlem/ret/net K/Z/komisyon/max DD anahtarları."""
    now = datetime(2026, 11, 24, 12, 0)
    trades = [
        {"tarih": "2026-11-23", "net_kar_zarar": 10.0, "komisyon": 1.0},
        {"tarih": "2026-11-20", "net_kar_zarar": -4.0, "komisyon": 0.5},
        {"tarih": "2026-11-01", "net_kar_zarar": 999.0, "komisyon": 9.0},  # eski
    ]
    rejects = [
        {"at": "2026-11-22T10:00:00", "event": "ORDER_REJECTED"},
        {"at": "2026-11-01T10:00:00", "event": "ORDER_REJECTED"},  # eski
    ]
    m = ops.weekly_metrics(trades=trades, rejects=rejects, now=now, days=7)

    for key in ("trades", "trade_count", "reject_count", "net_pnl",
                "total_commission", "max_drawdown", "fees", "win_rate",
                "best", "worst", "period_days"):
        assert key in m, f"eksik anahtar: {key}"
    assert m["trades"] == m["trade_count"] == 2
    assert m["reject_count"] == 1
    assert m["net_pnl"] == 6.0
    assert m["total_commission"] == m["fees"] == 1.5
    assert m["win_rate"] == 50.0
    assert m["max_drawdown"] == 4.0  # 0 -> 10 -> 6


def test_weekly_report_written_atomically_to_users(tmp_path) -> None:
    """Rapor auth.USERS_DIR/weekly_report.json'a atomik yazılır."""
    result = ops.weekly_report(notify=False)
    path = auth.USERS_DIR / "weekly_report.json"
    assert path.exists(), "haftalık rapor users/ altına yazılmadı"
    assert path.read_text(encoding="utf-8") == json.dumps(
        result, ensure_ascii=False, indent=2, default=str)
    assert path.parent == tmp_path / "isolated"

    stored = json.loads(path.read_text(encoding="utf-8"))
    for key in ("trades", "reject_count", "net_pnl", "total_commission",
                "max_drawdown"):
        assert key in stored
    # Geçici dosya artık kalmamalı (os.replace sonrası temizlik).
    assert not list(auth.USERS_DIR.glob(".weekly_report.json.*.tmp"))


def test_weekly_notification_payload_has_no_numbers(monkeypatch) -> None:
    """Bildirim status-only; K/Z/komisyon/DÖ viz sayıları dışa çıkmaz."""
    sent: list[str] = []
    delivered: list[str] = []

    def spy_send(title: str, msg: str, settings=None) -> bool:
        sent.append(f"{title}\n{msg}")
        return _REAL_SEND(title, msg, settings)

    monkeypatch.setattr(ops, "_send", spy_send)
    monkeypatch.setattr(
        notify, "send_notification",
        lambda text, settings=None: delivered.append(text) or [("ntfy", True, "ok")],
    )
    monkeypatch.setattr(
        ops, "_runtime_settings",
        lambda settings=None: {"alerts": {"ntfy_enabled": True}},
    )
    ops.weekly_report()

    assert sent and delivered, "bildirim kanalı hiç çağrılmadı"
    for payload in sent + delivered:
        assert not re.search(r"\d", payload), f"bildirimde sayı: {payload!r}"
        assert "HAFTALIK RAPOR HAZIR" in payload


def test_weekly_audit_payload_is_masked(monkeypatch) -> None:
    """Denetim kaydı append-only ve maskeli; tutarlar ham yazılmaz."""
    pnl, commission = -918273.45, 65432.10
    monkeypatch.setattr(ops, "weekly_metrics", lambda: {
        "period_days": 7, "trades": 3, "trade_count": 3, "reject_count": 2,
        "net_pnl": pnl, "total_commission": commission, "max_drawdown": 777.0,
    })
    ops.weekly_report(notify=False)

    audit_path = auth.USERS_DIR / state_store.AUDIT_FILE
    rows = [json.loads(line) for line in audit_path.read_text(encoding="utf-8").splitlines()
            if line.strip() and '"WEEKLY_REPORT"' in line]
    row = rows[-1]
    assert row["event"] == "WEEKLY_REPORT"
    assert row["payload"]["net_pnl"] == state_store.REDACTED
    assert row["payload"]["total_commission"] == state_store.REDACTED
    assert row["payload"]["max_drawdown"] == state_store.REDACTED
    raw = audit_path.read_text(encoding="utf-8")
    assert str(pnl) not in raw and str(commission) not in raw


# ------------------------------------------------- summary_report entegrasyonu


def test_summary_report_equity_section_uses_equity_report(monkeypatch) -> None:
    """summary_report, öz sermaye bölümünü equity_report ile üretir."""
    seen: list[dict] = []

    def spy(data: dict) -> str:
        seen.append(data)
        return "### Gün sonu öz sermaye (Kapı 8)\nÖZET"

    monkeypatch.setattr(equity_report, "report", spy)
    payload = {"equity": {"cash": 100.0, "equity": 120.0}}
    text = summary_report.equity_section(payload)
    assert seen == [payload["equity"]]
    assert "Kapı 8" in text
    assert summary_report.equity_section({}) == ""   # veri yoksa bölüm yok


def test_summary_report_build_adds_equity_when_data_available(monkeypatch) -> None:
    """Açık pozisyon verisi varsa build() Kapı 8 alanlarını ekler; API uyumlu."""
    monkeypatch.setattr(autonomous, "_load", dict)
    monkeypatch.setattr(autonomous, "accuracy", lambda state: {"rate": None, "n": 0})
    monkeypatch.setattr(tr_journal, "recent", lambda limit=500: [])
    monkeypatch.setattr(
        tr_monitor, "summary",
        lambda: {"trades": 0, "net_pnl": 0.0, "fees": 0.0},
    )
    live = {
        "position": {"symbol": "BTC_TRY", "qty": 1.0, "entry": 100.0, "price": 90.0},
        "history": [],
    }
    monkeypatch.setattr(tr_monitor, "live_metrics", lambda: live)
    monkeypatch.setattr(tr_scalper, "available_try", lambda: 1000.0)

    r = summary_report.build()
    assert r["equity"]["equity"] == 1090.0
    assert r["equity"]["unrealized_pnl"] == -10.0
    assert "Gün sonu öz sermaye (Kapı 8)" in summary_report.to_markdown(r)
    # Eski anahtarlar korundu.
    for key in ("decisions", "trades", "net_pnl", "fees", "balance", "position"):
        assert key in r

"""14 günlük kayan paper raporu — TAMAMEN ÇEVRİMDIŞI, gerçek defterden.

HARD RULES: gerçek emir yok, ağ/borsa çağrısı yok, uydurma işlem yok.
Tüm defterler tmp_path altında; ``ui.paper_forward.LEDGER_PATH`` monkeypatch
ile izole edilir. Sentetik satırlar yalnızca test kanıtıdır; sistemin bugünkü
durumu hâlâ NO-GO'dur.
"""

from __future__ import annotations

import ast
import importlib
import json
from pathlib import Path

import pytest

NOW = "2026-11-24T18:00:00"
ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def ledger(tmp_path, monkeypatch):
    """Paper-forward defterini bu testin geçici dizinine bağla."""
    from ui import paper_forward as pf

    path = tmp_path / "paper_forward.jsonl"
    monkeypatch.setattr(pf, "LEDGER_PATH", path)
    return path


def _write(ledger, rows) -> None:
    """Gerçek defter şemasında satırlar yaz (yalnızca test izolasyonunda)."""
    lines = []
    for i, spec in enumerate(rows):
        net = spec.get("net_pnl", 0.0)
        record = {
            "trade_id": spec.get("trade_id", f"t-{i}"),
            "at": spec.get("at", NOW),
            "status": spec.get("status", "completed"),
            "symbol": spec.get("symbol", "BTC_TRY"),
            "reason": spec.get("reason", "test"),
            "net_pnl_pct": spec.get("net_pnl_pct", net),
            "net_pnl": net,
            "commission": spec.get("commission", 0.0),
            "basis": "net_of_costs",
            "costs_included": ["commission", "spread", "slippage"],
        }
        for key in ("regime", "market_regime", "rule_adherence",
                    "adherence", "kural_uyumu"):
            if key in spec:
                record[key] = spec[key]
        lines.append(json.dumps(record, ensure_ascii=False))
    ledger.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")


def _run(days: int = 14, now: str = NOW) -> dict:
    from ui import paper_report

    return paper_report.report(days=days, now=now)


# ------------------------------------------------------------------ temel davranış

def test_empty_ledger_returns_zeros_and_no_go(ledger) -> None:
    """Defter yok → sıfırlar + NO-GO, istisna yok."""
    assert not ledger.exists()
    rep = _run()
    assert rep["completed_trades"] == 0
    assert rep["totals"] == {
        "trades": 0, "net_pnl": 0.0, "commission": 0.0, "wins": 0, "losses": 0,
    }
    assert len(rep["daily"]) == 14
    assert all(row["trades"] == 0 and row["net_pnl"] == 0.0
               for row in rep["daily"])
    assert rep["wilson_lower"] == 0.0
    assert rep["verdict"]["go"] is False
    for code in ("paper_trades_lt_30", "paper_net_nonpositive",
                 "regime_coverage_insufficient", "rule_adherence_unmeasured"):
        assert code in rep["verdict"]["reason_codes"]
    assert "outlier_dominated" not in rep["verdict"]["reason_codes"]


def test_29_completed_trades_are_no_go(ledger) -> None:
    """29 işlem → eşik altı; net pozitif olsa bile GO yok."""
    _write(ledger, [{"net_pnl": 1.0} for _ in range(29)])
    rep = _run()
    assert rep["completed_trades"] == 29
    assert "paper_trades_lt_30" in rep["verdict"]["reason_codes"]
    assert rep["verdict"]["go"] is False


def test_net_negative_and_zero_are_no_go(ledger) -> None:
    """30 işlem olsa bile net ≤ 0 → NO-GO (sıfır da pozitif değildir)."""
    _write(ledger, [{"net_pnl": -0.5} for _ in range(30)])
    rep = _run()
    assert rep["completed_trades"] == 30
    assert rep["totals"]["net_pnl"] == pytest.approx(-15.0)
    assert "paper_net_nonpositive" in rep["verdict"]["reason_codes"]
    assert rep["verdict"]["go"] is False

    _write(ledger, [{"net_pnl": 0.0} for _ in range(30)])
    zero = _run()
    assert zero["totals"]["net_pnl"] == 0.0
    assert "paper_net_nonpositive" in zero["verdict"]["reason_codes"]


# ------------------------------------------------------------------ rejim / uyum

def test_missing_regime_data_fails_closed(ledger) -> None:
    """Rejim alanı yoksa kapsama VARSAYILMAZ — fail-closed."""
    _write(ledger, [{"net_pnl": 1.0, "adherence": 1.0} for _ in range(30)])
    rep = _run()
    assert rep["regime_count"] == 0
    assert rep["regimes"] == []
    assert "regime_coverage_insufficient" in rep["verdict"]["reason_codes"]
    assert rep["verdict"]["go"] is False

    # Placeholder değer de "kayıtlı rejim" sayılmaz.
    _write(ledger, [{"net_pnl": 1.0, "regime": "unknown"} for _ in range(30)])
    assert _run()["regime_count"] == 0


def test_two_distinct_regimes_required(ledger) -> None:
    """İki farklı rejim kapsamayı sağlar; tek rejim sağlamaz."""
    rows = [
        {"net_pnl": 1.0, "regime": "bull" if i % 2 else "bear",
         "adherence": 1.0}
        for i in range(30)
    ]
    _write(ledger, rows)
    rep = _run()
    assert rep["regime_count"] == 2
    assert sorted(rep["regimes"]) == ["bear", "bull"]
    assert "regime_coverage_insufficient" not in rep["verdict"]["reason_codes"]

    _write(ledger, [{"net_pnl": 1.0, "regime": "bull"} for _ in range(30)])
    assert "regime_coverage_insufficient" in _run()["verdict"]["reason_codes"]


def test_rule_adherence_unmeasured_never_claims_adherence(ledger) -> None:
    """Uyum alanı yoksa yüzde uydurulmaz; kısmi ölçüm de yetmez."""
    _write(ledger, [
        {"net_pnl": 1.0, "regime": "bull" if i % 2 else "bear"}
        for i in range(30)
    ])
    rep = _run()
    assert rep["rule_adherence"] is None
    assert rep["rule_adherence_measured"] is False
    assert "rule_adherence_unmeasured" in rep["verdict"]["reason_codes"]
    assert "Kural uyumu | ölçülmedi" in _markdown(rep)
    assert "90" not in _markdown(rep)

    rows = [
        {"net_pnl": 1.0, "regime": "bull" if i % 2 else "bear"}
        for i in range(30)
    ]
    rows[0]["adherence"] = 1.0
    _write(ledger, rows)
    assert _run()["rule_adherence_measured"] is False


def _markdown(rep: dict) -> str:
    from ui import paper_report

    return paper_report.to_markdown(rep)


# ------------------------------------------------------------------ istatistikler

def test_outlier_dominated_when_single_trade_exceeds_profit_share(ledger) -> None:
    """Tek işlem toplam kârın %30'undan fazlasını yapıyorsa bayrak kalkar."""
    rows = [{"net_pnl": 30.0, "regime": "bull", "adherence": 1.0}]
    rows += [{"net_pnl": 1.0, "regime": "bear", "adherence": 1.0}
             for _ in range(29)]
    _write(ledger, rows)
    rep = _run()
    assert rep["outlier_share_pct"] > 30.0
    assert "outlier_dominated" in rep["verdict"]["reason_codes"]
    assert rep["verdict"]["go"] is False

    # Eşit dağılmış kârda tetiklenmez.
    _write(ledger, [
        {"net_pnl": 1.0, "regime": "bull" if i % 2 else "bear",
         "adherence": 1.0}
        for i in range(30)
    ])
    assert "outlier_dominated" not in _run()["verdict"]["reason_codes"]


def test_wilson_lower_bound_and_risk_metrics_are_used(ledger) -> None:
    """Wilson alt sınırı, max DD ve zarar serisi gerçek net seriden gelir."""
    from ui import paper_forward as pf

    _write(ledger, [
        {"net_pnl": 1.0 if i < 24 else -0.5,
         "net_pnl_pct": 0.01 if i < 24 else -0.005}
        for i in range(30)
    ])
    rep = _run()
    assert rep["totals"]["wins"] == 24
    assert rep["totals"]["losses"] == 6
    assert rep["wilson_lower"] == pf.wilson_lower(24, 30)
    assert 0 < rep["wilson_lower"] < rep["win_rate_pct"] / 100.0
    assert rep["max_drawdown"] == pytest.approx(3.0)
    assert rep["longest_loss_streak"] == 6


def test_no_fabricated_data_totals_come_only_from_ledger(ledger) -> None:
    """Toplamlar yalnızca defter satırlarından türetilir; rapor yazmaz."""
    _write(ledger, [
        {"net_pnl": 2.0, "net_pnl_pct": 0.2, "commission": 0.5},
        {"net_pnl": -1.0, "net_pnl_pct": -0.1, "commission": 0.25},
        {"net_pnl": 0.5, "net_pnl_pct": 0.05, "commission": 0.1},
    ])
    rep = _run()
    assert rep["completed_trades"] == 3
    assert rep["totals"]["net_pnl"] == pytest.approx(1.5)
    assert rep["totals"]["commission"] == pytest.approx(0.85)
    assert rep["daily"][-1]["trades"] == 3
    assert rep["daily"][-1]["net_pnl"] == pytest.approx(1.5)
    assert rep["daily"][0]["trades"] == 0
    assert ledger.read_text(encoding="utf-8").count("\n") == 3

    src = (ROOT / "ui" / "paper_report.py").read_text(encoding="utf-8")
    assert "from ui import paper_forward as pf" in src
    assert "record_trade(" not in src
    assert "90" not in src


def test_rolling_window_excludes_old_and_future_trades(ledger) -> None:
    """14 günlük kayan pencere dışındaki kayıtlar kanıt sayılmaz."""
    _write(ledger, [
        {"net_pnl": 5.0, "at": "2026-11-24T09:00:00"},
        {"net_pnl": 5.0, "at": "2026-11-11T09:00:00"},
        {"net_pnl": 99.0, "at": "2026-11-10T09:00:00"},
        {"net_pnl": 99.0, "at": "2026-11-25T09:00:00"},
    ])
    rep = _run()
    assert rep["window"] == {"start": "2026-11-11", "end": "2026-11-24"}
    assert rep["completed_trades"] == 2
    assert rep["totals"]["net_pnl"] == 10.0


def test_corrupt_and_pending_records_are_not_fabricated(ledger) -> None:
    """Bozuk satır ve tamamlanmamış işlem kanıt şişirmez."""
    _write(ledger, [{"net_pnl": 1.0}])
    with ledger.open("a", encoding="utf-8") as fh:
        fh.write("{BOZUK JSON\n")
        fh.write(json.dumps({
            "trade_id": "pending", "status": "pending", "net_pnl": 50.0,
            "net_pnl_pct": 1.0, "commission": 0.0, "at": NOW,
        }) + "\n")
    rep = _run()
    assert rep["corrupt_lines"] == 1
    assert rep["completed_trades"] == 1
    assert rep["totals"]["net_pnl"] == 1.0


def test_unreadable_timestamp_does_not_raise_and_is_not_counted(ledger) -> None:
    """Okunamayan zaman damgası istisna değil, hariç tutulma üretir."""
    _write(ledger, [
        {"net_pnl": 1.0, "at": "NOT-A-DATE"},
        {"net_pnl": 1.0, "at": NOW},
    ])
    rep = _run()
    assert rep["completed_trades"] == 1
    assert rep["totals"]["net_pnl"] == 1.0


# ------------------------------------------------------------------ karar / çıktı

def test_complete_evidence_can_reach_go_and_verdict_has_no_reasons(ledger) -> None:
    """Tüm kriterler gerçekten kayıtlıysa GO; hiçbir gerekçe kalmaz."""
    rows = []
    for i in range(30):
        rows.append({
            "net_pnl": 1.0 if i < 24 else -0.25,
            "net_pnl_pct": 0.01 if i < 24 else -0.0025,
            "commission": 0.05,
            "regime": "bull" if i % 2 else "bear",
            "rule_adherence": 1.0,
        })
    _write(ledger, rows)
    rep = _run()
    assert rep["verdict"]["go"] is True, rep["verdict"]["reasons"]
    assert rep["verdict"]["reason_codes"] == []
    assert rep["verdict"]["reasons"] == []
    assert rep["rule_adherence_measured"] is True
    md = _markdown(rep)
    assert "## Karar: GO" in md
    assert "Başarısız kriterler" not in md


def test_markdown_contains_zeros_and_verdict_reasons(ledger) -> None:
    """Boş defter Markdown'da sıfırları ve tüm NO-GO gerekçelerini gösterir."""
    md = _markdown(_run())
    assert "| 2026-11-11 | 0 | +0.00 | 0.00 | 0 | 0 |" in md
    assert "| Tamamlanan işlem | 0 |" in md
    assert "| Net Kar/Zarar | +0.00 |" in md
    assert "NO-GO" in md
    assert "Başarısız kriterler" in md
    for code in ("paper_trades_lt_30", "paper_net_nonpositive",
                 "regime_coverage_insufficient", "rule_adherence_unmeasured"):
        assert code in md


# ------------------------------------------------------------------ güvenlik / sayfa

def test_page_module_imports_offline(ledger) -> None:
    """Sayfa modülü çevrimdışı hatasız import edilir, render sunar."""
    module = importlib.import_module("app_pages.paper_raporu")
    assert callable(module.render)
    src = (ROOT / "app_pages" / "paper_raporu.py").read_text(encoding="utf-8")
    assert "paper_report.report(days=14)" in src
    assert "render()" in src
    assert "NO-GO" in src
    assert "paper_report.to_markdown(data)" in src


def test_no_network_or_order_calls_in_new_files(ledger) -> None:
    """Yeni modüller ağ/emir/broker import etmez, emir çağrısı yapmaz."""
    forbidden_imports = {
        "requests", "urllib", "socket", "aiohttp", "websocket",
        "http", "httpx", "order_gate", "broker", "binance",
    }
    forbidden_calls = {
        "urlopen", "place_order", "send_order", "create_order",
        "submit_order", "withdraw", "transfer_funds",
    }
    for rel in ("ui/paper_report.py", "app_pages/paper_raporu.py"):
        src = (ROOT / rel).read_text(encoding="utf-8")
        imported: set[str] = set()
        called: set[str] = set()
        for node in ast.walk(ast.parse(src)):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
            elif isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    called.add(node.func.id)
                elif isinstance(node.func, ast.Attribute):
                    called.add(node.func.attr)
        assert not (imported & forbidden_imports), (rel, sorted(imported & forbidden_imports))
        assert not (called & forbidden_calls), (rel, sorted(called & forbidden_calls))
        assert "open/v1/orders" not in src

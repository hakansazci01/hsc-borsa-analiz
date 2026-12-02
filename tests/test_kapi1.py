"""Kapı 1 — Edge kanıtı zorunluluğu (TAMAMEN ÇEVRİMDIŞI, paper-only).

HARD RULES: gerçek emir yok, ağ/borsa çağrısı yok, gizli değer yok.
Tüm defterler tmp_path altında; ``ui.paper_forward.LEDGER_PATH`` monkeypatch
ile izole edilir. Sentetik işlemler yalnızca test kanıtıdır, üretim kanıtı
DEĞİLDİR; sistemin bugünkü durumu hâlâ NO-GO'dur.
"""

from __future__ import annotations

import ast
import importlib
import inspect
import json

import pytest

GOOD_BACKTEST = {
    "dsr": 0.97,
    "pbo": 0.05,
    "oos_expectancy": 0.35,
    "trades": 45,
    "max_drawdown_pct": 12.0,
}


@pytest.fixture
def ledger(tmp_path, monkeypatch):
    """Paper-forward defterini bu testin geçici dizinine bağla."""
    from ui import paper_forward as pf

    path = tmp_path / "paper_forward.jsonl"
    monkeypatch.setattr(pf, "LEDGER_PATH", path)
    return path


def _seed(ledger, n: int, net_pct: float = 0.30, net: float = 0.30,
          commission: float = 0.05, prefix: str = "syn") -> None:
    """Sentetik TAMAMLANMIŞ paper işlemleri (yalnızca test izolasyonunda)."""
    from ui import paper_forward as pf

    for i in range(n):
        pf.record_trade(net_pct, net, commission, "grid cycle", "BTC_TRY",
                        trade_id=f"{prefix}-{i}")


# ------------------------------------------------------------------ temel kapılar

def test_empty_paper_ledger_is_no_go(ledger) -> None:
    """Defter yok → paper NO-GO ve backtest mükemmel olsa bile verdict NO-GO."""
    from ui import paper_forward as pf
    from ui import trial_ledger as tl

    assert not ledger.exists(), "import sırasında defter oluşturulmamalı"
    ready = pf.edge_ready()
    assert ready["go"] is False
    assert "paper_ledger_missing" in ready["reason_codes"]
    assert ready["stats"]["completed_trades"] == 0

    verdict = tl.compute_verdict(GOOD_BACKTEST)
    assert verdict["go"] is False
    assert verdict["paper_go"] is False
    assert "paper_ledger_missing" in verdict["paper_reason_codes"]
    assert "paper_ledger_missing" in verdict["failed_criteria"]


def test_29_completed_trades_are_no_go(ledger) -> None:
    """29 işlem → eşik altı; net pozitif olsa bile GO yok."""
    from ui import paper_forward as pf
    from ui import trial_ledger as tl

    _seed(ledger, 29)
    ready = pf.edge_ready()
    assert ready["stats"]["completed_trades"] == 29
    assert ready["go"] is False
    assert "paper_trades_lt_30" in ready["reason_codes"]
    assert tl.compute_verdict(GOOD_BACKTEST)["go"] is False


def test_30_trades_with_nonpositive_net_are_no_go(ledger) -> None:
    """30 işlem ama net ≤ 0 → GO yok (brüt kazanma oranı yetmez)."""
    from ui import paper_forward as pf
    from ui import trial_ledger as tl

    _seed(ledger, 30, net_pct=-0.20, net=-0.20, prefix="neg")
    ready = pf.edge_ready()
    assert ready["stats"]["completed_trades"] == 30
    assert ready["go"] is False
    assert "paper_net_nonpositive" in ready["reason_codes"]
    verdict = tl.compute_verdict(GOOD_BACKTEST)
    assert verdict["go"] is False
    assert "paper_net_nonpositive" in verdict["failed_criteria"]

    # Tam sıfır net de pozitif değildir.
    ledger.unlink()
    _seed(ledger, 30, net_pct=0.0, net=0.0, prefix="zero")
    assert "paper_net_nonpositive" in pf.edge_ready()["reason_codes"]


def test_backtest_dsr_pbo_failure_blocks_go_even_with_good_paper(ledger) -> None:
    """Paper kanıtı geçse bile DSR/PBO RED ise GO yok (iki kapı birden)."""
    from ui import trial_ledger as tl

    _seed(ledger, 30)
    assert tl.compute_verdict(GOOD_BACKTEST)["paper_go"] is True

    bad = {**GOOD_BACKTEST, "dsr": 0.10, "pbo": 0.55}
    verdict = tl.compute_verdict(bad)
    assert verdict["go"] is False
    assert verdict["paper_go"] is True, "paper kanıtı doğru raporlanmalı"
    assert any("DSR" in c for c in verdict["failed_criteria"])
    assert any("PBO" in c for c in verdict["failed_criteria"])


def test_verdict_cannot_be_overridden_and_both_gates_required(ledger, tmp_path, monkeypatch) -> None:
    """extra ile override YOK; GO yalnızca İKİ kapı da geçerse mümkün."""
    from ui import trial_ledger as tl

    out = tmp_path / "edge_verdict.json"

    # 1) Paper kanıtı yokken go=True / paper_go=True injection RED.
    with pytest.raises(ValueError, match="korumalı alan"):
        tl.write_edge_verdict(GOOD_BACKTEST, path=out, go=True, paper_go=True)

    # 2) Kaçak alan eklemek kararı etkilemez — hâlâ NO-GO.
    v = tl.write_edge_verdict(GOOD_BACKTEST, path=out, serbest_not="deneme")
    assert v["go"] is False and v["serbest_not"] == "deneme"
    assert v["paper_go"] is False
    assert tl.read_edge_verdict(path=out)["go"] is False

    # 3) Sentetik paper kanıtı + imzalı haftalık denetim eklenince (VE backtest
    #    geçince) GO üretilebilir — yalnızca tmp_path içindeki test kanıtıdır.
    from ui import weekly_audit

    monkeypatch.setattr(weekly_audit, "go_gate", lambda: (True, "test"))
    monkeypatch.setattr(weekly_audit, "status", lambda: True)
    _seed(ledger, 30)
    v = tl.write_edge_verdict(GOOD_BACKTEST, path=out)
    assert v["go"] is True and v["paper_go"] is True
    assert tl.read_edge_verdict(path=out)["go"] is True
    with pytest.raises(ValueError):
        tl.write_edge_verdict({}, path=out, go=True)


def test_corrupt_ledger_fails_closed(ledger) -> None:
    """Bozuk satır varsa kanıt sayılmaz; GO üretilmez."""
    from ui import paper_forward as pf
    from ui import trial_ledger as tl

    valid = {
        "trade_id": "ok-1", "status": "completed", "net_pnl_pct": 0.3,
        "net_pnl": 0.3, "commission": 0.05,
    }
    ledger.write_text("{BOZUK JSON\n" + json.dumps(valid) + "\n", encoding="utf-8")

    ready = pf.edge_ready()
    assert ready["go"] is False
    assert "paper_ledger_corrupt" in ready["reason_codes"]
    assert ready["stats"]["corrupt_lines"] == 1
    # Geçerli satır sayılsa bile (30 olsa) bozuk defter NO-GO kalır.
    verdict = tl.compute_verdict(GOOD_BACKTEST)
    assert verdict["go"] is False
    assert "paper_ledger_corrupt" in verdict["failed_criteria"]


def test_wilson_lower_bound_is_used(ledger) -> None:
    """Win rate Wilson alt sınırıyla birlikte raporlanır (nokta tahmin ≠ kanıt)."""
    from ui import paper_forward as pf

    for i in range(30):
        win = i < 24
        pf.record_trade(0.30 if win else -0.20, 0.30 if win else -0.20,
                        0.05, "grid", "BTC_TRY", trade_id=f"w-{i}")

    s = pf.stats()
    assert s["completed_trades"] == 30
    assert s["wins"] == 24 and s["losses"] == 6
    assert s["win_rate_pct"] == 80.0
    assert 0 < s["wilson_lower_pct"] < s["win_rate_pct"]
    assert s["wilson_lower"] < s["win_rate"]
    assert pf.wilson_lower(0, 5) == 0.0  # küçük örnekte alt sınır 0


def test_all_records_are_net_of_costs(ledger) -> None:
    """Kayıtlar komisyon+spread+kayma SONRASI net değerlerden hesaplanır."""
    from ui import paper_forward as pf

    pf.record_trade(-0.20, -0.20, 0.05, "stop", "BTC_TRY", trade_id="net-1")
    pf.record_trade(0.30, 0.30, 0.05, "target", "BTC_TRY", trade_id="net-2")

    rows = [json.loads(x) for x in ledger.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(rows) == 2
    for row in rows:
        assert row["basis"] == "net_of_costs"
        assert {"commission", "spread", "slippage"} <= set(row["costs_included"])
        assert row["status"] == "completed"
        assert "net_pnl" in row and "net_pnl_pct" in row

    s = pf.stats()
    assert s["net_total"] == 0.10          # -0.20 + 0.30, komisyon TEKRAR düşülmedi
    assert s["net_expectancy"] == 0.05
    assert s["commissions"] == 0.10        # ayrı raporlanır, net'e karışmaz


def test_drawdown_and_loss_streak_use_net_values(ledger) -> None:
    """Max DD ve en uzun zarar serisi net getirilerden türetilir."""
    from ui import paper_forward as pf

    series = [1.0, 2.0, -3.0, -1.0, 2.0, -0.5]
    for i, value in enumerate(series):
        pf.record_trade(value, value, 0.01, "grid", "BTC_TRY", trade_id=f"dd-{i}")

    s = pf.stats()
    # sermaye: 1, 3, 0, -1, 1, 0.5 → zirve 3.0'dan dip -1.0'a düşüş = 4.0
    assert s["max_drawdown"] == 4.0
    assert s["max_drawdown_pct"] == 4.0
    assert s["longest_loss_streak"] == 2
    assert s["net_total"] == 0.5


# ------------------------------------------------------------------ güvenlik

def test_paper_forward_has_no_orders_no_network_and_no_import_writes(ledger) -> None:
    """Modül emir/ağ import etmez; import sırasında defter oluşturmaz."""
    from ui import paper_forward as pf

    source = inspect.getsource(pf)
    # Docstring'de yasaklı kelimeler GEÇEBİLİR; önemli olan IMPORT edilmemesi.
    imported: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imported.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    forbidden = {"requests", "urllib", "socket", "aiohttp", "websocket",
                 "order_gate", "broker", "binance", "http", "httpx"}
    assert not (imported & forbidden), f"yasaklı import: {sorted(imported & forbidden)}"

    assert not ledger.exists()
    importlib.reload(pf)  # import yan etkisi testi — reload sonrası da dosya yok
    assert not ledger.exists()


def test_nonfinite_and_duplicate_records_are_rejected(ledger) -> None:
    """NaN/Inf ve tekrar eden trade_id kanıtı bozamaz."""
    from ui import paper_forward as pf

    with pytest.raises(ValueError):
        pf.record_trade(float("nan"), 1.0, 0.1, "bad", "BTC_TRY")
    with pytest.raises(ValueError):
        pf.record_trade(1.0, float("inf"), 0.1, "bad", "BTC_TRY")
    with pytest.raises(ValueError):
        pf.record_trade(1.0, 1.0, -0.5, "bad", "BTC_TRY")

    first = pf.record_trade(0.3, 0.3, 0.05, "grid", "BTC_TRY", trade_id="dup-1")
    second = pf.record_trade(0.3, 0.3, 0.05, "grid", "BTC_TRY", trade_id="dup-1")
    assert second.get("duplicate") is True and second["trade_id"] == first["trade_id"]
    assert len(ledger.read_text(encoding="utf-8").splitlines()) == 1

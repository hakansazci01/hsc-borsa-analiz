"""Gece strateji taraması — yalnızca ONERI, config/emir yok."""

from __future__ import annotations

import json

from ui import nightly_strategy_scan as ns


def test_run_nightly_en_iyi_alfayi_bulur(tmp_path, monkeypatch):
    script = tmp_path / "scan.py"
    script.write_text("def main():\n    pass\n", encoding="utf-8")
    report = tmp_path / "strategy_research.json"
    report.write_text(json.dumps({
        "tarih": "2026-12-09T03:30:00",
        "verdict": "ONERI",
        "live_allowed": False,
        "sonuclar": {
            "BTCUSDT": {
                "benchmark_bh_oos_pct": -21.784,
                "split": {
                    "rsi2_rev": {
                        "oos_net_pct": 9.181,
                        "oos_excess_vs_bh_pct": 30.965,
                    },
                    "ema_trend": {
                        "oos_net_pct": -2.973,
                        "oos_excess_vs_bh_pct": 18.811,
                    },
                },
            },
        },
    }), encoding="utf-8")
    monkeypatch.setattr(ns, "SCRIPTS", {"tarama": script})
    monkeypatch.setattr(ns, "REPORT", report)
    monkeypatch.setattr(ns, "MAKER_REPORT", tmp_path / "maker.json")
    monkeypatch.setattr(ns, "VARIANT_REPORT", tmp_path / "variant.json")
    monkeypatch.setattr(ns, "DCA_REPORT", tmp_path / "dca.json")
    out = ns.run_nightly()
    assert out["ok"] is True
    assert out["verdict"] == "ONERI" and out["live_allowed"] is False
    assert out["en_iyi_alfa"]["strategy"] == "rsi2_rev"
    assert out["en_iyi_alfa"]["excess_vs_bh_pct"] == 30.965


def test_scheduler_gecis_var():
    src = (ns.ROOT / "ui" / "autonomous_scheduler.py").read_text(encoding="utf-8")
    assert "strateji_tarama" in src and "03:30" in src
    assert "nightly_strategy_scan" in src


def test_bir_betik_patlarsa_digerleri_devam_eder(tmp_path, monkeypatch):
    iyi = tmp_path / "iyi.py"
    iyi.write_text("def main():\n    pass\n", encoding="utf-8")
    kotu = tmp_path / "kotu.py"
    kotu.write_text("def main():\n    raise RuntimeError('boom')\n", encoding="utf-8")
    monkeypatch.setattr(ns, "SCRIPTS", {"kotu": kotu, "iyi": iyi,
                                       "yok": tmp_path / "yok.py"})
    for ad in ("REPORT", "MAKER_REPORT", "VARIANT_REPORT", "DCA_REPORT",
               "BOOTSTRAP_REPORT"):
        monkeypatch.setattr(ns, ad, tmp_path / f"{ad}.json")
    out = ns.run_nightly()
    kosular = {k["ad"]: k for k in out["kosular"]}
    assert kosular["iyi"]["ok"] is True
    assert kosular["kotu"]["ok"] is False and kosular["kotu"]["error"] == "RuntimeError"
    assert kosular["yok"]["error"] == "betik_yok"
    assert out["ok"] is False and out["live_allowed"] is False
    assert out["verdict"] == "ONERI"

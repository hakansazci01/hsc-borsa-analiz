# -*- coding: utf-8 -*-
"""::DEV225 — altın/gümüş kağıt çalışması; emir YOK, maliyet bilinmiyor."""
from __future__ import annotations

import random

from ui import kiymetli_maden as km, order_gate


def _seri(n: int = 600) -> dict[str, list[float]]:
    rnd = random.Random(3)
    out: dict[str, list[float]] = {}
    for ad, base in (("ALTIN", 2000.0), ("GUMUS", 25.0)):
        p = [base]
        r = 0.0
        for _ in range(n - 1):
            r = 0.4 * r + rnd.gauss(0, 0.005)
            p.append(p[-1] * (1 + r))
        out[ad] = p
    return out


def test_fetch_fails_closed():
    assert isinstance(km.fetch("YOK_BOYLE_BIR_SEMBOL"), list)


def test_evaluate_structure_and_never_goes(monkeypatch):
    monkeypatch.setattr(order_gate, "status",
                        lambda: {"paper_only": True, "live_allowed": False,
                                 "verdict": "NO-GO"})
    r = km.evaluate(_seri(), cost_pct=0.6)
    assert r["ran"] is True and r["verdict"] == "NO-GO"
    assert r["go"] is False and r["live_allowed"] is False
    assert "dsr" in r and "pbo" in r


def test_refuses_when_gate_open(monkeypatch):
    monkeypatch.setattr(order_gate, "status",
                        lambda: {"paper_only": False, "live_allowed": True})
    assert km.evaluate(_seri())["ran"] is False


def test_missing_data_fails_closed(monkeypatch):
    monkeypatch.setattr(order_gate, "status",
                        lambda: {"paper_only": True, "live_allowed": False})
    assert km.evaluate({"ALTIN": [1.0] * 50})["ran"] is False

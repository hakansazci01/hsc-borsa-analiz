# -*- coding: utf-8 -*-
"""::DEV222 — keepalive arayüzü de izler; launcher+worker çifti korunur."""
from __future__ import annotations

from pathlib import Path

from ui import order_gate

ROOT = Path(__file__).resolve().parent.parent
KEEPALIVE = ROOT / "users" / "keepalive.ps1"


def test_keepalive_monitors_streamlit():
    text = KEEPALIVE.read_text(encoding="utf-8-sig")
    assert "_stcore/health" in text
    assert "launch_app.py" in text
    assert "RESTART streamlit" in text
    for mod in ("ui.watchdog_runner", "ui.tr_runner",
                "ui.autonomous_scheduler", "ui.autonomous",
                "ui.olasilik_motor"):
        assert mod in text


def test_keepalive_does_not_kill_real_workers():
    # .venv launcher + global worker çifti bu sistemde normal; global
    # süreçleri "temizleme" gerçek işçileri durdururdu.
    text = KEEPALIVE.read_text(encoding="utf-8-sig")
    assert "CLEAN stale global" not in text
    assert "Stop-Process" not in text


def test_gate_unchanged():
    gate = order_gate.status()
    assert gate["paper_only"] is True
    assert gate["live_allowed"] is False
    assert gate["verdict"] == "NO-GO"

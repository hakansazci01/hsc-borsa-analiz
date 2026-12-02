"""MFE/MAE testleri — canlı YOK."""

from __future__ import annotations

from ui import mfe_mae as mm


def test_excursion_long_short():
    h = [100, 110, 90, 105]
    l = [95, 100, 85, 100]
    long_r = mm.excursion(h, l, 100, 0, 3, "long")
    short_r = mm.excursion(h, l, 100, 0, 3, "short")
    assert long_r["ok"] is True and short_r["ok"] is True
    assert long_r["mfe_bps"] > 0 and long_r["mae_bps"] > 0
    assert short_r["mfe_bps"] > 0 and short_r["mae_bps"] > 0
    assert mm.excursion(h, l, 0, 0, 3)["ok"] is False
    assert mm.excursion(h, l, 100, 3, 0)["ok"] is False


def test_summarize_and_audit():
    rows = [{"ok": True, "mfe_bps": 100, "mae_bps": 50},
            {"ok": True, "mfe_bps": 200, "mae_bps": 40}]
    s = mm.summarize(rows)
    assert s["trades"] == 2 and s["mean_mfe"] == 150
    assert mm.summarize([])["ok"] is False
    a = mm.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False

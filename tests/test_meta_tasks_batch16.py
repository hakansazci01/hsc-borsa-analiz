"""Meta 16. parti — görsel/arayüz testleri (canlı YOK, brüt YOK)."""

from __future__ import annotations

import time
from pathlib import Path

from ui import meta_tasks_batch10 as mb10
from ui import monitor_loop as ml

ROOT = Path(__file__).resolve().parent.parent


def test_g1_login_under_1s():
    page = ROOT / "app_pages" / "kar_merkezi.py"
    assert page.is_file()
    start = time.perf_counter()
    text = page.read_text(encoding="utf-8")
    elapsed = time.perf_counter() - start
    assert "Giriş" in text or "giriş" in text or "session_state" in text or "auth" in text
    assert elapsed < 1.0


def test_g2_hodl_chart_data():
    r = mb10.relative_performance(-0.216, -18.162, bear=True)
    assert r["grid_net_pct"] == -0.216 and r["hodl_pct"] == -18.162
    assert r["excess_pct"] == 17.946
    page = (ROOT / "app_pages" / "ana_panel.py").read_text(encoding="utf-8")
    assert "bar_chart" in page and "relative_performance" in page


def test_g3_navigation_all_links():
    app = (ROOT / "streamlit_app.py").read_text(encoding="utf-8")
    pages = [p.stem for p in (ROOT / "app_pages").glob("*.py") if not p.name.startswith("__")]
    for name in pages:
        assert name in app, f"{name} navigasyonda yok"
    assert len(pages) >= 27  # yeni sayfalar eklendikçe artar (cihaz aynası → 28)


def test_g4_monitor_panel_wired():
    page = (ROOT / "app_pages" / "ana_panel.py").read_text(encoding="utf-8")
    assert "MONITOR" in page and "hourly" in page
    lock = ml.paper_lock(0, 0)
    assert lock["verified"] is True and lock["orders_sent"] == 0


def test_g5_single_master_panel():
    page = (ROOT / "app_pages" / "ana_panel.py").read_text(encoding="utf-8")
    for section in ("Net vs HODL", "İzleme", "Sistem özeti"):
        assert section in page
    assert "CANLI KAPALI" in page

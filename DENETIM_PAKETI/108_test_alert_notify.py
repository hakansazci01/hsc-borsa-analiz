# -*- coding: utf-8 -*-
"""::DEV103 — fiyat alarmı karşı cihaza salt bildirim olarak gider."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_allowed_action_and_endpoint():
    from backend.app.main import ALLOWED_ACTIONS
    from fastapi.testclient import TestClient
    from backend.app.main import app

    assert "alert_notify" in ALLOWED_ACTIONS
    with TestClient(app) as c:
        ok = c.post("/device/command", json={"action": "alert_notify",
                                            "target": "mobil",
                                            "payload": "BTC_TRY above 100"})
        bad = c.post("/device/command", json={"action": "place_order",
                                             "target": "mobil"})
    assert ok.status_code == 200 and ok.json()["ok"] is True
    assert ok.json()["verdict"] == "NO-GO"
    assert bad.json()["ok"] is False


def test_wiring():
    mirror = (ROOT / "app_pages" / "cihaz_aynasi.py").read_text(encoding="utf-8")
    panel = (ROOT / "app_pages" / "ana_panel.py").read_text(encoding="utf-8")
    assert 'action == "alert_notify"' in mirror
    assert "st.toast(" in mirror
    entry = (ROOT / "streamlit_app.py").read_text(encoding="utf-8")
    assert '"alert_notify"' in entry
    assert "_wa.evaluate(" in entry  # ::DEV105 genel zamanlayıcıda
    assert "_ms.enqueue(" in entry

"""Meta ::DEV54 — DEV44-53 kanıt özetleri tek sayfada. GO VERMEZ."""
from __future__ import annotations

from backend.app.core import report_text as rt


def test_modules_summary():
    r = rt.modules()
    assert r["ok"] is True and r["go"] is False and r["verdict"] == "NO-GO"
    assert r["live_allowed"] is False
    items = r["modules"]
    assert len(items) >= 9
    for m in items:
        assert {"module", "title", "summary", "ok"} <= set(m)
        assert m["summary"] and "GO" not in str(m["summary"]).upper().split()[0]
    codes = [m["module"] for m in items]
    for code in ("DEV44", "DEV45", "DEV47", "DEV48", "DEV49",
                 "DEV50", "DEV51", "DEV52", "DEV53"):
        assert code in codes


def test_text_report_includes_modules():
    r = rt.build(5)
    assert r["ok"] is True and r["verdict"] == "NO-GO"
    assert "MODÜL KANITLARI (DEV44-53)" in r["text"]
    assert "DEV53" in r["text"] and "NO-GO" in r["text"]
    assert "canlı işlem YOK" in r["text"]
    assert r["chars"] == len(r["text"])


def test_endpoint():
    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        r = c.get("/report/modules")
        t = c.get("/report/text?limit=3")
    assert r.status_code == 200 and r.json()["verdict"] == "NO-GO"
    assert r.json()["go"] is False and len(r.json()["modules"]) >= 9
    assert t.status_code == 200 and "DEV44-53" in t.json()["text"]

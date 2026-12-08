"""Meta ::DEV39 — düz metin denetim raporu testleri. NO-GO, emir YOK."""
from __future__ import annotations

from backend.app.core import report_text as rt


def test_plain_text_contract():
    r = rt.build(10)
    assert r["ok"] is True and r["verdict"] == "NO-GO"
    assert r["live_allowed"] is False
    assert "DENETİM RAPORU" in r["text"]
    assert "NO-GO" in r["text"] and "emir YOK" in r["text"]
    assert "MODÜL KANITLARI (DEV44-53)" in r["text"]  # ::DEV54
    assert "PERFORMANS BÜTÇESİ (DEV57)" in r["text"]  # ::DEV58
    assert "verify" in r["text"] and "EXE" in r["text"]
    assert r["chars"] == len(r["text"]) and r["chars"] > 80


def test_plain_text_endpoint():
    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        r = c.get("/report/text?limit=5")
    assert r.status_code == 200 and r.json()["ok"] is True
    j = r.json()
    assert j["verdict"] == "NO-GO" and j["live_allowed"] is False
    assert "NO-GO" in j["text"]

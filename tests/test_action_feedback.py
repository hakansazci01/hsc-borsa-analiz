# -*- coding: utf-8 -*-
"""Meta + Gemini ::DEV80 — her işlem için dört alanlı geri bildirim sözleşmesi."""
from __future__ import annotations

from pathlib import Path

from ui import action_feedback as af

ROOT = Path(__file__).resolve().parent.parent
FIELDS = ("title", "what", "how", "expected", "result", "next")


def test_contract_fields_and_safety():
    s = af.snapshot()
    assert s["ok"] is True and s["go"] is False and s["verdict"] == "NO-GO"
    assert s["live_allowed"] is False
    assert len(s["actions"]) >= 8
    for action in s["actions"]:
        c = af.card(action)
        for field in FIELDS:
            assert isinstance(c[field], str) and c[field].strip(), (action, field)
        assert c["verdict"] == "NO-GO" and c["live_allowed"] is False
        assert c["ok"] is True
        for token in (".py", "/api/", "http://", "app_pages"):
            assert token not in " ".join(c[field] for field in FIELDS)


def test_unknown_and_failure_are_fail_closed():
    bad = af.card("bilinmeyen")
    assert bad["ok"] is False and bad["verdict"] == "NO-GO"
    fail = af.card("install.link", False, "bağlantı kurulamadı")
    assert fail["ok"] is False and fail["result"] == "bağlantı kurulamadı"


def test_windows_render(tmp_path):
    from streamlit.testing.v1 import AppTest

    f = tmp_path / "feedback.py"
    f.write_text(
        "from ui import action_feedback as af\n"
        "af.render('install.link', True, 'Tek kullanımlık bağlantı hazır.')\n",
        encoding="utf-8")
    a = AppTest.from_file(str(f), default_timeout=60)
    a.run()
    assert not a.exception, a.exception
    md = " ".join(str(x.value) for x in a.markdown)
    for label in ("Ne yaptım?", "Nasıl?", "Beklenen:", "Sonuç:"):
        assert label in md
    assert "NO-GO" in " ".join(str(x.value) for x in a.caption)


def test_endpoint():
    from fastapi.testclient import TestClient
    from backend.app.main import app

    with TestClient(app) as c:
        r = c.get("/action/feedback?action=install.copy&ok=true")
    assert r.status_code == 200
    j = r.json()
    assert j["action_id"] == "install.copy" and j["ok"] is True
    assert j["go"] is False and j["verdict"] == "NO-GO"


def test_android_parity_action_ids():
    dart = (ROOT / "app" / "lib" / "core" / "action_feedback.dart")
    source = dart.read_text(encoding="utf-8") if dart.exists() else ""
    for action in af.snapshot()["actions"]:
        assert f"'{action}'" in source, f"Flutter'da eksik: {action}"

"""Mobil sade görünüm testleri — canlı YOK."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest

from ui import mobile_view as mv


def test_compact_cards():
    c = mv.compact_cards()
    assert c["ok"] is True and c["total"] == 5
    assert all(x["verdict"] == "NO-GO" and x["live_allowed"] is False for x in c["cards"])
    assert "NO-GO" in mv.headline()
    a = mv.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False


def test_render_no_exception(tmp_path):
    # Doğrudan render fonksiyonunu AppTest içinde çağır
    test_file = tmp_path / "app.py"
    test_file.write_text(
        "from ui import mobile_view as mv\nmv.render()\n", encoding="utf-8")
    a = AppTest.from_file(str(test_file), default_timeout=60)
    a.run()
    assert len(a.exception) == 0

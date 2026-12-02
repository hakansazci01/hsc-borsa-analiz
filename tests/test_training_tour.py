"""Eğitim turu testleri — canlı YOK."""

from __future__ import annotations

import streamlit as st
from streamlit.testing.v1 import AppTest

from ui import training_tour as tt


def test_steps_and_move():
    s = tt.steps()
    assert s["ok"] is True and s["total"] == 5 and s["controls"] >= 30
    a = tt.move(0, 1)
    assert a["step"] == 1 and a["live_allowed"] is False
    assert tt.move(0, -1)["step"] == 0
    assert tt.move(4, 1)["step"] == 4


def test_render_and_audit(tmp_path):
    test_file = tmp_path / "app.py"
    test_file.write_text("from ui import training_tour as tt\ntt.render()\n", encoding="utf-8")
    a = AppTest.from_file(str(test_file), default_timeout=60)
    a.run()
    assert len(a.exception) == 0
    aud = tt.audit()
    assert aud["verdict"] == "NO-GO" and aud["go"] is False
    assert aud["live_allowed"] is False

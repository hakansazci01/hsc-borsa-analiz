"""P0-29 — panel gerçeklik testleri (sabit değer yok, hesap türü, tazelik)."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent


def _render():
    a = AppTest.from_file(str(ROOT / "app_pages" / "ana_panel.py"), default_timeout=120)
    a.run()
    assert len(a.exception) == 0, a.exception
    alltext = []
    for attr in ("markdown", "caption", "warning", "error", "info"):
        for w in getattr(a, attr, []):
            alltext.append(str(w.value) if hasattr(w, "value") else str(w))
    return a, "\n".join(alltext)


def test_no_hardcoded_minus_0216():
    _, text = _render()
    assert "-0,216" not in text
    assert "-0.216" not in text


def test_paper_label_present():
    _, text = _render()
    assert "PAPER (kâğıt) — gerçek para kullanılmıyor" in text


def test_stale_warning_when_old(monkeypatch, tmp_path):
    # eski zaman damgası yaz
    state = ROOT / "users" / "olasilik_motor_state.json"
    backup = state.read_text(encoding="utf-8")
    try:
        d = json.loads(backup)
        d["updated"] = time.time() - 10_000
        state.write_text(json.dumps(d), encoding="utf-8")
        _, text = _render()
        assert "Veri bayat" in text
    finally:
        state.write_text(backup, encoding="utf-8")


def test_no_stale_warning_when_fresh():
    state = ROOT / "users" / "olasilik_motor_state.json"
    backup = state.read_text(encoding="utf-8")
    try:
        d = json.loads(backup)
        d["updated"] = time.time()
        state.write_text(json.dumps(d), encoding="utf-8")
        _, text = _render()
        assert "Veri bayat" not in text
    finally:
        state.write_text(backup, encoding="utf-8")

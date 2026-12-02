"""Destek takibi testleri — canlı YOK."""

from __future__ import annotations

from ui import support_tracking as st


def test_answer_and_ask(tmp_path, monkeypatch):
    p = tmp_path / "support.jsonl"
    monkeypatch.setattr(st, "SUPPORT_PATH", p)
    a = st.answer("neden işlem yok?")
    assert a["ok"] is True and "NO-GO" in a["answer"]
    r = st.ask("hakan", "neden işlem yok?")
    assert r["ok"] is True and r["answered"] is True
    assert st.answer("totally unknown")["ok"] is False
    assert st.ask("u", "")["ok"] is False


def test_common_and_audit(tmp_path, monkeypatch):
    monkeypatch.setattr(st, "SUPPORT_PATH", tmp_path / "s.jsonl")
    st.ask("u", "neden işlem yok?")
    st.ask("u2", "neden işlem yok?")
    c = st.common_questions()
    assert c["top"][0]["count"] == 2
    a = st.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False

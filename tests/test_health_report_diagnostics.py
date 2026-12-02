# -*- coding: utf-8 -*-
"""Meta + Gemini ::DEV79/#29 — bildirim hatası artık NEDENİYLE kayıtlı."""
from __future__ import annotations

import json
from pathlib import Path

from ui import autonomous_ops as ao
from ui import health_report as hr


def test_send_explain_reports_closed_channel():
    ok, reason = ao.send_explain("t", "m", {"alerts": {}})
    assert ok is False and reason == "kanal_kapalı"
    # `_send` test ortamında offline fixture ile taklit edildiği için burada
    # yalnızca yeni neden-kodlu API doğrulanır (eski çağrıcılar imzayı korur).


def test_send_explain_reports_delivery_and_exception(monkeypatch):
    import ui.autonomous_ops as module

    monkeypatch.setattr(module.notify, "send_notification",
                        lambda payload, settings: [("ntfy", True, "")])
    ok, reason = ao.send_explain(
        "t", "m", {"alerts": {"ntfy_enabled": True}})
    assert ok is True and reason == "ok"

    def _boom(payload, settings):
        raise RuntimeError("ag yok")

    monkeypatch.setattr(module.notify, "send_notification", _boom)
    ok, reason = ao.send_explain(
        "t", "m", {"alerts": {"ntfy_enabled": True}})
    assert ok is False and reason.startswith("gönderim_hatası:")


def test_health_report_logs_reason_not_generic_error(tmp_path, monkeypatch):
    logs: list[str] = []
    monkeypatch.setattr(ao, "_log", lambda msg: logs.append(msg))
    monkeypatch.setattr(ao, "send_explain",
                        lambda title, text: (False, "kanal_kapalı"))
    monkeypatch.setattr(hr, "REPORT_FILE", tmp_path / "daily_report.txt")
    monkeypatch.setattr(hr, "STATE", tmp_path / "last_health_report.json")

    r = hr.send()
    assert r["sent"] is False and r["reason"] == "kanal_kapalı"
    assert any("kanal_kapalı" in x and "hata)" not in x for x in logs)
    saved = json.loads((tmp_path / "last_health_report.json").read_text(
        encoding="utf-8"))
    assert saved["reason"] == "kanal_kapalı"

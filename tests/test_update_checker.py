"""Sürüm/güncelleme kontrolü testleri — canlı YOK."""

from __future__ import annotations

import json

from ui import update_checker as uc


def test_record_and_check(tmp_path, monkeypatch):
    p = tmp_path / "version.json"
    monkeypatch.setattr(uc, "_path", lambda: p)
    r = uc.record_install("0.9.0", "android")
    assert r["ok"] is True
    v = uc.installed_version()
    assert v["ok"] is True and v["version"] == "0.9.0"
    c = uc.check_update()
    assert c["needs_update"] is True
    uc.record_install(uc.CURRENT_VERSION, "pc")
    assert uc.check_update()["needs_update"] is False


def test_missing_and_audit(tmp_path, monkeypatch):
    p = tmp_path / "none.json"
    monkeypatch.setattr(uc, "_path", lambda: p)
    c = uc.check_update()
    assert c["ok"] is True and c["needs_update"] is True
    a = uc.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False

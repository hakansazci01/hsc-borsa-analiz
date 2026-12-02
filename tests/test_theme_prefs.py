"""Meta ::DEV56 — tema tercihi kalıcı, fail-closed, NO-GO korunur."""
from __future__ import annotations

from ui import theme_prefs as tp


def test_default_and_invalid(tmp_path, monkeypatch):
    monkeypatch.setattr(tp.auth, "USERS_DIR", tmp_path)
    assert tp.load() == "otomatik"
    bad = tp.save("mavi")
    assert bad["ok"] is False and bad["verdict"] == "NO-GO"
    assert bad["live_allowed"] is False
    assert not (tmp_path / "theme_mode").exists()


def test_save_valid_and_snapshot(tmp_path, monkeypatch):
    monkeypatch.setattr(tp.auth, "USERS_DIR", tmp_path)
    cfg = tmp_path / "config.toml"
    monkeypatch.setattr(tp, "CONFIG", cfg)
    r = tp.save("koyu")
    assert r["ok"] is True and r["mode"] == "koyu"
    assert r["verdict"] == "NO-GO" and r["live_allowed"] is False
    assert (tmp_path / "theme_mode").read_text(encoding="utf-8") == "koyu"
    assert 'base = "dark"' in cfg.read_text(encoding="utf-8")
    assert tp.load() == "koyu"
    s = tp.snapshot()
    assert s["ok"] is True and s["verdict"] == "NO-GO"
    assert s["requires_restart"] is True and "NO-GO" in s["reason"]
    ok = tp.save("açık")
    assert ok["ok"] is True and 'base = "light"' in cfg.read_text(encoding="utf-8")

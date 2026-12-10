"""Otonom kontrol merkezi — sır yok, kanıt envanteri var."""

from __future__ import annotations

import json

from ui import otonom_kontrol as ok


def test_snapshot_yazilabilir_ve_sir_icerir_mi(tmp_path, monkeypatch):
    monkeypatch.setattr(ok, "OUT", tmp_path / "otonom_kontrol.json")
    data = ok.run()
    assert data["otonom"] is True
    assert data["insan_onayi_gerekli"] is False
    assert data["live_allowed"] is False
    assert data["verdict"] == "NO-GO"
    assert "surecler" in data and "dosyalar" in data and "kapi" in data
    metin = json.dumps(data)
    for sır in ("TELEGRAM_BOT_TOKEN", "chat_id", "BOT_TOKEN", "api_key"):
        assert sır not in metin
    assert ok.OUT.exists()


def test_scheduler_otonom_kontrol_cagirir():
    src = (ok.ROOT / "ui" / "autonomous_scheduler.py").read_text(encoding="utf-8")
    assert "otonom_kontrol.run()" in src
    assert "users/otonom_kontrol.json" in src

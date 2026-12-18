"""Koruma surucusu durum dosyasi: atomik yazma ve bozuk/NUL JSON dayanikliligi."""
from __future__ import annotations

import json
import logging

from app.services import koruma_surucusu as ks


def test_durum_nul_bozuk_dosyada_guvenli_varsayilan_ve_log(tmp_path, monkeypatch, caplog):
    state = tmp_path / "koruma_surucusu.json"
    state.write_bytes(bytes(578))
    monkeypatch.setattr(ks, "STATE", state)
    with caplog.at_level(logging.WARNING, logger=ks.__name__):
        d = ks.durum()
    assert d == {"ok": False, "reason_code": "durum_yok", "tur": 0}
    assert any("DURUM OKUNAMADI/BOZUK" in r.message for r in caplog.records)


def test_durum_yaz_atomik_hata_eski_gecerli_dosyayi_bozmaz(tmp_path, monkeypatch, caplog):
    state = tmp_path / "koruma_surucusu.json"
    monkeypatch.setattr(ks, "STATE", state)
    assert ks._durum_yaz({"ok": True, "tur": 5, "mutabakat": {"ok": True},
                          "oco": {"ok": True}}) is True
    eski = state.read_text(encoding="utf-8")
    assert json.loads(eski)["tur"] == 5

    def patlat(src, dst):
        raise OSError("disk yazma yarida kesildi")

    monkeypatch.setattr(ks.os, "replace", patlat)
    with caplog.at_level(logging.WARNING, logger=ks.__name__):
        assert ks._durum_yaz({"ok": True, "tur": 6}) is False
    assert state.read_text(encoding="utf-8") == eski
    assert list(tmp_path.glob("koruma_surucusu.json.tmp.*")) == []
    assert ks.durum()["tur"] == 5
    assert any("DURUM YAZILAMADI" in r.message for r in caplog.records)


def test_bozuk_durumdan_sonra_tur_guvenli_varsayilanla_devam_eder(tmp_path, monkeypatch):
    state = tmp_path / "koruma_surucusu.json"
    state.write_bytes(bytes(100))
    monkeypatch.setattr(ks, "STATE", state)

    def patla(**kw):
        raise ValueError("bozuk kayit")

    monkeypatch.setattr(ks, "tur", patla)
    rapor = ks.guvenli_tur()
    assert rapor["ok"] is False and rapor["tur"] == 0
    veri = json.loads(state.read_text(encoding="utf-8"))
    assert veri["ok"] is False and veri["reason_code"] == "ValueError"
    assert ks.durum()["ok"] is False

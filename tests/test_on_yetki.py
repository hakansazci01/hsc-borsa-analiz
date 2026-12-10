"""Ön yetki (sen yokken) — insan tokenı olmadan arm YOK, kanıt olmadan tüketim YOK."""

from __future__ import annotations

import json

import pytest

from ui import consent_guard
from ui import otonom_yetki as oy


@pytest.fixture()
def on_env(tmp_path, monkeypatch):
    monkeypatch.setattr(oy, "USERS", tmp_path)
    monkeypatch.setattr(oy, "ON_YETKI_TOKEN", tmp_path / "human_arm_token.json")
    monkeypatch.setattr(oy, "KAYIT", tmp_path / "otonom_yetki.jsonl")
    monkeypatch.setattr(oy, "LOG", tmp_path / "otonom_yetki.log")
    monkeypatch.setattr(oy, "STATE", tmp_path / "otonom_yetki.json")
    monkeypatch.setattr(oy, "DENETIM", tmp_path / "otonom_denetim.json")
    monkeypatch.setattr(oy, "_sahip", lambda: "testu")
    monkeypatch.setattr(consent_guard, "SECRET_FILE", tmp_path / "consent_secret")
    monkeypatch.setattr(consent_guard, "USED_FILE", tmp_path / "consent_used.json")
    return tmp_path


def test_token_yoksa_arm_yok(on_env):
    r = oy.on_yetki_arm()
    assert r["ok"] is False and "yok" in r["reason"]
    assert oy.on_yetki_durum()["var"] is False


def test_olustur_ve_durum(on_env):
    r = oy.on_yetki_olustur(ttl_saat=12)
    assert r["ok"] is True
    st = oy.on_yetki_durum()
    assert st["var"] is True and st["gecerli"] is True
    assert st["kalan_sn"] > 11 * 3600
    token = json.loads((on_env / "human_arm_token.json").read_text(encoding="utf-8"))
    assert token["mode"] == "HUMAN_ARM" and token["user"] == "testu"
    assert "sig" in token
    assert oy.on_yetki_iptal()["silindi"] is True
    assert oy.on_yetki_durum()["var"] is False


def test_kanit_gecmezse_token_harcanmaz(on_env, monkeypatch):
    oy.on_yetki_olustur(ttl_saat=12)
    monkeypatch.setattr(oy, "degerlendir", lambda **k: {"armed": False})
    monkeypatch.setattr(oy, "arm_canli",
                        lambda **k: {"ok": False, "reason": "kanıt yetersiz"})
    r = oy.on_yetki_arm()
    assert r["ok"] is False and "kanıt" in r["reason"]
    assert oy.on_yetki_durum()["var"] is True  # token duruyor (süresi dolana kadar)


def test_kanit_gecerse_arm_ve_token_tuketilir(on_env, monkeypatch):
    oy.on_yetki_olustur(ttl_saat=12)
    monkeypatch.setattr(oy, "degerlendir", lambda **k: {"armed": False})
    monkeypatch.setattr(oy, "arm_canli",
                        lambda **k: {"ok": True, "verdict": "GO",
                                     "state": {"kademe": "A"}})
    r = oy.on_yetki_arm()
    assert r["ok"] is True and r["on_yetki_tuketildi"] is True
    assert oy.on_yetki_durum()["var"] is False  # tek kullanım: dosya silindi
    # Aynı token tekrar kullanılamaz
    assert oy.on_yetki_arm()["ok"] is False


def test_suresi_dolmus_token_reddedilir(on_env, monkeypatch):
    oy.on_yetki_olustur(ttl_saat=6)
    token = json.loads((on_env / "human_arm_token.json").read_text(encoding="utf-8"))
    token["expires"] = 1.0
    # imza bozulduğu için zaten reddedilir; süre kontrolü de fail-closed
    (on_env / "human_arm_token.json").write_text(json.dumps(token), encoding="utf-8")
    r = oy.on_yetki_arm()
    assert r["ok"] is False


def test_scheduler_on_yetkiyi_denetler():
    src = (oy.ROOT / "ui" / "autonomous_scheduler.py").read_text(encoding="utf-8")
    assert "on_yetki_arm()" in src and "on_yetki_durum()" in src

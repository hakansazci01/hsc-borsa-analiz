# -*- coding: utf-8 -*-
"""::DEV — kimlik görünümü, güvenli şifre sıfırlama, mobil yetkiler, WAN rehberi."""
from __future__ import annotations

import json
from pathlib import Path

from ui import auth, kimlik_yonetimi as ky, setup_code


def test_hesaplar_sifreyi_aciga_cikarmaz(monkeypatch, tmp_path):
    monkeypatch.setattr(auth, "ACCOUNTS_FILE", tmp_path / "accounts.json")
    auth.register("ahmet", "guclu-bir-sifre-123")
    r = ky.hesaplar()
    assert r["ok"] is True and r["hesap_sayisi"] == 1
    row = r["hesaplar"][0]
    assert row["kullanici"] == "ahmet"
    assert "guclu-bir-sifre-123" not in json.dumps(r, ensure_ascii=False)
    assert "PBKDF2" in r["algoritma"] and row["hash_uzunlugu"] == 64
    assert r["live_allowed"] is False and r["verdict"] == "NO-GO"


def test_sifre_sifirla_eski_sifreyi_gecer(monkeypatch, tmp_path):
    monkeypatch.setattr(auth, "ACCOUNTS_FILE", tmp_path / "accounts.json")
    auth.register("ahmet", "eski-sifre-12345")
    r = ky.sifre_sifirla("ahmet", "yeni-sifre-67890")
    assert r["ok"] is True and "tuzlu hash" in r["reason"]
    assert auth.login("ahmet", "yeni-sifre-67890") == "ahmet"
    try:
        auth.login("ahmet", "eski-sifre-12345")
        assert False, "eski şifre hâlâ geçerli"
    except ValueError:
        pass
    assert ky.sifre_sifirla("ahmet", "kisa")["ok"] is False


def test_mobil_yetkilerinda_emir_yok():
    m = ky.mobil_yetkiler()
    assert m["emir_yetkisi"] is False and m["para_cekme"] is False
    assert m["gercek_emir_baslatma"] is False
    komutlar = {x["komut"] for x in m["izinli"]}
    assert "place_order" not in komutlar and "send_order" not in komutlar


def test_dis_erisim_rehberi():
    monkeypatch_ip = setup_code.lan_ip
    d = ky.dis_erisim_rehberi()
    assert d["ok"] is True and len(d["adimlar"]) >= 4
    assert d["apk_link"].endswith("/apk")
    assert "router" in " ".join(d["adimlar"]).lower()
    assert monkeypatch_ip is not None
    assert d["verdict"] == "NO-GO"


def test_sayfa_baglantisi():
    root = Path(__file__).resolve().parent.parent
    src = (root / "app_pages" / "kimlik_ve_erisim.py").read_text(encoding="utf-8")
    for token in ("kimlik_yonetimi", "Şifre sıfırla", "Mobil yetkiler",
                  "Dışarıdan erişim", "NO-GO"):
        assert token in src

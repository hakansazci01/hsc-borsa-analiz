"""3.2 — Deterministik tam işlem günü simülasyonu."""
from __future__ import annotations

import time

import pytest

from ui import gun_simulasyonu as gs


def test_ayni_tohum_ayni_sonuc_ve_defter_gecici_klasorde(tmp_path):
    a = gs.calistir(tmp_path / "a", tohum=7)
    b = gs.calistir(tmp_path / "b", tohum=7)
    assert a["giris"] == b["giris"] and a["cikis"] == b["cikis"] and a["gunluk"] == b["gunluk"]
    assert (tmp_path / "a" / "kagit_defter.jsonl").exists()
    assert a["gunluk"]["islem"] >= 1 and a["gunluk"]["defter_satir"] == 2


def test_farkli_tohum_ve_5_sn_alti(tmp_path):
    t0 = time.time()
    a = gs.calistir(tmp_path / "c", tohum=1)
    b = gs.calistir(tmp_path / "d", tohum=2)
    assert time.time() - t0 < 5.0
    assert a["giris"]["fiyat"] != b["giris"]["fiyat"]
    assert "net_puan" in a["gunluk"]


def test_izleme_modu_girisi_engeller_adim_belli(tmp_path):
    with pytest.raises(gs.AdimHatasi) as e:
        gs.calistir(tmp_path / "e", dakika=15)
    assert e.value.adim == "giris_kapisi" and "izleme" in str(e.value)


def test_hata_hangi_adimda_belli(tmp_path, monkeypatch):
    def patla(*a, **k):
        raise RuntimeError("kapı koptu")
    monkeypatch.setattr(gs.price_crosscheck, "giris_kapisi", patla)
    with pytest.raises(gs.AdimHatasi) as e:
        gs.calistir(tmp_path / "f")
    assert e.value.adim == "giris_kapisi" and "kapı koptu" in e.value.mesaj


def test_ag_cagrisi_yok(tmp_path, monkeypatch):
    import socket
    monkeypatch.setattr(socket, "socket", lambda *a, **k: (_ for _ in ()).throw(AssertionError("ağ yok")))
    r = gs.calistir(tmp_path / "g", tohum=42)
    assert r["gunluk"]["islem"] >= 1

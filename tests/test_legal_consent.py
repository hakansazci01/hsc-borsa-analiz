"""YASAL ONAY KAYDI (F3) testleri — ağ yok, emir yok, sandbox kullanıcı dizini."""
from __future__ import annotations

from ui import auth, legal_consent as lc


def _sandbox(tmp_path, monkeypatch):
    monkeypatch.setattr(auth, "USERS_DIR", tmp_path)
    return tmp_path / "legal_accept.jsonl"


def test_kabul_kaydi_ve_sorgu(tmp_path, monkeypatch):
    defter = _sandbox(tmp_path, monkeypatch)
    assert lc.gerekli("ali") is True
    assert lc.durum("ali")["kabul"] is False

    r = lc.kabul_et("ali")
    assert r["ok"] is True and r["kabul"] is True
    assert r["versiyon"] == lc.SURUM
    assert r["live_allowed"] is False and r["go"] is False
    assert lc.gerekli("ali") is False

    # append-only: ikinci kabul yeni satır ekler, eskisini silmez
    lc.kabul_et("ali")
    assert len(defter.read_text(encoding="utf-8").splitlines()) == 2


def test_kullanici_izolasyonu(tmp_path, monkeypatch):
    _sandbox(tmp_path, monkeypatch)
    lc.kabul_et("ali")
    assert lc.durum("veli")["kabul"] is False
    assert lc.gerekli("veli") is True


def test_misafir_ve_bos_kullanici_onay_gerektirmez(tmp_path, monkeypatch):
    _sandbox(tmp_path, monkeypatch)
    assert lc.gerekli("") is False
    assert lc.gerekli("misafir") is False
    assert lc.gerekli("   ") is False


def test_eksik_madde_ve_bos_kullanici_reddedilir(tmp_path, monkeypatch):
    _sandbox(tmp_path, monkeypatch)
    r = lc.kabul_et("ali", maddeler=("gizlilik",))
    assert r["ok"] is False and r["reason"] == "eksik_madde"
    assert "kullanim_kosullari" in r["eksik"]
    assert lc.kabul_et("")["ok"] is False


def test_versiyon_degisince_yeniden_istenir(tmp_path, monkeypatch):
    _sandbox(tmp_path, monkeypatch)
    lc.kabul_et("ali")
    monkeypatch.setattr(lc, "SURUM", "yeni-surum")
    d = lc.durum("ali")
    assert d["kabul"] is False
    assert d["versiyon"] == "2026-12-12" and d["gerekli_surum"] == "yeni-surum"
    assert lc.gerekli("ali") is True


def test_ozet_deterministik():
    assert lc.ozet() == lc.ozet()
    assert len(lc.ozet()) == 16

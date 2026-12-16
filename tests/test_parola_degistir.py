"""Kasa parolası değiştirme: başarı, yanlış eski, uyuşmayan yeni, .eski, sızdırmama."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import parola_degistir as pd  # noqa: E402
from ui import backup_crypto as bc  # noqa: E402

ESKI = "eski-parola-123"
YENI = "yeni-parola-456"
DUZ = b'{"deneme": "kasa-icerik"}'


def _kasa(tmp_path, parola=ESKI):
    p = tmp_path / "kasa.json.enc"
    p.write_bytes(bc.zarf_olustur(DUZ, parola, baglam=pd.BAGLAM))
    return p


def test_dogru_eski_parola_ile_yeniden_sifreleme(tmp_path):
    p = _kasa(tmp_path)
    r = pd.degistir(p, ESKI, YENI, YENI)
    assert r["ok"] is True and r["dogrulandi"] is True
    assert bc.zarf_ac(p.read_bytes(), YENI, baglam=pd.BAGLAM) == DUZ
    try:
        bc.zarf_ac(p.read_bytes(), ESKI, baglam=pd.BAGLAM)
        eski_acildi = True
    except bc.SifreHatasi:
        eski_acildi = False
    assert eski_acildi is False


def test_yanlis_eski_parola_dosyayi_degistirmez(tmp_path):
    p = _kasa(tmp_path)
    once = p.read_bytes()
    r = pd.degistir(p, "yanlis", YENI, YENI)
    assert r["ok"] is False and r["reason"] == "eski_parola_yanlis"
    assert p.read_bytes() == once


def test_yeni_parolalar_uyusmazsa_red(tmp_path):
    p = _kasa(tmp_path)
    once = p.read_bytes()
    r = pd.degistir(p, ESKI, YENI, "baska")
    assert r["ok"] is False and r["reason"] == "yeni_parolalar_uyusmuyor"
    assert p.read_bytes() == once


def test_eski_yedek_olusur_ve_eski_parolayla_acilir(tmp_path):
    p = _kasa(tmp_path)
    r = pd.degistir(p, ESKI, YENI, YENI)
    yedek = pathlib.Path(r["yedek"])
    assert yedek.is_file() and yedek.name.endswith(".eski")
    assert bc.zarf_ac(yedek.read_bytes(), ESKI, baglam=pd.BAGLAM) == DUZ


def test_parola_ciktida_ve_dosyalarda_gorunmez(tmp_path):
    p = _kasa(tmp_path)
    r = pd.degistir(p, ESKI, YENI, YENI)
    metin = repr(r)
    assert ESKI not in metin and YENI not in metin
    # Yalnız bu testin ürettiği dosyalar (tmp_path'te ortamın kendi alt
    # klasörleri de olabilir; onları okumak testin konusu değil).
    for f in (p, pathlib.Path(r["yedek"])):
        ham = f.read_bytes()
        assert ESKI.encode() not in ham and YENI.encode() not in ham


def test_dogrulama_hatasinda_geri_donus(tmp_path, monkeypatch):
    p = _kasa(tmp_path)
    once = p.read_bytes()
    gercek = bc.zarf_ac
    sayac = {"n": 0}

    def _sahte(zarf, parola, **kw):
        sayac["n"] += 1
        if sayac["n"] >= 2:      # ikinci çağrı = yeni zarf doğrulaması
            raise bc.SifreHatasi("test")
        return gercek(zarf, parola, **kw)

    monkeypatch.setattr(pd.bc, "zarf_ac", _sahte)
    r = pd.degistir(p, ESKI, YENI, YENI)
    assert r["ok"] is False and r["reason"] == "dogrulama_basarisiz"
    assert p.read_bytes() == once
    assert list(tmp_path.glob("kasa.json.enc.*")) == []

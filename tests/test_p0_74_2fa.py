"""P0-74 — TOTP/2FA: RFC vektörleri, zaman penceresi, şifreli saklama, kapalı varsayılan."""
from __future__ import annotations

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import totp_2fa as t2  # noqa: E402

RFC_SIR = b"12345678901234567890"


@pytest.fixture()
def ortam(tmp_path, monkeypatch):
    monkeypatch.setattr(t2, "STATE", tmp_path / "totp_2fa.json")
    monkeypatch.setattr(t2, "KEY_FILE", tmp_path / "totp_master.key")
    monkeypatch.setattr(t2, "SAYAC", tmp_path / "totp_sayaci.json")
    return tmp_path


def _kur(ortam):
    r = t2.baslat("hakan")
    assert r["ok"] is True and r["sir"]
    kod = t2.totp(t2.sir_bayt(r["sir"]))
    e = t2.etkinlestir("hakan", kod)
    assert e["ok"] is True
    return r, kod, e


def test_rfc6238_test_vektorleri():
    """RFC 6238 Ek B (SHA1, 8 hane) birebir eşleşmeli."""
    vektorler = {
        59: "94287082",
        1111111109: "07081804",
        1111111111: "14050471",
        1234567890: "89005924",
        2000000000: "69279037",
        20000000000: "65353130",
    }
    for an, beklenen in vektorler.items():
        assert t2.totp(RFC_SIR, an, hane=8) == beklenen


def test_dogru_kod_kabul_yanlis_red():
    sir = t2.sir_bayt(t2.yeni_sir())
    kod = t2.totp(sir, at=1_000_000)
    assert t2.dogrula_kod(sir, kod, at=1_000_000) is True
    yanlis = "000000" if kod != "000000" else "111111"
    assert t2.dogrula_kod(sir, yanlis, at=1_000_000) is False
    assert t2.dogrula_kod(sir, "12345", at=1_000_000) is False


def test_zaman_penceresi_bir_adim_tolerans():
    sir = t2.sir_bayt(t2.yeni_sir())
    kod = t2.totp(sir, at=1_000_000)
    assert t2.dogrula_kod(sir, kod, at=1_000_000 + 30) is True
    assert t2.dogrula_kod(sir, kod, at=1_000_000 - 30) is True
    assert t2.dogrula_kod(sir, kod, at=1_000_000 + 90) is False


def test_dogrulanmadan_etkinlesmez(ortam):
    r = t2.baslat("hakan")
    assert r["ok"] is True
    d = t2.durum("hakan")
    assert d["aktif"] is False and d["bekleyen"] is True
    yanlis = "000000" if t2.totp(t2.sir_bayt(r["sir"])) != "000000" else "111111"
    assert t2.etkinlestir("hakan", yanlis)["ok"] is False
    assert t2.durum("hakan")["aktif"] is False


def test_sir_dosyada_duz_metin_degil_ve_kurtarma_tek_kullanimlik(ortam):
    r, _kod, e = _kur(ortam)
    ham = t2.STATE.read_text(encoding="utf-8")
    assert r["sir"] not in ham          # base32 sır düz metin YOK
    assert "HSC-SIFRELI-YEDEK" in ham   # backup_crypto zarfı
    kurtarma = e["kurtarma"][0]
    ilk = t2.dogrula("hakan", kurtarma)
    assert ilk["ok"] is True and ilk["kurtarma"] is True
    ikinci = t2.dogrula("hakan", kurtarma)
    assert ikinci["ok"] is False        # tek kullanımlık


def test_2fa_kapaliyken_eski_davranis_aynen(ortam):
    assert t2.STATE.exists() is False
    assert t2.dogrula("kimse", "")["ok"] is True
    assert t2.dogrula("kimse", "123456")["ok"] is True
    assert t2.durum("kimse")["aktif"] is False


def test_2fa_kapatma_kod_ister(ortam):
    _r, kod, _e = _kur(ortam)
    assert t2.kapat("hakan", "000000" if kod != "000000" else "111111")["ok"] is False
    assert t2.durum("hakan")["aktif"] is True
    assert t2.kapat("hakan", kod)["ok"] is True
    assert t2.durum("hakan")["aktif"] is False


def test_2fa_yanlis_kod_ayri_sayac_parola_sayacina_dokunmaz(ortam, monkeypatch):
    from ui import giris_kilidi

    monkeypatch.setattr(giris_kilidi, "STATE_FILE", ortam / "parola_sayaci.json")
    monkeypatch.setattr(giris_kilidi, "LEGACY_STATE_FILE", ortam / "eski_giris.json")
    _r, kod, _e = _kur(ortam)
    yanlis = "000000" if kod != "000000" else "111111"
    for _ in range(t2.MAX_DENEME):
        assert t2.dogrula("hakan", yanlis)["ok"] is False
    assert t2._sayac_oku()["hakan"].get("locked_until")
    # Parola sayacı dosyası 2FA yüzünden HİÇ yazılmadı.
    assert giris_kilidi.STATE_FILE.exists() is False


def test_2fa_kilitliyken_dogru_kod_da_reddedilir(ortam):
    _r, kod, _e = _kur(ortam)
    yanlis = "000000" if kod != "000000" else "111111"
    for _ in range(t2.MAX_DENEME):
        t2.dogrula("hakan", yanlis)
    r = t2.dogrula("hakan", kod)
    assert r["ok"] is False and r["reason"] == "cok_fazla_deneme"
    assert r["kalan_sn"] > 0


def test_2fa_basarili_kod_sayaci_sifirlar(ortam):
    _r, kod, _e = _kur(ortam)
    yanlis = "000000" if kod != "000000" else "111111"
    t2.dogrula("hakan", yanlis)
    assert t2._sayac_oku()["hakan"]["fails"] == 1
    assert t2.dogrula("hakan", kod)["ok"] is True
    assert "hakan" not in t2._sayac_oku()

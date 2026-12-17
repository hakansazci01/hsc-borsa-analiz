"""P0-68 açığı: kasa yedeği, sır dosyası izinleri ve ana anahtar uyarısı."""
from __future__ import annotations

import json
import os
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import backup_recovery as br  # noqa: E402
from ui import dosya_izni as di  # noqa: E402
from ui import giris_kilidi  # noqa: E402

KASA = "accounts_vault.json.enc"
KASA_ICERIK = b"KASA-SIR-ICERIK-123"


@pytest.fixture()
def izole(tmp_path, monkeypatch):
    monkeypatch.setattr(giris_kilidi, "STATE_FILE", tmp_path / "parola_sayaci.json")
    monkeypatch.setattr(giris_kilidi, "LEGACY_STATE_FILE", tmp_path / "eski.json")
    src = tmp_path / "src"
    src.mkdir()
    (src / KASA).write_bytes(KASA_ICERIK)
    return tmp_path, src


def test_kasa_parolasiz_yedege_sizmaz(izole):
    tmp, src = izole
    r = br.create_backup(user_dir=src, root=tmp / "bk", password=None)
    assert r["ok"] is True and r["secrets_reason"] == br.REASON_NO_PASSWORD
    yol = pathlib.Path(r["path"])
    assert not (yol / KASA).exists()
    assert not (yol / br.SECRETS_ENVELOPE).exists()
    for f in yol.iterdir():
        assert KASA_ICERIK not in f.read_bytes()


def test_kasa_parolali_yedekten_dogru_geri_yuklenir(izole):
    tmp, src = izole
    r = br.create_backup(user_dir=src, root=tmp / "bk", password="dogru-parola-123")
    assert r["ok"] is True and r["secrets_encrypted"] is True
    assert KASA in r["secret_files"]
    zarf = pathlib.Path(r["path"]) / br.SECRETS_ENVELOPE
    assert zarf.exists() and KASA_ICERIK not in zarf.read_bytes()
    hedef = tmp / "hedef"
    rr = br.restore_test(r["path"], hedef, password="dogru-parola-123")
    assert rr["ok"] is True and rr["secrets_restored"] == 1
    assert (hedef / KASA).read_bytes() == KASA_ICERIK
    assert list(hedef.glob("*.tmp")) == []


def test_kasa_dosyasi_yoksa_sorun_cikmaz(tmp_path):
    bos = tmp_path / "bos"
    bos.mkdir()
    r = br.create_backup(user_dir=bos, root=tmp_path / "bk", password="p")
    assert r["ok"] is True and r["secret_files"] == []
    assert r["secrets_encrypted"] is False


def test_bozuk_zarf_cozulmez_ve_yazmaz(izole):
    tmp, src = izole
    r = br.create_backup(user_dir=src, root=tmp / "bk", password="dogru-parola-123")
    yol = pathlib.Path(r["path"])
    (yol / br.SECRETS_ENVELOPE).write_bytes(b"bozuk-zarf")
    cozulen, kod = br._sir_coz(yol, "dogru-parola-123")
    assert cozulen is None and kod
    hedef = tmp / "hedef2"
    rr = br.restore_test(yol, hedef, password="dogru-parola-123")
    assert rr["ok"] is False
    assert not (hedef / KASA).exists()


def test_yanlis_parola_yazmaz_ve_sayaca_isler(izole):
    tmp, src = izole
    r = br.create_backup(user_dir=src, root=tmp / "bk", password="dogru-parola-123")
    hedef = tmp / "hedef3"
    rr = br.restore_test(r["path"], hedef, password="yanlis-parola")
    assert rr["ok"] is False
    assert not (hedef / KASA).exists()
    ham = giris_kilidi.STATE_FILE.read_text(encoding="utf-8")
    assert "yanlis-parola" not in ham
    assert json.loads(ham)["surec"]["fails"] >= 1


def test_atomik_yazim_yarim_dosya_birakmaz(tmp_path, monkeypatch):
    hedef = tmp_path / "atomik"
    hedef.mkdir()

    def patla(*a, **kw):
        raise OSError("disk dolu")

    monkeypatch.setattr(br.os, "replace", patla)
    with pytest.raises(OSError):
        br._atomik_yaz(hedef / "x.bin", b"abc")
    assert not (hedef / "x.bin").exists()
    assert list(hedef.glob("x.bin.*")) == []


def test_izinler_sikilastirilir(tmp_path):
    """C (Madde 13): POSIX chmod 0600, Windows icacls ACL — ikisi de çalışır."""
    p = tmp_path / "sir.txt"
    p.write_text("x", encoding="utf-8")
    if os.name != "nt":
        os.chmod(p, 0o644)
    assert di.izin_dar_mi(p) is False  # başlangıçta geniş/kalıtımlı
    r = di.sikilastir(p)
    assert r["ok"] is True, r
    assert di.izin_dar_mi(p) is True
    if os.name == "nt":
        assert r["yontem"] == "acl" and r["kullanici"]
        out = di._acl_satirlari(p)
        assert out and all("(i)" not in s.lower() for s in out)
        assert len(out) <= 2  # yalnız kullanıcı + SYSTEM
    else:
        assert (p.stat().st_mode & 0o777) == 0o600


def test_olmayan_dosya_sorun_cikmaz(tmp_path):
    r = di.sikilastir(tmp_path / "yok.txt")
    assert r["ok"] is True and r.get("yok") is True


def test_mevcut_sirlar_listesi_ve_onedrive_uyarisi(tmp_path):
    sonuc = di.mevcut_sirlari_sikilastir(tmp_path)
    assert len(sonuc) == len(di.SIR_DOSYALAR)
    assert all(x["ok"] for x in sonuc)
    p = tmp_path / "OneDrive" / "keys" / "admin_master.key"
    p.parent.mkdir(parents=True)
    p.write_text("x", encoding="utf-8")
    assert di.onedrive_uyarisi(p) == di.ONEDRIVE_UYARI
    q = tmp_path / "baska" / "admin_master.key"
    q.parent.mkdir()
    q.write_text("x", encoding="utf-8")
    assert di.onedrive_uyarisi(q) == ""
    assert di.onedrive_uyarisi(tmp_path / "yok.key") == ""

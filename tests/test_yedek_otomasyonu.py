"""Yedek otomasyonu: 7'lik döndürme, günlük kontrol ve kasa geri yükleme tatbikatı."""
from __future__ import annotations

import os
import pathlib
import sys
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import backup_recovery as br  # noqa: E402
from ui import giris_kilidi  # noqa: E402
from ui import yedek_otomasyonu as yo  # noqa: E402


@pytest.fixture()
def ortam(tmp_path, monkeypatch):
    monkeypatch.setattr(giris_kilidi, "STATE_FILE", tmp_path / "parola.json")
    monkeypatch.setattr(giris_kilidi, "LEGACY_STATE_FILE", tmp_path / "eski.json")
    src = tmp_path / "users"
    src.mkdir()
    (src / "accounts_vault.json.enc").write_bytes(b"KASA-123")
    (src / "decision_ledger.jsonl").write_text('{"x":1}\n', encoding="utf-8")
    return tmp_path, src


def _sahte_yedek(kok: pathlib.Path, ad: str, yas_sn: float = 0) -> pathlib.Path:
    p = kok / ad
    p.mkdir(parents=True)
    (p / "manifest.json").write_text("{}", encoding="utf-8")
    t = time.time() - yas_sn
    os.utime(p, (t, t))
    return p


def test_temizle_en_yeni_tut_saklar(tmp_path):
    kok = tmp_path / "oto"
    kok.mkdir()
    for i in range(5):
        _sahte_yedek(kok, f"backup_{i:02d}")
    silinen = yo.temizle(kok, 3)
    assert sorted(silinen) == ["backup_00", "backup_01"]
    assert sorted(p.name for p in kok.glob("backup_*")) == [
        "backup_02", "backup_03", "backup_04"]


def test_temizle_baska_dosyalara_dokunmaz(tmp_path):
    kok = tmp_path / "oto"
    kok.mkdir()
    _sahte_yedek(kok, "backup_00")
    (kok / "elle").mkdir()
    (kok / "not.txt").write_text("x", encoding="utf-8")
    yo.temizle(kok, 0)
    assert (kok / "elle").exists() and (kok / "not.txt").exists()


def test_gerekli_mi_taze_ve_bayat(tmp_path):
    kok = tmp_path / "oto"
    kok.mkdir()
    assert yo.gerekli_mi(kok) is True
    p = _sahte_yedek(kok, "backup_00", 0)
    assert yo.gerekli_mi(kok) is False
    eski = time.time() - 90000
    os.utime(p, (eski, eski))
    assert yo.gerekli_mi(kok) is True


def test_gunluk_al_parolali_kasa_geri_yuklenir(ortam):
    tmp, src = ortam
    r = yo.gunluk_al(user_dir=src, kok=tmp / "oto", password="parola-123",
                    zorla=True)
    assert r["ok"] is True and r["sirlar_dahil"] is True
    hedef = tmp / "hedef"
    rr = br.restore_test(r["path"], hedef, password="parola-123")
    assert rr["ok"] is True
    assert (hedef / "accounts_vault.json.enc").read_bytes() == b"KASA-123"


def test_gunluk_al_parolasiz_kasa_sizmaz(ortam):
    tmp, src = ortam
    r = yo.gunluk_al(user_dir=src, kok=tmp / "oto", password=None, zorla=True)
    assert r["ok"] is True and r["sirlar_dahil"] is False
    assert r["secrets_reason"] == br.REASON_NO_PASSWORD
    assert not (pathlib.Path(r["path"]) / "accounts_vault.json.enc").exists()


def test_kasa_uyarisi_yedek_yok(tmp_path):
    assert "Henüz" in yo.kasa_uyarisi(tmp_path / "yok")


def test_kasa_uyarisi_parolasiz(ortam):
    tmp, src = ortam
    yo.gunluk_al(user_dir=src, kok=tmp / "oto", password=None, zorla=True)
    assert "Kasa yedeğe girmiyor" in yo.kasa_uyarisi(tmp / "oto")


def test_kasa_uyarisi_parolali_temiz_ve_dogrulanir(ortam):
    tmp, src = ortam
    yo.gunluk_al(user_dir=src, kok=tmp / "oto", password="p", zorla=True)
    assert yo.kasa_uyarisi(tmp / "oto") == ""
    d = yo.dogrula_yedek(tmp / "oto")
    assert d["ok"] is True and d["reason"] == "ok" and d["files"] >= 1


def test_dogrula_zarf_yoksa_red(ortam):
    tmp, src = ortam
    r = yo.gunluk_al(user_dir=src, kok=tmp / "oto", password="p", zorla=True)
    (pathlib.Path(r["path"]) / br.SECRETS_ENVELOPE).unlink()
    d = yo.dogrula_yedek(tmp / "oto")
    assert d["ok"] is False and d["reason"] == "zarf_yok"


def test_dogrula_bozuk_manifest(ortam):
    tmp, src = ortam
    r = yo.gunluk_al(user_dir=src, kok=tmp / "oto", password="p", zorla=True)
    (pathlib.Path(r["path"]) / "manifest.json").write_text("{bozuk", encoding="utf-8")
    assert yo.dogrula_yedek(tmp / "oto")["reason"] == "manifest_bozuk"


def test_gunluk_al_taze_yedekte_atlar(ortam):
    tmp, src = ortam
    yo.gunluk_al(user_dir=src, kok=tmp / "oto", password="p", zorla=True)
    r2 = yo.gunluk_al(user_dir=src, kok=tmp / "oto", password="p")
    assert r2.get("atlandi") == "taze"

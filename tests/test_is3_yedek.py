"""İş 3/9 — yedek kapsamı, gerçek prova, SHA eşitliği, eksik tespiti, sır dışlama."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from ui import yedek_provasi as yp


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _kaynak_kur(tmp_path: Path) -> Path:
    kok = tmp_path / "kaynak"
    (kok / "users" / "alt").mkdir(parents=True)
    (kok / "users" / "backups").mkdir(parents=True)
    (kok / "results").mkdir(parents=True)
    (kok / "keys").mkdir(parents=True)
    (kok / "config.yaml").write_text("trading:\n  allow_real_orders: false\n",
                                     encoding="utf-8")
    (kok / "users" / "tr_daily_state.json").write_text('{"positions": []}',
                                                        encoding="utf-8")
    (kok / "users" / "alt" / "defter.jsonl").write_text('{"x": 1}\n',
                                                         encoding="utf-8")
    (kok / "results" / "sonuc.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    # Sırlar ve dışlananlar:
    (kok / "users" / "admin_master.key").write_text("GIZLI-KEY", encoding="utf-8")
    (kok / "users" / "consent_secret").write_text("GIZLI", encoding="utf-8")
    (kok / "users" / "accounts.json").write_text("{}", encoding="utf-8")
    (kok / "users" / "accounts_vault.json.enc").write_text("x", encoding="utf-8")
    (kok / "users" / "install_bridge_secret").write_text("GIZLI", encoding="utf-8")
    (kok / "users" / "mobile_session_secret").write_text("GIZLI", encoding="utf-8")
    (kok / "users" / ".env").write_text("API_KEY=GIZLI", encoding="utf-8")
    (kok / "keys" / "baska.key").write_text("GIZLI", encoding="utf-8")
    (kok / "users" / "backups" / "eski.json").write_text("{}", encoding="utf-8")
    (kok / "users" / "kilit.lock").write_text("x", encoding="utf-8")
    return kok


def test_kapsam_listesi_dogru_ve_sirlar_haric(tmp_path):
    kok = _kaynak_kur(tmp_path)
    rels = yp.kapsam(kok)
    assert "config.yaml" in rels
    assert "users/tr_daily_state.json" in rels
    assert "users/alt/defter.jsonl" in rels
    assert "results/sonuc.csv" in rels
    # Sırlar, keys/, .env, backups/, lock kapsamda YOK.
    for yasak in ("users/admin_master.key", "users/consent_secret",
                  "users/accounts.json", "users/accounts_vault.json.enc",
                  "users/install_bridge_secret", "users/mobile_session_secret",
                  "users/.env", "keys/baska.key", "users/backups/eski.json",
                  "users/kilit.lock"):
        assert yasak not in rels, yasak
    assert all(not yp.sir_mi(r) for r in rels)
    rapor = yp.kapsam_raporu(kok)
    assert rapor["ok"] is True and rapor["dosya_sayisi"] == len(rels)
    assert rapor["config"] == 1 and rapor["users"] == 2 and rapor["results"] == 1
    assert rapor["sirler_haric"] is True


def test_yedek_ve_geri_yukleme_sha_esitligi(tmp_path):
    kok = _kaynak_kur(tmp_path)
    yedek = tmp_path / "yedek"
    geri = tmp_path / "temiz" / "geri"
    once = {r: _sha(kok / r) for r in yp.kapsam(kok)}
    y = yp.yedek_al(kok, yedek)
    assert y["ok"] is True and y["dosya_sayisi"] == len(once)
    mf = json.loads((yedek / "manifest.json").read_text(encoding="utf-8"))
    assert mf["sirler_haric"] is True
    assert sorted(mf["files"]) == sorted(once)
    for rel, sha in once.items():
        assert mf["files"][rel]["sha256"] == sha
        assert _sha(yedek / "files" / rel) == sha
        assert not yp.sir_mi(rel)
    g = yp.geri_yukle(yedek, geri)
    assert g["ok"] is True and g["dosya_sayisi"] == len(once)
    d = yp.dogrula(yedek, geri)
    assert d["ok"] is True and d["eksik"] == [] and d["sha_uyusmaz"] == []
    assert d["sir_yok"] is True
    for rel, sha in once.items():
        assert _sha(geri / rel) == sha
    # Kaynak ağaçta sır dosyaları duruyor; prova onlara dokunmadı.
    assert (kok / "users" / "admin_master.key").exists()


def test_sir_dosyasi_yedege_girmez(tmp_path):
    kok = _kaynak_kur(tmp_path)
    yedek = tmp_path / "yedek"
    assert yp.yedek_al(kok, yedek)["ok"] is True
    tum = [p.relative_to(yedek / "files").as_posix()
           for p in (yedek / "files").rglob("*") if p.is_file()]
    assert tum
    for rel in tum:
        assert not yp.sir_mi(rel), rel
    metin = (yedek / "manifest.json").read_text(encoding="utf-8")
    assert "GIZLI" not in metin
    assert "admin_master.key" not in metin
    assert "consent_secret" not in metin
    # Manifeste elle sır eklenirse geri yükleme/doğrulama reddeder.
    mf_yol = yedek / "manifest.json"
    mf = json.loads(mf_yol.read_text(encoding="utf-8"))
    mf["files"]["users/admin_master.key"] = {"sha256": "0" * 64, "boyut": 1}
    mf_yol.write_text(json.dumps(mf), encoding="utf-8")
    assert yp.dogrula(yedek)["ok"] is False
    r = yp.geri_yukle(yedek, tmp_path / "x")
    assert r["ok"] is False and "sir" in r["reason"]


def test_eksik_dosya_tespiti(tmp_path):
    kok = _kaynak_kur(tmp_path)
    yedek = tmp_path / "yedek"
    geri = tmp_path / "geri"
    assert yp.yedek_al(kok, yedek)["ok"] is True
    assert yp.geri_yukle(yedek, geri)["ok"] is True
    hedef = geri / "users" / "tr_daily_state.json"
    hedef.unlink()
    d = yp.dogrula(yedek, geri)
    assert d["ok"] is False
    assert "users/tr_daily_state.json" in d["eksik"]
    # Yedek tarafında eksik dosya da yakalanır.
    (yedek / "files" / "results" / "sonuc.csv").unlink()
    d2 = yp.dogrula(yedek)
    assert d2["ok"] is False
    assert "results/sonuc.csv" in d2["eksik"]


def test_gercek_prova_raporu_ve_kaynak_degismez(tmp_path):
    kok = _kaynak_kur(tmp_path)
    once = {r: _sha(kok / r) for r in yp.kapsam(kok)}
    rapor_yolu = tmp_path / "rapor.json"
    r = yp.prova(kok, rapor_yolu, simdi=1700000000.0)
    assert r["ok"] is True
    assert r["kaynak_dosya_sayisi"] == r["yedek_dosya_sayisi"]
    assert r["yedek_dosya_sayisi"] == r["geri_dosya_sayisi"]
    assert r["manifest_dosya_sayisi"] == len(once)
    assert r["sha_uyusmaz"] == [] and r["eksik"] == []
    assert r["sirler_haric"] is True and r["sir_yok"] is True
    assert Path(r["rapor"]) == rapor_yolu
    yazili = json.loads(rapor_yolu.read_text(encoding="utf-8"))
    assert yazili["ok"] is True and "GIZLI" not in rapor_yolu.read_text(encoding="utf-8")
    # Kaynak ağaçtaki canlı BENZERİ dosyalar değişmedi/silinmedi.
    assert {r: _sha(kok / r) for r in yp.kapsam(kok)} == once
    # Canlı hedefe yazma fonksiyon düzeyinde reddedilir.
    assert yp.yedek_al(kok, kok / "users" / "alt")["ok"] is False
    assert yp.yedek_al(kok, kok)["ok"] is False

"""3.4 — Geri yükleme doğrulama."""
from __future__ import annotations

import json

from scripts import geri_yukleme_dogrula as gd


def _ortam(tmp_path, parola=None):
    (tmp_path / "config.yaml").write_text("risk:\n  allow_real_orders: false\n", encoding="utf-8")
    for d in ("users", "scripts", "docs", "app_pages"):
        (tmp_path / d).mkdir()
    (tmp_path / "users" / "decision_ledger.jsonl").write_text(
        json.dumps({"a": 1}) + "\n" + json.dumps({"a": 2}) + "\n", encoding="utf-8")
    if parola:
        from ui import backup_crypto as bc
        z = tmp_path / "users" / "backups" / "b1"
        z.mkdir(parents=True)
        (z / "secrets.enc").write_bytes(bc.zarf_olustur(b'{"x":1}', parola, baglam="b1"))
    return tmp_path


def test_saglam_hedef_gecer(tmp_path):
    r = gd.dogrula(_ortam(tmp_path))
    assert r["basarili"] is True and r["defter_satir"] == 2
    assert "GEÇTİ" in gd.ozet_metni(r)


def test_kasa_parola_yoksa_ifade(tmp_path):
    r = gd.dogrula(_ortam(tmp_path, "gizli123"))
    assert r["basarili"] is True
    assert r["kontroller"]["kasa"]["mesaj"] == "çözülemedi: parola yok"


def test_kasa_dogru_ve_yanlis_parola(tmp_path):
    kok = _ortam(tmp_path, "gizli123")
    assert gd.dogrula(kok, "gizli123")["kontroller"]["kasa"]["mesaj"] == "çözüldü"
    r = gd.dogrula(kok, "yanlis")
    assert r["basarili"] is False and "çözülemedi" in r["kontroller"]["kasa"]["mesaj"]


def test_bozuk_config_defter_eksik_klasor_ve_cikis_kodu(tmp_path):
    kok = _ortam(tmp_path)
    (kok / "users" / "decision_ledger.jsonl").write_text("bozuk json\n", encoding="utf-8")
    (kok / "config.yaml").write_text(":\n  - [", encoding="utf-8")
    (kok / "docs").rmdir()
    r = gd.dogrula(kok)
    assert r["basarili"] is False
    assert r["kontroller"]["config"]["ok"] is False
    assert r["kontroller"]["defter"]["ok"] is False
    assert r["kontroller"]["klasorler_izinler"]["ok"] is False
    assert gd.main([str(kok)]) == 1


def test_onarim_yok_hedef_degismez(tmp_path):
    kok = _ortam(tmp_path)
    (kok / "docs").rmdir()
    once = sorted(p.name for p in kok.iterdir())
    gd.dogrula(kok)
    assert sorted(p.name for p in kok.iterdir()) == once

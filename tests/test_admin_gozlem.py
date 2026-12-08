"""::DEV — üst düzey yönetici görünümü, şifre kasası, aktivite, yetkiler."""
from __future__ import annotations

from pathlib import Path

import pytest

from ui import admin_gozlem as ag
from ui import auth
from ui import sifre_kasasi as kasa


@pytest.fixture(autouse=True)
def _izole(monkeypatch, tmp_path):
    monkeypatch.setattr(auth, "ACCOUNTS_FILE", tmp_path / "accounts.json")
    monkeypatch.setattr(auth, "USERS_DIR", tmp_path)
    monkeypatch.setattr(kasa, "MASTER_FILE", tmp_path / "admin_master.key")
    monkeypatch.setattr(kasa, "AUDIT_FILE", tmp_path / "admin_kasa_denetim.jsonl")
    monkeypatch.setattr(ag, "U", tmp_path)


def test_kasa_sifreli_saklar_ve_onayla_acar():
    auth.register("patron", "cok-guclu-bir-sifre-2026")
    d = kasa.durum()
    assert d["ok"] is True and d["vaultlu_hesap"] == 1
    assert d["master_var"] is True
    # Yanlış onay açmaz.
    assert kasa.goster("patron", "yanlis")["ok"] is False
    r = kasa.goster("patron", "YONETICI-ONAYI")
    assert r["ok"] is True and r["sifre"] == "cok-guclu-bir-sifre-2026"
    assert r["verdict"] == "NO-GO" and r["live_allowed"] is False
    # Her açılış denetim kaydı bırakır.
    audit = kasa.AUDIT_FILE.read_text(encoding="utf-8")
    assert "vault_reveal" in audit


def test_eski_hash_kurtarilamaz():
    auth._save_accounts({"eski": {"salt": "aa", "hash": "bb" * 32,
                                  "created": "1"}})
    r = kasa.goster("eski", "YONETICI-ONAYI")
    assert r["ok"] is False and "kurtarılamaz" in r["reason"]


def test_yonetici_kullanicilari_ve_aktiviteleri():
    auth.register("patron", "sifre-1234567890")
    (ag.U / "kullanici_emirler.jsonl").write_text(
        '{"user":"patron","side":"BUY","symbol":"XRP_TRY"}\n', encoding="utf-8")
    (ag.U / "session_commands.json").write_text(
        '{"commands":[{"user":"patron","action":"navigate"}]}', encoding="utf-8")
    k = ag.kullanicilar()
    assert k["ok"] is True and len(k["kullanicilar"]) == 1
    row = k["kullanicilar"][0]
    assert row["kullanici"] == "patron" and row["emir_sayisi"] == 1
    assert row["cihaz_komutu"] == 1 and row["kasa"] == "şifreli kayıt var"
    a = ag.aktivite("patron")
    assert a["emir_sayisi"] == 1 and a["komut_sayisi"] == 1


def test_yetki_matrisi_emir_yok():
    m = ag.yetki_matrisi()
    assert m["ok"] is True and len(m["roller"]) >= 4
    for r in m["roller"]:
        assert r["para_cekme"] is False and r["emir_onayi"] in ("kullanıcıda", "YOK")
    assert r is not None


def test_sayfa_ve_navigasyon():
    root = Path(__file__).resolve().parent.parent
    src = (root / "app_pages" / "yonetim_merkezi.py").read_text(encoding="utf-8")
    for token in ("YONETICI-ONAYI", "sifre_kasasi", "Aktivite",
                  "Yetki matrisi", "NO-GO"):
        assert token in src
    nav = (root / "streamlit_app.py").read_text(encoding="utf-8")
    assert "app_pages/yonetim_merkezi.py" in nav

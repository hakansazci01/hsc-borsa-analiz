"""P0-21 — GİRİŞ DENEME KİLİDİ testleri.

Gerçek bekleme YOK: zaman `simdi=` ile enjekte edilir.
`users/` yazımı yok: accounts ve kilit durumu tmp_path'e yönlendirilir.
"""

from __future__ import annotations

import importlib
import json
import time

import pytest

from ui import auth
from ui import giris_kilidi as kilit

SIFRE = "dogru-parola-123"
KULLANICI = "hakan"


def _ortam(monkeypatch, tmp_path):
    monkeypatch.setattr(auth, "ACCOUNTS_FILE", tmp_path / "accounts.json")
    monkeypatch.setattr(kilit, "STATE_FILE", tmp_path / "giris_kilidi.json")
    import ui.sifre_kasasi as kasa

    monkeypatch.setattr(kasa, "sakla", lambda *a, **k: None)
    auth.register(KULLANICI, SIFRE)
    return tmp_path / "giris_kilidi.json"


def _yanlis(n: int, *, simdi: float | None = None) -> None:
    for _ in range(n):
        kilit.basarisiz(KULLANICI, simdi=simdi)


# ------------------------------------------------------- 1) eşik ve kilit
def test_esik_alti_deneme_kilit_lemez(monkeypatch, tmp_path):
    _ortam(monkeypatch, tmp_path)
    _yanlis(4)

    assert kilit.durum(KULLANICI)["ok"] is True
    assert auth.login(KULLANICI, SIFRE) == KULLANICI


def test_esikte_kilit_devreye_girer(monkeypatch, tmp_path):
    _ortam(monkeypatch, tmp_path)
    simdi = 1_800_000_000.0
    _yanlis(4, simdi=simdi)
    son = kilit.basarisiz(KULLANICI, simdi=simdi)

    assert son["fails"] == 5 and son["kalan_sn"] == 60.0
    durum = kilit.durum(KULLANICI, simdi=simdi)
    assert durum["ok"] is False
    assert durum["reason_code"] == "giris_kilitli"
    assert durum["kalan_sn"] == pytest.approx(60.0)


def test_artan_bekleme_merdiveni():
    assert kilit.kilit_suresi(4) == 0.0
    assert kilit.kilit_suresi(5) == 60.0
    assert kilit.kilit_suresi(9) == 60.0
    assert kilit.kilit_suresi(10) == 300.0
    assert kilit.kilit_suresi(20) == 900.0


def test_kilitliyken_dogru_parola_reddedilir(monkeypatch, tmp_path):
    _ortam(monkeypatch, tmp_path)
    for _ in range(5):
        with pytest.raises(ValueError):
            auth.login(KULLANICI, "yanlis-parola-000")

    with pytest.raises(ValueError) as hata:
        auth.login(KULLANICI, SIFRE)          # parola DOĞRU, kilit yine reddeder
    assert "saniye" in str(hata.value) or "kilitli" in str(hata.value)
    assert kilit.durum(KULLANICI)["ok"] is False


def test_sure_dolunca_kilit_acilir(monkeypatch, tmp_path):
    _ortam(monkeypatch, tmp_path)
    simdi = 1_800_000_000.0
    _yanlis(5, simdi=simdi)
    assert kilit.durum(KULLANICI, simdi=simdi + 59)["ok"] is False
    assert kilit.durum(KULLANICI, simdi=simdi + 61)["ok"] is True


def test_ikinci_esik_ve_surec_geneli(monkeypatch, tmp_path):
    _ortam(monkeypatch, tmp_path)
    simdi = 1_800_000_000.0
    _yanlis(10, simdi=simdi)
    assert kilit.durum(KULLANICI, simdi=simdi)["kalan_sn"] == pytest.approx(300.0)

    # Süreç geneli: 30 deneme (farklı kullanıcılar) → herkes kilitli.
    for i in range(20):
        kilit.basarisiz(f"kullanici{i}", simdi=simdi)
    assert kilit.durum("baska-biri", simdi=simdi)["ok"] is False
    assert kilit.durum("baska-biri", simdi=simdi)["kalan_sn"] == pytest.approx(300.0)


# ----------------------------------------------------- 2) kalıcılık / sır yok
def test_sayac_yeniden_baslatmada_korunur(monkeypatch, tmp_path):
    dosya = _ortam(monkeypatch, tmp_path)
    simdi = 1_800_000_000.0
    _yanlis(3, simdi=simdi)

    ham = json.loads(dosya.read_text(encoding="utf-8"))
    assert ham["kullanicilar"][KULLANICI]["fails"] == 3

    # "Yeniden başlatma": modül yeniden yüklenir, bellek sıfırlanır.
    importlib.reload(kilit)
    monkeypatch.setattr(kilit, "STATE_FILE", dosya)
    assert kilit.durum(KULLANICI, simdi=simdi)["fails"] == 3


def test_durum_dosyasinda_parola_yok(monkeypatch, tmp_path):
    dosya = _ortam(monkeypatch, tmp_path)
    _yanlis(2)
    metin = dosya.read_text(encoding="utf-8")

    assert SIFRE not in metin
    for yasak in ("password", "parola", "salt", "tuz", "hash", "digest"):
        assert yasak not in metin.lower()


def test_bozuk_durum_fail_closed(monkeypatch, tmp_path):
    dosya = _ortam(monkeypatch, tmp_path)
    dosya.write_text("{bozuk json", encoding="utf-8")

    durum = kilit.kontrol(KULLANICI)
    assert durum["ok"] is False
    assert durum["reason_code"] == "kilit_durumu_okunamadi"
    with pytest.raises(ValueError):
        auth.login(KULLANICI, SIFRE)


def test_basarili_giris_sayaci_sifirlar(monkeypatch, tmp_path):
    dosya = _ortam(monkeypatch, tmp_path)
    _yanlis(3)
    assert auth.login(KULLANICI, SIFRE) == KULLANICI

    ham = json.loads(dosya.read_text(encoding="utf-8"))
    assert KULLANICI not in ham["kullanicilar"]
    assert kilit.durum(KULLANICI)["ok"] is True


# ---------------------------------------------------------- 3) denetim kaydı
def test_denetim_kaydi_parolasiz_yazilir(monkeypatch, tmp_path):
    _ortam(monkeypatch, tmp_path)
    import ui.audit_log as audit_log

    yazilan: list[tuple] = []
    monkeypatch.setattr(audit_log, "append",
                        lambda u, e, p: yazilan.append((u, e, dict(p))) or True)
    monkeypatch.setattr(audit_log, "AUDIT_FILE", str(tmp_path / "audit.jsonl"))

    kilit.basarisiz(KULLANICI, simdi=1_800_000_000.0)
    kilit.kontrol(KULLANICI, simdi=1_800_000_000.0)

    assert yazilan, "denetim kaydı yazılmadı"
    olaylar = [kayit[2] for kayit in yazilan]
    assert all(k["decision"] == "LOGIN_GUARD" for k in olaylar)
    assert any(k["code"] == "giris_denemesi_basarisiz" for k in olaylar)
    for kayit in olaylar:                    # parola hiçbir alanda yok
        assert SIFRE not in json.dumps(kayit, ensure_ascii=False)


def test_kilitli_deneme_denetime_yazilir(monkeypatch, tmp_path):
    _ortam(monkeypatch, tmp_path)
    import ui.audit_log as audit_log

    yazilan: list[dict] = []
    monkeypatch.setattr(audit_log, "append",
                        lambda u, e, p: yazilan.append(dict(p)) or True)
    monkeypatch.setattr(audit_log, "AUDIT_FILE", str(tmp_path / "audit.jsonl"))

    simdi = 1_800_000_000.0
    _yanlis(5, simdi=simdi)
    yazilan.clear()
    assert kilit.kontrol(KULLANICI, simdi=simdi)["ok"] is False

    assert yazilan and yazilan[0]["code"] == "giris_kilitli"


# ------------------------------------------------------------ 4) panel görünümü
def test_kilit_mesaji_ve_status(monkeypatch, tmp_path):
    _ortam(monkeypatch, tmp_path)
    simdi = 1_800_000_000.0
    _yanlis(5, simdi=simdi)

    mesaj = kilit.kilit_mesaji(kilit.durum(KULLANICI, simdi=simdi))
    assert "60" in mesaj and "saniye" in mesaj

    durum = kilit.status()
    assert durum["okundu"] is True
    assert {"esik": 5, "sure_sn": 60.0} in durum["politika"]
    assert SIFRE not in json.dumps(durum, ensure_ascii=False)


def test_gercek_saat_ile_de_kilit_calisir(monkeypatch, tmp_path):
    """Zaman enjeksiyonu olmadan da kilit kurulur (üretim yolu)."""
    _ortam(monkeypatch, tmp_path)
    for _ in range(5):
        kilit.basarisiz(KULLANICI)

    durum = kilit.durum(KULLANICI, simdi=time.time())
    assert durum["ok"] is False and durum["kalan_sn"] > 0

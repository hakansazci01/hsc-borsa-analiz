"""P0-68 — şifreli API anahtar kasası testleri (sahte anahtar, ağ yok)."""
from __future__ import annotations

import pytest

from ui import anahtar_kasasi as ak
from ui import api_keys
from ui import secrets_access

PAROLA = "Test-Kasa-Parolasi-123!"
SAHTE = {"binance_tr": {"api_key": "SAHTE_API_KEY_ABC123",
                        "secret_key": "SAHTE_SECRET_XYZ789"},
         "gateio": {"key": "SAHTE_GATE_KEY_42", "secret": "SAHTE_GATE_SECRET_43"}}


@pytest.fixture()
def izole(tmp_path, monkeypatch):
    """Geçici kasa/düz dosya yolları + ortam parolası (gerçek sır okunmaz)."""
    monkeypatch.setenv(ak.ENV_PAROLA, PAROLA)
    monkeypatch.setattr(ak, "VAULT_PATH", tmp_path / "accounts_vault.json.enc")
    monkeypatch.setattr(ak, "LEGACY_SECRETS_PATH", tmp_path / "secrets.toml")
    return tmp_path


def test_yaz_oku_turu_dogru(izole):
    sonuc = ak.kasa_yaz(SAHTE)
    assert sonuc["ok"] is True and sonuc["yazildi"] is True
    assert ak.kasa_var() is True
    veri, hata = ak.kasa_oku()
    assert hata == ""
    assert veri == SAHTE
    assert secrets_access.get("binance_tr", "api_key") == "SAHTE_API_KEY_ABC123"
    assert secrets_access.get("gateio", "secret") == "SAHTE_GATE_SECRET_43"


def test_dosyada_duz_metin_anahtar_gecmiyor(izole):
    from ui import backup_crypto as bc

    ak.kasa_yaz(SAHTE)
    ham = (izole / "accounts_vault.json.enc").read_bytes()
    for deger in ("SAHTE_API_KEY_ABC123", "SAHTE_SECRET_XYZ789",
                  "SAHTE_GATE_KEY_42", "SAHTE_GATE_SECRET_43"):
        assert deger.encode() not in ham
    baslik = bc.baslik_oku(ham)
    assert baslik["magic"] == bc.MAGIC and baslik["kdf"] == "scrypt"
    assert baslik["baglam"] == ak.BAGLAM
    # düz metin secrets.toml yazılmadı
    assert not (izole / "secrets.toml").exists()


def test_sifre_cozulemezse_fail_closed(izole, monkeypatch):
    ak.kasa_yaz(SAHTE)
    # yanlış parola → veri yok, hata kodu var
    monkeypatch.setenv(ak.ENV_PAROLA, "Yanlis-Parola")
    veri, hata = ak.kasa_oku()
    assert veri == {} and hata
    assert secrets_access.get("binance_tr", "api_key") == ""
    assert secrets_access.get("binance_tr", "api_key", "YOK") == "YOK"
    # bozuk/oynanmış dosya → fail-closed
    monkeypatch.setenv(ak.ENV_PAROLA, PAROLA)
    yol = izole / "accounts_vault.json.enc"
    ham = bytearray(yol.read_bytes())
    ham[-5] ^= 0x01
    yol.write_bytes(bytes(ham))
    veri2, hata2 = ak.kasa_oku()
    assert veri2 == {} and hata2
    assert secrets_access.get("binance_tr", "api_key") == ""


def test_goc_idempotent(izole):
    duz = izole / "secrets.toml"
    duz.write_text(
        '[binance_tr]\napi_key = "SAHTE_API_KEY_ABC123"\n'
        'secret_key = "SAHTE_SECRET_XYZ789"\n\n'
        '[gateio]\nkey = "SAHTE_GATE_KEY_42"\nsecret = "SAHTE_GATE_SECRET_43"\n',
        encoding="utf-8")
    ilk = ak.goc_et()
    assert ilk["ok"] is True
    assert ilk["tasinan_bolum"] == 2
    assert ilk["tasinan_alan"] == 4
    assert ilk["degisiklik"] is True
    veri, hata = ak.kasa_oku()
    assert hata == "" and veri == SAHTE
    # düz metinde anahtar kalmadı
    duz_metin = duz.read_text(encoding="utf-8")
    for deger in ("SAHTE_API_KEY_ABC123", "SAHTE_SECRET_XYZ789",
                  "SAHTE_GATE_KEY_42", "SAHTE_GATE_SECRET_43"):
        assert deger not in duz_metin
    assert ak.duz_metin_var() is False
    # ikinci çalıştırma: değişiklik yok, kasa baytları aynı
    yol = izole / "accounts_vault.json.enc"
    once = yol.read_bytes()
    ikinci = ak.goc_et()
    assert ikinci["ok"] is True
    assert ikinci["degisiklik"] is False
    assert ikinci["tasinan_alan"] == 0
    assert ikinci["tasinan_bolum"] == 0
    assert yol.read_bytes() == once
    assert ak.kasa_oku()[0] == SAHTE


def test_panel_uyarisi_duz_metin_varken(izole):
    # düz metin var, kasa yok → kırmızı uyarı + taşı komutu
    (izole / "secrets.toml").write_text(
        '[binance_tr]\napi_key = "SAHTE_API_KEY_ABC123"\n', encoding="utf-8")
    d = api_keys.kasa_durumu()
    assert d["durum"] == "duz_metin"
    assert d["seviye"] == "error"
    assert "DÜZ METİN" in d["mesaj"] and "Şifreli kasaya taşı" in d["mesaj"]
    # göç sonrası şifreli kasa kullanılıyor
    assert ak.goc_et()["ok"] is True
    d2 = api_keys.kasa_durumu()
    assert d2["durum"] == "kasa"
    assert d2["seviye"] == "success"
    assert "Şifreli kasa kullanılıyor" in d2["mesaj"]
    # kasa bozulursa kırmızı uyarı (fail-closed görünür)
    yol = izole / "accounts_vault.json.enc"
    yol.write_bytes(b"bozuk-zarf")
    d3 = api_keys.kasa_durumu()
    assert d3["durum"] == "kasa_cozulemedi"
    assert d3["seviye"] == "error"
    assert "çözülemedi" in d3["mesaj"]

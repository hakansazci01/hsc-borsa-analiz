"""P0-27 — sürücü yerel fiyatla GERÇEKTEN izler mi?

Sürücü eskiden `fiyat=None` ile dönüyordu: açık bracket olsa bile
`oco.kontrol` hiç çağrılmıyordu. Bu testler fiyat kaynağını (yerel dosya),
bayat fiyat kuralını ve sembol sembol izlemeyi doğrular.

Ağ YOK, emir YOK: `kontrol_fn` taklit edilir, fiyat dosyaları tmp dizinde.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from app.services import koruma_surucusu as ks
from ui import oco


def _fiyat_dosyasi(dizin: Path, symbol: str, fiyat: float,
                   yas_sn: float = 0.0, ad: str | None = None) -> Path:
    """`btc_asistan_state*.json` biçiminde yerel fiyat dosyası yaz."""
    dizin.mkdir(parents=True, exist_ok=True)
    zaman = time.strftime("%Y-%m-%dT%H:%M:%S",
                          time.localtime(time.time() - yas_sn))
    yol = dizin / (ad or f"btc_asistan_state_{symbol}.json")
    yol.write_text(json.dumps({"symbol": symbol, "price": fiyat,
                               "updated_at": zaman}), encoding="utf-8")
    return yol


def _bracket(defter: Path, anahtar: str, symbol: str, *,
             giris: float = 100.0, stop: float = 95.0,
             hedef: float = 110.0, qty: float = 0.4) -> None:
    """Yerel modda açık bracket yaz (borsada emir YOK)."""
    yaz = oco._yaz({"tip": "kur", "anahtar": anahtar, "symbol": symbol,
                    "mod": oco.MOD_YEREL, "yon": "BUY", "giris": giris,
                    "stop": stop, "hedef": hedef, "qty": qty,
                    "bacaklar": []}, defter)
    assert yaz["ok"] is True


# --------------------------------------------------------------- fiyat_oku
def test_fiyat_oku_taze_fiyati_dondurur(tmp_path):
    _fiyat_dosyasi(tmp_path, "BTC_TRY", 2_393_030.0, yas_sn=10)

    sonuc = ks.fiyat_oku("BTC_TRY", dizin=tmp_path)

    assert sonuc["ok"] is True
    assert sonuc["fiyat"] == 2_393_030.0
    assert sonuc["symbol"] == "BTC_TRY"
    assert sonuc["reason_code"] == ""
    assert 0 <= sonuc["yas_sn"] <= ks.FIYAT_MAX_YAS_SN


def test_fiyat_oku_bayat_fiyati_reddeder(tmp_path):
    _fiyat_dosyasi(tmp_path, "BTC_TRY", 100.0, yas_sn=ks.FIYAT_MAX_YAS_SN + 60)

    sonuc = ks.fiyat_oku("BTC_TRY", dizin=tmp_path)

    assert sonuc["ok"] is False
    assert sonuc["fiyat"] is None
    assert sonuc["reason_code"] == "taze_fiyat_yok"


def test_fiyat_oku_sembol_bos_ise_veri_yok():
    sonuc = ks.fiyat_oku("", dizin=Path("."))

    assert sonuc["ok"] is False and sonuc["reason_code"] == "sembol_yok"


def test_fiyat_oku_baska_sembolun_fiyatini_kullanmaz(tmp_path):
    _fiyat_dosyasi(tmp_path, "ETH_TRY", 50_000.0)

    assert ks.fiyat_oku("BTC_TRY", dizin=tmp_path)["ok"] is False


def test_fiyat_oku_bozuk_ve_gecersiz_kayitlari_atlar(tmp_path):
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "btc_asistan_state_bozuk.json").write_text(
        "{bu json degil", encoding="utf-8")
    (tmp_path / "btc_asistan_state_eksik.json").write_text(
        json.dumps({"symbol": "BTC_TRY"}), encoding="utf-8")
    (tmp_path / "btc_asistan_state_sifir.json").write_text(
        json.dumps({"symbol": "BTC_TRY", "price": 0,
                    "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S")}),
        encoding="utf-8")

    sonuc = ks.fiyat_oku("BTC_TRY", dizin=tmp_path)

    assert sonuc["ok"] is False and sonuc["reason_code"] == "taze_fiyat_yok"


def test_fiyat_oku_ileri_saatli_kayit_bayat_sayilmaz(tmp_path):
    _fiyat_dosyasi(tmp_path, "BTC_TRY", 120.0, yas_sn=-30)   # saat kayması

    sonuc = ks.fiyat_oku("BTC_TRY", dizin=tmp_path)

    assert sonuc["ok"] is True and sonuc["fiyat"] == 120.0


# ------------------------------------------------------------------- tur()
def test_tur_bos_defterde_tek_tur_gibi_calisir(tmp_path):
    defter = tmp_path / "brackets.jsonl"

    rapor = ks.tur(state_path=defter)

    assert rapor["ok"] is True
    assert rapor["semboller"] == [] and rapor["fiyat_kaynagi"] == []
    assert rapor["toparlama"]["bracket"] == 0
    assert ks.durum()["tur"] == rapor["tur"]
    # İzleme kapsamı durum dosyasında görünür (sürücü neyi izledi?).
    assert ks.durum()["semboller"] == []
    assert ks.durum()["fiyat_kaynagi"] == []


def test_tur_her_sembolu_ayri_fiyatla_izler(tmp_path):
    defter = tmp_path / "brackets.jsonl"
    _bracket(defter, "btc-1", "BTC_TRY")
    _bracket(defter, "eth-1", "ETH_TRY", giris=100.0, stop=95.0, hedef=110.0)
    cagrilar: list[tuple[str, float]] = []
    fiyatlar = {"BTC_TRY": 2_400_000.0, "ETH_TRY": 55_000.0}

    def _kontrol(symbol, fiyat, **_kw):
        cagrilar.append((symbol, float(fiyat)))
        return {"ok": True, "tetiklenen": [], "kapatilan": 0, "hata": 0}

    def _oku(symbol, **_kw):
        return {"ok": True, "fiyat": fiyatlar[symbol], "yas_sn": 5.0,
                "reason_code": ""}

    rapor = ks.tur(state_path=defter, fiyat_oku_fn=_oku, kontrol_fn=_kontrol)

    assert rapor["semboller"] == ["BTC_TRY", "ETH_TRY"]
    assert cagrilar == [("BTC_TRY", 2_400_000.0), ("ETH_TRY", 55_000.0)]
    assert rapor["toparlama"]["bracket"] == 2
    assert len(rapor["turlar"]) == 2
    assert all(k["ok"] for k in rapor["fiyat_kaynagi"])
    assert rapor["ok"] is True


def test_tur_bayat_fiyatta_izlemeyi_atlar(tmp_path):
    defter = tmp_path / "brackets.jsonl"
    _bracket(defter, "btc-1", "BTC_TRY")
    cagrildi: list[str] = []

    def _kontrol(symbol, fiyat, **_kw):        # çağrılmamalı
        cagrildi.append(symbol)
        return {"ok": True}

    rapor = ks.tur(state_path=defter,
                   fiyat_oku_fn=lambda symbol, **_k: {
                       "ok": False, "fiyat": None,
                       "reason_code": "taze_fiyat_yok"},
                   kontrol_fn=_kontrol)

    assert cagrildi == []
    assert rapor["semboller"] == ["BTC_TRY"]
    assert rapor["fiyat_kaynagi"][0]["reason_code"] == "taze_fiyat_yok"
    assert "yerel_izleme" not in rapor["turlar"][0]


def test_tur_gercek_dosyadan_okunan_fiyati_kullanir(tmp_path):
    defter = tmp_path / "brackets.jsonl"
    fiyat_dizini = tmp_path / "users"
    _bracket(defter, "btc-1", "BTC_TRY")
    _fiyat_dosyasi(fiyat_dizini, "BTC_TRY", 99_999.0, yas_sn=5)
    fiyatlar: list[float] = []

    def _kontrol(symbol, fiyat, **_kw):
        fiyatlar.append(float(fiyat))
        return {"ok": True, "tetiklenen": [], "kapatilan": 0, "hata": 0}

    ks.tur(state_path=defter, fiyat_oku_fn=lambda s, **k: ks.fiyat_oku(
        s, dizin=fiyat_dizini, **k), kontrol_fn=_kontrol)

    assert fiyatlar == [99_999.0]


def test_tur_okuyucu_patlasa_bile_tur_duser_mez(tmp_path):
    defter = tmp_path / "brackets.jsonl"
    _bracket(defter, "btc-1", "BTC_TRY")

    def _patla(symbol, **_kw):
        raise RuntimeError("okuyucu coktu")

    rapor = ks.tur(state_path=defter, fiyat_oku_fn=_patla)

    assert rapor["ok"] is True
    assert rapor["fiyat_kaynagi"][0]["ok"] is False
    assert rapor["fiyat_kaynagi"][0]["reason_code"] == "RuntimeError"
    assert ks.durum()["tur"] == rapor["tur"]

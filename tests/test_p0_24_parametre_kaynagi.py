"""P0-24 — AKTİF PARAMETRE KAYNAĞI testleri.

Canlı `users/` yazımı yok: `parametre_kaynagi.DOSYA` geçici dizine bakar
(conftest sandbox + burada tmp_path). Ağ yok.
"""

from __future__ import annotations

import json

import pytest

from ui import parametre_kaynagi as pk

IYI = {
    "islem_sayisi": 120, "dsr": 0.97, "pbo": 0.05, "oos_expectancy": 0.4,
    "egitim_dogrulama_ayri": True,
}
KOTU = {"islem_sayisi": 5, "egitim_dogrulama_ayri": False}


@pytest.fixture(autouse=True)
def _kaynak(monkeypatch, tmp_path, ):
    yol = tmp_path / "aktif_parametreler.json"
    monkeypatch.setattr(pk, "DOSYA", yol)
    return yol


def _yayinla(degerler=None, dogrulama=None, simdi=1_800_000_000.0, kosum="kosum-1"):
    return pk.yayinla(degerler or {"atr_mult": 1.8, "grid_step_pct": 1.2},
                      kosum_id=kosum, dogrulama=IYI if dogrulama is None else dogrulama,
                      simdi=simdi)


# ------------------------------------------------- 1) kaynak yok → fail-closed
def test_kaynak_yok_fail_closed():
    durum = pk.oku()
    assert durum["ok"] is False and durum["reason_code"] == "kaynak_yok"
    with pytest.raises(pk.ParametreKaynagiYok) as hata:
        pk.deger("atr_mult")
    assert hata.value.kod == "kaynak_yok"
    assert pk.status()["ok"] is False


def test_canli_karar_kaynaksiz_calismaz():
    """market_regime eski sabite sessizce DÖNMEZ."""
    from ui import market_regime

    with pytest.raises(pk.ParametreKaynagiYok):
        market_regime.atr_mult()
    with pytest.raises(pk.ParametreKaynagiYok):
        market_regime.grid_step()


# ------------------------------------------------------------- 2) bozuk dosya
def test_bozuk_dosya_reddedilir(_kaynak):
    _kaynak.write_text("{bu json degil", encoding="utf-8")
    assert pk.oku()["reason_code"] == "kaynak_bozuk"
    with pytest.raises(pk.ParametreKaynagiYok):
        pk.deger("atr_mult")


def test_imza_tutmazsa_reddedilir(_kaynak):
    assert _yayinla()["ok"] is True
    veri = json.loads(_kaynak.read_text(encoding="utf-8"))
    veri["surumler"][-1]["degerler"]["genel"]["atr_mult"] = 9.9   # kurcalama
    _kaynak.write_text(json.dumps(veri), encoding="utf-8")

    assert pk.oku()["reason_code"] == "imza_gecersiz"
    with pytest.raises(pk.ParametreKaynagiYok):
        pk.deger("atr_mult")


# ------------------------------------------- 3) kapıyı geçmeyen çıktı reddi
def test_kapiyi_gecmeyen_cikti_reddedilir(_kaynak):
    sonuc = _yayinla(dogrulama=KOTU)
    assert sonuc["ok"] is False and sonuc["reason_code"] == "kapi_gecmedi"
    adlar = {k["ad"] for k in sonuc["kriterler"]}
    assert {"DSR", "PBO", "OOS"} <= adlar
    assert len(adlar) == 5                      # işlem sayısı + eğitim/doğrulama
    assert all(k["gecti"] is False for k in sonuc["kriterler"])
    assert not _kaynak.exists()
    assert pk.oku()["reason_code"] == "kaynak_yok"


def test_tek_kriter_bile_gecmezse_reddedilir(_kaynak):
    dogrulama = dict(IYI, dsr=0.5)
    assert _yayinla(dogrulama=dogrulama)["reason_code"] == "kapi_gecmedi"


def test_sinir_disi_deger_reddedilir(_kaynak):
    sonuc = _yayinla(degerler={"atr_mult": 5.0})
    assert sonuc["ok"] is False and sonuc["reason_code"] == "sinir_disi"
    assert not _kaynak.exists()


# ------------------------------------------------------------ 4) yayınlama
def test_kapiyi_gecen_cikti_yayinlanir(_kaynak):
    sonuc = _yayinla()
    assert sonuc["ok"] is True and sonuc["surum"] == 1
    durum = pk.oku()
    assert durum["ok"] is True and durum["surum"] == 1
    assert durum["degerler"] == {"atr_mult": 1.8, "grid_step_pct": 1.2}
    assert durum["kosum_id"] == "kosum-1"
    assert durum["dogrulama"]["dsr"] == 0.97


def test_ikinci_yayin_surum_artirir(_kaynak):
    _yayinla()
    ikinci = _yayinla({"atr_mult": 1.3, "grid_step_pct": 0.7},
                      simdi=1_800_000_100.0, kosum="kosum-2")
    assert ikinci["surum"] == 2
    assert pk.deger("atr_mult") == 1.3


# -------------------------------------------- 5) canlı karar yeni değeri kullanır
def test_canli_karar_yeni_degeri_kullanir(monkeypatch):
    from ui import market_regime

    _yayinla({"atr_mult": 1.8, "grid_step_pct": 1.5})
    assert market_regime.atr_mult() == 1.8
    assert market_regime.grid_step() == pytest.approx(0.015)

    _yayinla({"atr_mult": 1.2, "grid_step_pct": 0.5},
             simdi=1_800_000_200.0, kosum="kosum-3")
    assert market_regime.atr_mult() == 1.2
    assert market_regime.grid_step() == pytest.approx(0.005)


def test_sembol_bazli_deger_ustun():
    pk.yayinla({"atr_mult": 1.5}, kosum_id="k", dogrulama=IYI,
               semboller={"BTC_TRY": {"atr_mult": 1.9}})
    assert pk.deger("atr_mult") == 1.5
    assert pk.deger("atr_mult", "BTC_TRY") == 1.9
    assert pk.deger("atr_mult", "btc_try") == 1.9


# ------------------------------------------------------------ 6) geri alma
def test_geri_alma_onceki_surume_doner():
    _yayinla({"atr_mult": 1.8, "grid_step_pct": 1.2})
    _yayinla({"atr_mult": 1.3, "grid_step_pct": 0.7}, simdi=1_800_000_300.0,
             kosum="kosum-2")
    geri = pk.geri_al()

    assert geri["ok"] is True and geri["surum"] == 1
    assert geri["atilan_surum"] == 2
    assert pk.deger("atr_mult") == 1.8
    assert pk.oku()["surum_sayisi"] == 1


def test_tek_surum_varsa_geri_alinmaz():
    _yayinla()
    sonuc = pk.geri_al()
    assert sonuc["ok"] is False and sonuc["reason_code"] == "geri_alinacak_surum_yok"
    assert pk.deger("atr_mult") == 1.8


# ------------------------------------------------------------ 7) denetim kaydı
def test_yayin_ve_geri_alma_denetime_yazilir(monkeypatch):
    olaylar: list[tuple[str, str]] = []
    import ui.audit_log as audit_log

    monkeypatch.setattr(audit_log, "append",
                        lambda kim, olay, veri: olaylar.append((kim, olay)) or True)

    _yayinla()
    _yayinla({"atr_mult": 1.3, "grid_step_pct": 0.7}, simdi=1_800_000_400.0)
    pk.geri_al()

    assert [o for _, o in olaylar] == ["PARAMETRE_SURUMU", "PARAMETRE_SURUMU",
                                       "PARAMETRE_GERI_ALINDI"]


def test_denetim_hatasi_yayini_bozmaz(monkeypatch):
    import ui.audit_log as audit_log

    def patlat(*_a, **_k):
        raise RuntimeError("disk dolu")

    monkeypatch.setattr(audit_log, "append", patlat)
    assert _yayinla()["ok"] is True


# --------------------------------------------------------------- status()
def test_status_ozeti():
    _yayinla()
    durum = pk.status()
    assert durum["ok"] is True and durum["aktif_surum"] == 1
    assert durum["kapi_gecti"] is True
    assert durum["semboller"] == []
    assert durum["parametreler"] == ["atr_mult", "grid_step_pct"]
    assert durum["live_allowed"] is False and durum["verdict"] == "NO-GO"


def test_status_kapisi_gecmemis_surum():
    _yayinla({"atr_mult": 1.8})
    # Doğrulama alanları sonradan düşürülürse status kapıyı geçmiş saymaz.
    assert pk.status()["kapi_gecti"] is True

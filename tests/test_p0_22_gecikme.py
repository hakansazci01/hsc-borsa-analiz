"""P0-22 — EMİR/API GECİKME ÖLÇÜMÜ testleri.

Gerçek bekleme YOK: süre `saat=` (perf_counter yerine), zaman damgası `simdi=`.
`users/` yazımı yok: `gecikme.DOSYA` tmp_path'e yönlendirilir.
"""

from __future__ import annotations

import json
import math

import pytest

from ui import gecikme


@pytest.fixture(autouse=True)
def _depo(monkeypatch, tmp_path):
    dosya = tmp_path / "gecikme.jsonl"
    monkeypatch.setattr(gecikme, "DOSYA", dosya)
    return dosya


class _Cfg:
    def __init__(self, deger):
        self._d = deger

    def get(self, *_a):
        return self._d


# ---------------------------------------------------------- 1) süre doğru mu
def test_olcum_dogru_ms_verir():
    anlar = iter([100.0, 100.250])          # 250 ms
    with gecikme.olc("tr_api:/open/v1/orders", saat=lambda: next(anlar),
                     simdi=1_800_000_000.0) as olcum:
        olcum.sonuc = "basarili"

    kayit = gecikme.kayitlar()[-1]
    assert kayit["ms"] == pytest.approx(250.0)
    assert kayit["uc"] == "tr_api:/open/v1/orders"
    assert kayit["sonuc"] == "basarili"
    assert kayit["at"] == pytest.approx(1_800_000_000.0)


def test_olc_cagri_calisma_suresini_olcer():
    anlar = iter([10.0, 10.040])
    sonuc = gecikme.olc_cagri("emir:tr_scalper", lambda: "cevap",
                              saat=lambda: next(anlar), simdi=5.0)
    assert sonuc == "cevap"
    assert gecikme.kayitlar()[-1]["ms"] == pytest.approx(40.0)


# ------------------------------------------------- 2) hata / zaman aşımı ayrı
def test_hata_ve_zaman_asimi_ayri_sayilir():
    anlar = iter([0.0, 1.000, 10.0, 12.000])

    def saat():
        return next(anlar)

    with pytest.raises(ValueError):
        gecikme.olc_cagri("x:hata", lambda: (_ for _ in ()).throw(ValueError("bozuk")),
                          saat=saat, simdi=1.0)
    with pytest.raises(TimeoutError):
        gecikme.olc_cagri("x:zaman", lambda: (_ for _ in ()).throw(TimeoutError("timed out")),
                          saat=saat, simdi=2.0)

    kayitlar = gecikme.kayitlar()
    assert kayitlar[0]["uc"] == "x:hata" and kayitlar[0]["sonuc"] == "hata"
    assert kayitlar[1]["uc"] == "x:zaman" and kayitlar[1]["sonuc"] == "zaman_asimi"

    ozet = gecikme.ozet()["uclar"]
    assert ozet["x:hata"]["hata"] == 1 and ozet["x:hata"]["zaman_asimi"] == 0
    assert ozet["x:zaman"]["zaman_asimi"] == 1 and ozet["x:zaman"]["hata"] == 0


def test_ikili_sonuc_zaman_asimini_tanir():
    assert gecikme.ikili_sonuc((True, {"ok": 1})) == "basarili"
    assert gecikme.ikili_sonuc((False, "HTTP 500")) == "hata"
    assert gecikme.ikili_sonuc((False, "read timed out")) == "zaman_asimi"


def test_dekorator_donus_degerini_degistirmez():
    @gecikme.olculu("demo", sonuc_fn=gecikme.ikili_sonuc)
    def cagri(path="/x"):
        return False, "timeout"

    anlar = iter([0.0, 0.100])
    import ui.gecikme as g

    eski = g.time.perf_counter
    g.time.perf_counter = lambda: next(anlar)
    try:
        assert cagri("/x") == (False, "timeout")
    finally:
        g.time.perf_counter = eski

    kayit = gecikme.kayitlar()[-1]
    assert kayit["uc"] == "demo:/x" and kayit["sonuc"] == "zaman_asimi"


# ---------------------------------------------------------------- 3) p95
def test_p95_dogru_hesaplanir():
    for ms in range(1, 21):                  # 1..20 ms
        gecikme.kaydet("u:1", float(ms), simdi=1.0, esik=10_000.0)

    ozet = gecikme.ozet()["uclar"]["u:1"]
    assert ozet["adet"] == 20
    assert ozet["ortalama_ms"] == pytest.approx(10.5)
    # nearest-rank: ceil(0.95*20)=19 → 19. sıra (1 tabanlı) = 19 ms
    assert ozet["p95_ms"] == pytest.approx(19.0)
    assert ozet["en_yavas_ms"] == pytest.approx(20.0)
    assert math.ceil(0.95 * 20) == 19


def test_en_yavas_uc_bulunur():
    gecikme.kaydet("hizli", 5.0, simdi=1.0, esik=10_000.0)
    gecikme.kaydet("yavas", 900.0, simdi=2.0, esik=10_000.0)
    assert gecikme.ozet()["en_yavas_uc"] == "yavas"


# -------------------------------------------------------- 4) eşik + denetim
def test_config_esigi_okunur():
    assert gecikme.esik_ayari(_Cfg(900))["deger"] == 900.0
    assert gecikme.esik_ayari(_Cfg(None))["deger"] == gecikme.VARSAYILAN_ESIK_MS
    bozuk = gecikme.esik_ayari(_Cfg("abc"))
    assert bozuk["ok"] is False and bozuk["deger"] == gecikme.VARSAYILAN_ESIK_MS
    assert gecikme.esik_ms() == 1500.0        # config.yaml değeri


def test_esik_asimi_uyari_uretir(monkeypatch, tmp_path):
    import ui.audit_log as audit_log

    yazilan: list[dict] = []
    monkeypatch.setattr(audit_log, "append",
                        lambda u, e, p: yazilan.append(dict(p)) or True)
    monkeypatch.setattr(audit_log, "AUDIT_FILE", str(tmp_path / "audit.jsonl"))

    gecikme.kaydet("emir:tr_scalper:/open/v1/orders", 2500.0, simdi=10.0)
    assert any(k["code"] == "latency_slow" for k in yazilan)

    yazilan.clear()
    gecikme.kaydet("hizli:cagri", 50.0, simdi=11.0)
    assert yazilan == []


# -------------------------------------------------------- 5) dosya sınırlı
def test_dosya_sinirli_kalir(_depo):
    for i in range(gecikme.MAKS_KAYIT + 40):
        gecikme.kaydet("u:1", float(i), simdi=float(i), esik=1e9)

    satirlar = _depo.read_text(encoding="utf-8").splitlines()
    assert len(satirlar) == gecikme.MAKS_KAYIT
    kayitlar = gecikme.kayitlar()
    assert kayitlar[0]["ms"] == pytest.approx(40.0)      # en eskiler atıldı
    assert kayitlar[-1]["ms"] == pytest.approx(float(gecikme.MAKS_KAYIT + 39))


def test_bozuk_satir_okumayi_bozmaz(_depo):
    _depo.write_text('{"uc": "a", "ms": 1}\n{bozuk\n{"uc": "b", "ms": 2}\n',
                     encoding="utf-8")
    assert [k["uc"] for k in gecikme.kayitlar()] == ["a", "b"]


# ------------------------------------------------------------ 6) panel status
def test_status_ozet_sunuyor():
    gecikme.kaydet("tr_api:/x", 100.0, simdi=1.0, esik=10_000.0)
    durum = gecikme.status()

    assert durum["esik_ms"] == 1500.0
    assert durum["kayit_sayisi"] == 1 and durum["maks_kayit"] == gecikme.MAKS_KAYIT
    assert durum["ozet"]["uclar"]["tr_api:/x"]["adet"] == 1
    assert durum["son"][-1]["uc"] == "tr_api:/x"
    assert durum["live_allowed"] is False
    # Sır/değer yok: yalnız uç adı, ms, sonuç, zaman.
    assert set(durum["son"][-1]) == {"uc", "ms", "sonuc", "at"}


# --------------------------------------------------- 7) gerçek çağrı noktaları
def test_tr_api_cagrisi_olculur(monkeypatch):
    from ui import binance_tr_bot as b
    import ui.order_gate as order_gate

    monkeypatch.setattr(order_gate, "guard", lambda *a, **k: (False, "not_armed"))
    ok, veri = b._request("/open/v1/orders", signed=False, method="POST")

    assert ok is False
    kayit = gecikme.kayitlar()[-1]
    assert kayit["uc"] == "tr_api:/open/v1/orders"
    assert kayit["sonuc"] == "hata"          # reddedilen çağrı başarı sayılmaz
    assert kayit["ms"] >= 0.0


def test_gateway_emir_yolu_olculur(monkeypatch):
    from ui import order_gateway as gw

    monkeypatch.setattr(gw, "guard_order", lambda *a, **k: (True, "gateway_ok", {}))
    monkeypatch.setattr(gw, "_defterli_gonder",
                        lambda *a, **k: (False, {"msg": "zaman aşımı"}))
    monkeypatch.setattr(gw, "_mark_arrival", lambda: None)
    import ui.order_integrity as oi

    monkeypatch.setattr(oi, "intent_id", lambda *a, **k: "x")
    monkeypatch.setattr(oi, "record", lambda *a, **k: None)

    gw.send_payload({"symbol": "BTC_TRY", "side": 0, "quantity": "1"},
                    path=gw.ORDER_PATH, request_fn=lambda *a, **k: (True, {}),
                    strategy="test", symbol="BTC_TRY")

    kayit = gecikme.kayitlar()[-1]
    assert kayit["uc"].startswith("emir:test:")
    assert kayit["sonuc"] == "hata"

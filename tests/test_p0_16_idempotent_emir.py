"""P0-16 — emir gönderimi idempotent: aynı niyet en fazla bir gerçek emir.

Ağ çağrıları MOCK; canlı emir yok, users/ yazımı yok (defter tmp_path).
"""

from __future__ import annotations

from ui import emir_defteri as ed


class SahteBorsa:
    """request_fn taklidi: çağrıları ve client order id'leri kaydeder."""

    def __init__(self, cevaplar=None):
        self.cagrilar: list[dict] = []
        self.cevaplar = list(cevaplar or [])

    def __call__(self, path, payload, **kw):
        self.cagrilar.append(dict(payload))
        cevap = self.cevaplar.pop(0) if self.cevaplar else (
            True, {"code": 0, "data": {"orderId": 1, "executedQty": payload.get("quantity", "0")}})
        if isinstance(cevap, BaseException):
            raise cevap
        return cevap


def _gonder(borsa, defter, **kw):
    veri = dict(payload={"symbol": "BTC_TRY", "side": 0, "quantity": "1",
                         "type": 2},
                sym="BTC_TRY", taraf="BUY", qty=1.0, price=None,
                strategy="tr_scalper", request_fn=borsa,
                path="/open/v1/order", defter_path=defter,
                bar_time="2026-12-08 10:00")
    veri.update(kw)
    return ed.gonder(**veri)


# ------------------------------------------------------------------ 1) tek emir
def test_ayni_niyet_iki_kez_tek_ag_cagrisi(tmp_path):
    borsa = SahteBorsa()
    defter = tmp_path / "pending_orders.jsonl"

    ok1, s1 = _gonder(borsa, defter)
    ok2, s2 = _gonder(borsa, defter)

    assert ok1 is True and len(borsa.cagrilar) == 1
    assert ok2 is False and s2["duplicate"] is True
    assert s2["state"] == "gonderildi" and s2["sent"] is False
    assert len(borsa.cagrilar) == 1  # ikinci kez AĞA ÇIKILMADI


def test_client_order_id_deterministik_ve_gonderiliyor(tmp_path):
    borsa = SahteBorsa()
    defter = tmp_path / "p.jsonl"
    ok, sonuc = _gonder(borsa, defter)

    assert ok is True
    cid = borsa.cagrilar[0]["newClientOrderId"]
    anahtar = ed.niyet_anahtari("BTC_TRY", "BUY", 1.0, None, "tr_scalper",
                                "2026-12-08 10:00")
    assert cid == ed.client_order_id(anahtar) == sonuc["client_order_id"]
    assert len(cid) == 32


def test_niyet_anahtari_zaman_penceresine_duyarli():
    a = ed.niyet_anahtari("BTC_TRY", "BUY", 1, 100, "s", "2026-12-08 10:00")
    b = ed.niyet_anahtari("BTC_TRY", "BUY", 1, 100, "s", "2026-12-08 10:00")
    c = ed.niyet_anahtari("BTC_TRY", "BUY", 1, 100, "s", "2026-12-08 10:05")
    assert a == b and a != c


# ------------------------------------------------------- 2) bilinmeyen sonuç
def test_timeout_korlemesine_resend_yok_ve_mutabakat(tmp_path):
    defter = tmp_path / "p.jsonl"
    borsa = SahteBorsa([TimeoutError("timed out")])

    ok, sonuc = _gonder(borsa, defter)
    assert ok is False and sonuc["unknown"] is True
    assert len(borsa.cagrilar) == 1  # retry YOK

    anahtar = sonuc["intent_key"]
    assert ed.durum(anahtar, defter)["state"] == "bilinmiyor"

    # Borsa "doldu" diyor → dolduruldu; yeni emir gönderilmez.
    sonuc_mut = ed.mutabakat(
        lambda key, cid: {"durum": "dolduruldu", "filled_qty": 1.0},
        path=defter)
    assert sonuc_mut["cozulen"] == 1 and sonuc_mut["resend"] == []
    assert ed.durum(anahtar, defter)["state"] == "dolduruldu"
    ok2, s2 = _gonder(borsa, defter)
    assert ok2 is False and s2["duplicate"] is True
    assert len(borsa.cagrilar) == 1


def test_mutabakat_yoksa_ancak_sure_gecince_tek_resend(tmp_path):
    defter = tmp_path / "p.jsonl"
    borsa = SahteBorsa([TimeoutError("timeout")])
    ok, sonuc = _gonder(borsa, defter)
    anahtar = sonuc["intent_key"]

    # Süre geçmedi → resend YOK.
    erken = ed.mutabakat(lambda k, c: {"durum": "yok"}, path=defter, ttl_s=90)
    assert erken["resend"] == [] and ed.durum(anahtar, defter)["state"] == "bilinmiyor"

    # Süre geçti → TEK resend hakkı, AYNI client order id.
    gec = ed.mutabakat(lambda k, c: {"durum": "yok"}, path=defter, ttl_s=0)
    assert len(gec["resend"]) == 1
    assert gec["resend"][0]["client_order_id"] == sonuc["client_order_id"]

    borsa2 = SahteBorsa()
    ok2, s2 = _gonder(borsa2, defter)
    assert ok2 is True and len(borsa2.cagrilar) == 1
    assert borsa2.cagrilar[0]["newClientOrderId"] == sonuc["client_order_id"]

    # Üçüncü kez gönderim yok.
    ok3, s3 = _gonder(borsa2, defter)
    assert ok3 is False and s3["duplicate"] is True and len(borsa2.cagrilar) == 1


# ------------------------------------------------------- 3) borsa duplicate
def test_borsa_duplicate_derse_tek_emir(tmp_path):
    borsa = SahteBorsa([(False, {"code": -1007, "msg": "Duplicate order sent"})])
    defter = tmp_path / "p.jsonl"
    ok, sonuc = _gonder(borsa, defter)

    # F16 — exchange duplicate `ok=true` ile KARIŞTIRILMAZ; ayrı
    # `duplicate_intent`, `ok=false`. No new order; query ile reconcile.
    assert ok is False
    assert sonuc["duplicate"] is True
    assert sonuc["reason_code"] == "duplicate_intent"
    assert ed.durum(sonuc["intent_key"], defter)["state"] == "duplicate"
    assert len(borsa.cagrilar) == 1


def test_borsa_duplicate_plain_string_derse_tek_emir(tmp_path):
    """F16 — plain-string exchange rejection `-2010 Duplicate...`."""
    borsa = SahteBorsa([(False, "HTTP 400: -2010 Duplicate order sent")])
    defter = tmp_path / "p.jsonl"
    ok, sonuc = _gonder(borsa, defter)

    assert ok is False
    assert isinstance(sonuc, dict)
    assert sonuc["duplicate"] is True
    assert sonuc["reason_code"] == "duplicate_intent"
    assert ed.durum(sonuc["intent_key"], defter)["state"] == "duplicate"
    assert len(borsa.cagrilar) == 1


# ---------------------------------------------------------- 4) kısmi dolum
def test_kismi_dolum_kalan_dogru(tmp_path):
    borsa = SahteBorsa([(True, {"code": 0, "data": {"orderId": 7,
                                                   "executedQty": "0.4"}})])
    defter = tmp_path / "p.jsonl"
    ok, sonuc = _gonder(borsa, defter, qty=1.0)
    assert ok is True
    anahtar = sonuc["intent_key"]

    ed.kismi_dolum(anahtar, dolan=0.4, kalan=0.6, path=defter)
    assert ed.kalan(anahtar, defter) == 0.6
    kayit = ed.durum(anahtar, defter)
    assert kayit["filled_qty"] == 0.4 and kayit["partial"] is True
    # Tek niyet kaydı: dolan kısım ayrı niyet olarak SAYILMAZ.
    assert len(ed.durumlar(defter)) == 1


# ------------------------------------------------------------- 5) iptal
def test_iptal_sonrasi_resend_yok(tmp_path):
    borsa = SahteBorsa()
    defter = tmp_path / "p.jsonl"
    ok, sonuc = _gonder(borsa, defter)
    anahtar = sonuc["intent_key"]

    ed.guncelle(anahtar, "iptal", path=defter,
                client_order_id=sonuc["client_order_id"])
    ok2, s2 = _gonder(borsa, defter)
    assert ok2 is False and s2["duplicate"] is True
    assert s2["state"] == "iptal" and len(borsa.cagrilar) == 1


# --------------------------------------------------- 6) defter yazılamazsa
def test_defter_yazilamazsa_fail_closed(tmp_path):
    engel = tmp_path / "engel"
    engel.write_text("dosya", encoding="utf-8")  # dizin değil → yazılamaz
    borsa = SahteBorsa()
    ok, sonuc = _gonder(borsa, engel / "p.jsonl")

    assert ok is False
    assert sonuc["msg"] == "idempotency_defteri_yazilamadi"
    assert sonuc["sent"] is False and "defter_yazilamadi" in sonuc["reason"]
    assert borsa.cagrilar == []  # emir ÇIKMADI


def test_gateway_katmani_denetime_yaziyor(tmp_path, monkeypatch):
    """send_payload sarmalayıcısı reddi denetime yazar (tek kapı)."""
    from ui import order_gateway as og

    kayitlar: list[tuple] = []
    monkeypatch.setattr(og, "_audit", lambda kod, detay=None: kayitlar.append((kod, detay)))
    defter = tmp_path / "p.jsonl"
    monkeypatch.setattr(ed, "PENDING_ORDERS", defter)

    borsa = SahteBorsa()
    ok1, _ = og._defterli_gonder({"symbol": "BTC_TRY", "side": 0, "quantity": "1"},
                                 path="/open/v1/order", request_fn=borsa,
                                 sym="BTC_TRY", taraf="BUY", qty=1.0,
                                 price=None, strategy="tr_scalper",
                                 bar_time="2026-12-08 10:00")
    ok2, s2 = og._defterli_gonder({"symbol": "BTC_TRY", "side": 0, "quantity": "1"},
                                  path="/open/v1/order", request_fn=borsa,
                                  sym="BTC_TRY", taraf="BUY", qty=1.0,
                                  price=None, strategy="tr_scalper",
                                  bar_time="2026-12-08 10:00")
    assert ok1 is True and ok2 is False and s2["duplicate"] is True
    assert kayitlar and kayitlar[-1][0] == "duplicate_intent"
    assert len(borsa.cagrilar) == 1


def test_ozet_bilinmiyor_listeler(tmp_path):
    defter = tmp_path / "p.jsonl"
    borsa = SahteBorsa([TimeoutError("timeout")])
    _gonder(borsa, defter)
    ozet = ed.ozet(defter)
    assert ozet["niyet"] == 1
    assert ozet["durumlar"]["bilinmiyor"] == 1
    assert len(ozet["bilinmiyor"]) == 1

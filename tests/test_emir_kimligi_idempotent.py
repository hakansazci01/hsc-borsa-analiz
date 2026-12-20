"""Emir kimliği idempotentliği — çağıranın client order id'si tek doğruluk.

Ağ YOK, gerçek emir YOK: tüm istekler sahte; defter tmp_path'te.
"""
from __future__ import annotations

from app.services import paper_engine as pe
from ui import emir_defteri as ed
from ui import order_gateway as og


class SahteBorsa:
    def __init__(self, cevaplar=None):
        self.cagrilar: list[dict] = []
        self.cevaplar = list(cevaplar or [])

    def __call__(self, path, payload, **kw):
        self.cagrilar.append(dict(payload))
        cevap = self.cevaplar.pop(0) if self.cevaplar else (
            True, {"code": 0, "data": {"orderId": 1}})
        if isinstance(cevap, BaseException):
            raise cevap
        return cevap


def _payload(cid=None, symbol="BTC_TRY", side=0):
    p = {"symbol": symbol, "side": side, "quantity": "1", "type": 2}
    if cid is not None:
        p["newClientOrderId"] = cid
    return p


def _gonder(borsa, defter, *, payload=None, sym="BTC_TRY", taraf="BUY",
            qty=1.0, bar_time="2026-12-19 10:00", **kw):
    veri = dict(payload=payload if payload is not None else _payload(),
                sym=sym, taraf=taraf, qty=qty, price=None,
                strategy="tr_scalper", request_fn=borsa,
                path="/open/v1/order", defter_path=defter, bar_time=bar_time)
    veri.update(kw)
    return ed.gonder(**veri)


def test_cagiranin_client_order_id_defterde_ve_borsada_ayni(tmp_path):
    defter = tmp_path / "p.jsonl"
    borsa = SahteBorsa()
    ok, sonuc = _gonder(borsa, defter, payload=_payload("musteri-emir-123"))

    assert ok is True and sonuc["client_order_id"] == "musteri-emir-123"
    assert borsa.cagrilar[0]["newClientOrderId"] == "musteri-emir-123"
    kayit = ed.durum(sonuc["intent_key"], defter)
    assert kayit["client_order_id"] == "musteri-emir-123"
    assert kayit["state"] == "gonderildi"

    # Aynı istemci kimliğiyle ikinci gönderim: ağa çıkılmaz.
    ok2, s2 = _gonder(borsa, defter, payload=_payload("musteri-emir-123"))
    assert ok2 is False and s2["duplicate"] is True
    assert s2["reason_code"] == "duplicate_intent"
    assert s2["client_order_id"] == "musteri-emir-123"
    assert len(borsa.cagrilar) == 1

    # Açık parametre de aynı şekilde tek doğruluk olur.
    b2 = SahteBorsa()
    ok3, s3 = _gonder(b2, defter, payload=_payload(), sym="ETH_TRY",
                      client_order_id="param-cid-9", bar_time="2026-12-19 10:01")
    assert ok3 is True and s3["client_order_id"] == "param-cid-9"
    assert b2.cagrilar[0]["newClientOrderId"] == "param-cid-9"
    assert ed.durum(s3["intent_key"], defter)["client_order_id"] == "param-cid-9"


def test_yeniden_deneme_ayni_kimlik_korunur_ve_cakisma_engellenir(tmp_path):
    defter = tmp_path / "p.jsonl"
    borsa = SahteBorsa([TimeoutError("timed out")])
    payload = _payload("retry-cid-abc")
    ok, sonuc = _gonder(borsa, defter, payload=payload)
    assert ok is False and sonuc["unknown"] is True
    assert sonuc["client_order_id"] == "retry-cid-abc"
    assert len(borsa.cagrilar) == 1

    # TTL sonrası tek resend hakkı; kimlik AYNI kalır.
    mut = ed.mutabakat(lambda k, c: {"durum": "yok"}, path=defter, ttl_s=0)
    assert len(mut["resend"]) == 1
    assert mut["resend"][0]["client_order_id"] == "retry-cid-abc"

    b2 = SahteBorsa()
    ok2, s2 = _gonder(b2, defter, payload=payload)
    assert ok2 is True and len(b2.cagrilar) == 1
    assert b2.cagrilar[0]["newClientOrderId"] == "retry-cid-abc"
    assert s2["client_order_id"] == "retry-cid-abc"

    # Farklı zaman kovasına düşen tekrar aynı kimlikle YENİ EMİR AÇAMAZ.
    ok3, s3 = _gonder(b2, defter, payload=payload,
                      bar_time="2026-12-19 10:05")
    assert ok3 is False and s3["duplicate"] is True
    assert s3["reason_code"] == "client_order_id_cakismasi"
    assert s3["client_order_id"] == "retry-cid-abc"
    assert len(b2.cagrilar) == 1
    assert len(ed.durumlar(defter)) == 1


def test_farkli_niyet_ayni_kimlik_ve_gecersiz_kimlik_reddedilir(tmp_path):
    defter = tmp_path / "p.jsonl"
    borsa = SahteBorsa()
    ok, s1 = _gonder(borsa, defter, payload=_payload("ortak-kimlik"))
    assert ok is True and s1["client_order_id"] == "ortak-kimlik"

    ok2, s2 = _gonder(borsa, defter,
                      payload=_payload("ortak-kimlik", symbol="ETH_TRY"),
                      sym="ETH_TRY", taraf="SELL", bar_time="2026-12-19 10:02")
    assert ok2 is False and s2["duplicate"] is True
    assert s2["reason_code"] == "client_order_id_cakismasi"
    assert s2["state"] == "gonderildi"
    assert len(borsa.cagrilar) == 1
    assert len(ed.durumlar(defter)) == 1

    ok3, s3 = _gonder(borsa, defter, payload=_payload("gecersiz kimlik!"),
                      sym="XRP_TRY", bar_time="2026-12-19 10:03")
    assert ok3 is False and s3["reason_code"] == "gecersiz_client_order_id"
    assert s3["sent"] is False
    assert len(borsa.cagrilar) == 1
    assert len(ed.durumlar(defter)) == 1


def test_denetim_ve_ozet_kaniti(tmp_path, monkeypatch):
    defter = tmp_path / "p.jsonl"
    monkeypatch.setattr(ed, "PENDING_ORDERS", defter)
    olaylar: list[tuple[str, dict]] = []
    monkeypatch.setattr(og, "_audit",
                        lambda r, d=None: olaylar.append((r, dict(d or {}))))
    borsa = SahteBorsa()

    def gonder(sym="BTC_TRY", cid="audit-cid-1", taraf="BUY"):
        return og._defterli_gonder(
            _payload(cid, symbol=sym), path="/open/v1/order",
            request_fn=borsa, sym=sym, taraf=taraf, qty=1.0, price=None,
            strategy="tr_scalper", bar_time="2026-12-19 10:04")

    ok, s = gonder()
    assert ok is True
    ok2, s2 = gonder()
    assert ok2 is False and s2["duplicate"] is True
    ok3, s3 = gonder(sym="ETH_TRY", cid="audit-cid-1")
    assert ok3 is False and s3["reason_code"] == "client_order_id_cakismasi"
    assert len(borsa.cagrilar) == 1

    adlar = [a for a, _ in olaylar]
    assert "duplicate_intent" in adlar
    assert "client_order_id_cakismasi" in adlar
    cakisma = next(d for a, d in olaylar if a == "client_order_id_cakismasi")
    assert cakisma["client_order_id"] == "audit-cid-1"

    oz = ed.ozet(defter)
    assert oz["niyet"] == 1
    assert oz["client_order_id_tekil"] == 1
    assert oz["client_order_id_cakismasi"] == 0
    assert oz["yeniden_gonderim"] == 0
    assert oz["denemeler"] == 1
    assert oz["durumlar"]["gonderildi"] == 1


def test_paper_modda_ayni_niyet_tek_dolum_ve_gercek_deftere_yazilmaz(
        tmp_path, monkeypatch):
    monkeypatch.setattr(pe, "STATE_DIR", tmp_path / "paper")
    monkeypatch.setattr(pe, "_guard", lambda: "")
    defter = tmp_path / "pending_orders.jsonl"
    monkeypatch.setattr(ed, "PENDING_ORDERS", defter)

    def al(niyet):
        return pe.calistir("hakan", symbol="BTC_TRY", side="BUY", qty=2.0,
                           price=100.0, stop=95.0, target=150.0,
                           niyet=niyet, guard_atla=True,
                           simdi=1_800_000_000.0)

    ilk = al("paper-cid-1")
    ikinci = al("paper-cid-1")
    assert ilk["ok"] is True and ilk["reason_code"] == "doldu"
    assert ikinci["ok"] is True and ikinci["reason_code"] == "tekrar"
    assert ikinci["idempotent"] is True
    assert ikinci["fill"]["niyet"] == ilk["fill"]["niyet"] == "paper-cid-1"
    durum = pe.ozet("hakan")
    assert durum["dolum_sayisi"] == 1
    assert sum(float(p["qty"]) for p in durum["pozisyonlar"]) == 2.0
    # Paper emri gerçek emir niyeti defterine hiç yazılmaz.
    assert not defter.exists()
    assert ed.ozet(defter)["niyet"] == 0

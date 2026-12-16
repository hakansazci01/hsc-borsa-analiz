"""P0-71/P0-72 açığı: limit girişte beklemesiz takip ve kısmi dolum iptali."""
from __future__ import annotations

import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import entry_orders as eo  # noqa: E402


@pytest.fixture()
def ortam(tmp_path, monkeypatch):
    monkeypatch.setattr(eo, "TAKIP_FILE", tmp_path / "takip.json")
    monkeypatch.setattr(eo, "DENETIM_FILE", tmp_path / "denetim.jsonl")
    eo._TAKIPLER.clear()
    yield tmp_path
    eo._TAKIPLER.clear()


def _saat():
    an = [1000.0]
    return an, (lambda: an[0])


def _takip(an_fn, *, status, cancel=None, market=None, fallback="cancel",
           timeout=30.0, qty=1.0):
    iptaller = []

    def _cancel(oid):
        iptaller.append(oid)
        return (cancel or {"ok": True})

    return eo.LimitGiris(
        "BTC_TRY", 0, qty, 5, 99.5, fallback=fallback, timeout_sec=timeout,
        status_fn=status, cancel_fn=_cancel,
        market_fn=market or (lambda *a, **kw: {"ok": False}),
        now_fn=an_fn), iptaller


def test_tam_dolum(ortam):
    an, now = _saat()
    t, iptaller = _takip(now, status=lambda o: {
        "ok": True, "data": {"executedQty": "1.0", "status": "FILLED"}})
    r = t.poll()
    assert r["durum"] == "doldu" and r["ok"] is True
    assert r["filled_qty"] == 1.0 and r["remaining_qty"] == 0.0
    assert iptaller == []


def test_kismi_dolumda_kalan_iptal(ortam):
    an, now = _saat()
    t, iptaller = _takip(now, status=lambda o: {
        "ok": True, "data": {"executedQty": "0.4", "status": "PARTIALLY_FILLED"}})
    r = t.poll()
    assert r["durum"] == "kismi_iptal" and r["filled_qty"] == 0.4
    assert r["remaining_qty"] == 0.6 and iptaller == [5]
    # terminal: tekrar yoklama ikinci iptal üretmez
    r2 = t.poll()
    assert r2["durum"] == "kismi_iptal" and iptaller == [5]


def test_zaman_asimi_cancel(ortam):
    an, now = _saat()
    t, iptaller = _takip(now, status=lambda o: {
        "ok": True, "data": {"executedQty": "0", "status": "NEW"}})
    an[0] = 1000.0 + 31
    r = t.poll()
    assert r["durum"] == "iptal" and r["reason"] == "zaman_asimi"
    assert iptaller == [5]


def test_taninmayan_yanit_fail_closed_ve_denetim(ortam):
    an, now = _saat()
    t, iptaller = _takip(now, status=lambda o: {"ok": False, "reason": "bozuk_yanit"})
    r = t.poll()
    assert r["durum"] == "hata" and r["ok"] is False
    assert iptaller == [5]
    satirlar = [json.loads(x) for x in
                eo.DENETIM_FILE.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert any(s["olay"] == "hata" and s["order_id"] == 5 for s in satirlar)


def test_dolu_der_ama_dolum_alani_yoksa_hata(ortam):
    an, now = _saat()
    t, iptaller = _takip(now, status=lambda o: {
        "ok": True, "data": {"status": "FILLED"}})
    r = t.poll()
    assert r["durum"] == "hata" and r["reason"] == "dolum_alani_yok"
    assert iptaller == [5]


def test_fallback_market(ortam):
    an, now = _saat()
    pazar = []

    def _market(sym, yon, qty):
        pazar.append((sym, yon, qty))
        return {"ok": True, "data": {"data": {"executedQty": "1.0"}}}

    t, iptaller = _takip(now, fallback="market", market=_market,
                         status=lambda o: {"ok": True,
                                           "data": {"executedQty": "0", "status": "NEW"}})
    an[0] = 1000.0 + 31
    r = t.poll()
    assert r["durum"] == "market_fallback" and r["filled_qty"] == 1.0
    assert iptaller == [5] and pazar == [("BTC_TRY", 0, 1.0)]


def test_giris_emri_beklemeden_doner(ortam, monkeypatch):
    monkeypatch.setattr(eo, "_limit_fiyat", lambda *a: 99.5)

    def _uyku(*a):
        raise AssertionError("bekle=False uyumamalı")

    r = eo.giris_emri(
        "BTC_TRY", 0, 1.0, ref_price=100.0,
        settings={"entry_order_type": "limit"},
        order_fn=lambda *a, **kw: {"ok": True, "data": {"data": {"orderId": 5}}},
        status_fn=lambda oid: {"ok": True,
                               "data": {"executedQty": "0", "status": "NEW"}},
        cancel_fn=lambda oid: {"ok": True}, sleep_fn=_uyku,
        bekle=False, arka_plan=False)
    assert r["ok"] is True and r["pending"] is True and r["order_id"] == 5
    assert eo.takip_listesi()[0]["durum"] == "acik"


def test_takipler_yukle_ve_yokla(ortam):
    (ortam / "takip.json").write_text(json.dumps({"5": {
        "sembol": "BTC_TRY", "yon": 0, "qty": 1.0, "order_id": 5,
        "limit": 99.5, "fallback": "cancel", "timeout_sec": 30.0,
        "baslangic": 1000.0, "durum": "acik"}}), encoding="utf-8")
    an = [2000.0]
    n = eo.takipler_yukle(
        status_fn=lambda o: {"ok": True, "data": {"executedQty": "0", "status": "NEW"}},
        cancel_fn=lambda o: {"ok": True}, market_fn=lambda *a, **kw: {"ok": False},
        now_fn=lambda: an[0])
    assert n == 1
    r = eo.takipler_yokla()[0]
    assert r["durum"] == "iptal" and r["reason"] == "zaman_asimi"

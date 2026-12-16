"""Yedek kuyruk 2 — maker limit çıkış yolu ve başabaş: icra bilgisi yoksa taker."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import fee_model, tr_scalper  # noqa: E402


def _kayit_say(monkeypatch):
    kayitlar = []
    monkeypatch.setattr(tr_scalper, "_record_sell",
                        lambda *a, **kw: kayitlar.append((a, kw)) or {"ok": True})
    return kayitlar


def test_maker_icra_bilgisi_yoksa_satis_kaydedilmez(monkeypatch):
    kayitlar = _kayit_say(monkeypatch)
    monkeypatch.setattr(tr_scalper, "order_status",
                        lambda oid: {"ok": True, "data": {}})
    r = tr_scalper.confirm_limit_fill(5, "BTC_TRY", 1.0, "test")
    assert r["pending"] is True and kayitlar == []


def test_sifir_dolumda_pending_ve_satis_yok(monkeypatch):
    kayitlar = _kayit_say(monkeypatch)
    monkeypatch.setattr(tr_scalper, "order_status", lambda oid: {
        "ok": True, "data": {"executedQty": "0", "status": "NEW"}})
    r = tr_scalper.confirm_limit_fill(5, "BTC_TRY", 1.0, "test")
    assert r["pending"] is True and kayitlar == []


def test_sorgu_hatasinda_pending_ve_satis_yok(monkeypatch):
    kayitlar = _kayit_say(monkeypatch)
    monkeypatch.setattr(tr_scalper, "order_status",
                        lambda oid: {"ok": False, "reason": "borsa_yok"})
    r = tr_scalper.confirm_limit_fill(5, "BTC_TRY", 1.0, "test")
    assert r["pending"] is True and "borsa_yok" in r["reason"]
    assert kayitlar == []


def test_dolum_varsa_dolan_miktarla_kaydeder(monkeypatch):
    kayitlar = _kayit_say(monkeypatch)
    monkeypatch.setattr(tr_scalper, "order_status", lambda oid: {
        "ok": True, "data": {"executedQty": "0.4", "executedPrice": "10"}})
    monkeypatch.setattr(tr_scalper, "price", lambda s: 10.0)
    monkeypatch.setattr(tr_scalper, "asset_balance", lambda a: 0.4)
    tr_scalper.confirm_limit_fill(5, "BTC_TRY", 1.0, "test")
    assert len(kayitlar) == 1
    assert kayitlar[0][0][1] == 0.4  # qty = gerçekten dolan


def test_basabas_bilinmeyen_icrada_taker_muhafazakar():
    taker = fee_model.basabas_fiyat(100.0, execution="taker")
    maker = fee_model.basabas_fiyat(100.0, execution="maker")
    assert maker < taker
    for bilinmeyen in ("", None, "bilinmeyen", "LIMIT"):
        assert fee_model.basabas_fiyat(100.0, execution=bilinmeyen) == taker

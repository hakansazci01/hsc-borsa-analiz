"""Maker iptal izi: TTL iptali, başarısız iptalde yuvayı koruma, özet ve bozuk kayıt."""
from __future__ import annotations

import json
import pathlib
import sys
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import auth, audit_log, maker_emir as me, tr_scalper  # noqa: E402


@pytest.fixture()
def ortam(tmp_path, monkeypatch):
    monkeypatch.setattr(me, "STATE", tmp_path / "bekleyen.json")
    monkeypatch.setattr(auth, "USERS_DIR", tmp_path / "users")
    from ui import binance_tr_bot

    monkeypatch.setattr(binance_tr_bot, "_request",
                        lambda *a, **kw: (False, {"code": -1}))
    return tmp_path


def _bekleyen(tmp_path, order_id="5", yas=None):
    ts = time.time() - (me.TTL_SEC + 10 if yas is None else yas)
    (tmp_path / "bekleyen.json").write_text(
        json.dumps({"BTC_TRY": {"order_id": order_id, "ts": ts,
                                "price": 100.0, "qty": 1.0}}), encoding="utf-8")


def test_ttl_iptali_iz_birakir(ortam, monkeypatch):
    _bekleyen(ortam)
    monkeypatch.setattr(tr_scalper, "cancel_order",
                        lambda order_id=None, **kw: {"ok": True})
    assert "BTC_TRY" in me.suresi_gecenleri_iptal_et()
    o = me.iptal_ozeti()
    assert o["dagilim"].get("ttl_timeout") == 1
    assert o["son"][0]["order_id"] == "5" and o["son"][0]["gecen_sn"] >= me.TTL_SEC


def test_iptal_basarisizsa_yuva_korunur(ortam, monkeypatch):
    _bekleyen(ortam)
    monkeypatch.setattr(tr_scalper, "cancel_order",
                        lambda order_id=None, **kw: {"ok": False, "reason": "borsa_yok"})
    me.suresi_gecenleri_iptal_et()
    assert "BTC_TRY" in me._yukle()  # emir açık olabilir: yuva silinmedi
    assert me.iptal_ozeti()["dagilim"].get("borsa_yok") == 1


def test_bos_defter_ozeti(ortam):
    o = me.iptal_ozeti()
    assert o == {"sayi": 0, "dagilim": {}, "son": []}


def test_bozuk_denetim_satirlari_cokertmez(ortam, monkeypatch):
    monkeypatch.setattr(audit_log, "recent", lambda *a, **kw: [
        None, {}, {"type": "X"}, {"type": me.IZ_TIP, "neden": None}])
    o = me.iptal_ozeti()
    assert o["sayi"] == 1 and o["dagilim"] == {"bilinmiyor": 1}


def test_iz_alanlari_kalici_yazilir(ortam):
    me._iz("iptal", sembol="X_TRY", order_id=9, neden="test", gecen_sn=12.34)
    o = me.iptal_ozeti()
    assert o["sayi"] == 1
    r = o["son"][0]
    assert r["sembol"] == "X_TRY" and r["order_id"] == "9"
    assert r["neden"] == "test" and r["gecen_sn"] == 12.3

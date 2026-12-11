"""::DEV — kullanıcı onaylı BNB→TRY dönüşümü: SAT yönü ve yarı miktar."""
from __future__ import annotations

import time
from pathlib import Path

from ui import bnb_try_donusum as bd
from ui import sembol_katalogu as _kat


def _fiyat(monkeypatch):
    monkeypatch.setattr(_kat, "guncel_fiyat",
                        lambda s: {"ok": True, "fiyat": 28000.0, "ts": 0})


def test_plan_yari_bnb_ve_gercek_fiyat(monkeypatch):
    _fiyat(monkeypatch)
    monkeypatch.setattr(bd.ts, "asset_balance", lambda a: 0.02336168 if a == "BNB" else 24.408)
    monkeypatch.setattr(bd.ts, "available_try", lambda: 24.408)
    monkeypatch.setattr(bd.ts, "price", lambda s: 28000.0)
    monkeypatch.setattr(bd.ts, "_filters", lambda s: {"step": 0.0001})
    p = bd.plan()
    assert p["gecerli"] is True
    assert p["miktar"] == 0.0116
    assert p["bnb"] == 0.02336168
    assert p["tutar_try"] > 300


def test_convert_sadece_sat_yonuyle_arm_eder(monkeypatch):
    _fiyat(monkeypatch)
    # Etkileşimli insan oturumu taklit edilir (onay yalnız orada üretilir).
    monkeypatch.setattr(bd, "_insan_oturumu", lambda: True)
    monkeypatch.setattr(bd.ts, "asset_balance", lambda a: 0.02336168 if a == "BNB" else 24.408)
    monkeypatch.setattr(bd.ts, "available_try", lambda: 24.408)
    monkeypatch.setattr(bd.ts, "price", lambda s: 28000.0)
    monkeypatch.setattr(bd.ts, "_filters", lambda s: {"step": 0.0001})
    monkeypatch.setattr(bd.order_gate, "trip_reason", lambda: "")
    monkeypatch.setattr(bd.binance_tr_bot, "is_local_armed", lambda: True)
    arm = {}
    monkeypatch.setattr(bd.order_gate, "arm_user_order",
                        lambda **kw: (arm.update(kw) or (True, "ok")))
    sat = {}
    monkeypatch.setattr(bd.ts, "sell",
                        lambda s, q, r, **kw: (
                            sat.update({"symbol": s, "qty": q, "reason": r,
                                        "price_limit": kw.get("price_limit")})
                            or {"ok": True, "data": {"orderId": 7}}))
    monkeypatch.setattr(bd.ke, "_write", lambda row: row)
    r = bd.convert("misafir")
    assert r["ok"] is True
    assert arm["side"] == "SELL"
    assert arm["symbol"] == "BNB_TRY"
    assert arm["qty"] == 0.0116
    assert sat["symbol"] == "BNB_TRY" and sat["qty"] == 0.0116
    assert sat["price_limit"] > 0  # market emri reddedildiği için limit


def test_kill_switch_veya_arm_kapali_engeller(monkeypatch):
    _fiyat(monkeypatch)
    monkeypatch.setattr(bd.ts, "asset_balance", lambda a: 0.02 if a == "BNB" else 24.0)
    monkeypatch.setattr(bd.ts, "price", lambda s: 28000.0)
    monkeypatch.setattr(bd.ts, "_filters", lambda s: {"step": 0.0001})
    monkeypatch.setattr(bd.order_gate, "trip_reason", lambda: "kill_switch")
    assert bd.convert("misafir")["ok"] is False
    monkeypatch.setattr(bd.order_gate, "trip_reason", lambda: "")
    monkeypatch.setattr(bd.binance_tr_bot, "is_local_armed", lambda: False)
    assert bd.convert("misafir")["ok"] is False


def test_sayfa_baglantisi_ve_sat_yonu():
    root = Path(__file__).resolve().parent.parent
    mod = (root / "ui" / "tr_scalper.py").read_text(encoding="utf-8")
    assert "int(side) == 1" in mod  # Binance TR: 1=SAT
    assert '"SELL" if int(side) == 1 else "BUY"' in mod
    from ui import sinyal_sozlesmesi as ss

    s = ss.Sinyal(symbol="BNB_TRY", side=ss.Side.SELL, qty=1.0,
                  price=100.0, strategy="test", ts=time.time())
    payload = ss.emir_yuku(s, tip=1)
    assert payload["side"] == 1  # Binance TR: 1=SAT
    emir = (root / "ui" / "kullanici_emir.py").read_text(encoding="utf-8")
    assert 'side_int = 0 if side == "BUY" else 1' in emir  # 0=AL, 1=SAT
    page = (root / "app_pages" / "kullanici_karari.py").read_text(encoding="utf-8")
    assert "bnb_try_donusum" in page and "BNB'Yİ SAT / TRY'YE ÇEVİR" in page


def test_convert_arka_planda_onay_uretmez(monkeypatch):
    """Arka plan döngüsü (Streamlit oturumu yok) kendi onayını ÜRETEMEZ."""
    _fiyat(monkeypatch)
    monkeypatch.setattr(bd.ts, "asset_balance",
                        lambda a: 0.02 if a == "BNB" else 24.0)
    monkeypatch.setattr(bd.ts, "price", lambda s: 28000.0)
    monkeypatch.setattr(bd.ts, "_filters", lambda s: {"step": 0.0001, "tick": 1.0})
    monkeypatch.setattr(bd.order_gate, "trip_reason", lambda: "")
    monkeypatch.setattr(bd.binance_tr_bot, "is_local_armed", lambda: True)
    cagri = []
    monkeypatch.setattr(bd.order_gate, "arm_user_order",
                        lambda **kw: cagri.append(kw) or (True, "ok"))
    monkeypatch.setattr(bd, "_insan_oturumu", lambda: False)
    r = bd.convert("misafir")
    assert r["ok"] is False and "İnsan oturumu" in r["reason"]
    assert cagri == []  # onay üretilmedi, satış denenmedi

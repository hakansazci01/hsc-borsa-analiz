# -*- coding: utf-8 -*-
"""::DEV — gerçek komisyon ölçümü ve sat→al churn filtresi."""
from __future__ import annotations

import time
from pathlib import Path

from ui import fee_guard as fg


def test_live_fees_gercek_tr_oranlari(monkeypatch):
    fg._CACHE["data"] = None
    monkeypatch.setattr(fg, "_request", lambda *a, **k: None) if hasattr(fg, "_request") else None
    from ui import binance_tr_bot as bt

    monkeypatch.setattr(bt, "_request", lambda *a, **k: (True, {
        "code": 0, "data": {"fiatMakerCommission": "0.001000",
                            "fiatTakerCommission": "0.002000"}}))
    r = fg.live_fees()
    assert r["ok"] is True and r["taker_pct"] == 0.002 and r["maker_pct"] == 0.001
    assert fg.round_trip_taker_pct() == 0.004


def test_can_buy_yeni_sembol_ve_eski_satis(monkeypatch, tmp_path):
    monkeypatch.setattr(fg, "STATE", tmp_path / "son.json")
    assert fg.can_buy("XRP_TRY", 0.60)[0] is True
    fg.record_sell("XRP_TRY", 0.60)
    assert fg.can_buy("XRP_TRY", 0.61)[0] is False   # komisyon karşılanmadı
    assert fg.can_buy("XRP_TRY", 0.63)[0] is True    # +0.02 puan → izin
    assert fg.can_buy("SOL_TRY", 0.60)[0] is True    # başka sembol etkilenmez


def test_suresi_dolan_kilit(monkeypatch, tmp_path):
    monkeypatch.setattr(fg, "STATE", tmp_path / "son.json")
    fg.record_sell("XRP_TRY", 0.60)
    p = tmp_path / "son.json"
    import json

    d = json.loads(p.read_text(encoding="utf-8"))
    d["XRP_TRY"]["ts"] = time.time() - fg.COOLDOWN_SEC - 1
    p.write_text(json.dumps(d), encoding="utf-8")
    assert fg.can_buy("XRP_TRY", 0.60)[0] is True


def test_gercek_satis_komisyon_frenine_bildirilir():
    # ::DEV — gerçek satışta record_sell çağrılmazsa XRP 5 dk'da bir geri alınıyordu.
    root = Path(__file__).resolve().parent.parent
    ke = (root / "ui" / "kullanici_emir.py").read_text(encoding="utf-8")
    motor = (root / "ui" / "olasilik_motor.py").read_text(encoding="utf-8")
    assert "_fg.record_sell(symbol, probability)" in ke
    assert "probability=_prob" in motor
    assert fg.COOLDOWN_SEC >= 1800


def test_motor_baglantisi():
    root = Path(__file__).resolve().parent.parent
    m = (root / "ui" / "olasilik_motor.py").read_text(encoding="utf-8")
    assert "fee_guard as _fg" in m and "_fg.can_buy(" in m
    assert "rotasyon as _rz1" in m and "_rz1.record_sell(" in m

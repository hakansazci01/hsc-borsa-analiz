"""P0-67 — maliyet dahil başabaş stop testleri (ağ yok, sabit veri)."""
from __future__ import annotations

import time as _t

import pytest

from ui import fee_model
from ui import olasilik_motor as om
from ui import quick_profit as qp


def _risk_cfg():
    return {"risk": {"commission_pct": 0.0015, "maker_commission_pct": 0.0010,
                     "spread_pct": 0.0010, "slippage_pct": 0.0010,
                     "tax_pct": 0.0, "financing_pct": 0.0}}


def test_taker_basabas_girisin_ustunde_ve_net_negatif_degil():
    model = fee_model.from_config(_risk_cfg())
    assert model["round_trip_taker_pct"] == pytest.approx(0.006)
    from ui import fee_model as fm
    # sell_decision varsayılan taker turunu config.yaml'dan okur → 0.60 puan
    now = _t.time()
    pos = {"entry": 100.0, "qty": 1.0, "entry_ts": now, "locked_sl": 0.0}
    act, _, _, locked = qp.sell_decision(pos, {"price": 100.8, "rsi": 50},
                                         None, now)
    assert act == "PARTIAL"
    assert locked > 100.0
    # config.yaml taker turu üzerinden tam seviye
    beklenen = fm.basabas_fiyat(100.0, execution="taker")
    assert locked == pytest.approx(beklenen)
    assert locked > 100.0
    # bu seviyeden çıkış net ≥ 0 (taker maliyet = 0,60 puan)
    cost_puan = float(fm.from_config().get("round_trip_taker_pct", 0.0)) * 100.0
    net_puan = (locked / 100.0 - 1.0) * 100.0 - cost_puan
    assert net_puan >= -1e-9


def test_maker_basabas_daha_dusuk_ama_net_negatif_degil():
    now = _t.time()
    pos = {"entry": 100.0, "qty": 1.0, "entry_ts": now, "locked_sl": 0.0,
           "execution": "maker"}
    act, _, _, locked_maker = qp.sell_decision(pos, {"price": 100.8, "rsi": 50},
                                               None, now)
    assert act == "PARTIAL"
    taker = fee_model.basabas_fiyat(100.0, execution="taker")
    maker = fee_model.basabas_fiyat(100.0, execution="maker")
    assert maker < taker
    assert locked_maker == pytest.approx(maker)
    assert locked_maker > 100.0
    cost_maker_puan = float(
        fee_model.from_config().get("round_trip_maker_pct", 0.0)) * 100.0
    net_puan = (locked_maker / 100.0 - 1.0) * 100.0 - cost_maker_puan
    assert net_puan >= -1e-9
    # config.yaml maker oranı 0.0010 → tur 0.40 puan
    assert cost_maker_puan == pytest.approx(0.40)


def test_maliyet_sifir_eski_davranis_girise_esit():
    assert fee_model.basabas_fiyat(100.0, cost_pct=0.0) == 100.0
    assert fee_model.basabas_fiyat(100.0, execution="maker",
                                   cost_pct=0.0) == 100.0
    entry = 100.0
    # olasilik_motor: cost_pct=0 → +1R başabaş stop eski davranış gibi girişte
    assert om.pozisyon_stopu(entry, 102.0, 103.0, 2.0,
                             cost_pct=0.0) == pytest.approx(entry)
    # maliyetli hali girişin üstünde
    assert om.pozisyon_stopu(entry, 102.0, 103.0, 2.0,
                             cost_pct=0.006) == pytest.approx(100.6)


def test_olasilik_motor_ve_quick_profit_ayni_yardimciyi_kullanir(monkeypatch):
    cagri = {"n": 0, "arg": []}
    orijinal = fee_model.basabas_fiyat

    def _sarmal(entry, execution="taker", settings=None, cost_pct=None):
        cagri["n"] += 1
        cagri["arg"].append((entry, execution, cost_pct))
        return orijinal(entry, execution=execution, settings=settings,
                        cost_pct=cost_pct)

    monkeypatch.setattr(fee_model, "basabas_fiyat", _sarmal)
    s = om.pozisyon_stopu(100.0, 102.0, 103.0, 2.0, cost_pct=0.006)
    assert s == pytest.approx(100.6)
    now = _t.time()
    _, _, _, locked = qp.sell_decision(
        {"entry": 100.0, "qty": 1.0, "entry_ts": now, "locked_sl": 0.0},
        {"price": 100.8, "rsi": 50}, None, now)
    assert locked >= 100.0
    assert cagri["n"] == 2
    # olasilik_motor maliyeti açıkça geçirir; quick_profit execution seçer
    assert cagri["arg"][0][0] == 100.0
    assert cagri["arg"][0][2] == pytest.approx(0.006)
    assert cagri["arg"][1][1] in ("taker", "maker")


def test_kar_koruma_esigi_degismedi():
    now = _t.time()
    base = {"entry": 100.0, "qty": 1.0, "entry_ts": now, "locked_sl": 0.0}
    # %0.8 altında (0.7) kâr koruma stop'u kurulmaz
    act, _, _, locked = qp.sell_decision(base, {"price": 100.7, "rsi": 50},
                                         None, now)
    assert act == "HOLD" and locked == 0.0
    # %1.2'de kilit en az maliyet dahil başabaş (girişin üstünde)
    act, _, _, locked2 = qp.sell_decision(base, {"price": 101.2, "rsi": 50},
                                          None, now)
    assert locked2 >= fee_model.basabas_fiyat(100.0, execution="taker")

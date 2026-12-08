"""P0-15 — emir kuralları borsaya gitmeden uygulanır (tek doğrulama noktası).

Ağ çağrısı YOK, canlı emir YOK, users/ yazımı YOK.
"""

from __future__ import annotations

import pytest

from ui import emir_kurallari as ek

PHRASE = "CANLI-EMIR-ONAYLIYORUM"
FILTERS = {"minQty": 0.001, "stepSize": 0.001, "tickSize": 0.01,
           "minNotional": 10.0}
META = {
    "step": 0.001, "min_qty": 0.001, "tick": 0.01, "min_notional": 10.0,
    "band_min": 90.0, "band_max": 110.0, "band_source": "venue",
    "circuit_breaker": False,
    "t_plus_2": {"satis_bloke": False, "etiket": "T+2 takas (satış yasağı değil)"},
}


def _emir(**kw):
    veri = {"symbol": "THYAO", "side": "BUY", "qty": 100.0, "price": 100.0,
            "notional": 10000.0}
    veri.update(kw)
    return veri


# --------------------------------------------------------------- ret kodları
def test_gecerli_emir_gecer():
    karar = ek.validate(_emir(), META)
    assert karar["ok"] is True and karar["reason_code"] == "gecerli"
    assert karar["muaf"] is False
    assert karar["notes"]["devre_kesici"] == "kapali"
    assert "T+2" in karar["notes"]["t_plus_2"]


def test_bant_disi_ret():
    karar = ek.validate(_emir(price=150.0, notional=15000.0), META)
    assert karar["ok"] is False
    assert karar["reason_code"] == "fiyat_bandi_disi"
    assert karar["notes"]["band_max"] == 110.0


def test_lot_adimi_ret():
    karar = ek.validate(_emir(qty=100.0005), META)
    assert karar["reason_code"] == "lot_adedi_gecersiz"


def test_min_adet_alti_ret():
    karar = ek.validate(_emir(qty=0.0005, price=100.0, notional=0.05), META)
    assert karar["reason_code"] == "lot_adedi_gecersiz"


def test_tick_ret():
    karar = ek.validate(_emir(price=100.005, notional=10000.5), META)
    assert karar["reason_code"] == "fiyat_adimi_gecersiz"


def test_metadata_yok_fail_closed():
    for meta in ({}, None, {"step": 0.001}, {"step": 0.001, "min_qty": 0.001}):
        karar = ek.validate(_emir(), meta, strict=True)
        assert karar["ok"] is False
        assert karar["reason_code"] == "metadata_yok"


def test_bant_ve_devre_bilgisi_yokken_strict_red():
    dar = {k: v for k, v in META.items() if k not in ("band_min", "band_max",
                                                      "circuit_breaker")}
    karar = ek.validate(_emir(), dar, strict=True)
    assert karar["reason_code"] == "metadata_yok"
    assert "band" in karar["eksik"] or karar["notes"].get("devre_kesici") == "bilinmiyor"


def test_devre_kesici_aktif_ret():
    karar = ek.validate(_emir(), {**META, "circuit_breaker": True})
    assert karar["reason_code"] == "devre_kesici_aktif"


def test_asgari_tutar_alti():
    karar = ek.validate(_emir(qty=0.01, price=100.0, notional=1.0), META)
    assert karar["reason_code"] == "asgari_tutar_alti"


# ------------------------------------------------------------------ muafiyet
def test_sell_kapatma_bant_disi_muaf():
    """Panik çıkış kilitlenmesin: risk azaltan emir bant/devre/T+2'den muaf."""
    karar = ek.validate(
        _emir(side="SELL", price=50.0, notional=5000.0, kapatma=True),
        {**META, "circuit_breaker": True,
         "t_plus_2": {"satis_bloke": True, "etiket": "T+2"}})
    assert karar["ok"] is True and karar["muaf"] is True
    assert karar["notes"]["muafiyet"] == "azaltan_emir"


def test_iptal_muaf():
    karar = ek.validate(_emir(iptal=True), None)
    assert karar["ok"] is True and karar["muaf"] is True


def test_t_plus_2_varsayilan_blok_degil():
    """T+2 takas süresidir; aynı gün satış yasak değil → blok YOK."""
    karar = ek.validate(_emir(), META)
    assert karar["ok"] is True
    assert "satış yasağı değil" in karar["notes"]["t_plus_2"]


def test_t_plus_2_metada_blok_varsa_ret():
    karar = ek.validate(_emir(), {**META, "t_plus_2": {"satis_bloke": True}})
    assert karar["reason_code"] == "t_plus_2_bloke"


# ------------------------------------------------------- emir yolu entegrasyon
def _limits(**overrides):
    cfg = {"live": True, "armed": True,
           "symbol_whitelist": ["BTC_TRY", "ETH_TRY"],
           "max_order_try": 50.0, "max_notional_try": 50.0, "max_qty": 1000000,
           "price_collar_pct": 1.0, "max_orders_per_minute": 5,
           "min_seconds_between_orders": 1, "session_start": "00:00",
           "session_end": "23:59", "data_max_age_sec": 10,
           "approval_phrase": PHRASE, "max_open_positions": 1,
           "max_exposure_pct": 20}
    cfg.update(overrides)
    return cfg


@pytest.fixture
def armed(monkeypatch, tmp_path):
    from ui import kill_switch as ks
    from ui import order_gateway as og
    from ui import order_integrity as oi

    monkeypatch.setattr(og, "limits", _limits)
    monkeypatch.setenv("BOT_LIVE_CONFIRM", "1")
    monkeypatch.setenv("BOT_LIVE_ARM", "1")
    monkeypatch.setattr(ks, "FILE", tmp_path / "KILL_SWITCH")
    monkeypatch.setattr(ks, "HALT_FILE", tmp_path / "HALT_STATE")
    monkeypatch.setattr(ks, "LOG", tmp_path / "kill_switch.log")
    monkeypatch.setattr(ks, "LEGACY_PATHS",
                        (tmp_path / "STOP", tmp_path / "TR_SCALPER_STOP"))
    monkeypatch.setattr(oi, "RECON_STATE", tmp_path / "reconciliation_state.json")
    monkeypatch.setattr(oi, "LEDGER", tmp_path / "order_intents.jsonl")
    monkeypatch.setattr(og, "_state", lambda: {"arrivals": []})
    monkeypatch.setattr(og, "_save_state", lambda d: None)
    monkeypatch.setattr(og, "_audit", lambda *a, **k: None)
    oi.mark_reconciled({"qty": 0.0, "open_orders": 0},
                       {"qty": 0.0, "open_orders": 0})
    return tmp_path


def _order(**overrides):
    base = {"symbol": "BTC_TRY", "side": "BUY", "qty": 0.4, "price": 100.0,
            "reference_price": 100.0, "reference_age_sec": 1,
            "session_armed": True, "phrase": PHRASE, "filters": FILTERS}
    base.update(overrides)
    return base


def test_gateway_lot_ihlali_tek_motordan(armed):
    from ui import order_gateway as og

    ok, kod, detay = og.guard_order(**_order(qty=0.4005))
    assert (ok, kod) == (False, "qty_limit")
    assert detay["kural"] == "lot_adedi_gecersiz"  # denetim gerekçesi


def test_gateway_metadata_yok_fail_closed(armed):
    from ui import order_gateway as og

    kw = _order()
    kw.pop("filters")
    ok, kod, detay = og.guard_order(**kw)
    assert (ok, kod) == (False, "filters_missing")
    assert detay["kural"] == "metadata_yok"


def test_gateway_tick_ihlali(armed):
    from ui import order_gateway as og

    ok, kod, detay = og.guard_order(**_order(price=100.005))
    assert (ok, kod) == (False, "invalid_number")
    assert detay["kural"] == "fiyat_adimi_gecersiz"


def test_gateway_gecerli_emir(armed):
    from ui import order_gateway as og

    assert og.guard_order(**_order()) == (True, "gateway_ok",
                                          {"symbol": "BTC_TRY", "source": ""})


def test_ikinci_kopya_kontrol_kalmadi():
    """Eski filtre kontrolü silindi — tek motor ui.emir_kurallari."""
    from ui import order_gateway as og

    assert not hasattr(og, "_filter_breach")
    kodlar = [c for c in ek.REASON_CODES]
    assert {"fiyat_bandi_disi", "lot_adedi_gecersiz", "fiyat_adimi_gecersiz",
            "devre_kesici_aktif", "t_plus_2_bloke", "metadata_yok"} <= set(kodlar)
    assert set(kodlar) <= set(og.REASON_CODES) | {"gecerli", "asgari_tutar_alti"}

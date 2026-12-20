"""İş 3/4 — Risk limitleri: günlük zarar, drawdown, açık pozisyon, sembol sınırı.

Her limit için aşım yeni girişi durdurur; limit altında giriş geçer; kapatma
(SELL/kapatma=True) muaf kalır. Tüm yollar tmp_path; canlı emir yok.
"""
from __future__ import annotations

import json

import pytest

from ui import bildirimler
from ui import kill_switch as ks
from ui import portfoy_riski as pr
from ui import risk_brakes as rb


def _ayar(**kw):
    return {**pr.VARSAYILAN, "gecerli": True, **kw}


@pytest.fixture(autouse=True)
def _izole(monkeypatch, tmp_path):
    monkeypatch.setattr(rb, "STATE", tmp_path / "rb.json")
    monkeypatch.setattr(ks, "FILE", tmp_path / "KILL_SWITCH")
    monkeypatch.setattr(ks, "HALT_FILE", tmp_path / "HALT_STATE")
    monkeypatch.setattr(ks, "LOG", tmp_path / "kill_switch.log")
    monkeypatch.setattr(ks, "LEGACY_PATHS", (tmp_path / "STOP",))
    monkeypatch.setattr(bildirimler, "FILE", tmp_path / "bildirim.jsonl")
    rb.STATE.write_text(json.dumps({
        "day": rb.today(), "day_open_balance": 1000.0,
        "day_peak_balance": 1000.0, "day_realized_pnl": 0.0,
        "day_unrealized_pnl": 0.0}), encoding="utf-8")
    return tmp_path


def _gec(**kw):
    veri = dict(side="BUY", pozisyonlar=[], yeni_sembol="BTC_TRY",
                yeni_nominal=10.0, balance=1000.0, ayar=_ayar())
    veri.update(kw)
    return rb.yeni_giris_kapisi(**veri)


def test_config_varsayilanlari_muhafazakar():
    a = pr.ayarlar()
    assert a["gecerli"] is True
    assert a["max_open_positions"] == 3
    assert a["max_same_symbol_positions"] == 1
    assert a["max_total_position_pct"] == 0.40


def test_limit_altinda_giris_gecer():
    r = _gec()
    assert r["ok"] is True and r["kod"] == "ok" and r["yeni_giris"] is True
    assert r["live_allowed"] is False


def test_gunluk_zarar_limiti_asimi_girisi_durdurur_uyari_uretir():
    st = json.loads(rb.STATE.read_text(encoding="utf-8"))
    st["day_realized_pnl"] = -10.0          # %1 < %3
    rb.STATE.write_text(json.dumps(st), encoding="utf-8")
    assert _gec()["ok"] is True

    st["day_realized_pnl"] = -30.0          # %3 tamamı
    rb.STATE.write_text(json.dumps(st), encoding="utf-8")
    r = _gec()
    assert r["ok"] is False and r["kod"] == "daily_loss"
    rows = bildirimler.liste(10)
    assert rows and all(r["onem"] == "kritik" for r in rows)
    assert any(r["kaynak"] == "durdurma" and
               r["anahtar"] == "durdurma:gunluk_zarar" for r in rows)
    assert bildirimler.dry_run() is True


def test_drawdown_limiti_asimi_girisi_durdurur():
    st = json.loads(rb.STATE.read_text(encoding="utf-8"))
    st["day_peak_balance"] = 1000.0
    rb.STATE.write_text(json.dumps(st), encoding="utf-8")
    # %5 düşüş (%8 altında) geçer.
    assert _gec(balance=950.0)["ok"] is True
    # %8 düşüş limiti aşar.
    r = _gec(balance=920.0)
    assert r["ok"] is False and r["kod"] == "drawdown"


def test_toplam_acik_pozisyon_siniri():
    poz = [{"symbol": f"S{i}", "notional": 50.0} for i in range(2)]
    ayar = _ayar(max_open_positions=2, max_total_position_pct=0.9)
    r = _gec(pozisyonlar=poz, ayar=ayar, yeni_nominal=10.0)
    assert r["ok"] is False and r["kod"] == "portfoy_limiti"
    assert "azami acik pozisyon" in r["mesaj"]
    # Limit altı (1 pozisyon) geçer.
    assert _gec(pozisyonlar=poz[:1], ayar=ayar, yeni_nominal=10.0)["ok"] is True


def test_sembol_basina_sinir():
    poz = [{"symbol": "BTC_TRY", "notional": 50.0}]
    r = _gec(pozisyonlar=poz, yeni_sembol="BTC_TRY",
             ayar=_ayar(max_same_symbol_positions=1))
    assert r["ok"] is False and "ayni sembol" in r["mesaj"]
    # Farklı sembol geçer.
    assert _gec(pozisyonlar=poz, yeni_sembol="ETH_TRY",
                ayar=_ayar(max_same_symbol_positions=1))["ok"] is True


def test_toplam_nominal_siniri():
    poz = [{"symbol": "A", "notional": 350.0}]
    r = _gec(pozisyonlar=poz, yeni_nominal=100.0,
             ayar=_ayar(max_total_position_pct=0.40))
    assert r["ok"] is False and "toplam nominal" in r["mesaj"]


def test_kapatma_ve_sell_limiten_muaf():
    st = json.loads(rb.STATE.read_text(encoding="utf-8"))
    st["day_realized_pnl"] = -500.0
    rb.STATE.write_text(json.dumps(st), encoding="utf-8")
    assert _gec()["ok"] is False
    r = _gec(side="SELL", ayar=_ayar())
    assert r["ok"] is True and r["kod"] == "kapatma_muaf"
    assert _gec(kapatma=True)["ok"] is True


def test_order_gateway_limit_asiminda_satis_surer(monkeypatch, tmp_path):
    from ui import order_gateway as og
    from ui import order_integrity as oi

    cfg = {"live": True, "armed": True, "symbol_whitelist": ["BTC_TRY"],
           "max_order_try": 50.0, "max_notional_try": 50.0,
           "max_qty": 1000000, "price_collar_pct": 1.0,
           "max_orders_per_minute": 5, "min_seconds_between_orders": 1,
           "session_start": "00:00", "session_end": "23:59",
           "data_max_age_sec": 10, "approval_phrase": "CANLI-EMIR-ONAYLIYORUM",
           "max_open_positions": 5, "max_exposure_pct": 20}
    monkeypatch.setattr(og, "limits", lambda: cfg)
    monkeypatch.setenv("BOT_LIVE_CONFIRM", "1")
    monkeypatch.setenv("BOT_LIVE_ARM", "1")
    monkeypatch.setattr(oi, "RECON_STATE", tmp_path / "oi_recon.json")
    monkeypatch.setattr(oi, "LEDGER", tmp_path / "intents.jsonl")
    monkeypatch.setattr(og, "_state", lambda: {"arrivals": []})
    monkeypatch.setattr(og, "_save_state", lambda d: None)
    monkeypatch.setattr(og, "_audit", lambda *a, **k: None)
    monkeypatch.setattr(rb, "portfolio_balance", lambda: 1000.0)
    oi.mark_reconciled({"qty": 0.0, "open_orders": 0},
                       {"qty": 0.0, "open_orders": 0})
    st = json.loads(rb.STATE.read_text(encoding="utf-8"))
    st["day_realized_pnl"] = -100.0
    rb.STATE.write_text(json.dumps(st), encoding="utf-8")

    def order(side="BUY"):
        return og.guard_order(
            symbol="BTC_TRY", side=side, qty=0.4, price=100.0,
            reference_price=100.0, reference_age_sec=1,
            session_armed=True, phrase="CANLI-EMIR-ONAYLIYORUM",
            filters={"minQty": 0.001, "stepSize": 0.001,
                     "tickSize": 0.01, "minNotional": 10.0})

    assert order("BUY")[1] == "daily_loss"
    assert order("SELL")[1] == "gateway_ok"

"""P0-11 — olay blackout'u emir kapısına bağlı (giriş RED, risk azaltan serbest).

Ağ yok: takvim enjekte edilir / taklit edilir. Saatler sabittir.
"""
from __future__ import annotations

import time
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from ui import event_risk as er
from ui import order_gate as og
from ui import order_gateway as gw

SIMDI = datetime(2026, 12, 7, 12, 0, 0).astimezone()


def _olay(saat: datetime, ad: str = "TÜFE Enflasyon") -> dict:
    return {"Time": saat.strftime("%H:%M"), "Country": "TÜRKİYE",
            "Importance": "high", "Event": ad}


def _consent(side: str = "BUY") -> dict:
    return {"symbol": "BTC_TRY", "side": side, "qty": 1.0,
            "expires": time.time() + 60}


@pytest.fixture()
def gw_hazir(monkeypatch):
    """Gateway zinciri: kill/HALT kapalı, onay geçerli, denetim yakalanır."""
    from ui import gate_alerts
    from ui import kill_switch
    from ui import state_store

    denetim: list[tuple[str, dict]] = []
    monkeypatch.setattr(kill_switch, "is_active", lambda: False)
    monkeypatch.setattr(kill_switch, "is_halted", lambda: (False, ""))
    monkeypatch.setattr(state_store, "audit",
                        lambda event, payload=None: denetim.append((event, payload or {})))
    monkeypatch.setattr(gate_alerts, "record_if_new",
                        lambda trip, source="og", **k: {"ok": True, "recorded": True})
    return denetim


def _takvim(monkeypatch, olaylar, hata=None):
    monkeypatch.setattr(er, "today_events_checked", lambda: (list(olaylar), hata))


# ---------------- veri katmanı: pencere ve sınırlar
def test_pencere_ici_aktif_ve_kod():
    b = er.blackout(simdi=SIMDI, olaylar=[_olay(SIMDI + timedelta(minutes=5))])
    assert b["durum"] == "active" and b["aktif"] is True
    assert b["yeni_giris_engelli"] is True and b["kod"] == "event_blackout"
    assert b["olay"]["event"] == "TÜFE Enflasyon"
    assert b["kalan_dk"] == pytest.approx(5.0, abs=1.1)
    assert b["pencere_kalan_dk"] == pytest.approx(10.0, abs=1.1)


def test_pencere_siniri_tam_kenar():
    """±15 dk TAM kenar aktif; 16 dk dışı pasif."""
    for dakika in (15, -15):
        b = er.blackout(simdi=SIMDI,
                        olaylar=[_olay(SIMDI + timedelta(minutes=dakika))])
        assert b["aktif"] is True, dakika
        assert b["kod"] == "event_blackout"
    for dakika in (16, -16):
        b = er.blackout(simdi=SIMDI,
                        olaylar=[_olay(SIMDI + timedelta(minutes=dakika))])
        assert b["aktif"] is False, dakika
        assert b["yeni_giris_engelli"] is False and b["kod"] is None


def test_bos_takvim_serbest_okunamayan_takvim_kapali():
    bos = er.blackout(simdi=SIMDI, olaylar=[])
    assert bos["veri"] == "bos" and bos["durum"] == "none"
    assert bos["yeni_giris_engelli"] is False

    hatali = er.blackout(simdi=SIMDI, olaylar=[], hata="ConnectionError: x")
    assert hatali["veri"] == "okunamadi" and hatali["durum"] == "unavailable"
    assert hatali["yeni_giris_engelli"] is True
    assert hatali["kod"] == "event_data_unavailable"


def test_sonraki_olay_bilgisi():
    b = er.blackout(simdi=SIMDI, olaylar=[
        _olay(SIMDI + timedelta(minutes=90), "FED"),
        _olay(SIMDI + timedelta(minutes=30), "Enflasyon"),
    ])
    assert b["aktif"] is False and b["durum"] == "upcoming"
    assert b["sonraki"]["event"] == "Enflasyon"
    assert b["sonraki"]["kalan_dk"] == pytest.approx(30.0, abs=1.1)


# ---------------- gateway: giriş RED, risk azaltan serbest
def test_pencere_icinde_yeni_giris_event_blackout(gw_hazir, monkeypatch):
    _takvim(monkeypatch, [_olay(datetime.now().astimezone() + timedelta(minutes=3))])
    ok, reason, detail = gw.guard_order("BTC_TRY", "BUY", 1.0, 100.0,
                                        user_consent=_consent("BUY"))
    assert ok is False and reason == "event_blackout"
    assert detail.get("olay") and "kalan_dk" in detail
    assert detail["pencere_dk"] == 15
    # denetim kaydı (hangi olay / ne kadar kaldı) yazıldı
    assert any(e == "EVENT_BLACKOUT" and p["kod"] == "event_blackout"
               for e, p in gw_hazir)


def test_pencere_disinda_blackout_devreye_girmez(gw_hazir, monkeypatch):
    _takvim(monkeypatch, [_olay(datetime.now().astimezone() + timedelta(minutes=90))])
    _ok, reason, _detail = gw.guard_order("BTC_TRY", "BUY", 1.0, 100.0,
                                          user_consent=_consent("BUY"))
    assert reason != "event_blackout"
    assert not any(e == "EVENT_BLACKOUT" for e, _p in gw_hazir)


def test_pencere_icinde_satis_risk_azaltan_serbest(gw_hazir, monkeypatch):
    _takvim(monkeypatch, [_olay(datetime.now().astimezone() + timedelta(minutes=2))])
    _ok, reason, _detail = gw.guard_order("BTC_TRY", "SELL", 1.0, 100.0,
                                          user_consent=_consent("SELL"))
    assert reason != "event_blackout"          # risk azaltan engellenmez


def test_veri_yokken_giris_kapali_satis_serbest(gw_hazir, monkeypatch):
    _takvim(monkeypatch, [], hata="ConnectionError: takvim yok")
    ok, reason, detail = gw.guard_order("BTC_TRY", "BUY", 1.0, 100.0,
                                        user_consent=_consent("BUY"))
    assert ok is False and reason == "event_data_unavailable"
    assert detail["veri"] == "okunamadi"

    _ok, sat_reason, _d = gw.guard_order("BTC_TRY", "SELL", 1.0, 100.0,
                                         user_consent=_consent("SELL"))
    assert sat_reason != "event_data_unavailable"


def test_blackout_verisi_patlarsa_fail_closed(gw_hazir, monkeypatch):
    def _boom():
        raise RuntimeError("takvim modülü bozuk")

    monkeypatch.setattr(er, "blackout", _boom)
    ok, reason, _detail = gw.guard_order("BTC_TRY", "BUY", 1.0, 100.0,
                                         user_consent=_consent("BUY"))
    assert ok is False and reason == "event_data_unavailable"


def test_kill_switch_blackout_tan_once_gelir(gw_hazir, monkeypatch):
    from ui import kill_switch

    _takvim(monkeypatch, [_olay(datetime.now().astimezone())])
    monkeypatch.setattr(kill_switch, "is_active", lambda: True)
    ok, reason, _detail = gw.guard_order("BTC_TRY", "BUY", 1.0, 100.0,
                                         user_consent=_consent("BUY"))
    assert ok is False and reason == "kill_switch"


def test_iptal_yolu_blackout_okumaz():
    """Blackout yalnız guard_order içinde ve yalnız BUY için çağrılır."""
    src = Path(gw.__file__).read_text(encoding="utf-8")
    assert "_olay_blackout()" in src
    assert "_olay_blackout" not in src.split("def cancel_gate(", 1)[-1]
    govde = src.split("def guard_order(", 1)[1].split("\ndef ", 1)[0]
    assert 'if str(side).upper() == "BUY":' in govde
    assert "3.6) P0-11" in govde


def test_neden_kodlari_kayitli():
    for kod in ("event_blackout", "event_data_unavailable"):
        assert kod in gw.REASON_CODES


# ---------------- panel görünürlüğü (veri katmanı)
def test_status_blackout_verisini_tasir(monkeypatch):
    _takvim(monkeypatch, [_olay(datetime.now().astimezone() + timedelta(minutes=120))])
    st = og.status()
    eb = st["event_blackout"]
    assert eb["durum"] in ("upcoming", "none", "active")
    assert "sonraki" in eb and "yeni_giris_engelli" in eb


def test_status_veri_yoksa_engelli_isaretler(monkeypatch):
    _takvim(monkeypatch, [], hata="Timeout")
    st = og.status()
    assert st["event_blackout"]["yeni_giris_engelli"] is True
    assert st["event_blackout"]["kod"] == "event_data_unavailable"


def test_panel_satirlari_sonraki_olayi_gosterir(monkeypatch):
    _takvim(monkeypatch, [_olay(datetime.now().astimezone() + timedelta(minutes=60))])
    b = er.blackout()
    assert b["sonraki"] and b["sonraki"]["kalan_dk"] > 0


def test_gece_yarisi_sonraki_olay_kaybolmaz():
    """23:55'te 00:20 olayı 'yarın' sayılır; aynı güne sabitlenmez."""
    simdi = datetime(2026, 12, 8, 23, 55, 0).astimezone()
    b = er.blackout(simdi=simdi, olaylar=[_olay(datetime(2026, 1, 1, 0, 20))])
    assert b["sonraki"] is not None
    assert 0 < b["sonraki"]["kalan_dk"] <= 30
    assert b["sonraki"]["time"] == "00:20"

"""::DEV — kâr odaklı rotasyon: tut / sat / daha iyi coine geç."""
from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from ui import kullanici_emir as ke
from ui import rotasyon as rz


@pytest.fixture(autouse=True)
def _gunluk_izole(monkeypatch, tmp_path):
    # Canlı günlük sayaç testleri etkilemesin (motor 3 rotasyon yazmış olabilir).
    monkeypatch.setattr(rz, "GUNLUK", tmp_path / "gunluk.json")
    monkeypatch.setattr(rz, "_LOG_KEY", ())


def test_satis_sonra_daha_iyi_coin_icin_izin(monkeypatch, tmp_path):
    monkeypatch.setattr(rz, "KREDI", tmp_path / "kredi.json")
    rz.record_sell("ETH_TRY", 0.55)
    ok, gerekce = rz.rotation_ok("SOL_TRY", 0.58)
    assert ok is True and "SOL_TRY" in gerekce
    ok2, _ = rz.rotation_ok("ETH_TRY", 0.70)
    assert ok2 is False  # aynı coine dönüş yok


def test_olasilik_artisi_yetersize_izin_yok(monkeypatch, tmp_path):
    monkeypatch.setattr(rz, "KREDI", tmp_path / "kredi.json")
    rz.record_sell("ETH_TRY", 0.60)
    assert rz.rotation_ok("SOL_TRY", 0.605)[0] is False
    assert rz.rotation_ok("SOL_TRY", 0.62)[0] is True


def test_ayni_kredi_firsati_tek_loglanir(monkeypatch, tmp_path):
    # ::DEV — aynı satış kredisi her turda tekrar loglanmasın (churn/gürültü).
    monkeypatch.setattr(rz, "KREDI", tmp_path / "kredi.json")
    monkeypatch.setattr(rz, "_LOG_KEY", ())
    rz.record_sell("ETH_TRY", 0.55)
    ok1, msg1 = rz.rotation_ok("SOL_TRY", 0.70)
    ok2, msg2 = rz.rotation_ok("NIGHT_TRY", 0.72)
    assert ok1 is True and msg1
    assert ok2 is True and msg2 == ""  # izin var, tekrar log yok
    rz.consume()
    rz.record_sell("ETH_TRY", 0.55)
    assert rz.rotation_ok("SOL_TRY", 0.70)[1]  # yeni kredi → yeniden log


def test_gunluk_rotasyon_limiti(monkeypatch, tmp_path):
    # ::DEV — belge §8.2: günde en fazla 3 rotasyon; aksi halde komisyon erir.
    monkeypatch.setattr(rz, "KREDI", tmp_path / "kredi.json")
    monkeypatch.setattr(rz, "GUNLUK", tmp_path / "gunluk.json")
    monkeypatch.setattr(rz, "_LOG_KEY", ())
    for _ in range(rz.MAX_SWITCH_GUNLUK):
        rz.record_sell("ETH_TRY", 0.55)
        assert rz.rotation_ok("SOL_TRY", 0.70)[0] is True
        rz.consume()
        rz.record_switch()
    assert rz.gunluk_switch_sayisi() == rz.MAX_SWITCH_GUNLUK
    rz.record_sell("ETH_TRY", 0.55)
    ok, neden = rz.rotation_ok("SOL_TRY", 0.90)
    assert ok is False and "günlük rotasyon limiti" in neden

    # Yeni gün sayacı sıfırlar.
    d = json.loads(rz.GUNLUK.read_text(encoding="utf-8"))
    d["gun"] = "2020-01-01"
    rz.GUNLUK.write_text(json.dumps(d), encoding="utf-8")
    assert rz.gunluk_switch_sayisi() == 0


def test_eski_kredi_gecersiz(monkeypatch, tmp_path):
    monkeypatch.setattr(rz, "KREDI", tmp_path / "kredi.json")
    rz.record_sell("ETH_TRY", 0.55)
    d = json.loads(rz.KREDI.read_text(encoding="utf-8"))
    d["ts"] = time.time() - rz.MAX_YAS - 1
    rz.KREDI.write_text(json.dumps(d), encoding="utf-8")
    assert rz.rotation_ok("SOL_TRY", 0.90)[0] is False


def test_kredi_tuketilir(monkeypatch, tmp_path):
    monkeypatch.setattr(rz, "KREDI", tmp_path / "kredi.json")
    rz.record_sell("ETH_TRY", 0.55)
    rz.consume()
    assert rz.rotation_ok("SOL_TRY", 0.90)[0] is False


def test_sync_holdings_bnb_try_dahil_edilmez(monkeypatch, tmp_path):
    monkeypatch.setattr(ke, "REAL_POS_FILE", tmp_path / "pos.json")
    monkeypatch.setattr(rz._bt, "_request", lambda *a, **k: (True, {
        "code": 0, "data": {"accountAssets": [
            {"asset": "BNB", "free": "0.02"},
            {"asset": "TRY", "free": "100"},
            {"asset": "SOL", "free": "0.20"},
            {"asset": "XRP", "free": "1.0"},
        ]}}))
    monkeypatch.setattr(rz, "_fiyat", lambda s: 100.0 if s == "SOL_TRY" else 50.0)
    monkeypatch.setattr(rz, "_ortalama_maliyet", lambda s: 0.0)
    # ::DEV — step filtresi ağ çağırmasın (izolasyon).
    monkeypatch.setattr(
        "ui.tr_scalper._filters", lambda s: {"step": 0.01, "min_notional": 10.0})
    n = rz.sync_holdings("u")
    assert n == 2
    pos = ke.real_positions()
    assert "SOL_TRY" in pos and "XRP_TRY" in pos
    assert "BNB_TRY" not in pos and "TRY_TRY" not in pos


def test_sync_holdings_step_alti_tozu_eklemez(monkeypatch, tmp_path):
    """::DEV — miktar adımın altındaysa (satılamaz toz) rotasyon takibine
    eklenmez; aksi halde toz_temizle ile her turda ekle/sil döngüsü oluşur."""
    monkeypatch.setattr(ke, "REAL_POS_FILE", tmp_path / "pos.json")
    monkeypatch.setattr(rz._bt, "_request", lambda *a, **k: (True, {
        "code": 0, "data": {"accountAssets": [
            {"asset": "BTC", "free": "0.00000994"},
            {"asset": "SOL", "free": "0.20"},
        ]}}))
    monkeypatch.setattr(rz, "_fiyat", lambda s: 2525701.0 if s == "BTC_TRY" else 100.0)
    monkeypatch.setattr(rz, "_ortalama_maliyet", lambda s: 0.0)
    monkeypatch.setattr(
        "ui.tr_scalper._filters",
        lambda s: {"step": 1e-05 if s == "BTC_TRY" else 0.001})
    n = rz.sync_holdings("u")
    pos = ke.real_positions()
    assert n == 1
    assert "BTC_TRY" not in pos      # 9.94e-06 < step 1e-05 → toz, eklenmez
    assert "SOL_TRY" in pos


def test_motor_baglantisi():
    root = Path(__file__).resolve().parent.parent
    m = (root / "ui" / "olasilik_motor.py").read_text(encoding="utf-8")
    for s in ("rotation_ok(", "sync_holdings(", "ensure_quota(",
              "place_auto_sell("):
        assert s in m
    ke_src = (root / "ui" / "kullanici_emir.py").read_text(encoding="utf-8")
    # ::DEV — satış sonrası komisyon freni ve rotasyon kredisi tek noktada.
    for s in ("_fg.record_sell(", "_rz.record_sell("):
        assert s in ke_src

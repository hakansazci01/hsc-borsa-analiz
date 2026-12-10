"""Mini HUD veri özeti (GUI'siz, saf fonksiyonlar)."""
from __future__ import annotations

import json
import pathlib

from ui import mini_hud as hud


def _ortam(tmp_path: pathlib.Path) -> pathlib.Path:
    u = tmp_path / "users"
    u.mkdir()
    (u / "olasilik_motor_state.json").write_text(json.dumps({
        "updated": 1_000_000.0,
        "net_pct_cum": -12.345,
        "positions": {"BTCUSDT": {}, "ETHUSDT": {}},
        "maker_stats": {"deneme": 2, "dolum": 1},
    }), encoding="utf-8")
    (u / "olasilik_motor.log").write_text(
        "[2026-12-10 10:00:00] AL BTCUSDT olasılık %80.0\n"
        "[2026-12-10 10:05:00] SAT ETHUSDT net %-1.234 (izleyen_stop)\n",
        encoding="utf-8")
    (u / "btc_asistan_state.json").write_text(json.dumps({
        "price": 2430103.0, "decision": "AL",
    }), encoding="utf-8")
    (u / "edge_verdict.json").write_text(json.dumps({"go": False}),
                                        encoding="utf-8")
    return tmp_path


def test_ozet_gercek_dosyalardan(tmp_path):
    kok = _ortam(tmp_path)
    o = hud.durum_ozeti(kok, simdi=1_000_010.0)
    assert o["nabiz"] is True
    assert o["durum"] == "SAT"  # son işlem SAT olduğu için renk kırmızı
    assert o["renk"] == hud.RENK["SAT"]
    assert o["acik_pozisyon"] == 2
    assert o["net_pct_cum"] == -12.35
    assert o["btc_fiyat"] == 2430103.0 and o["btc_karar"] == "AL"
    assert o["kapi_go"] is False and o["kapi_metin"] == "NO-GO"
    assert o["son_islem"]["sembol"] == "ETHUSDT"
    assert o["son_islem"]["net"] == "1.234" or o["son_islem"]["net"] == "-1.234"


def test_bayat_veri_offline(tmp_path):
    kok = _ortam(tmp_path)
    o = hud.durum_ozeti(kok, simdi=1_000_000.0 + 7200)
    assert o["nabiz"] is False and o["tarama"] is False
    assert o["durum"] == "SAT"  # son işlem etiketi korunur ama nabız yok
    (kok / "users" / "olasilik_motor.log").unlink()
    o2 = hud.durum_ozeti(kok, simdi=1_000_000.0 + 7200)
    assert o2["durum"] == "OFFLINE"


def test_dosyalar_yoksa_guvenli(tmp_path):
    o = hud.durum_ozeti(tmp_path, simdi=123.0)
    assert o["durum"] == "OFFLINE"
    assert o["acik_pozisyon"] == 0 and o["net_pct_cum"] == 0.0
    assert o["btc_fiyat"] is None and o["son_islem"] is None
    assert o["kapi_metin"] == "NO-GO"


def test_son_islem_bozuk_satirlari_atlar(tmp_path):
    p = tmp_path / "log.txt"
    p.write_text(
        "[x] rastgele satır\n"
        "SAT yanlış biçim\n"
        "[2026-12-10 09:00:00] AL SOLUSDT olasılık %60\n",
        encoding="utf-8")
    s = hud.son_islem(p)
    assert s == {"yan": "AL", "sembol": "SOLUSDT", "net": None,
                 "saat": "2026-12-10 09:00:00"}


def test_bakiye_ozeti_al_sat():
    veri = {
        "ozet": {"nakit_try": 200.0, "varlik_degeri_try": 50.0, "taker": 0.002},
        "varliklar": [
            {"sembol": "BTC_TRY", "adet": 0.001, "birim_suan": 100000.0},
        ],
    }
    b = hud.bakiye_ozeti(
        "BTC_TRY", getter=lambda: veri,
        filtre_getter=lambda s: {"step": 0.00001, "min_notional": 10.0},
        max_order_try=10000.0)
    assert b["ok"] is True
    assert b["nakit_try"] == 200.0
    assert b["satilabilir_try"] == 100.0
    assert b["satilabilir_adet"] == 0.001
    assert b["alinabilir_try"] == round(200.0 / 1.002, 2)
    # step'e yuvarlanmış gerçek alınabilir miktar: 199 adım × 1e-05
    assert b["alinabilir_adet"] == 0.00199
    assert b["alinabilir_gercek_try"] == 199.0
    assert b["engeller"] == []
    # nakit minNotional altındaysa engel bildirilir
    az = hud.bakiye_ozeti(
        "BTC_TRY",
        getter=lambda: {"ozet": {"nakit_try": 5.0, "taker": 0.002},
                        "varliklar": []},
        filtre_getter=lambda s: {"step": 0.00001, "min_notional": 10.0})
    assert "nakit yok" in az["engeller"] or any(
        "minNotional" in x for x in az["engeller"])
    # ağ/kaynak hatası → fail-soft
    def _patla():
        raise RuntimeError("kaynak yok")

    assert hud.bakiye_ozeti(getter=_patla)["ok"] is False


class _FakePaper:
    acilan: list = []

    @classmethod
    def open_position(cls, *a, **k):
        cls.acilan.append((a, k))
        return {"id": "p1"}

    @classmethod
    def load_positions(cls, u):
        return [{"id": "p1", "symbol": "BTC_TRY", "entry": 90.0, "qty": 2.0}]

    @classmethod
    def close_position(cls, *a, **k):
        return {"ok": True}


def test_kagit_islem_gercek_emir_yolu_yok():
    b = {"fiyat": 100.0, "alinabilir_adet": 0.5, "adet": 1.0}
    al = hud.kagit_islem("BTC_TRY", "AL", bakiye=b, paper_mod=_FakePaper)
    assert al["ok"] is True and _FakePaper.acilan[0][0][2] == 0.5
    assert al["yon"] == "AL"
    assert al["tutar"] == 50.0 and al["komisyon"] == 0.1
    sat = hud.kagit_islem("BTC_TRY", "SAT", bakiye=b, paper_mod=_FakePaper)
    assert sat["ok"] is True and sat["yon"] == "SAT"
    assert sat["kz_pct"] == 11.111  # (100/90 - 1) * 100
    assert sat["tutar"] == 200.0
    yok = hud.kagit_islem("X_TRY", "SAT", bakiye=b, paper_mod=_FakePaper)
    assert yok["ok"] is False and yok["neden"] == "kagit_pozisyon_yok"
    fiyatsiz = hud.kagit_islem("BTC_TRY", "AL", bakiye={"fiyat": 0},
                              paper_mod=_FakePaper)
    assert fiyatsiz["neden"] == "fiyat_yok"


def test_radar_noktalari_gercek_tarama(tmp_path):
    u = tmp_path / "users"
    u.mkdir()
    (u / "firsat_avcilari.json").write_text(json.dumps({"detaylar": [
        {"sembol": "AAPL", "holdout_ort_pct": 4.2, "p_value": 0.03},
        {"sembol": "XYZ", "holdout_ort_pct": -1.5, "p_value": 0.4},
        {"sembol": "BOZUK"},
    ]}), encoding="utf-8")
    n = hud._radar_noktalari(u)
    assert len(n) == 3
    assert n[0]["sembol"] == "AAPL" and n[0]["pozitif"] is True
    assert n[0]["deger"] == 0.42
    assert n[1]["pozitif"] is False
    assert n[2]["holdout"] == 0.0
    assert hud._radar_noktalari(tmp_path / "yok") == []

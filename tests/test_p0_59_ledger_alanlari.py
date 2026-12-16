"""P0-59 — ledger yeni alanları ve geriye dönük uyum testleri."""
from __future__ import annotations

import importlib.util
import json
import time
from pathlib import Path

import numpy as np
import pytest

from ui import equity_egrisi
from ui import olasilik_motor as m

_spec = importlib.util.spec_from_file_location(
    "strateji_teshis_p059",
    Path(__file__).resolve().parent.parent / "scripts" / "strateji_teshis.py",
)
st = importlib.util.module_from_spec(_spec)
assert _spec and _spec.loader
_spec.loader.exec_module(st)


def _izole(monkeypatch, tmp_path):
    from ui import akilli_yaptirim as ay
    from ui import kullanici_emir as ke
    from ui import order_gate
    from ui import position_thesis as tez
    from ui import rsi2_rev as rsi2

    monkeypatch.setattr(m, "CONFIG", tmp_path / "config.json")
    monkeypatch.setattr(m, "STATE", tmp_path / "state.json")
    monkeypatch.setattr(m, "LEDGER", tmp_path / "ledger.jsonl")
    monkeypatch.setattr(m, "LOCK", tmp_path / "lock")
    monkeypatch.setattr(m, "LOG", tmp_path / "log.txt")
    monkeypatch.setattr(m, "_ileri_paper_serileri", lambda s: s)
    monkeypatch.setattr(rsi2, "karar_serisi", lambda s, yedek=None: list(yedek or []))
    monkeypatch.setattr(rsi2, "dort_saatlik_barlar", lambda s, fetch=None: [])
    monkeypatch.setattr(tez, "THESES", tmp_path / "thesis.jsonl")
    monkeypatch.setattr(ke, "auto_aktif_kullanicilar", list)
    monkeypatch.setattr(ay, "filtered_symbols", lambda syms: list(syms))
    monkeypatch.setattr(order_gate, "status", lambda: {
        "paper_only": True, "live_allowed": False, "verdict": "NO-GO"})
    from ui import params as params
    monkeypatch.setattr(params, "get",
                        lambda ad, default=None: 0.0 if ad == "corr_limit" else default)
    m.save_config(True, "Parçalı rotasyon", "Atak")


def _fiyatlar(n=150, artis=0.1):
    return [100.0 + i * artis for i in range(n)]


def _rows():
    return [json.loads(x) for x in
            m.LEDGER.read_text(encoding="utf-8").splitlines() if x.strip()]


def test_al_satirinda_yeni_alanlar_var(monkeypatch, tmp_path):
    _izole(monkeypatch, tmp_path)
    from ui import statistiksel_edge as se

    monkeypatch.setattr(se, "analiz", lambda s: {
        "izin": True, "tur": "dip_donusu", "dip_ort_pct": 3.0,
        "mom_ort_pct": 3.0, "atr_pct": 1.25, "rsi": 28.5,
        "rejim": "test_rejim", "spread_pct": 0.04, "neden": "test"})
    seri = {s: _fiyatlar() for s in ("BTCUSDT", "ETHUSDT", "SOLUSDT")}
    probs = {s: np.full(150, 0.8) for s in seri}
    monkeypatch.setattr(m.op, "probabilities", lambda *_a, **_k: probs)
    m.tick(fetch=lambda: seri)
    al = [r for r in _rows() if r.get("side") == "AL"]
    assert al
    r = al[0]
    for alan in ("atr_pct", "rsi", "edge_turu", "beklenen_net_pct",
                 "rejim", "spread_pct"):
        assert alan in r
    assert r["atr_pct"] == pytest.approx(1.25)
    assert r["rsi"] == pytest.approx(28.5)
    assert r["edge_turu"] == "dip_donusu"
    assert r["beklenen_net_pct"] == pytest.approx(3.0)
    assert r["rejim"] == "test_rejim"
    assert r["spread_pct"] == pytest.approx(0.04)


def test_sat_satirinda_cikis_fiyati_ve_mfe_zamani_var(monkeypatch, tmp_path):
    _izole(monkeypatch, tmp_path)
    from ui import statistiksel_edge as se

    monkeypatch.setattr(se, "analiz", lambda s: {
        "izin": False, "tur": "yok", "neden": "test"})
    stt = m._load_state()
    stt["positions"] = {"TESTUSDT": {
        "entry": 100.0, "last": 100.0, "peak": 100.0, "acc": 0.0,
        "ts": time.time() - 1200.0, "strategy": "dip_donusu", "probability": 0.7}}
    m._atomic(m.STATE, json.dumps(stt, ensure_ascii=False, indent=2))
    seri = {s: _fiyatlar() for s in ("BTCUSDT", "ETHUSDT", "SOLUSDT")}
    seri["TESTUSDT"] = [100.0] * 149 + [105.0]
    monkeypatch.setattr(m.ts, "atr_pct", lambda s: [2.0] * len(s))
    probs = {s: np.full(150, 0.8) for s in seri}
    monkeypatch.setattr(m.op, "probabilities", lambda *_a, **_k: probs)
    m.tick(fetch=lambda: seri)                 # MFE zirvesi +%5, kapanış yok
    seri["TESTUSDT"] = [100.0] * 149 + [95.0]
    m.tick(fetch=lambda: seri)                 # stop ile kapanış
    sat = [r for r in _rows()
           if r.get("side") == "SAT" and r.get("symbol") == "TESTUSDT"]
    assert sat, _rows()
    r = sat[-1]
    assert r["price"] == pytest.approx(95.0, rel=1e-4)
    assert r["entry_price"] == pytest.approx(100.0)
    assert r["mfe_pct"] == pytest.approx(5.0, rel=1e-3)
    assert r["mfe_ts"] is not None and isinstance(r["mfe_ts"], (int, float))
    assert r["mfe_bars"] is not None and r["mfe_bars"] >= 0
    assert r["mae_pct"] < 0
    assert r["mae_ts"] is not None and r["mae_bars"] is not None
    assert r["bars_held"] is not None and r["bars_held"] >= 0


def test_eski_satir_alan_yokken_okunuyor(tmp_path):
    kok = tmp_path
    (kok / "users").mkdir()
    eski = {"side": "SAT", "symbol": "ESKIUSDT", "gross_pct": -1.2,
            "net_pct": -1.8, "cost_pct": 0.6, "reason": "izleyen_stop",
            "ts": 100.0}
    (kok / "users" / "olasilik_motor_ledger.jsonl").write_text(
        json.dumps(eski, ensure_ascii=False) + "\n", encoding="utf-8")
    rows = equity_egrisi.sat_islemleri(kok)
    assert len(rows) == 1
    assert equity_egrisi.grup_adi(rows[0]) == "izleyen_stop"
    gruplar = equity_egrisi.reason_gruplari(kok)
    assert gruplar and gruplar[0]["sayi"] == 1
    assert gruplar[0]["toplam_net"] == pytest.approx(-1.8)
    # Eski satır missing new fields stays readable in the analysis script.
    res = st.analyze(kok / "users" / "olasilik_motor_ledger.jsonl",
                     kok / "yok_state.json")
    assert res["envanter"]["kayit"]["SAT"] == 1
    metin = st.render_text(res)
    assert "VERİ ENVANTERİ" in metin


def test_eksik_yeni_alanlar_veri_yok_sayilir(tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    rows = [
        {"side": "AL", "symbol": "AAAUSDT", "ts": 1.0, "price": 10.0,
         "probability": 0.6, "cost_pct": 0.6, "paper": True},
        {"side": "SAT", "symbol": "AAAUSDT", "ts": 10.0, "gross_pct": -0.5,
         "net_pct": -1.1, "cost_pct": 0.6, "reason": "izleyen_stop",
         "mfe_pct": 0.0, "mae_pct": -0.5},
    ]
    ledger.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    res = st.analyze(ledger, tmp_path / "yok.json")
    ya = res["yeni_alanlar"]
    for f, d in ya["giris"].items():
        assert d["dolu"] == 0 and d["veri_var"] is False
        if "ort" in d:
            assert d["ort"] is None
    for f, d in ya["kapanis"].items():
        assert d["dolu"] == 0 and d["veri_var"] is False
    text = st.render_text(res)
    assert text.count("veri yok") >= 1
    assert "AL giriş atr_pct: veri yok" in text
    assert "SAT kapanış price: veri yok" in text


def test_teshis_betigi_yeni_alan_dolulugunu_ve_ortalamayi_sayar(tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    rows = [
        {"side": "AL", "symbol": "AAAUSDT", "ts": 1.0, "price": 10.0,
         "probability": 0.6, "cost_pct": 0.6, "paper": True,
         "atr_pct": 2.0, "rsi": 30.0, "edge_turu": "dip_donusu",
         "beklenen_net_pct": 3.0, "rejim": "r", "spread_pct": 0.05},
        {"side": "SAT", "symbol": "AAAUSDT", "ts": 10.0, "gross_pct": 2.0,
         "net_pct": 1.4, "cost_pct": 0.6, "reason": "izleyen_stop",
         "mfe_pct": 3.0, "mae_pct": -0.5, "price": 10.2,
         "entry_price": 10.0, "bars_held": 3.0, "mfe_ts": 8.0,
         "mfe_bars": 2.0, "mae_ts": 2.0, "mae_bars": 1.0},
        {"side": "AL", "symbol": "BBBUSDT", "ts": 20.0, "price": 20.0,
         "probability": 0.6, "cost_pct": 0.6, "paper": True,
         "atr_pct": 1.0, "rsi": 60.0, "edge_turu": "momentum",
         "beklenen_net_pct": 4.0, "rejim": "r", "spread_pct": 0.10},
        {"side": "SAT", "symbol": "BBBUSDT", "ts": 30.0, "gross_pct": -2.0,
         "net_pct": -2.6, "cost_pct": 0.6, "reason": "izleyen_stop",
         "mfe_pct": 0.0, "mae_pct": -2.0, "price": 19.6,
         "entry_price": 20.0, "bars_held": 5.0, "mfe_ts": None,
         "mfe_bars": None, "mae_ts": 25.0, "mae_bars": 2.0},
    ]
    ledger.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    res = st.analyze(ledger, tmp_path / "yok.json")
    ya = res["yeni_alanlar"]
    assert ya["giris"]["atr_pct"]["dolu"] == 2 and ya["giris"]["atr_pct"]["toplam"] == 2
    assert ya["giris"]["atr_pct"]["kazanan"]["ort"] == pytest.approx(2.0)
    assert ya["giris"]["atr_pct"]["kaybeden"]["ort"] == pytest.approx(1.0)
    assert ya["giris"]["edge_turu"]["degerler"]["dip_donusu"] == 1
    assert ya["kapanis"]["price"]["dolu"] == 2
    assert ya["kapanis"]["mfe_ts"]["dolu"] == 1 and ya["kapanis"]["mfe_ts"]["eksik"] == 1
    assert ya["kapanis"]["bars_held"]["kazanan"]["ort"] == pytest.approx(3.0)
    text = st.render_text(res)
    assert "AL giriş atr_pct: 2/2 dolu" in text
    assert "SAT kapanış mfe_ts: 1/2 dolu" in text

"""Strateji karnesi testleri (emir YOK, saf istatistik)."""
from __future__ import annotations

import json

from ui import strateji_karnesi as sk


def _satirlar(strateji: str, netler: list[float], mae=-1.0, mfe=2.0):
    return [{"side": "SAT", "strategy": strateji, "net_pct": n,
             "mae_pct": mae, "mfe_pct": mfe} for n in netler]


def test_karne_seviyeleri():
    rows = (
        _satirlar("iyi", [1.0, 1.2, 0.8, 1.1, 0.9, 1.3, 1.0, 0.7, 1.4, 1.0, 1.1])
        + _satirlar("kotu", [-2.0, -1.8, -2.2, -1.9, -2.1, -2.0,
                             -1.7, -2.3, -2.0, -1.9, -2.1])
        + _satirlar("az", [5.0, -5.0])
        + _satirlar("genis", [10.0, -10.0, 9.0, -9.0, 8.0, -8.0,
                              7.0, -7.0, 6.0, -6.0])
    )
    k = sk.karne(rows, min_n=10)
    sv = {x["strateji"]: x for x in k["stratejiler"]}
    assert sv["iyi"]["seviye"] == "DEVAM" and sv["iyi"]["ci95_alt"] > 0
    assert sv["kotu"]["seviye"] == "DUR" and sv["kotu"]["ci95_ust"] < 0
    assert sv["az"]["seviye"] == "YETERSIZ" and sv["az"]["n"] == 2
    assert sv["genis"]["seviye"] == "IZLE"
    assert k["live_allowed"] is False and k["verdict"] == "NO-GO"


def test_karne_mae_mfe_ve_kazanma():
    rows = _satirlar("x", [2.0, -1.0, 3.0, 0.0], mae=-1.5, mfe=4.0)
    k = sk.karne(rows, min_n=2)
    x = k["stratejiler"][0]
    assert x["n"] == 4
    assert x["kazanma_orani"] == 0.5
    assert x["net_ort_pct"] == 1.0
    assert x["mae_ort_pct"] == -1.5 and x["mfe_ort_pct"] == 4.0
    assert x["drift"] is None  # n < 20: drift için yeterli örnek yok


def test_karne_drift_tespiti():
    """İkinci yarıdaki belirgin dağılım kayması ml_pipeline ile yakalanır."""
    netler = [1.0, 0.9, 1.1, 0.8, 1.2, 1.0, 0.95, 1.05, 1.15, 0.85] * 2
    kaymis = netler[:10] + [100.0 + i for i in range(10)]
    k = sk.karne(_satirlar("kayan", kaymis), min_n=10)
    d = k["stratejiler"][0]["drift"]
    assert d is not None and d["drift"] is True and d["action"] == "retrain"
    stabil = sk.karne(_satirlar("stabil", netler), min_n=10)["stratejiler"][0]["drift"]
    assert stabil is not None and stabil["drift"] is False


def test_izin_dur_engeller():
    k = sk.karne(_satirlar("kotu", [-2.0] * 11), min_n=10)
    r = sk.izin(k, "kotu")
    assert r["izin"] is False and r["seviye"] == "DUR"
    assert r["live_allowed"] is False
    assert sk.izin(k, "bilinmeyen")["izin"] is True
    iyi = sk.karne(_satirlar("iyi", [1.0] * 11), min_n=10)
    assert sk.izin(iyi, "iyi")["izin"] is True


def test_ozet_bozuk_satiri_atlar(tmp_path):
    p = tmp_path / "defter.jsonl"
    p.write_text(
        json.dumps({"side": "SAT", "strategy": "s", "net_pct": 1.0}) + "\n"
        + "bozuk satir\n"
        + json.dumps({"side": "AL", "strategy": "s"}) + "\n",
        encoding="utf-8")
    k = sk.ozet(p)
    assert len(k["stratejiler"]) == 1
    assert k["stratejiler"][0]["n"] == 1
    assert sk.ozet(tmp_path / "yok.jsonl")["stratejiler"] == []

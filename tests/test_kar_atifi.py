"""Kâr atıf analizi testleri (ağ yok, emir yok, sentetik defter)."""
from __future__ import annotations

import json

from ui import kar_atifi as ka


def _defter(tmp_path, rows):
    p = tmp_path / "defter.jsonl"
    p.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
                 encoding="utf-8")
    return p


def test_ozet_gruplar_ve_tani(tmp_path):
    rows = []
    for _ in range(12):
        rows.append({"side": "SAT", "symbol": "BTCUSDT", "strategy": "genel",
                     "reason": "izleyen_stop", "net_pct": -4.0,
                     "mae_pct": -5.0, "mfe_pct": 1.0})
    for _ in range(10):
        rows.append({"side": "SAT", "symbol": "ETHUSDT", "strategy": "rsi2_rev",
                     "reason": "rsi2_rev:hedef", "net_pct": 2.0,
                     "mae_pct": -0.5, "mfe_pct": 2.5})
    rows.append({"side": "AL", "symbol": "X", "strategy": "genel"})  # AL sayılmaz
    r = ka.ozet(_defter(tmp_path, rows))
    assert r["ok"] is True and r["islem"] == 22
    assert r["verdict"] == "NO-GO" and r["live_allowed"] is False
    assert r["genel"]["toplam_pct"] == -28.0
    assert r["genel"]["kazanma"] == round(10 / 22, 3)
    # çıkış nedeni grupları: 'rsi2_rev:hedef' -> 'rsi2_rev'
    assert set(r["gruplar"]["reason"]) == {"izleyen_stop", "rsi2_rev"}
    assert r["gruplar"]["reason"]["izleyen_stop"]["n"] == 12
    # 12 işlemli -48%'lik grup tanı listesinde olmalı
    assert any("izleyen_stop" in t for t in r["tani"])
    assert not any("rsi2_rev" in t for t in r["tani"])
    assert r["ort_mfe_pct"] > 0


def test_kar_yakalama_ve_bos_defter(tmp_path):
    p = _defter(tmp_path, [
        {"side": "SAT", "symbol": "A", "reason": "x", "net_pct": 1.0, "mfe_pct": 2.0},
        {"side": "SAT", "symbol": "A", "reason": "x", "net_pct": -1.0, "mfe_pct": 0.0},
    ])
    r = ka.ozet(p)
    assert r["kar_yakalama"] == 0.0  # net 0 / pozitif MFE 2
    bos = ka.ozet(tmp_path / "yok.jsonl")
    assert bos["ok"] is True and bos["islem"] == 0
    assert bos["kar_yakalama"] is None


def test_analiz_ve_gercek_defter():
    a = ka.analiz()
    assert a["verdict"] == "NO-GO" and a["live_allowed"] is False
    # Gerçek defter okunabiliyorsa tutarlı bir özet dönmeli (ağ yok).
    r = ka.ozet()
    assert r["ok"] is True and r["live_allowed"] is False
    if r["islem"]:
        assert r["genel"]["n"] == r["islem"]

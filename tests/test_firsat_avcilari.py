# -*- coding: utf-8 -*-
"""::DEV — tüm gerçek TRY çiftlerinde fırsat avı (530 katalog / 306 borsa)."""
from __future__ import annotations

import json
import time
from pathlib import Path

from ui import firsat_avcilari as fa


def _yaz_cache(yol: Path, yas: float, izinli: list[str] | None = None):
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps({"ok": True, "ts": time.time() - yas,
                               "izinli": izinli or ["WCT_TRY"]}),
                   encoding="utf-8")


def test_fail_closed_ve_bilindikler(monkeypatch, tmp_path):
    monkeypatch.setattr(fa, "CACHE", tmp_path / "yok.json")
    assert fa.izinli("BTC_TRY") is True
    assert fa.izinli("WCT_TRY") is False  # önbellek yok → fail-closed
    assert fa.taze_mi() is False


def test_tarama_gercek_ciftleri_ve_edge_kullanir(monkeypatch, tmp_path):
    monkeypatch.setattr(fa, "CACHE", tmp_path / "tarama.json")

    def _faux_tara(**kw):
        syms = kw.get("semboller") or []
        assert all(s.endswith("_TRY") for s in syms)
        return {"ok": True, "uygun": [
            {"sembol": "WCT_TRY", "olasilik_pct": 78.0,
             "likidite_usd": 291_000, "atr_pct": 0.9},
            {"sembol": "DUSUK_TRY", "olasilik_pct": 70.0,
             "likidite_usd": 100, "atr_pct": 0.9},
        ]}

    monkeypatch.setattr(fa.kapsamli_tarama, "tara", _faux_tara)
    monkeypatch.setattr(fa.fee_guard, "live_fees", lambda: {
        "ok": True, "maker_pct": 0.001, "taker_pct": 0.002})
    monkeypatch.setattr(fa.se, "analiz", lambda s: {
        "izin": True, "tur": "dip_donusu", "neden": "test edge",
        "p_value": 0.0001, "t_stat": 4.0, "holdout_ort_pct": 0.5})
    r = fa.tara(limit=10, workers=2)
    assert r["ok"] is True
    assert "WCT_TRY" in r["izinli"]
    assert "DUSUK_TRY" not in r["izinli"]  # likidite eşiği
    assert fa.izinli("WCT_TRY") is True
    assert fa.taze_mi() is True
    assert "WCT_TRY" in fa.adaylar(limit=3)


def test_grace_suresi_ve_fail_closed(monkeypatch, tmp_path):
    monkeypatch.setattr(fa, "CACHE", tmp_path / "tarama.json")
    _yaz_cache(fa.CACHE, yas=fa.TTL + 60)
    assert fa.taze_mi() is False
    assert fa.izinli("WCT_TRY") is True   # grace: son onaylı liste geçerli
    _yaz_cache(fa.CACHE, yas=fa.GRACE_SEC + 60)
    assert fa.izinli("WCT_TRY") is False  # çok eski → fail-closed
    assert fa.izinli("BTC_TRY") is True   # bilindikler hep geçerli


def test_ensure_fresh_arka_plan_ve_kilit(monkeypatch, tmp_path):
    monkeypatch.setattr(fa, "CACHE", tmp_path / "tarama.json")
    monkeypatch.setattr(fa, "_REFRESHING", False)
    cagri = []

    def _tara():
        cagri.append(1)
        _yaz_cache(fa.CACHE, yas=0)

    monkeypatch.setattr(fa, "tara", _tara)
    # Taze liste → yenilemeye gerek yok.
    _yaz_cache(fa.CACHE, yas=0)
    assert fa.ensure_fresh() is False
    # Bayat liste → bir kez tetikler, cooldown ikincisini engeller.
    _yaz_cache(fa.CACHE, yas=fa.TTL + 60)
    assert fa.ensure_fresh() is True
    assert fa.ensure_fresh() is False
    deadline = time.time() + 5
    while not fa.taze_mi() and time.time() < deadline:
        time.sleep(0.02)
    assert len(cagri) == 1
    assert fa.taze_mi() is True


def test_baglanti():
    root = Path(__file__).resolve().parent.parent
    gw = (root / "ui" / "order_gateway.py").read_text(encoding="utf-8")
    ke = (root / "ui" / "kullanici_emir.py").read_text(encoding="utf-8")
    motor = (root / "ui" / "olasilik_motor.py").read_text(encoding="utf-8")
    assert "firsat_avcilari as _fa" in gw
    assert "firsat_avcilari as _fa" in ke
    assert "firsat_avcilari as _fa" in motor
    assert "_fa0.ensure_fresh()" in motor  # 30 dk sonra evren daralmasın
    cfg = (root / "config.yaml").read_text(encoding="utf-8")
    assert 'symbol_whitelist: ["*"' in cfg

"""İş 3/3 — Veri tazeliği: mevcut yardımcı, bayat veri kararı engeller, panel yaşı."""
from __future__ import annotations

import time
from datetime import UTC, datetime, timedelta

import pandas as pd

from ui import data_freshness as fr
from ui import trust_gate


def _snap(quote_time: str, *, price: float = 100.0):
    return {
        "quote_source": "pytest",
        "info": {"price": price, "change_pct": 1.0, "bid": 99.9, "ask": 100.1,
                 "quote_time": quote_time},
    }


def test_bayat_snapshot_karari_bastirir_taze_gecer(monkeypatch, tmp_path):
    monkeypatch.setattr(fr, "LEDGER", tmp_path / "feed.json")
    fr.mark_verified("IS3TEST", now=time.time())
    taze = _snap(datetime.now(UTC).isoformat())
    taze.update({"age_sec": 2.0, "stale": False})
    g_taze = trust_gate.evaluate("IS3TEST", {"decision": "AL", "confidence": 70}, taze)
    assert g_taze["level"] in ("ok", "warn")
    assert trust_gate.apply_gate({"action": "AL", "confidence": 70}, g_taze)["action"] == "AL"

    eski_dt = (datetime.now(UTC) - timedelta(minutes=45)).isoformat()
    bayat = _snap(eski_dt)
    bayat.update({"age_sec": 2700.0, "stale": True})
    g_bayat = trust_gate.evaluate("IS3TEST", {"decision": "AL", "confidence": 70}, bayat)
    assert g_bayat["level"] == "fail"
    karar = trust_gate.apply_gate({"action": "AL", "confidence": 70}, g_bayat)
    assert karar["action"] == "BEKLE" and karar["gated"] is True
    assert karar["confidence"] <= 30


def test_zaman_damgasi_yoksa_fail_closed_ve_eski_quote_yasi_yakalanir():
    # age_sec yok: quote_time'dan mevcut age_minutes ile yaş hesaplanır.
    eski = _snap((datetime.now(UTC) - timedelta(minutes=45)).isoformat())
    g = trust_gate.evaluate("IS3TEST", {"decision": "AL", "confidence": 70}, eski)
    assert g["level"] == "fail" and g["age_min"] >= 44
    bos = _snap(None)
    g2 = trust_gate.evaluate("IS3TEST", {"decision": "AL", "confidence": 70}, bos)
    assert g2["level"] == "fail"


def test_snapshot_yasi_mevcut_yardimciyla_hesaplar(monkeypatch, tmp_path):
    monkeypatch.setattr(fr, "LEDGER", tmp_path / "feed.json")
    fr.mark_verified("IS3TEST", now=time.time())

    def _frame(ts):
        return pd.DataFrame({"Close": [100.0, 101.0]},
                            index=[pd.Timestamp(ts - timedelta(minutes=15)),
                                   pd.Timestamp(ts)])

    from ui import tr_candles

    monkeypatch.setattr(tr_candles, "fetch",
                        lambda s, i, n: _frame(datetime.now(UTC)))
    snap = fr.snapshot("IS3TEST")
    assert snap["age_sec"] is not None and snap["age_sec"] < 60
    assert snap["stale"] is False and snap["evidence"] == "TAZE"

    monkeypatch.setattr(tr_candles, "fetch",
                        lambda s, i, n: _frame(datetime.now(UTC) - timedelta(hours=2)))
    bayat = fr.snapshot("IS3TEST")
    assert bayat["stale"] is True and bayat["evidence"] == "BAYAT"
    assert bayat["age_sec"] > fr.MAX_AGE_SEC
    g = trust_gate.evaluate("IS3TEST", {"decision": "AL", "confidence": 70}, bayat)
    assert g["level"] == "fail"


def test_panel_yas_gostergesi_taze_ve_bayat(monkeypatch, tmp_path):
    import streamlit as st

    monkeypatch.setattr(fr, "LEDGER", tmp_path / "feed.json")
    fr.mark_verified("IS3TEST", now=time.time())
    gorulen: list[tuple[str, str]] = []
    monkeypatch.setattr(st, "caption", lambda s, **k: gorulen.append(("caption", s)))
    monkeypatch.setattr(st, "warning", lambda s, **k: gorulen.append(("warning", s)))

    taze = fr.freshness_badges("IS3TEST", snap={"age_sec": 2.0, "stale": False})
    assert taze["stale"] is False
    assert any("TAZE" in s and "2.0 sn" in s for _, s in gorulen)

    gorulen.clear()
    bayat = fr.freshness_badges("IS3TEST", snap={"age_sec": 999.0, "stale": True})
    assert bayat["stale"] is True
    assert any("BAYAT" in s and "999.0 sn" in s for _, s in gorulen)

"""İş 3/10 — panel gözlemlenebilirlik snapshot'ı: kaynaklar, bilinmiyor, maskeleme."""
from __future__ import annotations

import json
import time
from pathlib import Path

from ui import data_freshness, error_log, gozlem, risk_brakes, takilma_uyarisi, tr_scalper

ROOT = Path(__file__).resolve().parent.parent


def _izole(monkeypatch, tmp_path):
    monkeypatch.setattr(takilma_uyarisi, "KORUMA", tmp_path / "koruma.json")
    monkeypatch.setattr(data_freshness, "LEDGER", tmp_path / "feed.json")
    monkeypatch.setattr(risk_brakes, "STATE", tmp_path / "risk.json")
    monkeypatch.setattr(tr_scalper, "STATE", tmp_path / "tr_state.json")
    monkeypatch.setattr(error_log, "LOG_PATH", tmp_path / "errors.jsonl")
    return tmp_path


def test_eksik_veri_bilinmiyor_ve_uydurma_yok(monkeypatch, tmp_path):
    _izole(monkeypatch, tmp_path)
    g = gozlem.snapshot(simdi=1_800_000_000.0)
    assert g["ok"] is True
    assert g["son_dongu"]["metin"] == "bilinmiyor"
    assert g["son_dongu"]["zaman"] == "bilinmiyor"
    assert g["veri_yasi"]["metin"] == "bilinmiyor"
    assert g["acik_pozisyon"]["sayi"] is None
    assert g["acik_pozisyon"]["metin"] == "bilinmiyor"
    assert g["gunluk_kar_zarar"]["metin"] == "bilinmiyor"
    assert g["gunluk_kar_zarar"]["tl"] is None
    assert g["son_hata"]["zaman"] == "bilinmiyor"
    assert g["son_hata"]["mesaj"] == "bilinmiyor"
    assert g["live_allowed"] is False


def test_degerler_dogru_kaynaktan_gelir(monkeypatch, tmp_path):
    _izole(monkeypatch, tmp_path)
    an = time.time()
    (tmp_path / "koruma.json").write_text(json.dumps(
        {"tur": 4321, "at": an - 5.0}), encoding="utf-8")
    (tmp_path / "feed.json").write_text(json.dumps(
        {"symbol": "BTC_TRY", "verified_at": an - 7.0,
         "note": "crosscheck", "live_allowed": False}), encoding="utf-8")
    (tmp_path / "tr_state.json").write_text(json.dumps({"positions": [
        {"symbol": "BTC_TRY", "qty": 2, "avg_entry": 10.0},
        {"symbol": "ETH_TRY", "cost": 5.5},
    ]}), encoding="utf-8")
    gun = time.strftime("%Y-%m-%d", time.localtime(an))
    (tmp_path / "risk.json").write_text(json.dumps(
        {"day": gun, "day_net_pnl": 12.34}), encoding="utf-8")
    (tmp_path / "errors.jsonl").write_text(json.dumps(
        {"at": "2026-12-21T10:00:00+00:00", "ts": an - 60,
         "event_type": "TR_RUNNER_LOOP", "what": "ana döngü istisnası"},
        ensure_ascii=False) + "\n", encoding="utf-8")

    g = gozlem.snapshot(simdi=an)
    assert g["son_dongu"]["tur"] == 4321
    assert g["son_dongu"]["yas_sn"] == 5.0
    assert g["son_dongu"]["zaman"] != "bilinmiyor"
    assert g["son_dongu"]["metin"].startswith("tur 4321")
    assert g["veri_yasi"]["yas_sn"] == 7.0
    assert g["veri_yasi"]["taze"] is True
    assert g["veri_yasi"]["metin"] == "7.0 sn"
    assert g["acik_pozisyon"]["sayi"] == 2
    assert g["acik_pozisyon"]["nominal_tl"] == 25.5
    assert "2" in g["acik_pozisyon"]["metin"]
    assert g["gunluk_kar_zarar"]["tl"] == 12.34
    assert "+12.34 TL" in g["gunluk_kar_zarar"]["metin"]
    assert g["son_hata"]["zaman"] == "2026-12-21T10:00:00+00:00"
    assert "TR_RUNNER_LOOP" in g["son_hata"]["mesaj"]


def test_gunluk_kar_zarar_eski_gun_ve_bozuk_pozisyon_bilinmiyor(
        monkeypatch, tmp_path):
    _izole(monkeypatch, tmp_path)
    an = time.time()
    (tmp_path / "tr_state.json").write_text(json.dumps(
        {"positions": [{"symbol": "BTC_TRY"}]}), encoding="utf-8")
    (tmp_path / "risk.json").write_text(json.dumps(
        {"day": "2000-01-01", "day_net_pnl": 99.0}), encoding="utf-8")
    g = gozlem.snapshot(simdi=an)
    assert g["acik_pozisyon"]["sayi"] == 1
    assert g["acik_pozisyon"]["nominal_tl"] is None
    assert "bilinmiyor" in g["acik_pozisyon"]["metin"]
    assert g["gunluk_kar_zarar"]["tl"] is None
    assert g["gunluk_kar_zarar"]["metin"] == "bilinmiyor"


def test_son_hata_maskelenmis_ve_kisa(monkeypatch, tmp_path):
    _izole(monkeypatch, tmp_path)
    uzun = ("servis hatası token=GIZLI123 api_key=SUPERGIZLI "
            "password=parola123 " + "x" * 400)
    (tmp_path / "errors.jsonl").write_text(json.dumps(
        {"at": "2026-12-21T11:22:33+00:00", "ts": time.time(),
         "event_type": "TR_RUNNER_LOOP", "what": uzun},
        ensure_ascii=False) + "\n", encoding="utf-8")
    h = gozlem.snapshot()["son_hata"]
    assert h["var"] is True
    assert h["zaman"] == "2026-12-21T11:22:33+00:00"
    assert "GIZLI123" not in h["mesaj"]
    assert "SUPERGIZLI" not in h["mesaj"]
    assert "parola123" not in h["mesaj"]
    assert len(h["mesaj"]) <= 160
    assert "TR_RUNNER_LOOP" in h["mesaj"]
    # error_log.son_hata doğrudan da maskeler.
    assert "GIZLI123" not in error_log.son_hata()["mesaj"]


def test_panel_tek_snapshot_kullanir():
    src = (ROOT / "app_pages" / "ana_panel.py").read_text(encoding="utf-8")
    assert "gozlem as _goz" in src
    assert "_goz.snapshot()" in src
    assert src.count("_goz.snapshot()") == 1
    for anahtar in ("Gözlemlenebilirlik", "Son döngü", "Veri yaşı",
                    "Açık pozisyon", "Günlük Kar/Zarar", "Son hata"):
        assert anahtar in src

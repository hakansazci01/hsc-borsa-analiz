"""F0 — tek doğruluk motoru: mod, banner ve manifest testleri."""
from __future__ import annotations

import json
import time

import ui.kullanici_emir as ke
import ui.order_gate as og
import ui.truth_engine as te


def _kapali(monkeypatch):
    monkeypatch.setattr(og, "trip_reason", lambda: "")
    monkeypatch.setattr(og, "otonom_armed", lambda: False)
    monkeypatch.setattr(og, "insan_kilidi", lambda: False)
    monkeypatch.setattr(og, "user_order_context", lambda: None)
    monkeypatch.setattr(og, "edge_status", lambda: {
        "go": False, "reasons": ["edge yok"]})
    monkeypatch.setattr(ke, "auto_aktif_kullanicilar", list)


def test_paper_mode_and_static_banner(monkeypatch):
    _kapali(monkeypatch)
    assert te.derive_mode() == "PAPER"
    snap = te.snapshot()
    assert snap["paper_only"] is True
    assert "GERÇEK ALIM-SATIM EMRİ GÖNDERİLMEZ" in te.banner_text(snap)


def test_consent_auto_mode_changes_banner(monkeypatch):
    _kapali(monkeypatch)
    monkeypatch.setattr(ke, "auto_aktif_kullanicilar", lambda: ["u"])
    monkeypatch.setattr(ke, "auto_status", lambda user: {
        "kalan_emir": 3, "kalan_try": 250.0,
        "config": {"ts": time.time(), "sure_saat": 2.0}})

    snap = te.snapshot()
    assert snap["mode"] == "LIVE_CONSENT_AUTO"
    text = te.banner_text(snap)
    assert "ONAYLI GERÇEK MOD AÇIK" in text
    assert "kalan 3 emir" in text
    # EN KRİTİK: yanlış "gerçek emir yok" metni artık çıkmaz.
    assert "GERÇEK ALIM-SATIM EMRİ GÖNDERİLMEZ" not in text


def test_halt_is_supreme(monkeypatch):
    _kapali(monkeypatch)
    monkeypatch.setattr(ke, "auto_aktif_kullanicilar", lambda: ["u"])
    monkeypatch.setattr(og, "trip_reason", lambda: "kill_switch")
    assert te.derive_mode() == "HALTED"
    assert "DURDURULDU" in te.banner_text()


def test_publish_writes_manifest(monkeypatch, tmp_path):
    _kapali(monkeypatch)
    target = tmp_path / "mode_manifest.json"
    monkeypatch.setattr(te, "MANIFEST_FILE", target)
    snap = te.publish()
    assert target.exists()
    data = json.loads(target.read_text(encoding="utf-8"))
    assert data["mode"] == snap["mode"] == "PAPER"
    assert "code_version" in data

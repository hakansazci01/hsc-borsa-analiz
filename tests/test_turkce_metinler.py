"""1.4 — Kullanıcıya görünen hata metinleri Türkçe; davranış değişmedi."""
from __future__ import annotations

import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_main_ve_experiment_ingilizce_hata_metni_kalmadi():
    main = (ROOT / "backend" / "app" / "main.py").read_text(encoding="utf-8")
    exp = (ROOT / "backend" / "app" / "services" / "experiment.py").read_text(encoding="utf-8")
    assert "Version not found" not in main
    assert 'detail="Invalid credentials"' not in main
    assert "Experiment not found" not in exp
    assert "Experiment not in planned state" not in exp
    assert "Sürüm bulunamadı" in main and "Kimlik bilgileri geçersiz" in main
    assert "Deney bulunamadı" in exp


def test_mobil_giris_401_turkce_detay():
    from fastapi.testclient import TestClient
    from backend.app.main import app
    with TestClient(app) as c:
        r = c.post("/mobile_auth/login", json={"username": "yok", "password": "yanlis"})
    assert r.status_code == 401
    assert r.json()["detail"] == "Kimlik bilgileri geçersiz"


def test_metin_duzeltme_belgesi_listeler():
    doc = (ROOT / "docs" / "TURKCE_METIN_DUZELTMELERI.md").read_text(encoding="utf-8")
    assert "main.py:665" in doc and "experiment.py:116" in doc
    assert "Sürüm bulunamadı" in doc and "Kimlik bilgileri geçersiz" in doc

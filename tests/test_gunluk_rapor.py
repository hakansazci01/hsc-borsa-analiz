"""3.3 — Günlük rapor."""
from __future__ import annotations

import json
import time

from scripts import gunluk_rapor as gr


def _ortam(tmp_path):
    u = tmp_path / "users"; (u / "backups" / "b1").mkdir(parents=True)
    now = time.time()
    (u / "olasilik_motor_ledger.jsonl").write_text("\n".join([
        json.dumps({"side": "SAT", "ts": now - 60, "net_pct": 2.5, "reason": "stop"}),
        json.dumps({"side": "AL", "ts": now - 120, "reason": "filtre"}),
        json.dumps({"side": "SAT", "ts": now - 3 * 86400, "net_pct": 9.0}),
    ]) + "\n", encoding="utf-8")
    (u / "koruma_surucusu.json").write_text(json.dumps({"tur": 77}), encoding="utf-8")
    (u / "error_log.jsonl").write_text(json.dumps({"ts": now - 10, "level": "error"}) + "\n", encoding="utf-8")
    return tmp_path


def test_son_24_saat_ozeti(tmp_path):
    kok = _ortam(tmp_path)
    v = gr.topla(kok)
    assert v["kapanan"] == 1 and v["net_puan"] == 2.5
    assert v["nedenler"]["stop"] == 1 and v["nedenler"]["filtre"] == 1
    assert v["koruma_tur"] == 77 and v["hata"] == 1 and v["uyari"] == 0
    assert "b1" in v["yedek"] and "%" in v["disk"]


def test_dosya_adi_ve_ayni_gun_guncelleme(tmp_path):
    kok = _ortam(tmp_path)
    p = gr.rapor_yaz(kok, simdi=1_800_000_000.0)
    assert p.name == "2027-01-15.md" and p.parent == kok / "users" / "gunluk_raporlar"
    first = p.read_text(encoding="utf-8")
    (kok / "users" / "koruma_surucusu.json").write_text(json.dumps({"tur": 78}), encoding="utf-8")
    p2 = gr.rapor_yaz(kok, simdi=1_800_000_000.0 + 60)
    assert p2 == p and "78" in p2.read_text(encoding="utf-8") and p2.read_text(encoding="utf-8") != first


def test_90_gunden_eski_yalniz_kendi_klasorunde_silinir(tmp_path):
    kok = _ortam(tmp_path)
    k = kok / "users" / "gunluk_raporlar"; k.mkdir(parents=True)
    eski = k / "eski.md"; eski.write_text("x", encoding="utf-8")
    baska = kok / "users" / "baska.md"; baska.write_text("x", encoding="utf-8")
    an = time.time()
    import os
    os.utime(eski, (an - 100 * 86400, an - 100 * 86400))
    os.utime(baska, (an - 100 * 86400, an - 100 * 86400))
    silinen = gr.eski_raporlari_sil(k, an)
    assert silinen == ["eski.md"] and not eski.exists() and baska.exists()


def test_markdown_bolumleri_ve_zamanlayici_yok():
    md = gr.markdown(gr.topla())
    for b in ("Kapanan işlem", "Ret nedenleri", "Son koruma turu", "Hata/uyarı", "Yedek", "Disk", "Sürüm"):
        assert b in md
    src = (gr.__file__)
    from pathlib import Path
    t = Path(src).read_text(encoding="utf-8")
    for yasak in ("schedule", "crontab", "APScheduler", "while True"):
        assert yasak not in t

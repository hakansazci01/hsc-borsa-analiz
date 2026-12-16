"""A.7 — Sistem sağlık metrikleri: son tur, son 100 ort/en uzun, 24 saat."""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import saglik_metrikleri as sm  # noqa: E402


def _rows(n, sure=1.0, at=1000.0):
    return [{"tur": i + 1, "at": at + i, "sure_sn": sure + (i % 3)}
            for i in range(n)]


def test_son_tur_ve_son_100_ort_en_uzun():
    rows = _rows(150, sure=2.0, at=0.0)
    r = sm.ozet(rows, simdi=10_000_000.0)
    # son 100: i=50..149; i%3 dağılımı 0,1,2 → ort 3.0, max 4.0
    assert r["olculen"] is True
    assert r["son_tur_suresi"] == rows[-1]["sure_sn"]
    assert r["son_100_en_uzun"] == 4.0
    assert r["son_100_ort"] == 3.01


def test_son_24_saat_tur_sayisi():
    now = 1_000_000.0
    rows = [
        {"tur": 1, "at": now - 100_000, "sure_sn": 1.0},  # 24 saat dışı
        {"tur": 2, "at": now - 3600, "sure_sn": 1.0},
        {"tur": 3, "at": now - 10, "sure_sn": 1.2},
        {"tur": 3, "at": now - 5, "sure_sn": 1.2},        # aynı tur tekrar sayılmaz
    ]
    r = sm.ozet(rows, simdi=now)
    assert r["son_24_saat_tur"] == 2
    assert r["toplam_tur"] == 4


def test_veri_yoksa_olculemedi():
    r = sm.ozet([], simdi=1000.0)
    assert r["olculen"] is False
    assert r["son_tur_suresi"] is None and r["son_100_ort"] is None
    assert r["son_100_en_uzun"] is None and r["son_24_saat_tur"] == 0
    r2 = sm.ozet([{"at": 900.0}], simdi=1000.0)
    assert r2["olculen"] is False and r2["son_24_saat_tur"] == 1


def test_canli_bozuk_dosya_cokertmez(tmp_path, monkeypatch):
    monkeypatch.setattr(sm, "TUR_DOSYA", tmp_path / "tur.jsonl")
    monkeypatch.setattr(sm, "KALP_DOSYA", tmp_path / "kalp.jsonl")
    monkeypatch.setattr(sm, "KORUMA", tmp_path / "koruma.json")
    (tmp_path / "tur.jsonl").write_text("{bozuk\n" + json.dumps(
        {"tur": 1, "at": time_now(), "sure_sn": 0.5}) + "\n", encoding="utf-8")
    (tmp_path / "koruma.json").write_text('{"tur": 7}', encoding="utf-8")
    r = sm.canli()
    assert r["olculen"] is True and r["son_tur_no"] == 7
    assert r["son_tur_suresi"] == 0.5


def time_now():
    import time
    return time.time()


def test_panel_apptest_saglik_karti():
    from streamlit.testing.v1 import AppTest

    a = AppTest.from_file(
        str(ROOT / "app_pages" / "sistem_durumu.py"), default_timeout=180).run()
    assert len(a.exception) == 0, [str(x) for x in a.exception]
    assert any("Sistem sağlık metrikleri" in str(x.value) for x in a.subheader)

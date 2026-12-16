"""Kuyruk 2/4 — limit giriş/kısmi dolum görünürlüğü (panel + mobil veri)."""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import entry_orders as eo  # noqa: E402


def test_takip_ozeti_miktar_kalan_yas_durum(tmp_path, monkeypatch):
    monkeypatch.setattr(eo, "TAKIP_FILE", tmp_path / "takip.json")
    eo._TAKIPLER.clear()
    try:
        (tmp_path / "takip.json").write_text(json.dumps({"5": {
            "sembol": "BTC_TRY", "qty": 1.0, "filled": 0.4, "kalan": 0.6,
            "baslangic": 100.0, "durum": "kismi_iptal", "order_id": 5}}),
            encoding="utf-8")
        rows = eo.takip_ozeti(simdi=130.0)
        assert len(rows) == 1
        r = rows[0]
        assert r["sembol"] == "BTC_TRY" and r["istenen"] == 1.0
        assert r["dolan"] == 0.4 and r["kalan"] == 0.6
        assert r["yas_sn"] == 30.0 and r["durum"] == "kismi_iptal"
    finally:
        eo._TAKIPLER.clear()


def test_takip_ozeti_bos(tmp_path, monkeypatch):
    monkeypatch.setattr(eo, "TAKIP_FILE", tmp_path / "yok.json")
    eo._TAKIPLER.clear()
    assert eo.takip_ozeti() == []

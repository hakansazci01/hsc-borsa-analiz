"""İşlem geçmişi: SAT eşleme, özet, Türkçe başlıklı UTF-8 CSV, boş/bozuk kaynak."""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import islem_gecmisi as ig  # noqa: E402

ROWS = [
    {"side": "AL", "symbol": "BTC_TRY", "price": 100, "ts": 1000},
    {"side": "SAT", "symbol": "BTC_TRY", "entry_price": 90, "price": 110,
     "net_pct": 5.5, "reason": "hedef", "ts": 1700000000},
    {"side": "SAT", "symbol": "ETH_TRY", "entry_price": None, "price": 50,
     "net_pct": -2.0, "reason": "izleyen_stop", "ts": 1700000100},
]


def test_satirlar_yalniz_sat_ve_alanlar():
    rows = ig.satirlar(ROWS)
    assert len(rows) == 2
    assert rows[0]["sembol"] == "BTC_TRY" and rows[0]["net_puan"] == 5.5
    assert rows[1]["giris"] is None          # uydurulmadı
    assert rows[0]["tarih"].startswith("20")


def test_ozet():
    o = ig.ozet(ig.satirlar(ROWS))
    assert o["islem"] == 2 and o["net_toplam"] == 3.5
    assert o["kazanan"] == 1 and o["kaybeden"] == 1
    assert o["kazanma_orani"] == 0.5
    assert o["en_iyi"] == 5.5 and o["en_kotu"] == -2.0


def test_csv_turkce_baslik_ve_satirlar():
    m = ig.csv_metni(ig.satirlar(ROWS))
    assert m.startswith("\ufeffTarih,Sembol,Giriş,Çıkış,Net Puan,Neden")
    assert "BTC_TRY" in m and "hedef" in m
    assert len(m.strip().splitlines()) == 3


def test_bos_defter():
    assert ig.satirlar([]) == []
    o = ig.ozet([])
    assert o["islem"] == 0 and o["net_toplam"] == 0.0
    assert o["kazanma_orani"] is None
    assert ig.csv_metni([]).strip().splitlines()[0].endswith("Neden")


def test_bozuk_satirlar_atlanir(tmp_path):
    p = tmp_path / "l.jsonl"
    p.write_text("bozuk\n{bad}\n"
                 + json.dumps({"side": "SAT", "symbol": "X", "net_pct": 1})
                 + "\n", encoding="utf-8")
    rows = ig.satirlar(p)
    assert len(rows) == 1 and rows[0]["sembol"] == "X"


def test_eksik_alanlar_bos_kalir():
    r = ig.satirlar([{"side": "SAT"}])[0]
    assert r["sembol"] == "" and r["net_puan"] is None and r["neden"] == ""

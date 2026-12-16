"""P0-38 — strateji atfi duzeltme."""
from __future__ import annotations

import json
from pathlib import Path

from ui import equity_egrisi as eq

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "users" / "olasilik_motor_ledger.jsonl"


def test_strateji_turetme_reason_dan():
    row = {"strategy": None, "reason": "izleyen_stop"}
    assert eq.strateji_turet(row) == "izleyen_stop"
    row2 = {"strategy": None, "reason": "rsi2_rev:8 bar süre doldu"}
    assert eq.strateji_turet(row2) == "rsi2_rev"
    row3 = {"strategy": "dca", "reason": "x"}
    assert eq.strateji_turet(row3) == "dca"


def test_bos_ise_bilinmiyor():
    assert eq.strateji_turet({"strategy": None, "reason": None}) == "bilinmiyor"
    assert eq.strateji_turet({}) == "bilinmiyor"
    assert eq.grup_adi({"strategy": None, "reason": None}) == "bilinmiyor"


def test_gecmis_satirlar_degismiyor():
    """Geçmiş kurcalanmaz: hash zinciri bütün + SAT sayısı asla küçülmez.

    Sabit 218 sayısı canlı defter büyüdükçe bayatlıyordu; zincir doğrulaması
    içeriği gerçekten korur (silinen/değişen satır yakalanır).
    """
    from ui import olasilik_motor as om

    rows = [json.loads(x) for x in LEDGER.read_text(encoding="utf-8").splitlines() if x.strip()]
    sat = [r for r in rows if r.get("side") == "SAT"]
    assert len(sat) >= 218
    z = om.zincir_dogrula()
    assert z["ok"] is True and z["n"] == len(rows)


def test_reason_gruplari_dogru_sayiyor():
    rows = [json.loads(x) for x in LEDGER.read_text(encoding="utf-8").splitlines() if x.strip()]
    sat = [r for r in rows if r.get("side") == "SAT"]
    gruplar = eq.reason_gruplari()
    toplam = sum(g["sayi"] for g in gruplar)
    assert toplam == len(sat)  # atıf defterle birebir tutarlı
    # None grubu olmamali
    assert all(g["grup"] != "None" for g in gruplar)
    # izleyen_stop en buyuk
    assert gruplar[0]["grup"] == "izleyen_stop"
    assert gruplar[0]["sayi"] == max(g["sayi"] for g in gruplar)


def test_panel_render_olur():
    from streamlit.testing.v1 import AppTest
    a = AppTest.from_file(str(ROOT / "app_pages" / "ana_panel.py"), default_timeout=120)
    a.run()
    assert len(a.exception) == 0


def test_yeni_kapanis_strateji_kaydediliyor():
    # olasilik_motor kodunda strategy field eklendi mi kontrol
    src = (ROOT / "ui" / "olasilik_motor.py").read_text(encoding="utf-8")
    assert '"strategy": str(pos.get("strategy") or "bilinmiyor")' in src

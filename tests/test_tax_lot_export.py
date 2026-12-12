"""VERGİ/LOT EXPORT (P1) — FIFO/LIFO/HIFO maliyet bazı ve CSV; emir yok."""
from __future__ import annotations

from ui import tax_lot_export as tx

ISLEMLER = [
    {"side": "BUY", "qty": 1, "price": 100, "ts": 1},
    {"side": "BUY", "qty": 1, "price": 200, "ts": 2},
    {"side": "SELL", "qty": 1, "price": 300, "ts": 3},
]


def test_fifo_lifo_hifo_farki():
    fifo = tx.cost_basis(ISLEMLER, "FIFO")
    lifo = tx.cost_basis(ISLEMLER, "LIFO")
    hifo = tx.cost_basis(ISLEMLER, "HIFO")
    assert fifo["ok"] and lifo["ok"] and hifo["ok"]
    assert fifo["realized"][0]["buy_price"] == 100
    assert lifo["realized"][0]["buy_price"] == 200
    assert hifo["realized"][0]["buy_price"] == 200
    assert fifo["total_gain"] == 200
    assert fifo["live_allowed"] is False and fifo["go"] is False


def test_gecersiz_metod_ve_boş_liste():
    assert tx.cost_basis(ISLEMLER, "ORTALAMA")["ok"] is False
    bos = tx.cost_basis([], "FIFO")
    assert bos["ok"] is True and bos["total_gain"] == 0


def test_csv_satirlari():
    rows = tx.export_csv_rows(tx.cost_basis(ISLEMLER, "FIFO"))
    assert rows[0] == "qty,buy_price,sell_price,gain,method"
    assert len(rows) == 2 and "FIFO" in rows[1]


def test_uc_noktasi(monkeypatch):
    from fastapi.testclient import TestClient

    from backend.app.main import app
    from ui import trade_stats

    monkeypatch.setattr(trade_stats, "_rows", lambda: [
        {"adet": "1", "alış_fiyatı": "100", "satış_fiyatı": "150",
         "tarih": "2026-12-01"},
        {"adet": "0", "alış_fiyatı": "100", "satış_fiyatı": "150",
         "tarih": "2026-12-02"},  # geçersiz → atlanır
    ])
    with TestClient(app) as c:
        r = c.get("/tax/lots")
        assert r.status_code == 200
        d = r.json()
        assert d["ok"] is True and d["total_gain"] == 50
        assert d["kaynak_islem"] == 1 and d["atlanan"] == 1
        assert d["live_allowed"] is False and d["verdict"] == "NO-GO"
        csv = c.get("/tax/lots?format=csv")
        assert csv.status_code == 200
        assert csv.text.startswith("qty,buy_price")

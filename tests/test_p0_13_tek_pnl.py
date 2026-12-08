"""P0-13 — TEK P&L kaynağı testleri.

(a) iki taraf aynı snapshot'ı döndürüyor
(b) kaynak yokken "veri yok" ve sayı yok
(c) boş defterde 0 ile hata ayrımı
(d) ücretler realized'a BİR KEZ giriyor (çift sayım yok)

Testler geçici klasör kullanır; `users/` altına yazılmaz.
"""

from __future__ import annotations

import json

import pytest

from ui import pnl_source


def _defter(tmp_path, trades, positions=None, ad="tr_daily_state.json"):
    yol = tmp_path / ad
    yol.write_text(json.dumps({
        "history": trades,
        "positions": positions or [],
        "realized_pnl": sum(float(t.get("net_pnl", 0)) for t in trades),
    }), encoding="utf-8")
    return yol


def _islem(entry: float, exit_: float, qty: float, fee: float,
           sembol: str = "BTC_TRY", zaman: str = "2026-12-07 10:00:00"):
    gross = (exit_ - entry) * qty
    return {"symbol": sembol, "qty": qty, "entry": entry, "exit": exit_,
            "gross_pnl": round(gross, 4), "fee": round(fee, 4),
            "net_pnl": round(gross - fee, 4), "exit_time": zaman,
            "duration_sec": 60, "motor": "MICRO"}


# ---------------------------------------------------------------- (a)
def test_iki_taraf_ayni_snapshot(tmp_path, monkeypatch):
    """Streamlit (ui.pnl_source) ve FastAPI köprüsü AYNI sözlüğü döndürür."""
    from app.core import pnl as backend_pnl

    yol = _defter(tmp_path, [_islem(100, 110, 2, 1.5), _islem(50, 48, 3, 0.9)])
    ui_snap = pnl_source.pnl_snapshot(state_path=yol, balance=1000.0)
    api_snap = backend_pnl.snapshot(state_path=yol, balance=1000.0)

    assert ui_snap == api_snap
    assert set(pnl_source.FIELDS) <= set(ui_snap)
    assert ui_snap["realized"] == pytest.approx(20 - 1.5 - 6 - 0.9)
    assert ui_snap["trade_count"] == 2
    assert ui_snap["fees"] == pytest.approx(2.4)
    assert ui_snap["equity"] == pytest.approx(1000.0)
    assert ui_snap["as_of"] == "2026-12-07 10:00:00"
    assert ui_snap["source"] == pnl_source.SOURCE


def test_streamlit_paneli_ayni_sayiyi_gosterir(tmp_path, monkeypatch):
    """Panelin özeti (ui.tr_monitor.summary) aynı defterden aynı sayıyı verir."""
    from ui import tr_monitor

    yol = _defter(tmp_path, [_islem(100, 110, 2, 1.5)])
    monkeypatch.setattr(pnl_source, "STATE", yol)
    monkeypatch.setattr(pnl_source, "LEGACY", tmp_path / "arsiv_yok.json")

    s = tr_monitor.summary()
    snap = pnl_source.pnl_snapshot()
    assert s["net_pnl"] == snap["realized"]
    assert s["trades"] == snap["trade_count"]
    assert s["fees"] == snap["fees"]
    assert s["source"] == snap["source"]


# ---------------------------------------------------------------- (b)
def test_kaynak_yok_sayi_yok(tmp_path):
    snap = pnl_source.pnl_snapshot(state_path=tmp_path / "yok.json", balance=1000.0)
    assert snap["ok"] is False
    assert snap["veri"] == "yok"
    assert snap["reason"]
    for alan in ("realized", "unrealized", "fees", "equity",
                 "open_positions", "trade_count", "as_of"):
        assert snap[alan] is None


def test_bozuk_json_sayi_yok(tmp_path):
    yol = tmp_path / "bozuk.json"
    yol.write_text("{bu json degil", encoding="utf-8")
    snap = pnl_source.pnl_snapshot(state_path=yol, balance=1000.0)
    assert snap["ok"] is False and snap["realized"] is None and "JSON" in snap["reason"]


# ---------------------------------------------------------------- (c)
def test_bos_defter_sifir_hata_degil(tmp_path):
    yol = _defter(tmp_path, [])
    snap = pnl_source.pnl_snapshot(state_path=yol, balance=1000.0)
    assert snap["ok"] is True and snap["veri"] == "var"
    assert snap["realized"] == 0.0
    assert snap["fees"] == 0.0
    assert snap["trade_count"] == 0
    assert snap["open_positions"] == 0
    assert snap["unrealized"] == 0.0
    assert snap["equity"] == 1000.0  # boş defter: 0 sayı, hata değil


def test_fiyat_yokken_unrealized_uydurulmaz(tmp_path):
    yol = _defter(tmp_path, [], [{"symbol": "BTC_TRY", "qty": 1.0, "entry": 100.0}])
    snap = pnl_source.pnl_snapshot(state_path=yol, balance=1000.0)
    assert snap["ok"] is True
    assert snap["open_positions"] == 1
    assert snap["unrealized"] is None and snap["equity"] is None
    assert "BTC_TRY" in snap["reason"]


def test_bakiye_yokken_equity_yok(tmp_path):
    snap = pnl_source.pnl_snapshot(state_path=_defter(tmp_path, [_islem(100, 110, 1, 0.5)]))
    assert snap["realized"] == pytest.approx(9.5)
    assert snap["equity"] is None and "bakiye" in snap["reason"]


# ---------------------------------------------------------------- (d)
def test_ucretler_bir_kez_duser(tmp_path):
    islem = _islem(entry=100.0, exit_=120.0, qty=2.0, fee=3.0)  # gross 40, net 37
    snap = pnl_source.pnl_snapshot(
        state_path=_defter(tmp_path, [islem]), balance=500.0)
    assert snap["realized"] == pytest.approx(37.0)
    assert snap["fees"] == pytest.approx(3.0)
    # realized zaten komisyon düşülmüş net tutardır: ikinci kez düşülmez.
    assert snap["realized"] == pytest.approx(islem["net_pnl"])
    assert snap["realized"] != pytest.approx(islem["gross_pnl"] - 2 * islem["fee"])
    assert snap["detail"]["fee_realized_icinde"] is True


# ---------------------------------------------------------------- endpoint
def test_pnl_endpoint_tek_kaynak(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from backend.app.main import app

    yol = _defter(tmp_path, [_islem(100, 110, 2, 1.5)])
    monkeypatch.setattr(pnl_source, "STATE", yol)
    monkeypatch.setattr(pnl_source, "LEGACY", tmp_path / "arsiv_yok.json")

    with TestClient(app) as client:
        r = client.get("/pnl")
        assert r.status_code == 200
        govde = r.json()
        # SQL boş, JSON dolu → P0-14 sözleşmesi: AÇIK json_fallback işareti.
        assert govde["source"] in (pnl_source.SOURCE, pnl_source.SOURCE_JSON_FALLBACK)
        assert govde["source"] == pnl_source.pnl_snapshot()["source"]
        assert govde["realized"] == pytest.approx(18.5)
        assert govde["trade_count"] == 1
        assert {f for f in pnl_source.FIELDS} <= set(govde)
        # Aynı portföy, aynı sayı: UI fonksiyonu ile uç birebir aynı.
        assert govde["realized"] == pnl_source.pnl_snapshot()["realized"]

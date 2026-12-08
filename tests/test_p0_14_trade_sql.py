"""P0-14 — işlem geçmişi SQL'de: yazma, idempotency, kuyruk, okuma.

Testler geçici SQLite + geçici kuyruk dosyası kullanır; canlı DB/users yok.
"""

from __future__ import annotations

import json

import pytest

from ui import pnl_source, trade_repo


def _close(**kw):
    veri = dict(symbol="BTC_TRY", entry=100.0, exit_price=110.0, qty=2.0,
                fee=1.5, net_pnl=18.5, exit_time="2026-12-08 10:00:00",
                reason="tp", motor="MICRO")
    veri.update(kw)
    return veri


def _bos_json(tmp_path, monkeypatch, rows=None):
    yol = tmp_path / "tr_daily_state.json"
    yol.write_text(json.dumps({"history": rows or [], "positions": []}), encoding="utf-8")
    monkeypatch.setattr(pnl_source, "STATE", yol)
    monkeypatch.setattr(pnl_source, "LEGACY", tmp_path / "arsiv_yok.json")
    return yol


# ------------------------------------------------------------------ (a)
def test_fill_ve_close_sql_e_yazilir_ve_pnl_ayni(tmp_path, monkeypatch):
    db = tmp_path / "trades.db"
    _bos_json(tmp_path, monkeypatch)

    f = trade_repo.record_fill(symbol="BTC_TRY", qty=2.0, price=100.0,
                               client_order_id="111", db_path=db,
                               pending_path=tmp_path / "p.jsonl")
    c = trade_repo.record_close(**_close(), client_order_id="222",
                                db_path=db, pending_path=tmp_path / "p.jsonl")
    assert f["ok"] is True and f["duplicate"] is False
    assert c["ok"] is True and c["duplicate"] is False

    kayitlar = trade_repo.query(db_path=db)
    assert kayitlar["ok"] is True
    assert len(kayitlar["rows"]) == 2
    assert {r["status"] for r in kayitlar["rows"]} == {"filled", "closed"}
    assert {r["symbol"] for r in kayitlar["rows"]} == {"BTC_TRY"}

    snap = pnl_source.pnl_snapshot(db_path=db,
                                   pending_path=tmp_path / "p.jsonl")
    assert snap["source"] == "sql"
    assert snap["realized"] == pytest.approx(18.5)
    assert snap["fees"] == pytest.approx(1.5)
    assert snap["trade_count"] == 1  # yalnız kapanış sayılır
    assert snap["as_of"] == "2026-12-08 10:00:00"
    assert snap["detail"]["positions_source"] == "json"


# ------------------------------------------------------------------ (b)
def test_ayni_kapanis_iki_kez_tek_satir(tmp_path):
    db, kuyruk = tmp_path / "trades.db", tmp_path / "p.jsonl"
    ilk = trade_repo.record_close(**_close(), db_path=db, pending_path=kuyruk)
    ikinci = trade_repo.record_close(**_close(), db_path=db, pending_path=kuyruk)
    assert ilk["duplicate"] is False and ikinci["duplicate"] is True

    rows = trade_repo.query(db_path=db)["rows"]
    assert len(rows) == 1
    snap = trade_repo.snapshot(db_path=db)
    assert snap["trade_count"] == 1
    assert snap["realized"] == pytest.approx(18.5)  # çift sayılmadı


# ------------------------------------------------------------------ (c)
def test_db_yok_kuyruk_sonra_aktarim(tmp_path, monkeypatch):
    engel = tmp_path / "engel"
    engel.write_text("bu bir dosya, dizin değil", encoding="utf-8")
    kuyruk = tmp_path / "pending.jsonl"

    sonuc = trade_repo.record_close(**_close(), db_path=engel / "trades.db",
                                    pending_path=kuyruk)
    assert sonuc["ok"] is False and sonuc["queued"] is True
    assert kuyruk.exists()
    assert trade_repo.pending_count(pending_path=kuyruk) == 1

    # Bağlantı geldi: aktarım + kuyruk temizliği
    db = tmp_path / "trades.db"
    aktarim = trade_repo.drain(db_path=db, pending_path=kuyruk)
    assert aktarim["ok"] is True and aktarim["moved"] == 1 and aktarim["kept"] == 0
    assert kuyruk.exists() is False
    assert trade_repo.snapshot(db_path=db)["trade_count"] == 1
    assert trade_repo.snapshot(db_path=db)["realized"] == pytest.approx(18.5)


def test_aktarim_hatasi_kuyrukta_kalir(tmp_path):
    kuyruk = tmp_path / "pending.jsonl"
    kuyruk.write_text(json.dumps({"kind": "close", "rec": {"symbol": "X"}}) + "\n",
                      encoding="utf-8")
    engel = tmp_path / "engel"
    engel.write_text("dosya", encoding="utf-8")
    sonuc = trade_repo.drain(db_path=engel / "trades.db", pending_path=kuyruk)
    assert sonuc["ok"] is False and sonuc["kept"] == 1
    assert trade_repo.pending_count(pending_path=kuyruk) == 1


# ------------------------------------------------------------------ (d)
def test_sql_bos_json_dolu_json_fallback(tmp_path, monkeypatch):
    db = tmp_path / "trades.db"
    _bos_json(tmp_path, monkeypatch, rows=[{
        "symbol": "BTC_TRY", "qty": 2.0, "entry": 100.0, "exit": 110.0,
        "gross_pnl": 20.0, "fee": 1.5, "net_pnl": 18.5,
        "exit_time": "2026-12-08 10:00:00", "duration_sec": 60, "motor": "MICRO",
    }, {
        "symbol": "ETH_TRY", "qty": 1.0, "entry": 50.0, "exit": 48.0,
        "gross_pnl": -2.0, "fee": 0.5, "net_pnl": -2.5,
        "exit_time": "2026-12-08 11:00:00", "duration_sec": 30, "motor": "MICRO",
    }])
    snap = pnl_source.pnl_snapshot(db_path=db, pending_path=tmp_path / "p.jsonl")
    assert snap["source"] == "json_fallback"
    assert snap["realized"] == pytest.approx(16.0)
    assert snap["trade_count"] == 2
    assert "json_fallback" in snap["reason"]
    assert snap["divergence"]["only_in_json"] == 2
    assert snap["divergence"]["sql"]["trade_count"] == 0


def test_sql_dolu_json_ayrisirsa_fark_raporlanir(tmp_path, monkeypatch):
    db = tmp_path / "trades.db"
    trade_repo.record_close(**_close(), db_path=db, pending_path=tmp_path / "p.jsonl")
    _bos_json(tmp_path, monkeypatch, rows=[{
        "symbol": "ETH_TRY", "qty": 1.0, "entry": 50.0, "exit": 48.0,
        "gross_pnl": -2.0, "fee": 0.5, "net_pnl": -2.5,
        "exit_time": "2026-12-08 11:00:00", "duration_sec": 30, "motor": "MICRO",
    }])
    snap = pnl_source.pnl_snapshot(db_path=db, pending_path=tmp_path / "p.jsonl")
    assert snap["source"] == "sql"
    assert snap["realized"] == pytest.approx(18.5)  # sayı SQL'den
    assert snap["divergence"]["only_in_json"] == 1
    assert snap["divergence"]["only_in_sql"] == 1
    assert "ayrışıyor" in snap["reason"]


# ------------------------------------------------------------------ (e)
def test_fee_cift_sayilmaz(tmp_path, monkeypatch):
    db = tmp_path / "trades.db"
    _bos_json(tmp_path, monkeypatch)
    trade_repo.record_close(**_close(), db_path=db, pending_path=tmp_path / "p.jsonl")
    snap = pnl_source.pnl_snapshot(db_path=db, pending_path=tmp_path / "p.jsonl")
    # net = gross(20) - fee(1.5); snapshot tekrar düşmez.
    assert snap["realized"] == pytest.approx(18.5)
    assert snap["realized"] == pytest.approx(20.0 - snap["fees"])
    assert snap["fees"] == pytest.approx(1.5)
    assert snap["realized"] + snap["fees"] == pytest.approx(20.0)


# ------------------------------------------------------------------ şema
def test_sql_semasi_model_ile_ayni(tmp_path):
    import sqlite3

    from app.core.database import Trade

    db = tmp_path / "trades.db"
    trade_repo.record_fill(symbol="X", qty=1.0, price=1.0, db_path=db,
                           pending_path=tmp_path / "p.jsonl")
    conn = sqlite3.connect(str(db))
    try:
        kolonlar = {r[1] for r in conn.execute("PRAGMA table_info(trades)").fetchall()}
    finally:
        conn.close()
    model = {c.name for c in Trade.__table__.columns}
    assert model <= kolonlar, f"eksik kolon: {model - kolonlar}"


# ------------------------------------------------------------------ endpoint
def test_endpointler(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from backend.app.main import app

    db = tmp_path / "trades.db"
    kuyruk = tmp_path / "p.jsonl"
    kendi = tmp_path / "bos.json"
    kendi.write_text(json.dumps({"history": [], "positions": []}), encoding="utf-8")
    monkeypatch.setattr(pnl_source, "STATE", kendi)
    monkeypatch.setattr(pnl_source, "LEGACY", tmp_path / "arsiv_yok.json")
    monkeypatch.setattr(trade_repo, "DB_PATH", db)

    trade_repo.record_close(**_close(), db_path=db, pending_path=kuyruk)

    with TestClient(app) as client:
        pnl = client.get("/pnl")
        assert pnl.status_code == 200
        govde = pnl.json()
        assert govde["source"] == "sql"
        assert govde["realized"] == pytest.approx(18.5)
        assert "divergence" in govde

        trades = client.get("/trades?limit=10")
        assert trades.status_code == 200
        veri = trades.json()
        assert veri["ok"] is True and len(veri["rows"]) == 1
        assert veri["rows"][0]["symbol"] == "BTC_TRY"

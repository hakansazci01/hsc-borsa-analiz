"""P0-14 — TEK işlem defteri: SQL ``trades`` tablosu (tek yazma / tek okuma).

* Yazma: ``record_fill()`` / ``record_close()`` — başka yazma yolu yok.
* Okuma: ``snapshot()`` / ``query()`` — Kar/Zarar yalnız buradan hesaplanır.
* JSON defter (``users/tr_daily_state.json``) SİLİNMEZ; arşiv/yedek kalır.
  SQL boşken JSON'a düşüş ``ui.pnl_source`` içinde ``source="json_fallback"``
  olarak AÇIKÇA işaretlenir (sessiz geçiş yok).
* DB erişilemezse kayıt KAYBOLMAZ: ``users/pending_trades.jsonl`` kuyruğuna
  yazılır, sonraki başarılı bağlantıda aktarılır ve kuyruk satırı silinir.
  Aktarım hatası loglanır ve satır kuyrukta kalır — "yazdım" denip kaybolmaz.

Şema tek kaynaktan: ``backend/app/core/database.py::Trade`` (create_all ile
kurulan DDL). Bu modül aynı DDL'i ``CREATE TABLE IF NOT EXISTS`` olarak uygular;
çünkü Streamlit süreci async engine'i başlatmaz. İki DDL aynı testte
(``tests/test_p0_14_trade_sql.py``) PRAGMA ile karşılaştırılır.

Komisyon: kapanış satırı GİRİŞ+ÇIKIŞ komisyonunu tek alanda taşır (JSON
defterdeki ``fee`` ile aynı), ``realized_pnl`` bu ücretin düşülmüş net halidir.
Dolum (fill) satırı ücret taşımaz (``fee=0``) → toplamda ÇİFT SAYIM YOK.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import sqlite3
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Mapping

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.environ.get("HSC_DB_PATH") or (ROOT / "hsc.db"))
PENDING = ROOT / "users" / "pending_trades.jsonl"
TABLE = "trades"
log = logging.getLogger(__name__)

#: SQLite DDL — ``backend/app/core/database.py::Trade`` modeliyle birebir.
DDL = """
CREATE TABLE IF NOT EXISTS trades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client_order_id VARCHAR(64),
    venue VARCHAR(16) NOT NULL DEFAULT 'BINANCE_TR',
    symbol VARCHAR(32) NOT NULL,
    side VARCHAR(8) NOT NULL,
    qty FLOAT NOT NULL DEFAULT 0,
    price FLOAT NOT NULL DEFAULT 0,
    fee FLOAT NOT NULL DEFAULT 0,
    fee_currency VARCHAR(8) NOT NULL DEFAULT 'TRY',
    filled_at DATETIME,
    closed_at DATETIME,
    realized_pnl FLOAT,
    status VARCHAR(16) NOT NULL DEFAULT 'filled',
    engine VARCHAR(32) NOT NULL DEFAULT 'tr_scalper',
    mode VARCHAR(8) NOT NULL DEFAULT 'paper',
    source_hash VARCHAR(64) NOT NULL UNIQUE,
    created_at DATETIME
)
"""

INDEXES = (
    "CREATE INDEX IF NOT EXISTS ix_trades_symbol ON trades(symbol)",
    "CREATE INDEX IF NOT EXISTS ix_trades_closed_at ON trades(closed_at)",
    "CREATE UNIQUE INDEX IF NOT EXISTS uq_trades_order_close "
    "ON trades(client_order_id, closed_at)",
)

#: Teklik anahtarına giren alanlar — aynı kapanış iki kez yazılamaz.
_HASH_KEYS = (
    "client_order_id", "venue", "symbol", "side", "qty", "price", "fee",
    "fee_currency", "filled_at", "closed_at", "realized_pnl", "status",
    "engine", "mode",
)
_COLUMNS = (
    "client_order_id", "venue", "symbol", "side", "qty", "price", "fee",
    "fee_currency", "filled_at", "closed_at", "realized_pnl", "status",
    "engine", "mode", "source_hash", "created_at",
)


def _canon(rec: Mapping[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key in _HASH_KEYS:
        value = rec.get(key)
        if isinstance(value, float):
            value = round(value, 8)
        out[key] = value
    return out


def trade_hash(rec: Mapping[str, Any]) -> str:
    """Idempotency anahtarı: aynı işlem → aynı hash → tek satır."""
    payload = json.dumps(_canon(rec), sort_keys=True, ensure_ascii=False,
                         default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _pending_path(pending_path: str | Path | None) -> Path:
    return Path(pending_path) if pending_path is not None else Path(PENDING)


def _db_file(db_path: str | Path | None) -> Path:
    return Path(db_path) if db_path is not None else Path(DB_PATH)


def _now() -> str:
    return datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")


def _connection(db_path: str | Path | None) -> sqlite3.Connection:
    conn = sqlite3.connect(str(_db_file(db_path)), timeout=2.0)
    conn.row_factory = sqlite3.Row
    _ensure(conn)
    return conn


def _ensure(conn: sqlite3.Connection) -> None:
    conn.execute(DDL)
    for ddl in INDEXES:
        conn.execute(ddl)
    conn.commit()


def _insert(conn: sqlite3.Connection, rec: Mapping[str, Any]) -> dict[str, Any]:
    row = dict(_canon(rec))
    row["source_hash"] = trade_hash(rec)
    row["created_at"] = rec.get("created_at") or _now()
    placeholders = ", ".join("?" for _ in _COLUMNS)
    try:
        cur = conn.execute(
            f"INSERT INTO {TABLE} ({', '.join(_COLUMNS)}) VALUES ({placeholders})",
            [row.get(k) for k in _COLUMNS],
        )
        conn.commit()
    except sqlite3.IntegrityError:
        # Idempotency: aynı kapanış/dolum ikinci kez yazılmaz.
        conn.rollback()
        return {"ok": True, "duplicate": True, "id": None}
    return {"ok": True, "duplicate": False, "id": int(cur.lastrowid)}


def _append_pending(kind: str, rec: Mapping[str, Any], pending_path: str | Path | None) -> bool:
    yol = _pending_path(pending_path)
    try:
        yol.parent.mkdir(parents=True, exist_ok=True)
        with yol.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"kind": kind, "rec": dict(rec)},
                                ensure_ascii=False, sort_keys=True) + "\n")
        return True
    except OSError as exc:  # kuyruğa da yazılamıyorsa açıkça başarısız
        log.warning("pending_trades yazılamadı: %s", exc)
        return False


def _write(kind: str, rec: Mapping[str, Any], *, db_path: Any,
           pending_path: Any) -> dict[str, Any]:
    """Tek yazma noktası: SQL'e dene, olmazsa kuyruğa yaz."""
    try:
        conn = _connection(db_path)
        try:
            sonuc = _insert(conn, rec)
        finally:
            conn.close()
    except (sqlite3.Error, OSError) as exc:
        kuyruk = _append_pending(kind, rec, pending_path)
        log.warning("trades yazılamadı (%s) — kuyruğa %s", exc,
                    "eklendi" if kuyruk else "EKLENEMEDİ")
        return {"ok": False, "queued": bool(kuyruk), "duplicate": False,
                "reason": f"SQL erişilemedi: {exc}",
                "queue": str(_pending_path(pending_path)) if kuyruk else None}
    # Başarılı yazımdan sonra bekleyen kuyruğu aktarmayı dene (best effort).
    if _pending_path(pending_path).exists():
        try:
            drain(db_path=db_path, pending_path=pending_path)
        except Exception as exc:  # aktarım hatası yazımı bozmaz
            log.warning("kuyruk aktarımı başarısız: %s", exc)
    return {**sonuc, "source": "sql", "reason": ""}


def record_fill(*, symbol: str, side: str = "BUY", qty: float, price: float,
                fee: float = 0.0, fee_currency: str = "TRY",
                filled_at: str | None = None, client_order_id: str | None = None,
                venue: str = "BINANCE_TR", engine: str = "tr_scalper",
                mode: str = "paper", db_path: Any = None,
                pending_path: Any = None) -> dict[str, Any]:
    """Dolum kaydı — SQL ``trades`` satırı (status='filled')."""
    rec = {
        "client_order_id": client_order_id or None,
        "venue": venue, "symbol": str(symbol), "side": str(side).upper(),
        "qty": float(qty), "price": float(price), "fee": float(fee),
        "fee_currency": fee_currency, "filled_at": filled_at or _now(),
        "closed_at": None, "realized_pnl": None, "status": "filled",
        "engine": engine, "mode": mode,
    }
    return _write("fill", rec, db_path=db_path, pending_path=pending_path)


def record_close(*, symbol: str, entry: float, exit_price: float, qty: float,
                 fee: float, net_pnl: float, exit_time: str | None = None,
                 reason: str = "", motor: str = "—",
                 client_order_id: str | None = None,
                 venue: str = "BINANCE_TR", engine: str = "tr_scalper",
                 mode: str = "paper", db_path: Any = None,
                 pending_path: Any = None) -> dict[str, Any]:
    """Kapanış kaydı — ``realized_pnl`` burada (komisyon düşülmüş net).

    ``fee`` giriş+çıkış komisyonu toplamıdır — JSON defterdeki ``fee`` ile aynı.
    """
    kapandi = exit_time or _now()
    rec = {
        "client_order_id": client_order_id or None,
        "venue": venue, "symbol": str(symbol), "side": "SELL",
        # price = giriş fiyatı, closed_at satırında çıkış realized_pnl içinde.
        "qty": float(qty), "price": float(entry), "fee": float(fee),
        "fee_currency": "TRY", "filled_at": None, "closed_at": kapandi,
        "realized_pnl": float(net_pnl), "status": "closed",
        "engine": engine, "mode": mode,
    }
    sonuc = _write("close", rec, db_path=db_path, pending_path=pending_path)
    sonuc["exit_price"] = float(exit_price)
    sonuc["reason"] = sonuc.get("reason") or reason
    return sonuc


def drain(*, db_path: Any = None, pending_path: Any = None) -> dict[str, Any]:
    """Kuyruğu aktar: başarılı satırlar SİLİNİR, hata kuyrukta kalır."""
    yol = _pending_path(pending_path)
    if not yol.exists():
        return {"ok": True, "moved": 0, "kept": 0, "reason": ""}
    try:
        satirlar = [s for s in yol.read_text(encoding="utf-8").splitlines() if s.strip()]
    except OSError as exc:
        log.warning("kuyruk okunamadı: %s", exc)
        return {"ok": False, "moved": 0, "kept": None,
                "reason": f"kuyruk okunamadı: {exc}"}
    kept: list[str] = []
    moved = 0
    hata = ""
    for satir in satirlar:
        try:
            kayit = json.loads(satir)
            rec = kayit.get("rec") or {}
            conn = _connection(db_path)
            try:
                _insert(conn, rec)
            finally:
                conn.close()
            moved += 1
        except (ValueError, sqlite3.Error, OSError, AttributeError) as exc:
            kept.append(satir)
            hata = f"{type(exc).__name__}: {exc}"
    if kept:
        try:
            gecici = yol.with_suffix(yol.suffix + ".tmp")
            gecici.write_text("\n".join(kept) + "\n", encoding="utf-8")
            gecici.replace(yol)
        except OSError as exc:
            log.warning("kuyruk temizlenemedi: %s", exc)
            return {"ok": False, "moved": moved, "kept": len(kept),
                    "reason": f"kuyruk temizlenemedi: {exc}"}
        log.warning("kuyrukta %d kayıt aktarılamadı (%s)", len(kept), hata)
    else:
        try:
            yol.unlink(missing_ok=True)
        except OSError as exc:
            log.warning("boş kuyruk silinemedi: %s", exc)
    return {"ok": not kept, "moved": moved, "kept": len(kept), "reason": hata}


def query(*, limit: int = 200, symbol: str | None = None,
          status: str | None = None, db_path: Any = None) -> dict[str, Any]:
    """SQL sorgusu — işlem geçmişi buradan okunur (JSON'a düşülmez)."""
    kosul, params = [], []
    if symbol:
        kosul.append("symbol = ?")
        params.append(str(symbol))
    if status:
        kosul.append("status = ?")
        params.append(str(status))
    sql = f"SELECT * FROM {TABLE}"
    if kosul:
        sql += " WHERE " + " AND ".join(kosul)
    sql += " ORDER BY COALESCE(closed_at, filled_at, created_at) DESC LIMIT ?"
    params.append(int(limit))
    try:
        conn = _connection(db_path)
        try:
            rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
        finally:
            conn.close()
    except (sqlite3.Error, OSError) as exc:
        return {"ok": False, "rows": [], "reason": f"SQL okunamadı: {exc}"}
    return {"ok": True, "rows": rows, "reason": ""}


def snapshot(*, db_path: Any = None) -> dict[str, Any]:
    """SQL'den Kar/Zarar anlık görüntüsü (komisyon çift sayılmaz)."""
    try:
        conn = _connection(db_path)
        try:
            row = conn.execute(
                f"SELECT COUNT(*) AS c, SUM(realized_pnl) AS r, SUM(fee) AS f, "
                f"MAX(closed_at) AS a FROM {TABLE} WHERE status = 'closed'"
            ).fetchone()
        finally:
            conn.close()
    except (sqlite3.Error, OSError) as exc:
        return {"ok": False, "trade_count": None, "realized": None,
                "fees": None, "as_of": None, "source": "sql",
                "reason": f"SQL erişilemedi: {exc}"}
    return {
        "ok": True,
        "trade_count": int(row["c"] or 0),
        "realized": round(float(row["r"] or 0.0), 4),
        "fees": round(float(row["f"] or 0.0), 4),
        "as_of": row["a"],
        "source": "sql",
        "reason": "",
    }


def hash_set(*, db_path: Any = None) -> set[str]:
    """SQL'deki kapanış hash'leri — iki kaynağın ayrıştığı işlemleri bulmak için."""
    try:
        conn = _connection(db_path)
        try:
            rows = conn.execute(
                f"SELECT source_hash FROM {TABLE} WHERE status = 'closed'"
            ).fetchall()
        finally:
            conn.close()
    except (sqlite3.Error, OSError):
        return set()
    return {str(r["source_hash"]) for r in rows}


def pending_count(*, pending_path: Any = None) -> int:
    yol = _pending_path(pending_path)
    try:
        return sum(1 for s in yol.read_text(encoding="utf-8").splitlines() if s.strip())
    except OSError:
        return 0

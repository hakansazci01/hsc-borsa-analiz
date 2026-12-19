"""TEK Kar/Zarar KAYNAĞI — bütün Kar/Zarar sayıları buradan gelir (P0-13 + P0-14).

Okuma sırası:
1. **SQL** (``trades`` tablosu, ``ui.trade_repo``) — tek sorgu yolu.
2. SQL'de hiç kapanış yoksa ama JSON defterde kayıt varsa: JSON okunur ve
   ``source="json_fallback"`` olarak **AÇIKÇA** işaretlenir (sessiz geçiş yok).
3. Kaynak okunamazsa sayı ÜRETİLMEZ: ``veri="yok"``, sayısal alanlar ``None``.

JSON defter (``users/tr_daily_state.json`` + arşiv ``tr_scalper_state.json``)
SİLİNMEZ; arşiv/yedek olarak kalır. Tek okuma yolu SQL'dir; JSON yalnız
fallback ve ayrışma karşılaştırması için okunur.

Tek şema: ``realized, unrealized, fees, equity, open_positions, trade_count,
as_of, source``.

Kurallar:
* ``realized`` komisyon düşülmüş NET tutardır; ``fees`` yalnız RAPORLANIR,
  realized'dan ikinci kez düşülmez (çift sayım yok).
* ``unrealized`` güncel fiyat ister; fiyatı olmayan sembol varsa ``None``.
* ``equity`` bakiye ister; verilmezse ``None``.
* Açık pozisyonlar JSON state'ten okunur (``detail.positions_source`` = "json").
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Mapping

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "users" / "tr_daily_state.json"
#: Arşiv defteri: eski koşunun kapanmış işlemleri BURADA kalır (silinmez).
#: Yalnız varsayılan okuma yolunda birleştirilir; `state_path` verilirse okunmaz.
LEGACY = ROOT / "users" / "tr_scalper_state.json"
SOURCE = "users/tr_daily_state.json (+ arşiv users/tr_scalper_state.json)"
SOURCE_SQL = "sql"
SOURCE_JSON_FALLBACK = "json_fallback"

#: Tek şema — iki taraf da yalnız bu alanları okur.
FIELDS: tuple[str, ...] = (
    "realized", "unrealized", "fees", "equity",
    "open_positions", "trade_count", "as_of", "source",
)


def _num(value: Any) -> float | None:
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    if f != f or f in (float("inf"), float("-inf")):
        return None
    return f


def _veri_yok(reason: str, source: str = SOURCE) -> dict[str, Any]:
    """Kaynak okunamadı: hiçbir sayı yok, yalnız neden var."""
    snap: dict[str, Any] = {f: None for f in FIELDS}
    snap.update({
        "ok": False,
        "veri": "yok",
        "reason": reason,
        "source": source,
        "as_of": None,
        "divergence": {},
        "detail": {},
    })
    return snap


def _oku(state_path: str | Path | None) -> tuple[dict[str, Any] | None, str, Path]:
    yol = Path(state_path) if state_path is not None else STATE
    try:
        raw = yol.read_text(encoding="utf-8")
    except OSError as exc:
        return None, f"{yol} okunamadı: {type(exc).__name__}: {exc}", yol
    try:
        data = json.loads(raw)
    except ValueError as exc:
        return None, f"{yol} geçerli JSON değil: {exc}", yol
    if not isinstance(data, dict):
        return None, f"{yol} beklenen nesne (dict) değil", yol
    return data, "", yol


def _json_rows(state_path: str | Path | None) -> tuple[list[Mapping[str, Any]], str, Path]:
    """JSON defter satırları (aktif + varsayılan modda arşiv, çift kayıt yok)."""
    data, hata, yol = _oku(state_path)
    if data is None:
        return [], hata, yol
    hist = data.get("history")
    rows = [r for r in hist if isinstance(r, Mapping)] if isinstance(hist, list) else []
    if state_path is None:
        arsiv, _arsiv_hata, _arsiv_yol = _oku(LEGACY)
        if arsiv is not None:
            eski = arsiv.get("history")
            if isinstance(eski, list):
                gorulen = {f"{r.get('symbol')}|{r.get('exit_time')}|{r.get('entry')}"
                           for r in rows}
                for r in eski:
                    if not isinstance(r, Mapping):
                        continue
                    anahtar = f"{r.get('symbol')}|{r.get('exit_time')}|{r.get('entry')}"
                    if anahtar in gorulen:
                        continue
                    gorulen.add(anahtar)
                    rows.append(r)
    return rows, hata, yol


def _json_close_rec(row: Mapping[str, Any]) -> dict[str, Any]:
    """JSON kapanışı → SQL kapanış kaydı (ayrışma karşılaştırması için)."""
    return {
        "client_order_id": str(row.get("client_order_id") or "") or None,
        "venue": str(row.get("venue") or "BINANCE_TR"),
        "symbol": str(row.get("symbol") or ""),
        "side": "SELL",
        "qty": _num(row.get("qty")),
        "price": _num(row.get("entry")),
        "fee": _num(row.get("fee")),
        "fee_currency": "TRY",
        "filled_at": None,
        "closed_at": row.get("exit_time"),
        "realized_pnl": _num(row.get("net_pnl")),
        "status": "closed",
        "engine": str(row.get("engine") or "tr_scalper"),
        "mode": str(row.get("mode") or "paper"),
    }


def _sql_snapshot(db_path: Any) -> dict[str, Any] | None:
    try:
        from ui import trade_repo
    except Exception:  # repo yoksa SQL yolu yok — sessizce değil, raporda
        return {"ok": False, "trade_count": None, "realized": None,
                "fees": None, "as_of": None, "source": "sql",
                "reason": "ui.trade_repo yüklenemedi"}
    return trade_repo.snapshot(db_path=db_path)


def _divergence(rows: list[Mapping[str, Any]], sql: dict[str, Any],
                json_snap: dict[str, Any], db_path: Any) -> dict[str, Any]:
    """İki kaynağın ayrıştığı nokta — işlem bazında, uydurma yok."""
    try:
        from ui import trade_repo
    except Exception:
        return {}
    sql_hashes = trade_repo.hash_set(db_path=db_path) if sql.get("ok") else set()
    json_hashes = {trade_repo.trade_hash(_json_close_rec(r)): r for r in rows}
    only_json = sorted(set(json_hashes) - sql_hashes)
    only_sql = sorted(sql_hashes - set(json_hashes))
    return {
        "json": json_snap,
        "sql": {k: sql.get(k) for k in ("realized", "fees", "trade_count", "as_of")},
        "realized_diff": (None if sql.get("realized") is None
                          else round(json_snap["realized"] - sql["realized"], 4)),
        "fees_diff": (None if sql.get("fees") is None
                      else round(json_snap["fees"] - sql["fees"], 4)),
        "count_diff": (None if sql.get("trade_count") is None
                       else json_snap["trade_count"] - sql["trade_count"]),
        "only_in_json": len(only_json),
        "only_in_sql": len(only_sql),
        "only_in_json_symbols": sorted({str(json_hashes[h].get("symbol") or "")
                                        for h in only_json})[:10],
        "only_in_sql_symbols": [],
        "note": "JSON defter arşivdir; sayı SQL'den gelir. Fark varsa aktarım eksiktir.",
    }


def _as_of(rows: list[Mapping[str, Any]], yol: Path) -> str | None:
    zamanlar = [str(r.get("exit_time")) for r in rows if r.get("exit_time")]
    if zamanlar:
        return max(zamanlar)
    try:
        return time.strftime("%Y-%m-%d %H:%M:%S",
                             time.localtime(yol.stat().st_mtime))
    except OSError:
        return None


def pnl_snapshot(
    *,
    state_path: str | Path | None = None,
    prices: Mapping[str, Any] | None = None,
    balance: Any = None,
    db_path: Any = None,
    pending_path: Any = None,
) -> dict[str, Any]:
    """Tek doğru Kar/Zarar anlık görüntüsü: SQL önce, yoksa açıkça JSON fallback.

    Args:
        state_path: Alternatif JSON defter yolu (verilirse SQL okunmaz —
            testlerin deterministik verisi için).
        prices: Sembol -> güncel fiyat (açık pozisyon varsa zorunlu).
        balance: Kullanılabilir nakit (₺); yoksa ``equity`` ``None``.
        db_path: Alternatif SQLite dosyası (testler geçici DB verir).
        pending_path: Alternatif kuyruk dosyası.

    Returns:
        ``ok, veri, reason, divergence, detail`` + tek şema alanları.
    """
    rows, json_hata, yol = _json_rows(state_path)

    # --- JSON sayıları (fallback + ayrışma karşılaştırması)
    netler = [_num(r.get("net_pnl")) for r in rows]
    ucretler = [_num(r.get("fee")) for r in rows]
    json_snap = {
        "realized": round(sum(n for n in netler if n is not None), 4),
        "fees": round(sum(f for f in ucretler if f is not None), 4),
        "trade_count": len(rows),
        "as_of": _as_of(rows, yol),
    }

    sql = None if state_path is not None else _sql_snapshot(db_path)

    eksikler: list[str] = []
    divergence: dict[str, Any] = {}
    if sql is not None and sql.get("ok") and (sql.get("trade_count") or 0) > 0:
        realized = sql["realized"]
        fees = sql["fees"]
        trade_count = sql["trade_count"]
        as_of = sql["as_of"]
        source = SOURCE_SQL
        divergence = _divergence(rows, sql, json_snap, db_path)
        if divergence.get("realized_diff") or divergence.get("count_diff"):
            eksikler.append(
                "SQL ve JSON ayrışıyor: realized farkı "
                f"{divergence['realized_diff']}, işlem farkı {divergence['count_diff']}")
    elif sql is not None and not sql.get("ok"):
        if rows:
            realized, fees, trade_count, as_of = (
                json_snap["realized"], json_snap["fees"],
                json_snap["trade_count"], json_snap["as_of"])
            source = SOURCE_JSON_FALLBACK
            eksikler.append(f"SQL okunamadı ({sql.get('reason')}) — JSON arşivi")
        else:
            return _veri_yok(f"SQL okunamadı: {sql.get('reason')}",
                             source=SOURCE_SQL)
    elif rows:
        # SQL var ama boş; JSON'da kayıt var → AÇIK fallback işareti.
        # `state_path` verilmişse (SQL okunmadı) kaynak JSON defterdir.
        realized, fees, trade_count, as_of = (
            json_snap["realized"], json_snap["fees"],
            json_snap["trade_count"], json_snap["as_of"])
        source = SOURCE if sql is None else SOURCE_JSON_FALLBACK
        eksikler.append("SQL boş — JSON arşivi kullanıldı (json_fallback)")
        if sql is not None and sql.get("ok"):
            divergence = _divergence(rows, sql, json_snap, db_path)
    else:
        if state_path is not None and json_hata:
            return _veri_yok(json_hata)
        realized, fees, trade_count = 0.0, 0.0, 0
        as_of = sql.get("as_of") if sql else None
        source = SOURCE_SQL if sql is not None else SOURCE
        if json_hata and state_path is None:
            eksikler.append(f"JSON defter okunamadı: {json_hata}")

    # --- Açık pozisyonlar (JSON state; SQL'de yalnız dolum/kapanış var)
    pozisyonlar: list[Mapping[str, Any]] = []
    data, _hata, _yol = _oku(state_path)
    if isinstance(data, dict):
        ham = data.get("positions")
        pozisyonlar = [
            p for p in (ham if isinstance(ham, list) else [])
            if isinstance(p, Mapping) and (_num(p.get("qty")) or 0.0) > 0
        ]

    unrealized: float | None
    market_value: float | None
    if not pozisyonlar:
        unrealized, market_value = 0.0, 0.0
    else:
        fiyat_yok: list[str] = []
        kz = 0.0
        deger = 0.0
        for p in pozisyonlar:
            sembol = str(p.get("symbol") or "")
            qty = _num(p.get("qty")) or 0.0
            entry = _num(p.get("entry"))
            fiyat = _num((prices or {}).get(sembol)) if isinstance(prices, Mapping) else None
            if fiyat is None:
                fiyat = _num(p.get("price"))
            if fiyat is None or entry is None:
                fiyat_yok.append(sembol or "?")
                continue
            kz += qty * (fiyat - entry)
            deger += qty * fiyat
        if fiyat_yok:
            unrealized, market_value = None, None
            eksikler.append("güncel fiyat yok: " + ", ".join(sorted(set(fiyat_yok))))
        else:
            unrealized, market_value = round(kz, 4), round(deger, 4)

    bakiye = _num(balance)
    if bakiye is None:
        equity = None
        eksikler.append("bakiye verilmedi — equity hesaplanmadı")
    elif market_value is None:
        equity = None
        eksikler.append("unrealized eksik — equity hesaplanmadı")
    else:
        equity = round(bakiye + market_value, 4)

    return {
        "ok": True,
        "veri": "var",
        "reason": "; ".join(eksikler),
        "realized": realized,
        "unrealized": unrealized,
        "fees": fees,
        "equity": equity,
        "open_positions": len(pozisyonlar),
        "trade_count": trade_count,
        "as_of": as_of,
        "source": source,
        "divergence": divergence,
        "detail": {
            "state": str(yol),
            "balance": bakiye,
            "market_value": market_value,
            "fee_realized_icinde": True,
            "positions_source": "json",
            "source_table": "trades",
            "open_symbols": [str(p.get("symbol") or "") for p in pozisyonlar],
            "net_pnl_series": [n for n in netler if n is not None],
            "durations": [_num(r.get("duration_sec")) or 0.0 for r in rows],
            "sql": ({k: sql.get(k) for k in ("ok", "realized", "fees",
                                             "trade_count", "as_of", "reason")}
                    if sql is not None else None),
            "pending": _pending(pending_path),
        },
    }


def _pending(pending_path: Any) -> int | None:
    try:
        from ui import trade_repo

        return trade_repo.pending_count(pending_path=pending_path)
    except Exception:
        return None

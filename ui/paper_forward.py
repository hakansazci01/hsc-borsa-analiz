"""Kapı 1 — PAPER-FORWARD edge kanıtı (yerel, append-only, paper-only).

Bu modül yalnızca TAMAMLANMIŞ PAPER işlemlerinin maliyet sonrası (komisyon +
spread + kayma düşülmüş) sonuçlarını tutar ve "edge kanıtı var mı?" sorusuna
fail-closed cevap verir.

HARD RULES:
- EMİR YOK, ağ/borsa/WS çağrısı YOK, gizli değer YOK.
- ``order_gate`` / ``broker`` / gerçek üretim defterleri import edilmez.
- Import sırasında HİÇBİR dosya yazılmaz/oluşturulmaz; defter yalnızca açık
  ``record_trade()`` çağrısıyla eklenir (append-only).
- Defter yoksa / bozuksa / yetersizse GO üretilmez: ``edge_ready()["go"]``
  False döner. Bugünkü durum budur ve dürüstçe korunur.

Defter: ``users/paper_forward.jsonl`` (``auth.USERS_DIR`` üzerinden; testlerde
``LEDGER_PATH`` sabiti monkeypatch ile izole edilir).
"""

from __future__ import annotations

import json
import math
import os
import time
import uuid
from pathlib import Path
from typing import Any

from ui import auth

LEDGER_FILENAME = "paper_forward_v2.jsonl"
# ::DEV — v2: yalnızca DÜZELTİLMİŞ giriş kuralından (edge ≥ 2× maliyet)
# sonra açılan kağıt işlemler kaydedilir. v1, edge'siz açılan 129 işlemin
# %-164 net erimesini içeriyordu; onu kanıt olarak kullanmak doğru olmaz.
# Test / override kancası. ``None`` iken yol ÇAĞRI ANINDA auth.USERS_DIR'den
# çözülür; import anında sabitlenmez (canlı users/ import sırasında dokunulmaz).
LEDGER_PATH: Path | None = None

MIN_COMPLETED_TRADES = 30
MIN_NET_TOTAL = 0.0
STATUS_COMPLETED = "completed"
BASIS = "net_of_costs"
COSTS_INCLUDED = ("commission", "spread", "slippage")


def _ledger_path() -> Path:
    """Aktif defter yolu (override varsa o, yoksa kullanıcı dizini)."""
    if LEDGER_PATH is not None:
        return Path(LEDGER_PATH)
    return Path(auth.USERS_DIR) / LEDGER_FILENAME


def _finite(value: Any, field: str) -> float:
    """Sonlu sayı zorunluluğu — NaN/Inf deftere asla girmez (fail-closed)."""
    if isinstance(value, bool):
        raise ValueError(f"{field} sayısal olmalı (bool değil)")
    try:
        out = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field} sayısal olmalı") from None
    if not math.isfinite(out):
        raise ValueError(f"{field} sonlu olmalı (NaN/Inf reddedildi)")
    return out


def wilson_lower(wins: int, n: int, z: float = 1.28) -> float:
    """Kazanma oranının %90 tek yönlü Wilson ALT sınırı (NIST formülü, 0-1).

    ``ui.evidence.wilson_lower`` ile aynı formül; burada yerel tutulmasının
    nedeni paper-forward defterinin hiçbir işlem/ağ modülüne bağlı olmaması.
    """
    if n <= 0:
        return 0.0
    p = min(1.0, max(0.0, float(wins) / n))
    den = 1.0 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, min(1.0, centre - half))


def _read(path: str | Path | None = None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Defteri okur. Bozuk satır GEÇERLİ sayılmaz ve açıkça işaretlenir."""
    p = Path(path) if path is not None else _ledger_path()
    if not p.exists():
        return [], {"exists": False, "corrupt_lines": 0, "read_error": False}
    try:
        text = p.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return [], {"exists": True, "corrupt_lines": 1, "read_error": True}
    records: list[dict[str, Any]] = []
    corrupt = 0
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except (ValueError, TypeError):
            corrupt += 1
            continue
        if not isinstance(obj, dict):
            corrupt += 1
            continue
        # Yapısal olarak bozuk kayıt da bozuk sayılır — kanıt şişirilemez.
        try:
            _finite(obj.get("net_pnl_pct"), "net_pnl_pct")
            _finite(obj.get("net_pnl"), "net_pnl")
            _finite(obj.get("commission"), "commission")
        except ValueError:
            corrupt += 1
            continue
        records.append(obj)
    return records, {"exists": True, "corrupt_lines": corrupt, "read_error": False}


def record_trade(
    net_pnl_pct: float,
    net_pnl: float,
    commission: float,
    reason: str,
    symbol: str,
    at: str | None = None,
    trade_id: str | None = None,
) -> dict[str, Any]:
    """Tamamlanmış bir PAPER işlemini deftere EKLE (append-only).

    ``net_pnl_pct`` / ``net_pnl`` değerleri KOMİSYON + SPREAD + KAYMA
    DÜŞÜLMÜŞ net sonuçlar olmalıdır; ``commission`` yalnızca raporlama için
    ayrıca saklanır (çift düşüm yok). ``trade_id`` verilirse tekrar eden
    kayıtlar ignore edilir (idempotency).
    """
    pct = _finite(net_pnl_pct, "net_pnl_pct")
    amt = _finite(net_pnl, "net_pnl")
    com = _finite(commission, "commission")
    if com < 0:
        raise ValueError("commission negatif olamaz (maliyet gizlenemez)")

    existing, _ = _read()
    tid = str(trade_id) if trade_id else uuid.uuid4().hex[:16]
    for entry in existing:
        if str(entry.get("trade_id")) == tid:
            duplicate = dict(entry)
            duplicate["duplicate"] = True
            return duplicate

    record: dict[str, Any] = {
        "trade_id": tid,
        "at": at or time.strftime("%Y-%m-%dT%H:%M:%S"),
        "status": STATUS_COMPLETED,
        "symbol": str(symbol).upper(),
        "reason": str(reason),
        "net_pnl_pct": pct,
        "net_pnl": amt,
        "commission": com,
        "basis": BASIS,
        "costs_included": list(COSTS_INCLUDED),
    }
    # G4 — hash-zinciri: önceki kaydın entry_hash'i prev_hash olur.
    try:
        from ui import ledger_chain
        existing2, _ = _read()
        prev = ledger_chain.son_hash(existing2)
        record = ledger_chain.zincir_ekle(record, prev)
    except Exception:
        pass
    p = _ledger_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False, allow_nan=False) + "\n")
        fh.flush()
        os.fsync(fh.fileno())
    return record


def stats(path: str | Path | None = None) -> dict[str, Any]:
    """Defter istatistikleri — HEPSİ maliyet sonrası (net) değerlerden.

    max_drawdown / max_drawdown_pct pozitif büyüklük olarak verilir.
    """
    records, meta = _read(path)
    completed = [r for r in records if str(r.get("status")) == STATUS_COMPLETED]
    n = len(completed)
    pnls = [float(r["net_pnl"]) for r in completed]
    pcts = [float(r["net_pnl_pct"]) for r in completed]
    commissions = [float(r["commission"]) for r in completed]

    net_total = float(sum(pnls))
    expectancy = float(sum(pcts) / n) if n else 0.0
    wins = sum(1 for x in pcts if x > 0)
    losses = n - wins
    wilson = wilson_lower(wins, n)

    def _max_dd(series: list[float]) -> float:
        equity = peak = worst = 0.0
        for x in series:
            equity += x
            peak = max(peak, equity)
            worst = max(worst, peak - equity)
        return worst

    streak = longest = 0
    for x in pcts:
        if x <= 0:  # zarar veya sıfır → kazanma serisi kesilir
            streak += 1
            longest = max(longest, streak)
        else:
            streak = 0

    return {
        "completed_trades": n,
        "trades": n,
        "n": n,
        "net_total": round(net_total, 6),
        "net_total_pnl": round(net_total, 6),
        "net_total_pct": round(float(sum(pcts)), 6),
        "net_expectancy": round(expectancy, 6),
        "net_expectancy_pct": round(expectancy, 6),
        "wins": wins,
        "losses": losses,
        "win_rate_pct": round(100.0 * wins / n, 4) if n else 0.0,
        "win_rate": (wins / n) if n else 0.0,
        "wilson_lower_pct": round(100.0 * wilson, 4),
        "wilson_lower": round(wilson, 6),
        "commissions": round(float(sum(commissions)), 6),
        "commission_total": round(float(sum(commissions)), 6),
        "max_drawdown": round(_max_dd(pnls), 6),
        "max_drawdown_pct": round(_max_dd(pcts), 6),
        "longest_loss_streak": longest,
        "basis": BASIS,
        "ledger_exists": bool(meta["exists"]),
        "corrupt_lines": int(meta["corrupt_lines"]),
        "valid": bool(meta["exists"] and not meta["corrupt_lines"] and not meta["read_error"]),
    }


def edge_ready(path: str | Path | None = None) -> dict[str, Any]:
    """Kapı 1 kararı. GO yalnızca ≥30 net-pozitif paper işlem varsa mümkün.

    Eksik/bozuk defter, yetersiz örneklem veya net ≤ 0 → ``go=False`` ve
    makine tarafından okunabilir ``reason_codes`` döner. Backtest DSR/PBO
    burada KULLANILMAZ; bu yalnızca paper tarafının kanıtıdır.
    """
    _records, meta = _read(path)
    s = stats(path)
    codes: list[str] = []
    reasons: list[str] = []

    if not meta["exists"]:
        codes.append("paper_ledger_missing")
        reasons.append("paper-forward defteri yok — hiç kanıt üretilmedi")
    elif meta["read_error"] or meta["corrupt_lines"]:
        codes.append("paper_ledger_corrupt")
        reasons.append(
            f"paper-forward defteri bozuk ({meta['corrupt_lines']} geçersiz satır)"
        )
    else:
        if s["completed_trades"] < MIN_COMPLETED_TRADES:
            codes.append("paper_trades_lt_30")
            reasons.append(
                f"tamamlanmış paper işlem {s['completed_trades']} < {MIN_COMPLETED_TRADES}"
            )
        if not (s["net_total"] > MIN_NET_TOTAL):
            codes.append("paper_net_nonpositive")
            reasons.append(
                f"net paper kar {s['net_total']:+.6f} ≤ 0 (komisyon+spread+kayma sonrası)"
            )

    return {
        "go": not codes,
        "reason_codes": codes,
        "reasons": reasons,
        "stats": s,
        "thresholds": {
            "min_completed_trades": MIN_COMPLETED_TRADES,
            "min_net_total": MIN_NET_TOTAL,
        },
        "basis": BASIS,
        "ledger": str(Path(path) if path is not None else _ledger_path()),
        "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }

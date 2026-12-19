"""
Kapı 8 — GÜN SONU ÖLÇÜMÜ (nakit + açık pozisyon güncel değeri = öz sermaye).

Kural: ölçüm "bakiye" ile yapılmaz. Bakiyede görünmeyen açık zarar "yok"
sayılmaz. Fiyat gelmezse pozisyon SIFIRLANMAZ: son bilinen giriş fiyatıyla
değerlenir ve ``valuation_unavailable`` bayrağı açılır (sessiz sıfır YOK).

HARD RULES: emir YOK, ağ çağrısı YOK, secret YOK. Fiyatlar çağrıcıdır verir;
bu modül hiçbir yere bağlanmaz, yalnızca saf hesap + yerel metin üretir.
"""

from __future__ import annotations

import json
import math
import threading
import time
from collections.abc import Iterable, Mapping
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

REDACTED_NOTE = "fiyat alınamadı — son bilinen giriş fiyatı kullanıldı"


def _number(value: Any) -> float | None:
    """Sayıya çevir; None/boş/NaN/inf -> None (uydurma sıfır YOK)."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, str) and not value.strip():
        return None
    try:
        out = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return out if math.isfinite(out) else None


def _amount(value: Any) -> float:
    number = _number(value)
    return number if number is not None else 0.0


def _first(mapping: Mapping[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in mapping and mapping[key] not in (None, ""):
            return mapping[key]
    return None


def _price_from(prices: Any, symbol: str) -> float | None:
    """`prices` eşlemesinden sembolün güncel fiyatını al (büyük/küçük duyarsız).

    Desteklenen biçimler::

        {"BTC_TRY": 100.0}
        {"BTC_TRY": {"price": 100.0}}
        {"BTC_TRY": {"last": 100.0}}
    """
    if isinstance(prices, Mapping):
        raw = prices.get(symbol)
        if raw is None:
            target = str(symbol).strip().upper()
            for key, value in prices.items():
                if str(key).strip().upper() == target:
                    raw = value
                    break
    else:
        raw = None
    if isinstance(raw, Mapping):
        raw = _first(raw, "price", "mark", "last", "px", "close", "fiyat")
    price = _number(raw)
    # Sıfır/negatif fiyat geçerli piyasa fiyatı değildir; eksik sayılır.
    return price if price is not None and price > 0 else None


def _position_fields(position: Any) -> tuple[str, float, float | None]:
    """(sembol, adet, giriş fiyatı) — eksik alanlar None/0 olarak döner."""
    if not isinstance(position, Mapping):
        return "—", 0.0, None
    symbol = str(_first(position, "symbol", "sembol", "coin") or "—")
    qty = _amount(_first(position, "qty", "adet", "quantity", "amount"))
    entry = _number(_first(position, "avg_entry", "entry_price", "entry",
                           "alis_fiyati", "cost_basis", "-cost"))
    return symbol, max(0.0, qty), entry


def _trade_net_pnl(trade: Any) -> float:
    """Tek işlemin KOMİSYON DAHİL net Kar/Zarar'i.

    trades.csv'de ``net_kar_zarar`` zaten komisyon sonrasıdır; varsa doğrudan
    kullanılır (çift düşüm olmaz). Yoksa brüt Kar/Zarar - komisyon hesaplanır.
    """
    if not isinstance(trade, Mapping):
        return 0.0
    net = _number(_first(trade, "net_kar_zarar", "net_pnl", "net",
                         "net_profit", "net_kar"))
    if net is not None:
        return net
    gross = _number(_first(trade, "gross_pnl", "pnl", "profit", "kar", "kâr"))
    if gross is None:
        return 0.0
    commission = sum(
        _amount(trade.get(key))
        for key in ("commission", "komisyon", "fee", "fees",
                    "buy_commission", "sell_commission")
    )
    return gross - commission


def max_drawdown(values: Iterable[Any]) -> float:
    """Zirveden dibe mutlak (TL) maksimum düşüş — daima >= 0."""
    peak = -math.inf
    worst = 0.0
    seen = False
    for value in values:
        number = _number(value)
        if number is None:
            continue
        seen = True
        peak = max(peak, number)
        worst = max(worst, peak - number)
    return round(worst, 4) if seen else 0.0


def daily_equity(
    balance: Any,
    positions: Iterable[Any],
    prices: Any,
    trades: Iterable[Any],
    *,
    equity_curve: Iterable[Any] | None = None,
) -> dict[str, Any]:
    """Gün sonu öz sermaye ve net Kar/Zarar hesabı — tamamen yerel, ağsız.

    Args:
        balance: Güncel nakit / kullanılabilir bakiye.
        positions: Açık pozisyonlar (qty, entry/symbol alanlı sözlükler).
        prices: Sembol -> güncel fiyat eşlemesi (çağrıcıdan gelir).
        trades: Kapanmış işlemler (komisyon dahil net Kar/Zarar alanlı sözlükler).
        equity_curve: Verilirse maksimum düşüş bu seriden hesaplanır; verilmezse
            işlem sırası + açık pozisyon değerlemesinden türetilir.

    Returns:
        cash, market_value, equity, unrealized_pnl, realized_net_pnl,
        total_net_pnl, max_drawdown, max_drawdown_pct, open_position_count,
        valuation_unavailable, unvalued_symbols, missing_cost_basis.
    """
    cash = _amount(balance)
    market_value = 0.0
    unrealized = 0.0
    realized = 0.0
    unvalued: list[str] = []
    missing_basis: list[str] = []
    open_count = 0

    for position in positions or []:
        symbol, qty, entry = _position_fields(position)
        if not isinstance(position, Mapping):
            continue
        open_count += 1
        mark = _price_from(prices, symbol)
        if mark is None:
            if entry is None or entry <= 0:
                # Ne fiyat ne maliyet bazı: değer uydurmak yerine AÇIKÇA işaretle.
                unvalued.append(symbol)
                missing_basis.append(symbol)
                continue
            mark = entry  # son bilinen giriş fiyatı — SIFIR değil
            unvalued.append(symbol)
        market_value += qty * mark
        if entry is None or entry <= 0:
            missing_basis.append(symbol)
        else:
            unrealized += qty * (mark - entry)

    for trade in trades or []:
        realized += _trade_net_pnl(trade)

    equity = cash + market_value
    total = realized + unrealized
    starting_cash = cash - realized

    if equity_curve is not None:
        curve = list(equity_curve)
    else:
        curve = [starting_cash]
        running = starting_cash
        for trade in trades or []:
            running += _trade_net_pnl(trade)
            curve.append(running)
        curve.append(equity)  # açık pozisyon Kar/Zarar'i de eğriye girer (gizlenmez)

    drawdown = max_drawdown(curve)
    peak = max((_number(v) or 0.0) for v in curve) if curve else 0.0

    return {
        "cash": round(cash, 4),
        "market_value": round(market_value, 4),
        "equity": round(equity, 4),
        "starting_cash": round(starting_cash, 4),
        "unrealized_pnl": round(unrealized, 4),
        "realized_net_pnl": round(realized, 4),
        "total_net_pnl": round(total, 4),
        "max_drawdown": drawdown,
        "max_drawdown_pct": round(drawdown / peak * 100, 4) if peak > 0 else 0.0,
        "open_position_count": open_count,
        "valuation_unavailable": bool(unvalued or missing_basis),
        "unvalued_symbols": sorted(set(unvalued)),
        "missing_cost_basis": sorted(set(missing_basis)),
        "valuation_note": REDACTED_NOTE if unvalued else "",
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }


def report(data: Mapping[str, Any]) -> str:
    """Yerel Markdown/önzet özet — dışa gönderilmez, bildirim değildir."""
    d = dict(data)
    lines = [
        "### Gün sonu öz sermaye (Kapı 8)",
        "",
        "| Ölçü | Değer |",
        "|---|---|",
        f"| Nakit | {d.get('cash', 0):,.2f} ₺ |",
        f"| Açık pozisyon güncel değeri | {d.get('market_value', 0):,.2f} ₺ |",
        f"| **Öz sermaye (nakit + açık değer)** | **{d.get('equity', 0):,.2f} ₺** |",
        f"| Gerçekleşmemiş Kar/Zarar | {d.get('unrealized_pnl', 0):+,.2f} ₺ |",
        f"| Gerçekleşmiş net Kar/Zarar (komisyon dahil) | {d.get('realized_net_pnl', 0):+,.2f} ₺ |",
        f"| Toplam net Kar/Zarar | {d.get('total_net_pnl', 0):+,.2f} ₺ |",
        f"| Maksimum düşüş | {d.get('max_drawdown', 0):,.2f} ₺ (%{d.get('max_drawdown_pct', 0):.2f}) |",
        f"| Açık pozisyon sayısı | {d.get('open_position_count', 0)} |",
    ]
    # F2.3 — günlük rapor ek ölçüleri (yoksa eski çağrıcılar etkilenmez).
    if "total_commission" in d:
        lines.append(f"| Toplam komisyon | {d.get('total_commission', 0):,.2f} ₺ |")
    if "completed_cycles" in d:
        lines.append(f"| Tamamlanan çevrim | {d.get('completed_cycles', 0)} |")
    if "reject_count" in d:
        lines.append(f"| Ret sayısı | {d.get('reject_count', 0)} |")
    if "halt_count" in d:
        lines.append(f"| HALT sayısı | {d.get('halt_count', 0)} |")
    comparison = d.get("comparison")
    if isinstance(comparison, Mapping):
        lines += ["", "### Önceki güne göre", ""]
        if not comparison.get("available"):
            lines.append(f"> {comparison.get('note', 'önceki gün raporu yok')}")
        else:
            lines += ["| Ölçü | Fark |", "|---|---|"]
            labels = (
                ("Öz sermaye", "equity"),
                ("Gerçekleşmiş net Kar/Zarar", "realized_net_pnl"),
                ("Toplam komisyon", "total_commission"),
                ("Tamamlanan çevrim", "completed_cycles"),
                ("Açık pozisyon değeri", "open_position_value"),
                ("Maksimum düşüş", "max_drawdown"),
                ("Ret sayısı", "reject_count"),
                ("HALT sayısı", "halt_count"),
            )
            deltas = comparison.get("deltas") or {}
            for label, key in labels:
                value = deltas.get(key)
                shown = f"{value:+,.2f}" if isinstance(value, (int, float)) else "—"
                lines.append(f"| {label} | {shown} |")
    if d.get("valuation_unavailable"):
        symbols = ", ".join(d.get("unvalued_symbols", []) or []) or "—"
        basis = ", ".join(d.get("missing_cost_basis", []) or []) or "—"
        lines += [
            "",
            ("> **UYARI — açık zarar gizlenmedi:** fiyat alınamayan pozisyon "
            f"({symbols}) son bilinen giriş fiyatıyla değerlendi; "
            f"maliyet bazı eksik olanlar: {basis}. Değerleme tam değildir."),
        ]
    lines.append("")
    return "\n".join(lines)


# Uyumluluk takma adı — çağrıcılar `to_markdown` da kullanabilir.
to_markdown = report


# ---------------------------------------------------------------- F2.3 günlük rapor
# Yazılan her şey YERELDİR: users/daily_equity/ altına tarihli Markdown + JSON.
# Ağ/emir/secret YOK. state_store yalnızca yazım anında (lazy) import edilir.

_DUE_LOCK = threading.Lock()


def _as_datetime(value: Any = None) -> datetime:
    """`now`/`at` için datetime üret — None/date/ISO metin kabul edilir."""
    if value is None:
        return datetime.now()
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime.combine(value, datetime.min.time())
    text = str(value).strip()
    if not text:
        return datetime.now()
    return datetime.fromisoformat(text)


def _report_day(at: Any = None) -> date:
    return _as_datetime(at).date()


def _daily_dir() -> Path:
    """Rapor dizini HER ÇAĞRIDA auth.USERS_DIR'den türetilir (test sandbox'u)."""
    from ui import auth

    return auth.USERS_DIR / "daily_equity"


def _commission_total(trades: Iterable[Any]) -> float:
    """İşlemlerde açıkça kayıtlı komisyonların toplamı (TL)."""
    total = 0.0
    for trade in trades or []:
        if not isinstance(trade, Mapping):
            continue
        total += sum(
            _amount(trade.get(key))
            for key in ("commission", "komisyon", "fee", "fees",
                        "buy_commission", "sell_commission")
        )
    return round(total, 4)


_NON_CYCLE_STATUSES = frozenset({
    "REJECTED", "REDD", "RED", "HALT", "BLOCKED", "PENDING",
    "OPEN", "CANCELLED", "VOID", "EXPIRED",
})


def _cycle_count(trades: Iterable[Any]) -> int:
    """Tamamlanmış çevrim sayısı — ret/HALT/açık/emir iptali sayılmaz."""
    count = 0
    for trade in trades or []:
        if not isinstance(trade, Mapping):
            continue
        status = str(_first(trade, "status", "durum", "event", "state") or "").strip().upper()
        if status in _NON_CYCLE_STATUSES:
            continue
        count += 1
    return count


def _event_counts(day: date, trades: Iterable[Any]) -> tuple[int, int]:
    """Ret ve HALT sayıları — YEREL kanıtlardan (işlem satırları + denetim izi)."""
    rejects = 0
    halts = 0
    for trade in trades or []:
        if not isinstance(trade, Mapping):
            continue
        status = str(_first(trade, "status", "durum", "event", "state",
                            "reason_code") or "").strip().upper()
        if "REJECT" in status or status in ("REDD", "RED"):
            rejects += 1
        if "HALT" in status:
            halts += 1

    # Birincil kaynak: merkezi append-only denetim kaydı (yerel dosya).
    try:
        from ui import auth, state_store

        path = auth.USERS_DIR / state_store.AUDIT_FILE
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except (ValueError, TypeError):
                continue  # bozuk satır uydurma değildir; atlanır
            if not isinstance(row, dict):
                continue
            stamp = str(row.get("at") or row.get("time") or "")
            if not stamp.startswith(day.isoformat()):
                continue
            event = str(row.get("event") or row.get("type") or "").upper()
            if "REJECT" in event or event in ("REDD", "RED"):
                rejects += 1
            if "HALT" in event:
                halts += 1
    except (OSError, ValueError, TypeError):
        pass  # denetim okunamazsa 0 — iş mantığı durmaz, uydurma yok
    return rejects, halts


def _pick(mapping: Mapping[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in mapping and mapping[key] not in (None, ""):
            return mapping[key]
    return None


def _number_or_none(value: Any) -> float | None:
    return _number(value)


def _load_previous(previous: Any, day: date) -> dict[str, Any] | None:
    """Önceki gün: sözlük, dosya yolu veya None -> dünün yerel JSON'u."""
    from ui import state_store

    if previous is None:
        source: Any = _daily_dir() / f"{(day - timedelta(days=1)).isoformat()}.json"
    else:
        source = previous
    if isinstance(source, Mapping):
        return dict(source)
    data = state_store.read_json(Path(source), default=None)
    return data if isinstance(data, dict) else None


def _compare(current: Mapping[str, Any], previous: Mapping[str, Any] | None) -> dict[str, Any]:
    """Önceki günle karşılaştırma — veri yoksa farklar UYDURULMAZ (None)."""
    aliases = {
        "equity": ("equity",),
        "realized_net_pnl": ("realized_net_pnl", "net_pnl"),
        "total_commission": ("total_commission", "commission", "fees"),
        "completed_cycles": ("completed_cycles", "completed_cycle_count", "cycle_count"),
        "open_position_value": ("open_position_value", "market_value"),
        "max_drawdown": ("max_drawdown",),
        "reject_count": ("reject_count", "rejects"),
        "halt_count": ("halt_count", "halts"),
    }
    if previous is None:
        return {
            "available": False,
            "previous_date": None,
            "deltas": {key: None for key in aliases},
            "note": "önceki gün raporu yok — karşılaştırma yapılamadı",
        }
    deltas: dict[str, float | None] = {}
    for key, names in aliases.items():
        now_value = _number_or_none(current.get(key))
        old_value = _number_or_none(_pick(previous, *names))
        deltas[key] = round(now_value - old_value, 4) if (
            now_value is not None and old_value is not None) else None
    return {
        "available": True,
        "previous_date": str(_pick(previous, "date", "day") or ""),
        "deltas": deltas,
        "note": "",
    }


def daily_report(
    balance: Any,
    positions: Iterable[Any],
    prices: Any,
    trades: Iterable[Any],
    *,
    at: Any = None,
    previous: Any = None,
) -> dict[str, Any]:
    """F2.3 — tarihli YEREL gün sonu raporu (Markdown + atomik JSON).

    Öz sermaye = nakit + açık pozisyon piyasa değeri. Gerçekleşmiş Kar/Zarar komisyon
    DAHİLDIR; komisyon, çevrim, ret/HALT sayıları ayrıca raporlanır. `previous`
    bir sözlük, bir JSON dosya yolu veya None olabilir (None -> dünün raporu).

    HARD RULES: emir YOK, ağ çağrısı YOK, secret YOK — yalnızca yerel dosya I/O.
    """
    from ui import state_store  # lazy: import anında dosya/state dokunulmaz

    day = _report_day(at)
    trade_list = list(trades or [])
    base = daily_equity(balance, positions, prices, trade_list)
    rejects, halts = _event_counts(day, trade_list)

    payload: dict[str, Any] = {
        "date": day.isoformat(),
        "cash": base["cash"],
        "market_value": base["market_value"],
        "equity": base["equity"],
        "open_position_value": base["market_value"],
        "unrealized_pnl": base["unrealized_pnl"],
        "realized_net_pnl": base["realized_net_pnl"],
        "total_net_pnl": base["total_net_pnl"],
        "total_commission": _commission_total(trade_list),
        "completed_cycles": _cycle_count(trade_list),
        "max_drawdown": base["max_drawdown"],
        "max_drawdown_pct": base["max_drawdown_pct"],
        "reject_count": rejects,
        "halt_count": halts,
        "open_position_count": base["open_position_count"],
        "valuation_unavailable": base["valuation_unavailable"],
        "unvalued_symbols": base["unvalued_symbols"],
        "missing_cost_basis": base["missing_cost_basis"],
        "generated_at": base["generated_at"],
    }
    payload["comparison"] = _compare(payload, _load_previous(previous, day))

    directory = _daily_dir()
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{day.isoformat()}.md").write_text(
        report(payload), encoding="utf-8")
    state_store.atomic_write_json(directory / f"{day.isoformat()}.json", payload)
    return payload


def due_daily(now: Any = None, hour: str = "23:59") -> bool:
    """Günde BİR kez, saat `hour`'dan sonra tetiklenir (kalıcı, çakışmaz).

    Aynı gün içinde ikinci çağrı False döner. Süreç yeniden başlasa da marker
    users/ altında kalır; süreç içi kilit + dosya kilidi çakışmayı engeller.
    """
    from ui import auth, state_store

    parts = str(hour).split(":")
    if len(parts) != 2:
        raise ValueError("hour 'HH:MM' biçiminde olmalı")
    try:
        target_hour, target_minute = (int(x) for x in parts)
    except ValueError as exc:
        raise ValueError("hour 'HH:MM' biçiminde olmalı") from exc

    moment = _as_datetime(now)
    today = moment.date().isoformat()
    if (moment.hour, moment.minute) < (target_hour, target_minute):
        return False

    marker = auth.USERS_DIR / "daily_equity_last.json"
    with _DUE_LOCK, state_store.locked_json(marker) as state:
        if state.get("last") == today:
            return False
        state["last"] = today
        state["at"] = moment.strftime("%Y-%m-%dT%H:%M:%S")
        state["source"] = "equity_report.due_daily"
    return True

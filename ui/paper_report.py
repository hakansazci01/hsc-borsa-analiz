"""14 günlük KAYAN paper-forward raporu — yalnızca gerçek yerel defterden.

HARD RULES:
- EMİR YOK, ağ/borsa/WS çağrısı YOK, secret YOK.
- Tek veri kaynağı ``ui.paper_forward`` defteridir; uydurma/örnek işlem YOK.
- Rejim veya kural uyumu alanı yoksa VARSAYILMAZ: fail-closed, açık gerekçe üretilir.
- Defter yoksa/bozuksa istisna YOK: sıfırlar + NO-GO döner.

Takvim günü esaslı kayan pencere: ``now`` günü dahil son ``days`` gün.
Zaman damgası okunamayan kayıtlar pencerede sayılmaz (kanıt şişirilemez).
"""

from __future__ import annotations

import math
import time
from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING, Any

from ui import paper_forward as pf

if TYPE_CHECKING:
    from collections.abc import Mapping

DEFAULT_DAYS = 14
MIN_COMPLETED_TRADES = pf.MIN_COMPLETED_TRADES
OUTLIER_PROFIT_SHARE = 0.30

_REGIME_KEYS = ("regime", "market_regime", "rejim", "piyasa_rejimi")
_ADHERENCE_KEYS = (
    "rule_adherence", "adherence", "kural_uyumu",
    "rule_adherence_pct", "adherence_pct",
)
_UNKNOWN_REGIMES = frozenset({
    "", "unknown", "none", "n/a", "na", "bilinmiyor", "yok", "-",
})


def _number(value: Any) -> float | None:
    """Sonlu sayı veya None — NaN/Inf/metin kanıt olarak kullanılmaz."""
    if value is None or isinstance(value, bool):
        return None
    try:
        out = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return out if math.isfinite(out) else None


def _as_datetime(value: Any = None) -> datetime:
    """``now`` için datetime üret — None / date / datetime / ISO metin."""
    if value is None:
        return datetime.now()
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime.combine(value, datetime.min.time())
    text = str(value).strip()
    if not text:
        return datetime.now()
    try:
        return datetime.fromisoformat(text)
    except ValueError as exc:
        raise ValueError("now bir ISO tarih/datetime olmalı") from exc


def _naive(value: datetime) -> datetime:
    """Saat dilimi bilgisini kaldır — yerel defter damgaları naive tutarlıdır."""
    return value.replace(tzinfo=None) if value.tzinfo is not None else value


def _parse_at(value: Any) -> datetime | None:
    """Defter ``at`` alanı — okunamıyorsa None (pencereye ALINMAZ)."""
    if isinstance(value, datetime):
        return _naive(value)
    if isinstance(value, date):
        return datetime.combine(value, datetime.min.time())
    if value is None:
        return None
    try:
        return _naive(datetime.fromisoformat(str(value).strip()))
    except (ValueError, TypeError):
        return None


def _regime_of(record: Mapping[str, Any]) -> str | None:
    """Kayıtta açıkça yazılı, boş/placeholder olmayan rejim değeri."""
    for key in _REGIME_KEYS:
        raw = record.get(key)
        if raw is None:
            continue
        text = str(raw).strip().lower()
        if text and text not in _UNKNOWN_REGIMES:
            return text
    return None


def _adherence_of(record: Mapping[str, Any]) -> float | None:
    """Kayıtta açıkça ölçülmüş kural uyumu — yoksa None (asla varsayılmaz)."""
    for key in _ADHERENCE_KEYS:
        value = _number(record.get(key))
        if value is not None:
            return value
    return None


def _max_drawdown(series: list[float]) -> float:
    equity = peak = worst = 0.0
    for value in series:
        equity += value
        peak = max(peak, equity)
        worst = max(worst, peak - equity)
    return worst


def _empty_bucket(day: date) -> dict[str, Any]:
    """Penceredeki bir gün — kayıt yoksa sıfırlar (uydurma değil, yokluk)."""
    return {
        "date": day.isoformat(),
        "trades": 0,
        "net_pnl": 0.0,
        "commission": 0.0,
        "wins": 0,
        "losses": 0,
    }


def report(days: int = DEFAULT_DAYS, now: Any = None) -> dict[str, Any]:
    """Gerçek paper-forward defterinden 14 günlük kayan rapor + NO-GO kararı.

    ``days`` takvim günü sayısıdır; ``now`` (None → şimdi) pencerenin son gününü
    belirler. Yalnızca ``status=completed`` ve geçerli zaman damgalı kayıtlar
    kullanılır. Karar gerekçeleri makine (``reason_codes``) ve insan
    (``reasons`` / ``failed``) için ayrı ayrı döner.
    """
    window_days = max(1, int(days))
    today = _naive(_as_datetime(now)).date()
    start = today - timedelta(days=window_days - 1)

    records, meta = pf._read()
    ledger_exists = bool(meta.get("exists"))
    corrupt_lines = int(meta.get("corrupt_lines") or 0)

    buckets = {
        start + timedelta(days=offset): _empty_bucket(start + timedelta(days=offset))
        for offset in range(window_days)
    }

    selected: list[tuple[datetime, Mapping[str, Any]]] = []
    if ledger_exists and not meta.get("read_error"):
        for record in records:
            if str(record.get("status")) != pf.STATUS_COMPLETED:
                continue
            moment = _parse_at(record.get("at"))
            if moment is None:
                continue
            if start <= moment.date() <= today:
                selected.append((moment, record))
    selected.sort(key=lambda item: (item[0], str(item[1].get("trade_id") or "")))

    pnls: list[float] = []
    pcts: list[float] = []
    commissions: list[float] = []
    regimes: set[str] = set()
    adherence: list[float] = []

    for moment, record in selected:
        net = _number(record.get("net_pnl")) or 0.0
        pct = _number(record.get("net_pnl_pct")) or 0.0
        commission = max(0.0, _number(record.get("commission")) or 0.0)
        bucket = buckets[moment.date()]
        bucket["trades"] += 1
        bucket["net_pnl"] += net
        bucket["commission"] += commission
        if net > 0:
            bucket["wins"] += 1
        else:
            bucket["losses"] += 1
        pnls.append(net)
        pcts.append(pct)
        commissions.append(commission)
        regime = _regime_of(record)
        if regime is not None:
            regimes.add(regime)
        measured = _adherence_of(record)
        if measured is not None:
            adherence.append(measured)

    for bucket in buckets.values():
        bucket["net_pnl"] = round(bucket["net_pnl"], 6)
        bucket["commission"] = round(bucket["commission"], 6)

    n = len(pnls)
    net_total = float(sum(pnls))
    commission_total = float(sum(commissions))
    wins = sum(1 for value in pnls if value > 0)
    losses = n - wins
    wilson = pf.wilson_lower(wins, n)

    gross_profit = sum(value for value in pnls if value > 0)
    best_trade = max(pnls, default=0.0)
    outlier_share = (best_trade / gross_profit) if gross_profit > 0 else 0.0

    streak = longest_streak = 0
    for value in pnls:
        if value <= 0:
            streak += 1
            longest_streak = max(longest_streak, streak)
        else:
            streak = 0

    adherence_measured = n > 0 and len(adherence) == n
    adherence_mean = (
        sum(adherence) / len(adherence)
        if adherence_measured else None
    )

    codes: list[str] = []
    failed: dict[str, str] = {}

    def _fail(code: str, detail: str) -> None:
        codes.append(code)
        failed[code] = detail

    if n < MIN_COMPLETED_TRADES:
        _fail("paper_trades_lt_30",
              f"tamamlanmış paper işlem {n} < {MIN_COMPLETED_TRADES} "
              f"({window_days} günlük kayan pencerede)")
    if not net_total > 0:
        _fail("paper_net_nonpositive",
              f"net paper kâr {net_total:+.6f} ≤ 0 (komisyon+spread+kayma sonrası)")
    if len(regimes) < 2:
        _fail("regime_coverage_insufficient",
              f"kayıtlı farklı piyasa rejimi {len(regimes)} < 2 — "
              "defterde rejim alanı yoksa kapsama VARSAYILMAZ; fail-closed")
    if outlier_share > OUTLIER_PROFIT_SHARE:
        _fail("outlier_dominated",
              f"tek işlem toplam kârın %{100 * outlier_share:.1f}'ini oluşturuyor "
              f"(>% {100 * OUTLIER_PROFIT_SHARE:.0f}) — sonuç tek pozisyona bağımlı")
    if not adherence_measured:
        _fail("rule_adherence_unmeasured",
              "kural uyumu (adherence) alanı hiçbir işlemde ölçülmemiş — "
              f"{len(adherence)}/{n} kayıtta değer var; uydurma bir uyum oranı iddia edilmez")

    verdict = {
        "go": not codes,
        "reason_codes": codes,
        "reasons": [f"{code}: {failed[code]}" for code in codes],
        "failed": failed,
    }

    return {
        "days": window_days,
        "window": {"start": start.isoformat(), "end": today.isoformat()},
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "basis": pf.BASIS,
        "ledger": str(pf._ledger_path()),
        "ledger_exists": ledger_exists,
        "corrupt_lines": corrupt_lines,
        "daily": [dict(buckets[start + timedelta(days=offset)])
                  for offset in range(window_days)],
        "totals": {
            "trades": n,
            "net_pnl": round(net_total, 6),
            "commission": round(commission_total, 6),
            "wins": wins,
            "losses": losses,
        },
        "completed_trades": n,
        "wilson_lower": wilson,
        "wilson_lower_pct": round(100.0 * wilson, 4),
        "win_rate_pct": round(100.0 * wins / n, 4) if n else 0.0,
        "max_drawdown": round(_max_drawdown(pnls), 6),
        "max_drawdown_pct": round(_max_drawdown(pcts), 6),
        "longest_loss_streak": longest_streak,
        "regimes": sorted(regimes),
        "regime_count": len(regimes),
        "rule_adherence": (round(adherence_mean, 6)
                           if adherence_mean is not None else None),
        "rule_adherence_measured": adherence_measured,
        "outlier_share_pct": round(100.0 * outlier_share, 4),
        "verdict": verdict,
    }


def to_markdown(data: Mapping[str, Any]) -> str:
    """Yerel, okunabilir Markdown raporu — dışa gönderilmez, emir üretmez."""
    d = dict(data)
    verdict = d.get("verdict") or {}
    codes = list(verdict.get("reason_codes") or [])
    failed = dict(verdict.get("failed") or {})
    window = dict(d.get("window") or {})
    totals = dict(d.get("totals") or {})
    go = bool(verdict.get("go"))

    lines = [
        f"# Paper Raporu ({d.get('days', DEFAULT_DAYS)} gün) — kayan pencere",
        "",
        (f"- Pencere: **{window.get('start', '—')} → {window.get('end', '—')}** "
        f"({d.get('days', DEFAULT_DAYS)} takvim günü)"),
        "- Kaynak: **yerel `ui.paper_forward` defteri** — gerçek kayıtlar; uydurma işlem YOK.",
        f"- Sonuç temeli: **{d.get('basis', pf.BASIS)}** (komisyon + spread + kayma düşülmüş).",
        "- Bu rapor çevrimdışıdır: ağa çıkmaz, emir göndermez, canlı adım önermez.",
        "",
        f"## Karar: {'GO' if go else 'NO-GO'}",
    ]
    if not go:
        lines += [
            "",
            ("> **Canlı işlem YOK.** Aşağıdaki gerekçelerin hiçbiri kaldırılmadığı "
            "sürece bu rapor canlı geçiş için izin vermez."),
        ]
    if codes:
        lines += ["", "### Başarısız kriterler", ""]
        for code in codes:
            lines.append(f"- `{code}` — {failed.get(code, 'gerekçe kaydedilmedi')}")
    elif go:
        lines += ["", "Tüm kriterler defter kayıtlarıyla doğrulandı; yine de emir YOK."]

    lines += [
        "",
        "## Günlük kayıtlar (kayıt olmayan günler sıfır)",
        "",
        "| Tarih | İşlem | Net Kar/Zarar | Komisyon | Kâr | Zarar |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in d.get("daily") or []:
        lines.append(
            f"| {row.get('date', '—')} | {int(row.get('trades', 0))} | "
            f"{float(row.get('net_pnl', 0.0)):+.2f} | "
            f"{float(row.get('commission', 0.0)):.2f} | "
            f"{int(row.get('wins', 0))} | {int(row.get('losses', 0))} |"
        )

    adherence = d.get("rule_adherence")
    adherence_text = (
        f"{float(adherence):.4f}"
        if d.get("rule_adherence_measured") and adherence is not None
        else "ölçülmedi"
    )
    lines += [
        "",
        "## Toplamlar ve risk ölçüleri",
        "",
        "| Ölçü | Değer |",
        "|---|---:|",
        f"| Tamamlanan işlem | {int(d.get('completed_trades', 0))} |",
        f"| Net Kar/Zarar | {float(totals.get('net_pnl', 0.0)):+.2f} |",
        f"| Toplam komisyon | {float(totals.get('commission', 0.0)):.2f} |",
        f"| Kar/Zarar | {int(totals.get('wins', 0))} / {int(totals.get('losses', 0))} |",
        f"| Kazanma oranı | %{float(d.get('win_rate_pct', 0.0)):.2f} |",
        f"| Wilson alt sınır | %{float(d.get('wilson_lower_pct', 0.0)):.2f} |",
        f"| Maksimum düşüş | {float(d.get('max_drawdown', 0.0)):.2f} |",
        f"| En uzun zarar serisi | {int(d.get('longest_loss_streak', 0))} |",
        f"| Farklı rejim | {int(d.get('regime_count', 0))} |",
        f"| Tek işlemin kâr payı | %{float(d.get('outlier_share_pct', 0.0)):.2f} |",
        f"| Kural uyumu | {adherence_text} |",
        f"| Bozuk defter satırı | {int(d.get('corrupt_lines', 0))} |",
        "",
        "Yerel kanıt raporudur; dışa gönderilmez, bildirim/emir üretmez.",
        "",
    ]
    return "\n".join(lines)

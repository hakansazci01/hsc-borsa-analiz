"""::DEV184 — GERÇEK FİYAT VERİSİYLE, GERÇEK PARA OLMADAN kağıt testi.

Kullanıcı "başlayalım" dediğinde çalıştırılacak güvenli sürümdür:
- Fiyatlar salt okunur kaynaklardan alınır.
- Her alım/satım YALNIZCA deftere simüle edilir, komisyon + kayma düşülür.
- Gerçek emir YOK, `armed` YOK, `allow_real_orders` YOK.
- Kapı kapalıysa test BAŞLAMAZ (fail-closed).

1 saatlik protokol; ölçülen şey "brüt fiyat farkı" DEĞİL,
**maliyet sonrası net tutardır**.
"""
from __future__ import annotations

import itertools
import time
from typing import Any

from ui import fee_model, order_gate
from ui import net_kar_plani as nk

DURATION_SEC = 3600.0
MAX_TRADES = 20
THRESHOLD_PCT = 0.25  # küçük eşik: 1 saatlik pencerede ölçülebilir sinyal


def safety() -> dict[str, Any]:
    """Gerçek para yolu kapalı mı? Kapalı değilse test RED."""
    gate = order_gate.status()
    safe = bool(gate.get("paper_only")) and not bool(gate.get("live_allowed"))
    return {"ok": True, "safe": safe,
            "verdict": "NO-GO" if safe else "RED — gerçek para yolu açık",
            "go": False, "live_allowed": False}


def simulate(prices: list[Any], *, cost_pct: float = 0.6,
             threshold_pct: float = THRESHOLD_PCT,
             max_trades: int = MAX_TRADES) -> dict[str, Any]:
    """Fiyat serisi üzerinde maliyet sonrası net simülasyon (salt hesap)."""
    guard = safety()
    if not guard["safe"]:
        return {"ok": True, "ran": False, "reason": guard["verdict"],
                "verdict": "NO-GO", "go": False, "live_allowed": False}
    series: list[float] = []
    for raw in prices:
        try:
            value = float(raw)
        except (TypeError, ValueError):
            continue
        if value > 0:
            series.append(value)
    if len(series) < 3:
        return {"ok": True, "ran": False, "reason": "yeterli fiyat örneği yok",
                "verdict": "NO-GO", "go": False, "live_allowed": False}

    # ::DEV188 — eşik maliyetin altında kalırsa her çevrim matematiksel
    # olarak zarar eder; test "kazanamaz" değil, "maliyeti aşar mı" ölçmeli.
    threshold = max(float(threshold_pct), float(cost_pct))
    trades: list[dict[str, Any]] = []
    position = False
    entry = 0.0
    for prev, price in itertools.pairwise(series):
        change = (price - prev) / prev * 100.0
        if not position and change <= -threshold and len(trades) < max_trades:
            position, entry = True, price
        elif position and change >= threshold:
            gross = (price - entry) / entry * 100.0
            if gross > 25.0:  # veri/kaynak hatası — işlem sayılmaz
                position = False
                continue
            net = gross - cost_pct  # gidiş-dönüş maliyeti bir kez
            trades.append({"gross_pct": round(gross, 6),
                           "cost_pct": round(cost_pct, 6),
                           "net_pct": round(net, 6),
                           "net_try_on_100": round(net, 4)})
            position = False
    net_total = sum(float(t["net_pct"]) for t in trades)
    wins = sum(1 for t in trades if t["net_pct"] > 0)
    return {"ok": True, "ran": True, "samples": len(series),
            "effective_threshold_pct": round(threshold, 6),
            "trades": len(trades), "wins": wins,
            "losses": len(trades) - wins,
            "net_pct_total": round(net_total, 6),
            "net_try_on_100": round(net_total, 4),
            "cost_pct_per_trade": round(cost_pct, 6),
            "verdict": "NO-GO", "go": False, "live_allowed": False,
            "detail": trades}


def run_live(*, duration_sec: float = DURATION_SEC,
             interval_sec: float = 30.0,
             symbols: list[str] | None = None,
             price_source: Any = None,
             max_cycles: int = 120) -> dict[str, Any]:
    """Gerçek (salt okunur) fiyatları topla, kağıt emirleri kaydet.

    Bu fonksiyon ASLA emir göndermez. Kapı kapalı değilse hiç başlamaz.
    `price_source` testlerde enjekte edilebilir; varsayılan gerçek ticker.
    """
    guard = safety()
    if not guard["safe"]:
        return {"ok": True, "ran": False, "reason": guard["verdict"],
                "verdict": "NO-GO", "go": False, "live_allowed": False}

    from pathlib import Path

    from ui import auth

    root = Path(__file__).resolve().parent.parent
    ledger = Path(auth.USERS_DIR) / "gercek_veri_paper_test.jsonl"
    report_path = root / "reports" / "GERCEK_VERI_PAPER_TEST.md"
    syms = list(symbols or ["BTC_TRY"])
    source = price_source
    if source is None:
        # ::DEV187 — alarm listesine bağlı price_map BOŞ dönerdi; gerçek
        # salt-okunur fiyat kaynağı doğrudan kullanılır.
        from ui import binance_tr_bot as bt

        def source(_user: str) -> dict[str, float]:
            out: dict[str, float] = {}
            for sym in syms:
                try:
                    value = bt.ticker_price(sym)
                    if value is not None:
                        out[sym] = float(value)
                except Exception:
                    continue
            return out
    cost = float(fee_model.from_config().get("round_trip_taker_pct", 0.0)) * 100.0
    started = time.time()
    # ::DEV191 — semboller aynı seriye karıştırılırsa BTC↔ETH geçişi
    # yapay devasa fiyat sıçraması üretir ve %69000 "kâr" yazdırır.
    samples_by: dict[str, list[float]] = {s: [] for s in syms}
    cycles = 0
    ledger.parent.mkdir(parents=True, exist_ok=True)

    while cycles < max(1, int(max_cycles)) and (time.time() - started) < duration_sec:
        try:
            prices = source("paper_test")
            for sym in syms:
                if isinstance(prices, dict):
                    raw = prices.get(sym)
                elif isinstance(prices, (list, tuple)):
                    raw = prices[0] if prices else None
                else:
                    raw = prices
                try:
                    value = float(raw)
                except (TypeError, ValueError):
                    continue
                if value > 0:
                    samples_by[sym].append(value)
        except Exception as exc:
            with ledger.open("a", encoding="utf-8") as fh:
                fh.write(auth._now() + " hata " + type(exc).__name__ + "\n")
        cycles += 1
        if cycles < max_cycles and (time.time() - started + interval_sec) < duration_sec:
            time.sleep(interval_sec)

    per_symbol = {sym: simulate(vals, cost_pct=cost)
                  for sym, vals in samples_by.items()}
    # ::DEV192 — "işlem yok" ile "sistem bozuk" ayrımı kanıtla gösterilir.
    market_stats: dict[str, dict[str, float]] = {}
    for sym, vals in samples_by.items():
        if len(vals) < 2:
            continue
        changes = [abs(b - a) / a * 100.0 for a, b in itertools.pairwise(vals)]
        market_stats[sym] = {
            "min": round(min(vals), 2), "max": round(max(vals), 2),
            "max_change_pct": round(max(changes), 4),
            "opportunities": sum(1 for c in changes if c >= cost),
        }
    ran = any(bool(r.get("ran")) for r in per_symbol.values())
    trades = sum(int(r.get("trades") or 0) for r in per_symbol.values())
    wins = sum(int(r.get("wins") or 0) for r in per_symbol.values())
    losses = sum(int(r.get("losses") or 0) for r in per_symbol.values())
    net_total = round(sum(float(r.get("net_pct_total") or 0)
                          for r in per_symbol.values()), 6)
    result = {
        "ok": True, "ran": ran,
        "samples": sum(len(v) for v in samples_by.values()),
        "effective_threshold_pct": round(cost, 6),
        "trades": trades, "wins": wins, "losses": losses,
        "net_pct_total": net_total, "net_try_on_100": round(net_total, 4),
        "cost_pct_per_trade": round(cost, 6),
        "per_symbol": {sym: {k: r.get(k) for k in
                             ("ran", "samples", "trades", "wins",
                              "losses", "net_pct_total")}
                       for sym, r in per_symbol.items()},
        "market_stats": market_stats,
        "detail": [dict(t, symbol=sym) for sym, r in per_symbol.items()
                   for t in (r.get("detail") or [])],
        "verdict": "NO-GO", "go": False, "live_allowed": False,
    }
    result.update({"cycles": cycles, "symbols": syms,
                   "duration_sec": duration_sec, "ledger": str(ledger)})
    with ledger.open("a", encoding="utf-8") as fh:
        fh.write(auth._now() + " SONUC " + str({
            "cycles": cycles, "samples": result.get("samples"),
            "trades": trades, "net_pct": net_total,
            "per_symbol": result["per_symbol"]}) + "\n")

    report_path.parent.mkdir(parents=True, exist_ok=True)
    if result.get("ran"):
        text = [
            "# GERÇEK FİYAT / KAĞIT EMİR TESTİ",
            "",
            (f" Süre: {duration_sec:.0f} saniye · döngü: {cycles} · "
            f"fiyat örneği: {result['samples']}"),
            "",
            (f"- Simüle işlem: {result['trades']} · kazanç: {result['wins']} · "
            f"kayıp: {result['losses']}"),
            f"- Her işlemde maliyet: %{cost:.3f}",
            (f"- Maliyet sonrası net: **%{result['net_pct_total']:.4f}** "
            f"(₺100 üzerinden ₺{result['net_try_on_100']:.4f})"),
            "- Sembol bazında:",
        ]
        for sym, row in result.get("per_symbol", {}).items():
            text.append(f"  - {sym}: örnek {row.get('samples')} · "
                        f"işlem {row.get('trades')} · net %{row.get('net_pct_total')}")
        for sym, row in result.get("market_stats", {}).items():
            text.append(f"  - {sym} fiyat aralığı {row['min']}–{row['max']} · "
                        f"en büyük 30 sn hareket %{row['max_change_pct']:.3f} · "
                        f"maliyeti aşan fırsat {int(row['opportunities'])}")
        if not result.get("trades"):
            text.append(
                "- Bu saat boyunca fiyat, %0,6'lık maliyeti karşılayacak kadar "
                "hareket etmedi; sistem işlem açmadı. Bu zarar değil, fırsat "
                "bulunmadığı anlamına gelir. Kuralı maliyetin altına çekmek "
                "garantili zarar verir; bu yüzden eşik düşürülmez."
            )
        text.extend([
            "- Bu rakamlar gerçek parayla elde edilmedi; gerçek emir gönderilmedi.",
            "- Semboller ayrı ayrı değerlendirilir; farklı fiyatlar karıştırılmaz.",
            "- Karar: **NO-GO** — gerçek para yolu kapalı.",
            "",
        ])
    else:
        text = ["# GERÇEK FİYAT / KAĞIT EMİR TESTİ", "",
                f"Test başlatılamadı: {result.get('reason', 'kanıt yok')}",
                "", "- Gerçek emir gönderilmedi. Karar: **NO-GO**.", ""]
    report_path.write_text("\n".join(text), encoding="utf-8")
    result["report"] = str(report_path)
    return result


def protocol() -> dict[str, Any]:
    """1 saatlik güvenli testin adımları (sade Türkçe)."""
    cost = fee_model.from_config()
    return {
        "ok": True,
        "sure": "1 saat",
        "adimlar": [
            "Gerçek fiyatlar salt okunur kaynaktan 30 saniyede bir okunur.",
            "Alım/satım yalnızca deftere simüle edilir; gerçek emir çıkmaz.",
            f"Her çevrimde gidiş-dönüş maliyeti %{cost['round_trip_taker_pct']*100:.3f} düşülür.",
            "Her işlemin brütü, maliyeti ve neti ayrı kaydedilir.",
            "Sonunda net toplam, kazanma oranı ve kanıt durumu raporlanır.",
            "Net sıfır veya negatifse sistem işlem önermez (NO-GO korunur).",
        ],
        "guvenlik": safety(),
        "plan_ornegi": nk.plan(100, 110, win_rate=0.5, avg_win_pct=0.4,
                               avg_loss_pct=0.3,
                               round_trip_cost_pct=cost["round_trip_taker_pct"]*100,
                               min_sample=1),
        "verdict": "NO-GO", "go": False, "live_allowed": False,
    }

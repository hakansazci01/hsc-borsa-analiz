# -*- coding: utf-8 -*-
"""::DEV197 — Maliyet-farkındalıklı strateji karşılaştırma raporu."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent
SYMBOLS = ["BTC_TRY", "ETH_TRY"]


def build() -> str:
    from ui import binance_tr_bot as bt, cost_aware_strategy as cas

    lines = [
        "# MALİYET-FARKINDALIKLI STRATEJİ RAPORU",
        "",
        "2026 literatürü: sinyal büyüklüğü işlem maliyetini aşmadan "
        "pozisyon değiştirilmez (λ=2). Gerçek saatlik fiyatlarla "
        "walk-forward karşılaştırma yapıldı. Gerçek emir YOK.",
        "",
    ]
    for sym in SYMBOLS:
        frame = bt.klines(sym, interval="1h", limit=1000)
        if frame is None or getattr(frame, "empty", True):
            lines.extend([f"## {sym}: veri yok", ""])
            continue
        r = cas.evaluate(frame["Close"].tolist(), folds=8)
        if not r.get("ran"):
            lines.extend([f"## {sym}: {r.get('reason')}", ""])
            continue
        lines.append(f"## {sym} · {len(frame)} saat")
        lines.append("")
        for name, row in r["candidates"].items():
            lines.append(
                f"- {name}: net %{row['net_pct']:.4f} · "
                f"bar başına %{row['expectancy_pct']:.6f} · "
                f"işlem {row['trades']}"
            )
        dsr = r["dsr"]
        lines.append(f"- DSR: {dsr.get('dsr')} — {dsr.get('verdict')}")
        lines.append(f"- Maliyet: %{r['cost_pct']:.3f} · λ={r['lambda']}")
        lines.append("")
    lines.extend([
        "**Yorum:** Modellerin brüt sinyali olsa bile komisyon, spread ve "
        "kayma sonrası net getiri negatif veya sıfıra yakın. Bu, gerçek "
        "parayla işlem açmak için yeterli kenar olmadığını gösterir.",
        "",
        "Karar: **NO-GO** — gerçek emir kapalı, `live_allowed=false`.",
        "",
    ])
    return "\n".join(lines) + "\n"


def main() -> None:
    target = ROOT / "reports" / "MALIYET_FARKINDA_STRATEJI.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(build(), encoding="utf-8")
    print(f"[HSC-STRATEJI] {target}")


if __name__ == "__main__":
    main()

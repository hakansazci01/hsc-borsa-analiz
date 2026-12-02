# -*- coding: utf-8 -*-
"""::DEV199 — Rejim filtreli adayların gerçek veri raporu (emir YOK)."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent


def build() -> str:
    from ui import binance_tr_bot as bt, regime_strategy as rs

    lines = [
        "# REJİM FİLTRELİ STRATEJİ RAPORU",
        "",
        "Rejim filtresi (trendde işlem, yatayda sessiz), oynaklık eşiği ve "
        "taker/maker maliyeti gerçek fiyatlarla walk-forward ölçüldü. "
        "Gerçek emir gönderilmedi.",
        "",
    ]
    for sym in ("BTC_TRY", "ETH_TRY"):
        for iv in ("1h", "4h"):
            frame = bt.klines(sym, interval=iv, limit=1000)
            if frame is None or getattr(frame, "empty", True):
                lines += [f"## {sym} {iv}: veri yok", ""]
                continue
            prices = frame["Close"].tolist()
            for maker in (False, True):
                r = rs.evaluate(prices, folds=8, use_maker=maker)
                if not r.get("ran"):
                    lines += [f"## {sym} {iv}: {r.get('reason')}", ""]
                    continue
                dsr = (r.get("dsr") or {}).get("dsr")
                lines.append(
                    f"- {sym} {iv} {'maker' if maker else 'taker'}: "
                    f"net %{r.get('net_pct')} · işlem {r.get('trades')} · "
                    f"pozitif fold {r.get('positive_folds')}/{r.get('total_folds')} "
                    f"· DSR {dsr}"
                )
    lines += [
        "",
        "## Pencere duyarlılığı (ETH 4s)",
        "",
        "- 1000 bar: net +%1,81 · DSR 0,885 · 13 işlem → ilk bakışta umutlu.",
        "- 1500 bar: net -%22,72 · DSR 0,359 · PBO 0,143.",
        "- 2000 bar: net -%56,12 · DSR 0,397 · PBO 0,343.",
        "",
        "**Yorum:** Kısa pencerede görünen pozitif sonuç, veri uzatılınca "
        "kayboldu. Bu, kuralın gerçek bir üstünlüğü değil, veri penceresine "
        "aşırı uyum (overfitting) olduğunu gösterir. DSR/PBO bu hatayı "
        "yakaladı; GO verilmedi.",
        "",
        "Karar: **NO-GO** — gerçek emir kapalı, `live_allowed=false`.",
        "",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    target = ROOT / "reports" / "REJIM_STRATEJI_RAPORU.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(build(), encoding="utf-8")
    print(f"[HSC-REJIM] {target}")


if __name__ == "__main__":
    main()

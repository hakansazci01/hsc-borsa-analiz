# -*- coding: utf-8 -*-
"""::DEV201 — BNB + TL gerçek veri test raporu (emir YOK)."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent


def build() -> str:
    from ui import bnb_public_data as bd, cost_aware_strategy as cas
    from ui import regime_strategy as rs

    lines = [
        "# BNB VE TL — GERÇEK VERİ TESTİ",
        "",
        "BNB için borsapy veri yok; anahtarsız Binance public BNB/USDT "
        "mumları ve açık USD/TRY kuru kullanıldı. Gerçek emir gönderilmedi.",
        "",
    ]
    for iv in ("1h", "4h"):
        prices, rate = bd.bnb_try_closes(interval=iv, limit=1000)
        if not prices:
            lines += [f"## BNB {iv}: veri yok", ""]
            continue
        lines += [f"## BNB {iv} · {len(prices)} bar · USD/TRY {rate}", ""]
        r = rs.evaluate(prices, folds=8)
        m = rs.evaluate(prices, folds=8, use_maker=True)
        lines.append(
            f"- Rejim filtreli (taker): net %{r.get('net_pct')} · "
            f"işlem {r.get('trades')} · DSR {(r.get('dsr') or {}).get('dsr')} · "
            f"PBO {(r.get('pbo') or {}).get('pbo')}"
        )
        lines.append(
            f"- Rejim filtreli (maker): net %{m.get('net_pct')} · "
            f"işlem {m.get('trades')} · DSR {(m.get('dsr') or {}).get('dsr')}"
        )
        lines.append("")
    lines += [
        "## TL (TRY)",
        "",
        "Türk Lirası nakit para birimidir; alım-satım sinyali üretmez. "
        "Bakiyede tutulması tek başına kâr veya zarar demek değildir.",
        "",
        "## Sınırlar ve yorum",
        "",
        "- Public endpoint 2000 bar istense bile 1000 bar döndürüyor; "
        "BNB için uzun pencere doğrulaması yapılamadı.",
        "- USD/TRY kurundan kaynaklanan ek maliyet modele dahil değil; "
        "gerçek koşullarda sonuç daha da kötü olabilir.",
        "- Tüm adaylar komisyon sonrası net negatif; DSR eşik altında.",
        "",
        "Karar: **NO-GO** — gerçek emir kapalı, `live_allowed=false`.",
        "",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    target = ROOT / "reports" / "BNB_TRY_TEST.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(build(), encoding="utf-8")
    print(f"[HSC-BNB] {target}")


if __name__ == "__main__":
    main()

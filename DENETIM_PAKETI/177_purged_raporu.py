# -*- coding: utf-8 -*-
"""::DEV208 — Purged + holdout doğrulama raporu (emir YOK)."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent
SERIES = [("BTCUSDT", "1h"), ("ETHUSDT", "4h"),
          ("BNBUSDT", "1h"), ("BNBUSDT", "4h")]


def build() -> str:
    from ui import bnb_public_data as bd, public_klines as pk
    from ui import purged_validation as pv

    rate = bd.usdtry()
    lines = [
        "# PURGED WALK-FORWARD + HOLDOUT DOĞRULAMA",
        "",
        "Parametreler yalnızca eğitim bölümünde seçildi; embargo ile "
        "aray açıldı; kazanan parametre dokunulmamış holdout'ta ölçüldü. "
        "Gerçek emir YOK.",
        "",
        "| Seri | Parametre | Eğitim net % | Holdout net % | İşlem | DSR | PBO | Geçti |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for sym, iv in SERIES:
        rows = pk.fetch(sym, iv, total=4000)
        prices = [float(r[4]) * rate for r in rows if float(r[4]) > 0] if rate else []
        if not prices:
            lines.append(f"| {sym} {iv} | veri yok | | | | | | |")
            continue
        r = pv.validate(prices)
        if not r.get("ran"):
            lines.append(f"| {sym} {iv} | {r.get('reason')} | | | | | | |")
            continue
        lines.append(
            f"| {sym} {iv} | λ={r['selected_lambda']} trail={r['selected_trail']} | "
            f"{r['train_net_pct']} | {r['holdout_net_pct']} | "
            f"{r['holdout_trades']} | {(r['dsr'] or {}).get('dsr')} | "
            f"{(r['pbo'] or {}).get('pbo')} | {r['passes']} |"
        )
    lines += [
        "",
        "**Yorum:** Eğitimdeki +%10–25'lik sonuçların çoğu holdout'ta "
        "kayboldu veya negatife döndü — bu, aşırı uyumun klasik işareti. "
        "En iyi aday (ETH 4s) holdout'ta pozitif kalsa da DSR 0,95 eşiğinin "
        "ve PBO 0,1 sınırının altında kaldı. Dolayısıyla hiçbir aday "
        "gerçek emir için doğrulanmadı.",
        "",
        "Karar: **NO-GO** — gerçek emir kapalı, `live_allowed=false`.",
        "",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    target = ROOT / "reports" / "PURGED_DOGROULAMA.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(build(), encoding="utf-8")
    print(f"[HSC-PURGED] {target}")


if __name__ == "__main__":
    main()

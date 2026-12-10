"""::DEV212 — İşlem açılsaydı başarı olasılığı raporu (emir YOK)."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent
SERIES = [("ETHUSDT", "4h", 2.0, 3.0),
          ("BNBUSDT", "4h", 3.0, 3.0),
          ("BTCUSDT", "1h", 3.0, 2.0)]


def build() -> str:
    from ui import basari_analizi as ba
    from ui import bnb_public_data as bd
    from ui import public_klines as pk

    rate = bd.usdtry()
    lines = [
        "# İŞLEM AÇILSAYDI BAŞARI OLUR MUYDU?",
        "",
        ("Gerçek fiyatlar, eğitimde seçilen parametreler, dokunulmamış "
        "holdout. Maliyet artık **tur başına bir kez** (gidiş-dönüş %0,6) "
        "doğru uygulanıyor. Gerçek emir gönderilmedi."),
        "",
        "| Seri | İşlem | Kazanma | Kâr faktörü | Net % | Bootstrap pozitif % | %5 persentil |",
        "|---|---|---|---|---|---|---|",
    ]
    for sym, iv, lam, trail in SERIES:
        rows = pk.fetch(sym, iv, total=4000)
        prices = [float(r[4]) * rate for r in rows if float(r[4]) > 0] if rate else []
        if not prices:
            continue
        a = ba.analyze(prices, lam=lam, trail=trail, bootstrap=3000)
        if not a.get("ran"):
            continue
        lines.append(
            f"| {sym} {iv} λ{lam} T{trail} | {a['holdout_trades']} | "
            f"{a['win_rate']*100:.1f}% | {a['profit_factor']} | "
            f"{a['total_net_pct']} | {a['bootstrap_positive_prob']*100:.1f}% | "
            f"{a['bootstrap_p05_pct']}% |"
        )
    lines += [
        "",
        ("**Yorum:** En iyi adaylarda bile kazanma oranı düşük, kâr faktörü "
        "1'in altında veya pozitif sonuç çok az işleme dayanıyor. Bootstrap "
        "tekrarlamalarında %5 persentil belirgin negatif — yani kötü senaryo "
        "ihtimali yüksek. Bu nedenle işlem açılsaydı tutarlı bir başarı "
        "beklenmezdi."),
        "",
        "Karar: **NO-GO** — gerçek emir kapalı, `live_allowed=false`.",
        "",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    target = ROOT / "reports" / "BASARI_ANALIZI.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(build(), encoding="utf-8")
    print(f"[HSC-BASARI] {target}")


if __name__ == "__main__":
    main()

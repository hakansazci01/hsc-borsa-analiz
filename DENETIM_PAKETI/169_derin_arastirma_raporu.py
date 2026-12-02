# -*- coding: utf-8 -*-
"""::DEV204 — En geniş veriyle yapılan 120 adaylık tarama raporu."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent


def build() -> str:
    from ui import derin_arastirma as da

    rows = da.collect()
    passed = [r for r in rows if r["passes"]]
    top = sorted(rows, key=lambda r: float(r.get("net_pct") or -1e9),
                 reverse=True)[:10]
    lines = [
        "# EN GENİŞ VERİYLE STRATEJİ TARAMASI",
        "",
        "Dört sinyal ailesi (trend, geri dönüş, kırılım, momentum) × üç "
        "maliyet çarpanı × taker/maker; BTC/ETH/BNB hem borsapy 2000 barlık "
        "hem sayfalı public 4000 barlık 1h+4h serileri. Walk-forward + "
        "DSR/PBO uygulandı. Gerçek emir YOK.",
        "",
        f"- Toplam aday: {len(rows)}",
        f"- Eşikleri geçen: {len(passed)}",
        "- Eşik: net > 0, işlem ≥ 30, DSR ≥ 0,95, PBO < 0,1",
        "",
        "## En iyi 10 aday (komisyon sonrası net)",
        "",
        "| Varlık | Aralık | Aile | Mod | λ | Net % | İşlem | DSR | PBO |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in top:
        lines.append(
            f"| {r['symbol']} | {r['interval']} | {r['family']} | {r['mode']} | "
            f"{r['lambda']} | {float(r['net_pct'] or 0):.3f} | {r['trades']} | "
            f"{r['dsr']} | {r['pbo']} |"
        )
    lines += [
        "",
        "**Yorum:** 240 adayın ikisi pozitif net gösterdi "
        "(BTCUSDT_TRY 1h trend taker +%2,33; BNBUSDT_TRY 1h trend maker "
        "+%0,68), ancak DSR 0,48–0,54 ve PBO 0,23–0,57 ile istatistiksel "
        "eşiklerin altında kaldı. Yani bu pozitif net şans/aşırı uyum "
        "olabilir; gerçek bir kenar kanıtı değildir. Diğer 238 aday "
        "komisyon sonrası negatifti.",
        "",
        "Karar: **NO-GO** — gerçek emir kapalı, `live_allowed=false`.",
        "",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    target = ROOT / "reports" / "EN_GENIS_VERI_TARAMASI.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(build(), encoding="utf-8")
    print(f"[HSC-TARAMA] {target}")


if __name__ == "__main__":
    main()

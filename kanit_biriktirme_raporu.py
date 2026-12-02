# -*- coding: utf-8 -*-
"""::DEV194 — Kanıt biriktirme özetini sade Türkçe rapora yazar (emir YOK)."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent


def build() -> str:
    from ui import kanit_biriktirme as kb

    s = kb.summary()
    exp = s.get("expectancy_pct")
    exp_text = f"%{exp:.6f}" if exp is not None else "yok"
    edge = (
        "Maliyetler dahil edildiğinde işlem başına net beklenti sıfıra çok "
        "yakın. Bu, kuralın gerçek bir üstünlüğü OLDUĞUNU göstermez; "
        "komisyonları ancak dengelemiş görünüyor."
        if exp is not None and abs(exp) < 0.05 else
        "İşlem başına net beklenti ölçüldü; yine de tek başına GO kanıtı değildir."
    )
    return "\n".join([
        "# KANIT BİRİKTİRME RAPORU",
        "",
        "Gerçek geçmiş fiyatlarla, gerçek komisyon/kayma düşülerek kağıt "
        "üstü çalıştırıldı. Gerçek emir gönderilmedi.",
        "",
        f"- Oturum: {s['sessions']} · işlem: {s['trades']} · "
        f"kazanç: {s['wins']} · kayıp: {s['losses']}",
        f"- Toplam net: %{s['net_pct_total']:.6f}",
        f"- İşlem başına net beklenti: {exp_text}",
        f"- Sayısal eşik geçildi mi: {'evet' if s['ready'] else 'hayır'} "
        f"(en az {s['min_sessions']} oturum, {s['min_trades']} işlem)",
        "",
        f"**Yorum:** {edge}",
        "",
        "- Oturumlar örtüşen mumları içerebilir; bağımsız deneme sayılmaz.",
        "- Karar: **NO-GO** — gerçek para yolu kapalı, `live_allowed=false`.",
        "",
    ]) + "\n"


def main() -> None:
    target = ROOT / "reports" / "KANIT_BIRIKTIRME.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(build(), encoding="utf-8")
    print(f"[HSC-KANIT] {target}")


if __name__ == "__main__":
    main()

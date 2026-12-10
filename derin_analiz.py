"""::DEV195 — Son derin analiz: gerçek para hazırlığı, kanıtlarla (emir YOK)."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent


def build() -> str:
    from ui import fee_model, order_gate
    from ui import gercek_mod_hazirlik as hm
    from ui import kanit_biriktirme as kb

    gate = order_gate.status()
    edge = order_gate.edge_status()
    kanit = kb.summary()
    hazir = hm.snapshot()
    cost = fee_model.from_config()
    exp = kanit.get("expectancy_pct")
    return "\n".join([
        "# SON DERİN ANALİZ — GERÇEK PARA HAZIRLIĞI",
        "",
        "Bu analiz gerçek emir açmaz. Sonuç: **HAZIR DEĞİL, NO-GO**.",
        "",
        "## Kapı ve kanıt",
        "",
        (f"- Kağıt üstü mod: {gate.get('paper_only')} · gerçek emir izni: "
        f"{gate.get('live_allowed')} · karar: **{gate.get('verdict')}**"),
        f"- Maliyet sonrası kanıt: {edge.get('go')}",
        *[f"  - {r}" for r in edge.get("reasons", [])[:6]],
        (f"- Kanıt biriktirme: {kanit['sessions']} oturum, {kanit['trades']} işlem, "
        f"{kanit['wins']} kazanç / {kanit['losses']} kayıp"),
        f"- İşlem başına net beklenti: %{exp:.6f}" if exp is not None
        else "- İşlem başına net beklenti: yok",
        (f"- Hazırlık kontrolü: {hazir['passed']}/{hazir['total']} — "
        f"hazır: {hazir['ready']}"),
        f"- Gidiş-dönüş maliyet: %{float(cost['round_trip_taker_pct'])*100:.3f}",
        "",
        "## Yorum",
        "",
        ("Kanıt defterinde işlem sayısı eşiği geçildi; ancak komisyon sonrası "
        "net beklenti sıfıra çok yakın. Bu, kuralın gerçek bir üstünlüğü "
        "olduğunu göstermez. İstatistik eşikleri (DSR ≥ 0,95, PBO < 0,1) "
        "karşılanmadı; kağıt-ileri ve insan denetimi onayı yok; verdict "
        "kendi kanıt alanlarıyla tutarlı değil."),
        "",
        ("Bu koşullarda gerçek parayla işlem açmak, bakiyeyi komisyonlara "
        "kaybettirme riski taşır. Kodla bu eşiği zorla açmak doğru değildir; "
        "eksik olan şey kod değil, **gerçek ve tekrarlanabilir net kâr kanıtıdır**."),
        "",
        "## Gerekli koşullar (hepsi birden)",
        "",
        "1. Farklı zamanlarda tekrarlanan, komisyon sonrası net pozitif kanıt.",
        "2. DSR ≥ 0,95 ve PBO < 0,1; en az 30 işlem; drawdown sınır içinde.",
        "3. Kağıt-ileri onayı ve imzalı insan denetimi.",
        "4. Taze, kod sürümüyle bağlı, iç tutarlı verdict.",
        "5. Risk sınırları ve kill-switch hazır; yeterli sermaye.",
        "6. Kullanıcının açık onayı ve bilinçli `armed` açılışı.",
        "",
        f"Şu an karar: **{gate.get('verdict')}** — gerçek emir kapalı.",
        "",
    ]) + "\n"


def main() -> None:
    target = ROOT / "reports" / "DERIN_ANALIZ.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(build(), encoding="utf-8")
    print(f"[HSC-DERIN] {target}")


if __name__ == "__main__":
    main()

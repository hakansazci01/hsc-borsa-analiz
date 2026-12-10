"""::DEV182 — Sade Türkçe net kâr analizini gerçek sistem verilerinden yazar.

Çalıştırma: .venv\\Scripts\\python.exe net_kar_analizi.py
Hiçbir yere emir göndermez; yalnızca rapor dosyası üretir.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPORT = ROOT / "reports" / "NET_KAR_ANALIZI.md"


def _settings() -> dict:
    try:
        import yaml

        loaded = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
        return loaded if isinstance(loaded, dict) else {}
    except Exception:
        return {}


def build() -> str:
    from ui import fee_model, order_gate
    from ui import net_kar_plani as nk

    cost = fee_model.from_config(_settings())
    def pct(key):
        return float(cost.get(key, 0.0)) * 100.0
    round_trip = pct("round_trip_taker_pct")
    breakdown = (
        f"Komisyon iki kez %{pct('commission_pct'):.3f}, alış-satış farkı bir kez "
        f"%{pct('spread_pct'):.3f}, kayma iki kez %{pct('slippage_pct'):.3f}, "
        f"vergi iki kez %{pct('tax_pct'):.3f}, finansman bir kez "
        f"%{pct('financing_pct'):.3f}."
    )
    edge = order_gate.edge_status()
    # Örnek hesaplama: gerçek başarı beklentisi doğrulanmış kanıttan gelmelidir.
    example = nk.plan(100, 110, win_rate=0.5, avg_win_pct=4.0,
                      avg_loss_pct=2.0, round_trip_cost_pct=round_trip,
                      risk_fraction=0.01, stop_distance_pct=2.0,
                      min_sample=10)
    plain = nk.analyze(example)
    edge_line = ("Kanıt var, yine de gerçek emir kapalı."
                 if edge.get("go") else
                 "Yeterli maliyet sonrası kanıt yok; işlem açılmaz.")

    lines = [
        "# NET KÂR ANALİZİ",
        "",
        "Bu belge sade bir dille neyi hedeflediğimizi ve başarının nasıl ",
        "ölçüldüğünü anlatır. Bir kazanç vaadi DEĞİLDİR.",
        "",
        "## Tek amaç",
        "",
        "Sermaye; alım ve satım işlemlerinin komisyonu, alış-satış farkı ve ",
        "kayma düşüldükten sonra büyümelidir. Ekranda görünen brüt rakamlar ",
        "değil, **maliyet sonrası net tutar** esas alınır.",
        "",
        "## Sistem şu anda ne yapabilir?",
        "",
        "- Fiyat alarmlarını sürekli izler; hedef fiyata gelince sade Türkçe ",
        "bir bildirim gönderir (Windows ve telefon arasında).",
        "- Aynı bildirimin iki kez gösterilmesini engeller; süresi geçmiş ",
        "bildirimleri göstermez.",
        "- Her işlem fikrini komisyon ve kayma ile birlikte değerlendirir; ",
        "maliyete değmeyen fikri açmaz.",
        "- Kağıt üstü denemeleri ve günlük net sonuçları kayıt altında tutar.",
        "- Bütün denetim kayıtları tek pakette ve değiştirilmediği kanıtıyla ",
        "saklanır.",
        "",
        "## Başarı nasıl ölçülür?",
        "",
        "1. Her işlemin net sonucu kaydedilir: kazanç/kayıp + tüm maliyetler.",
        "2. Yeterli sayıda işlemden sonra ortalama net beklenti hesaplanır.",
        "3. Beklenti sıfırın altındaysa sistem işlem önermez (DURAKLAT).",
        "4. Hedefe giden yol; kaç işlem, işlem başına ne kadar risk ve hangi ",
        "brüt kenar gerektiği olarak planlanır.",
        "5. Gerçek emirler kapalıdır; yalnızca doğrulanmış kanıt ve açık onay ",
        "durumu değiştirebilir.",
        "",
        "## Güncel maliyet ve kanıt durumu",
        "",
        f"- Gidiş-dönüş işlem maliyeti: **%{round_trip:.3f}** (yapılandırmadan okundu).",
        f"- Döküm: {breakdown}",
        f"- Kanıt durumu: {edge_line}",
        f"- Karar: **{edge.get('verdict', 'NO-GO')}** — gerçek emir YOK.",
        "",
        "## Örnek yol haritası (hesaplama örneği, vaat değil)",
        "",
        f"- {plain['baslik']}: {plain['aciklama']}",
        f"- Gerekli brüt kenar (işlem başına): **%{example['required_gross_edge_pct']:.3f}**"
        if example.get("required_gross_edge_pct") else "- Yeterli net beklenti yok; işlem açılmaz.",
        (f"- İşlem başına risk bütçesi: **₺{example['risk_budget']:.2f}** "
        f"(başlangıç ₺100, örnek %1 risk)."),
        "- Bu sayılar yalnızca nasıl hesaplandığını gösterir; gerçek piyasada ",
        "aynı sonuç tekrarlanmaz.",
        "",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(build(), encoding="utf-8")
    print(f"[HSC-NETKAR] {REPORT}")


if __name__ == "__main__":
    main()

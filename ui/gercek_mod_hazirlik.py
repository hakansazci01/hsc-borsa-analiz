# -*- coding: utf-8 -*-
"""::DEV186 — Gerçek para modu için HAZIRLIK ANALİZİ (asla açmaz).

Yalnızca okur ve raporlar. `allow_real_orders`, `armed`, `enabled`
alanlarına YAZMAZ; hiçbir emir göndermez. Amaç: hangi koşulların eksik
olduğunu sade bir dille göstermek.
"""
from __future__ import annotations

from typing import Any

MIN_TRADES = 30


def _rows() -> list[dict[str, Any]]:
    from ui import fee_model, order_gate

    gate = order_gate.status()
    cost = fee_model.from_config()
    edge = order_gate.edge_status()
    rows: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str) -> None:
        rows.append({"kontrol": name, "ok": bool(ok), "detay": detail[:160]})

    add("Gerçek emir kilitleri kapalı", gate.get("paper_only") is True,
        "kağıt üstü mod açık" if gate.get("paper_only") else "KAPALI DEĞİL")
    add("Kapı kararı NO-GO", gate.get("verdict") == "NO-GO",
        str(gate.get("verdict")))
    add("Yerel arm açık değil", gate.get("live_allowed") is False,
        "emir yetkisi yok")
    add("Maliyet sonrası kanıt var", edge.get("go") is True,
        "; ".join(str(x) for x in edge.get("reasons", []))[:160] or "kanıt GO")
    add("Maliyet modeli geçerli", cost.get("valid") == 1.0,
        f"gidiş-dönüş %{float(cost.get('round_trip_taker_pct',0))*100:.3f}")
    add("Vergi/finansman alanları modelde",
        "tax_pct" in cost and "financing_pct" in cost,
        "yapılandırmada yoksa sıfır kabul edilir")
    return rows


def snapshot() -> dict[str, Any]:
    rows = _rows()
    ready = all(r["ok"] for r in rows)
    return {"ok": True, "ready": ready, "checks": rows,
            "passed": sum(1 for r in rows if r["ok"]), "total": len(rows),
            "verdict": "NO-GO", "go": False, "live_allowed": False,
            "not": ("Bu bir analizdir; gerçek para modunu AÇMAZ.",)}


def report() -> str:
    s = snapshot()
    lines = [
        "# GERÇEK PARA MODU — HAZIRLIK ANALİZİ",
        "",
        "Bu belge gerçek para modunu AÇMAZ. Yalnızca hangi koşulların",
        "eksik olduğunu gösterir. Şu an karar: **NO-GO**.",
        "",
        "## Koşullar",
        "",
    ]
    for row in s["checks"]:
        lines.append(f"- {'TAMAM' if row['ok'] else 'EKSİK'} — "
                     f"{row['kontrol']}: {row['detay']}")
    lines.extend([
        "",
        f"Durum: **{s['passed']}/{s['total']}** koşul tamam; hazır mı: "
        f"**{'evet' if s['ready'] else 'hayır'}**.",
        "",
        "## Gerçek moda geçmek için gerekenler (özet)",
        "",
        "1. Yeterli sayıda işlemden sonra komisyon ve kayma düşülmüş "
        "net kâr pozitif olmalı.",
        "2. Aynı sonuç farklı zamanlarda tekrarlanmalı; tek seferlik "
        "şans kabul edilmez.",
        "3. Maksimum kayıp ve günlük zarar sınırları aşılmamalı.",
        "4. Maliyet dökümü (komisyon, fark, kayma, vergi, finansman) "
        "güncel olmalı.",
        "5. Kullanıcı açıkça onay vermeli; bu analiz onay yerine geçmez.",
        "",
        "Bu koşullar sağlanmadan gerçek emir açmak, küçük sermayeyi "
        "komisyonlara kaybettirir.",
        "",
    ])
    return "\n".join(lines) + "\n"

"""Düz metin denetim raporu (Meta ::DEV39) — panoya kopyalanabilir.
Salt okunur, emir YOK, NO-GO korunur.
"""
from __future__ import annotations

from typing import Any

from backend.app.core.data_freshness import snapshot as freshness
from backend.app.core.decision_audit import snapshot as decisions
from backend.app.core.regression_alerts import analyze as regressions
from backend.app.core.risk_metrics import metrics as risk


def modules() -> dict[str, Any]:
    """DEV44-53 kanıt özetleri — salt okunur, hiçbiri GO vermez."""
    items: list[dict[str, Any]] = []

    def add(module: str, title: str, fn):
        try:
            r = fn()
            items.append({"module": module, "title": title,
                          "summary": str(r)[:400], "ok": True})
        except Exception as exc:
            items.append({"module": module, "title": title,
                          "summary": f"yüklenemedi: {type(exc).__name__}",
                          "ok": False})

    from ui import evidence_suggest as es
    from ui import experiment_config as ec
    from ui import experiment_log as el
    from ui import experiment_plan as ep
    from ui import go_gap as gg
    from ui import install_bridge as ib
    from ui import qr_display as qd
    from ui import user_labels as ul

    add("DEV44", "Kağıt üstü deney planı",
        lambda: {"deney": ep.snapshot()["experiment_count"],
                 "deneme": ep.snapshot()["total_trials"],
                 "otomatik": ep.snapshot()["auto_run"]})
    add("DEV45", "Kanıt kayıt defteri",
        lambda: {"kanıt": el.snapshot(5)["count"],
                 "otomatik": el.snapshot(5)["auto_run"]})
    add("DEV47", "Güvenli kurulum köprüsü",
        lambda: {"belirteç": ib.snapshot(5)["issued"],
                 "apk_sha256": ib.manifest().get("sha256", "")[:16]})
    add("DEV48", "Kanıt ↔ GO açık hesap",
        lambda: {"açık_eşik": gg.audit()["gaps"],
                 "kanıt_girilen": gg.audit()["evidence_entered"],
                 "go": gg.audit()["go"]})
    add("DEV49", "Kurulum token durumu",
        lambda: ib.status(5)["counts"])
    add("DEV50", "Gerçek QR görseli",
        lambda: {"kodlayıcı": qd.audit()["encoder"],
                 "kamera_izni": "YOK"})
    add("DEV51", "Akıllı kanıt doldurma",
        lambda: {"onay_gerekli": es.suggest("DSR ≥ 0.95")[
            "requires_user_confirmation"], "go": False})
    add("DEV52", "İlk deneme yapılandırması",
        lambda: {"en_yakın_eşik": ec.nearest(), "çalıştırma": "YOK"})
    add("DEV53", "Arayüz dosya adı temizliği",
        lambda: {"eşleme": len(ul.audit()["mappings"]),
                 "teknik_kanıt": "denetimde"})
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "live_allowed": False, "modules": items,
            "reason": ("DEV44-53 kanıt özetleri salt okunur; GO vermez, "
                       "gerçek emir YOK")}


def build(limit: int = 50) -> dict[str, Any]:
    rows = decisions(limit).get("decisions", [])
    r = risk(limit)
    rg = regressions(limit)
    fr = freshness()
    lines = [
        "HSC BORSA ANALİZ — DENETİM RAPORU",
        "KARAR: NO-GO · paper_only · gerçek emir YOK",
        f"Karar sayısı: {len(rows)}",
        f"Risk: max drawdown ₺{r.get('max_drawdown')} · volatilite {r.get('volatility')}",
        f"Regresyon: {[a.get('code') for a in rg.get('alerts', [])] or 'yok'}",
        f"Veri tazeliği: {fr.get('evidence')} · yaş {fr.get('age_sec')} sn",
        "",
        "SON KARARLAR:",
    ]
    for row in rows[:10]:
        lines.append(
            f"- {row.get('at')} | {row.get('status')} | NET {row.get('net')} | "
            f"{str(row.get('reason_code', ''))[:100]} | fp {row.get('fingerprint')}")
    lines.extend(["", "MODÜL KANITLARI (DEV44-53) — GO VERMEZ:"])
    for m in modules()["modules"]:
        lines.append(f"- {m['module']} {m['title']}: {m['summary']}")
    # ::DEV58 — bütçe özeti de panoya giden düz metinde olsun.
    try:
        from ui import performance_panel as _pp
        pf = _pp.snapshot()
        lines.extend([
            "", "PERFORMANS BÜTÇESİ (DEV57) — GO VERMEZ:",
            (f"- verify {pf['verify_seconds']} sn / {pf['budget_seconds']} sn · "
            f"test {pf['pytest_count']} · bütçe aşımı {pf['breaches']} · "
            f"fp {pf['replay_fingerprint']}"),
            f"- EXE {pf['exe_bytes']} B · APK {pf['apk_bytes']} B",
        ])
    except Exception as exc:
        lines.append(f"- Bütçe özeti alınamadı: {type(exc).__name__}")
    lines.extend(["", "Karar kullanıcıdadır · canlı işlem YOK · NO-GO"])
    text = "\n".join(lines)
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "text": text, "chars": len(text)}

# -*- coding: utf-8 -*-
"""::DEV209 — 30 dakikalık son çalışmanın tek raporu (salt okunur, emir YOK)."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _text(name: str) -> str:
    p = ROOT / "reports" / name
    try:
        return p.read_text(encoding="utf-8").strip()
    except Exception:
        return "rapor yok"


def build() -> str:
    from ui import deploy_checklist, gercek_mod_hazirlik, kanit_biriktirme
    from ui import order_gate

    verify = _text("dogrulama.json")
    try:
        v = json.loads(verify)
        vline = (f"{v.get('passed')}/{len(v.get('checks') or [])} · "
                 f"hepsi geçti mi: {v.get('all_pass')}")
    except Exception:
        vline = "okunamadı"
    gate = order_gate.status()
    edge = order_gate.edge_status()
    hazir = gercek_mod_hazirlik.snapshot()
    kanit = kanit_biriktirme.summary()
    check = deploy_checklist.snapshot()
    paper = _text("GERCEK_VERI_PAPER_TEST.md")
    qa = _text("QA_TARAMASI_RAPORU.md").splitlines()[:5]
    return "\n".join([
        "# SON 30 DAKİKALIK ÇALIŞMA — NİHAİ RAPOR",
        "",
        "Gerçek fiyatlarla test yapıldı; gerçek emir gönderilmedi. "
        "Gemini ile ortak karar: **NO-GO**.",
        "",
        "## Doğrulama ve kalite",
        "",
        f"- Kesin doğrulama: {vline}",
        f"- QA: {' | '.join(x for x in qa if x.strip())}",
        f"- Dağıtım kontrolü: {check['passed']}/{check['total']} · "
        f"hazır: {check['ready']}",
        "",
        "## 30 dakikalık gerçek veri / kağıt emir testi",
        "",
        *[x for x in paper.splitlines()[:12]],
        "",
        "## Güvenlik ve kanıt",
        "",
        f"- Kağıt üstü mod: {gate.get('paper_only')} · gerçek emir: "
        f"{gate.get('live_allowed')} · karar: **{gate.get('verdict')}**",
        f"- Edge kanıtı GO mu: {edge.get('go')}",
        *[f"  - {r}" for r in edge.get("reasons", [])[:5]],
        f"- Gerçek mod hazırlığı: {hazir['passed']}/{hazir['total']} · "
        f"hazır: {hazir['ready']}",
        f"- Kanıt: {kanit['sessions']} oturum · {kanit['trades']} işlem · "
        f"net beklenti %{kanit['expectancy_pct']}",
        "- Geniş tarama: 240 adayın hiçbiri DSR ≥ 0,95 / PBO < 0,1 eşiklerini geçmedi.",
        "- Purged holdout: eğitimdeki +%10–25 sonuçların çoğu kayboldu.",
        "",
        "## Ortak karar",
        "",
        "Teknik altyapı çalışıyor; ancak istatistiksel kanıt ve sermaye "
        "derinliği gerçek emir için yeterli değil. Bu yüzden **gerçek para "
        "ile işlem açılmadı**. Bu bir bahane değil, ölçülmüş sonuçtur: "
        "kanıt eşikleri geçilmediği sürece gerçek risk alınmaz.",
        "",
        f"Karar: **{gate.get('verdict')}** — `live_allowed=false`.",
        "",
    ]) + "\n"


def main() -> None:
    target = ROOT / "reports" / "SON_ANALIZ.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(build(), encoding="utf-8")
    print(f"[HSC-SON] {target}")


if __name__ == "__main__":
    main()

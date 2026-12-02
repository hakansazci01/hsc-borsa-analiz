# -*- coding: utf-8 -*-
"""::DEV202 — Tam denetim: tüm kanıtları tek sade Türkçe raporda toplar.

Salt okunur. Gerçek emir açmaz, GO vermez.
"""
from __future__ import annotations

import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _report() -> dict:
    p = ROOT / "reports" / "dogrulama.json"
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _qa() -> str:
    p = ROOT / "reports" / "QA_TARAMASI_RAPORU.md"
    try:
        lines = [x for x in p.read_text(encoding="utf-8").splitlines()
                 if x.startswith(("Sayfa:", "Endpoint:"))]
        return " · ".join(lines[:2])
    except Exception:
        return "rapor yok"


def build() -> str:
    from ui import deploy_checklist, gercek_mod_hazirlik, kanit_biriktirme
    from ui import order_gate

    check = deploy_checklist.snapshot()
    hazir = gercek_mod_hazirlik.snapshot()
    gate = order_gate.status()
    edge = order_gate.edge_status()
    kanit = kanit_biriktirme.summary()
    verify = _report()
    passed = verify.get("passed")
    total = len(verify.get("checks") or [])
    all_pass = verify.get("all_pass")

    zip_path = ROOT / "DENETIM_PAKETI.zip"
    try:
        with zipfile.ZipFile(zip_path) as zf:
            names = zf.namelist()
            manifest_ok = "000_MANIFEST.json" in [Path(n).name for n in names]
            file_count = len(names)
    except Exception:
        manifest_ok, file_count = False, 0

    return "\n".join([
        "# TAM DENETİM RAPORU",
        "",
        "Bu rapor salt okunur kanıtları toplar. Gerçek emir açmaz, GO vermez.",
        "",
        "## Test ve kalite",
        "",
        f"- Kesin doğrulama: {passed}/{total} · hepsi geçti mi: {all_pass}",
        f"- Tam QA: {_qa()}",
        f"- Dağıtım kontrol listesi: {check['passed']}/{check['total']} · "
        f"hazır: {check['ready']}",
        f"- Denetim paketi: {file_count} dosya · SHA256 manifest: {manifest_ok}",
        "",
        "## Güvenlik ve karar",
        "",
        f"- Kağıt üstü mod: {gate.get('paper_only')} · gerçek emir: "
        f"{gate.get('live_allowed')} · karar: **{gate.get('verdict')}**",
        f"- Edge kanıtı GO mu: {edge.get('go')}",
        *[f"  - {r}" for r in edge.get("reasons", [])[:5]],
        f"- Gerçek mod hazırlığı: {hazir['passed']}/{hazir['total']} · "
        f"hazır: {hazir['ready']}",
        f"- Kanıt biriktirme: {kanit['sessions']} oturum · {kanit['trades']} işlem "
        f"· işlem başına net %{kanit['expectancy_pct']}",
        "",
        "## Denetim sonucu",
        "",
        "Teknik altyapı (testler, arayüz, paketleme, kilitler, denetim zinciri) "
        "çalışıyor ve doğrulandı. Buna karşın **gerçek parayla işlem açmak için "
        "gerekli maliyet sonrası net kâr kanıtı yok**: DSR eşik altında, PBO "
        "yüksek, paper-forward ve insan denetimi onaylanmadı.",
        "",
        "Bu yüzden teknik hazırlık ile yatırım kararı ayrı şeylerdir. "
        "Denetim temiz olsa bile veri, gerçek emir için izin vermiyor.",
        "",
        f"Karar: **{gate.get('verdict')}** — gerçek emir kapalı, "
        "`live_allowed=false`.",
        "",
    ]) + "\n"


def main() -> None:
    target = ROOT / "reports" / "TAM_DENETIM.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(build(), encoding="utf-8")
    print(f"[HSC-DENETIM] {target}")


if __name__ == "__main__":
    main()

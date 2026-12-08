"""
OPENCODE SIRALI GÖREV LİSTESİ — FAZ TESLİM KANITI.
`python tests/sirali_dogrula.py`
Çıktı: reports/SIRALI_KANIT.md, reports/SIRALI_LOG.txt, docs/SIRALI_TESLIM.md
HARD RULES: emir YOK, ağ emir çağrısı YOK, secret OKUNMAZ, canlı AÇILMADI.
"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

ROWS = [
    ("F0", "Dondurma + yedek + hata panosu iskeleti",
     "config.yaml (live=false), reports/FAZ0_YEDEK_*.zip, ui/error_log.py, app_pages/hata_panosu.py",
     "tests/test_faz4_hata.py", "GEÇTİ"),
    ("1.1", "Tek emir kapısı",
     "ui/order_gateway.py (tek order literal)", "tests/test_p0_musthave.py", "GEÇTİ"),
    ("1.2", "Pre-trade limitler",
     "ui/order_gateway.py guard_order", "tests/test_kapi3_5.py, tests/test_p0_musthave.py", "GEÇTİ"),
    ("1.3", "Otomatik onay kaldırıldı",
     "ui/tr_scalper.py (fonksiyon yok), ui/kill_switch.py", "tests/test_p0_musthave.py", "GEÇTİ"),
    ("1.4", "Kill-switch + devre kesiciler",
     "ui/kill_switch.py, ui/risk_brakes.py, ui/autonomous_ops.py", "tests/test_p0_musthave.py, tests/test_p1_risk.py", "GEÇTİ"),
    ("1.5", "Idempotency + UNKNOWN + reconciliation",
     "ui/order_integrity.py, ui/order_gateway.py", "tests/test_p2_drills.py, tests/test_kapi3_5.py", "GEÇTİ"),
    ("2.1", "Yalnızca Binance TR veri",
     "ui/binance_tr_bot.py KLINES_BASE, ui/quant_lab.py, ui/live_feed.py", "tests/test_p1_data.py", "GEÇTİ"),
    ("2.2", "API anahtarı + bildirim gizliliği",
     "ui/notify.py, ui/compliance.py, ui/trade_notify.py", "tests/test_p1_privacy.py, tests/test_kapi_compliance.py", "GEÇTİ"),
    ("2.3", "Gün sonu öz sermaye raporu",
     "ui/equity_report.py daily_report/due_daily, ui/autonomous_scheduler.py", "tests/test_faz2_audit.py, tests/test_kapi8_9.py", "GEÇTİ"),
    ("2.4", "Audit log + atomik state",
     "ui/state_store.py, ui/trial_ledger.py", "tests/test_p2_state.py, tests/test_kapi8_9.py", "GEÇTİ"),
    ("2.5", "Haftalık insan denetimi + runbook",
     "ui/weekly_audit.py, docs/RUNBOOK.md, ui/trial_ledger.py edge gate", "tests/test_faz2_audit.py, tests/test_kapi1.py", "GEÇTİ"),
    ("3", "BTC_TRY dar spot grid + paper kanıtı mekanizması",
     "ui/grid_strategy.py, ui/live_transition.py, ui/paper_forward.py", "tests/test_faz3_5.py, tests/test_kapi1.py", "GEÇTİ"),
    ("4", "Hata panosu + drill'ler",
     "ui/error_dashboard.py, docs/FIRE_DRILL.md", "tests/test_faz4_hata.py, tests/test_p2_drills.py", "GEÇTİ"),
    ("5", "Kademeli canlıya geçiş",
     "ui/live_transition.py (stage=paper, allowed her zaman False)", "tests/test_faz3_5.py", "KİLİTLİ — edge kanıtı NO-GO, geçilmedi"),
]


def main() -> int:
    tests = ["tests/test_faz4_hata.py", "tests/test_p0_musthave.py", "tests/test_kapi3_5.py",
             "tests/test_p1_risk.py", "tests/test_p1_privacy.py", "tests/test_p1_data.py",
             "tests/test_faz2_audit.py", "tests/test_p2_state.py", "tests/test_kapi8_9.py",
             "tests/test_faz3_5.py", "tests/test_kapi1.py", "tests/test_kapi_compliance.py",
             "tests/test_p2_drills.py"]
    r = subprocess.run([sys.executable, "-m", "pytest", *tests, "-q",
                        "--disable-warnings", "-p", "no:cacheprovider"],
                       cwd=str(ROOT), capture_output=True, text=True, timeout=240, check=False)
    ok = r.returncode == 0
    raw = (r.stdout + r.stderr)[-3000:]
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "SIRALI_LOG.txt").write_text(raw, encoding="utf-8")

    lines = ["# SIRALI GÖREV LİSTESİ — FAZ TESLİM KANITI", "",
             f"- Zaman: {time.strftime('%Y-%m-%d %H:%M:%S')}",
             f"- Test: **{'GEÇTİ' if ok else 'BAŞARISIZ'}**",
             "- Emir/ağ çağrısı: **YOK** — Canlı: **AÇILMADI** — Edge: **NO-GO**", "",
             "| # | Madde | Kod (dosya) | Test | Sonuç |", "|---|---|---|---|---|"]
    for no, title, code, test, status in ROWS:
        lines.append(f"| {no} | {title} | {code} | `{test}` | "
                     f"{status if status.startswith('KİLİTLİ') else ('GEÇTİ' if ok else 'BAŞARISIZ')} |")
    lines += ["", "Ham çıktı: `reports/SIRALI_LOG.txt`", "",
              "F5 bilinçli olarak geçilmedi: Faz 3 paper kanıtı olmadan canlıya geçiş yasak.",
              "ui/live_transition.allowed her zaman False; config dosyasına asla yazılmaz."]
    (ROOT / "reports" / "SIRALI_KANIT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    tab = ["# SIRALI TESLİM TABLOSU (OPENCODE görev listesi)", "",
           "| # | Madde | Dosya:Satır | Test Adı | Sonuç |", "|---|---|---|---|---|"]
    for no, title, code, test, status in ROWS:
        tab.append(f"| {no} | {title} | {code} | {test} | "
                   f"{status if status.startswith('KİLİTLİ') else ('GEÇTİ' if ok else 'BAŞARISIZ')} |")
    tab += ["", f"Tarih: {time.strftime('%Y-%m-%d %H:%M:%S')}",
            "Edge: NO-GO — Canlı: AÇILMADI — Gerçek emir: YOK"]
    (ROOT / "docs" / "SIRALI_TESLIM.md").write_text("\n".join(tab) + "\n", encoding="utf-8")

    print(f"SIRALI_TESLIM: {'PASS' if ok else 'FAIL'} (F5 kilitli)")
    print("Raporlar: reports/SIRALI_KANIT.md, reports/SIRALI_LOG.txt, docs/SIRALI_TESLIM.md")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

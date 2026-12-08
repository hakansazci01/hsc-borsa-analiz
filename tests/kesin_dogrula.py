"""
KESİN SİSTEM TANIMI — KAPı 1-10 DOĞRULAMA / KANIT ÜRETİMİ.
`python tests/kesin_dogrula.py`

Çıktı: reports/KESIN_KANIT.md, reports/KESIN_LOG.txt, docs/KESIN_TESLIM.md
HARD RULES: emir YOK, ağ emir çağrısı YOK, secret OKUNMAZ, canlı AÇILMAZ.
"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

GATES = [
    ("Kapı 1", "Edge kanıtı (≥30 paper işlem, net>0, DSR/PBO/Wilson)",
     "ui/paper_forward.py, ui/trial_ledger.py compute_verdict",
     "tests/test_kapi1.py, tests/test_validation_stats.py",
     "Paper defteri yok → NO-GO; backtest iyi olsa bile paper şart; override yok."),
    ("Kapı 2", "Tek emir kapısı",
     "ui/order_gateway.py (tek '/open/v1/orders' literal)",
     "tests/test_p0_musthave.py",
     "Gateway dışı emir yolu yok; LIVE=false iken tüm emirler RED."),
    ("Kapı 3", "Pre-trade limitler",
     "ui/order_gateway.py guard_order (TR formatı, minNotional/step/tick, fat-finger, çift emir)",
     "tests/test_kapi3_5.py, tests/test_p0_musthave.py",
     "Filtre yoksa fail-closed; limit ihlali neden kodu ile RED."),
    ("Kapı 4", "Kill-switch + STOP",
     "ui/kill_switch.py (tek KILL_SWITCH), ui/tr_runner.py, ui/autonomous_ops.py watchdog",
     "tests/test_p0_musthave.py, tests/test_p2_drills.py",
     "Tek dosya, silen kod yok, watchdog başlatmaz, ≤5 sn etki."),
    ("Kapı 5", "Pozisyon mutabakatı (borsa=gerçek)",
     "ui/order_integrity.py require_reconciliation, ui/tr_runner.py startup",
     "tests/test_kapi3_5.py, tests/test_p2_drills.py",
     "Mutabakat yapılmadan emir RED; borsa doğru kabul edilir; drift → HALT."),
    ("Kapı 6", "Belirsiz emir kuralı",
     "ui/order_gateway.py submit (UNKNOWN), ui/order_integrity.py",
     "tests/test_p2_drills.py (drill 4)",
     "Timeout/5xx = UNKNOWN; kör retry yok; aynı intent_id; reconciliation şart."),
    ("Kapı 7", "Idempotency",
     "ui/order_integrity.py intent_id/client_order_id",
     "tests/test_p0_musthave.py, tests/test_p2_drills.py",
     "Deterministik intent; aynı sinyal ikinci kez emir göndermez."),
    ("Kapı 8", "Gün sonu ölçümü (öz sermaye)",
     "ui/equity_report.py, ui/summary_report.py",
     "tests/test_kapi8_9.py",
     "Nakit + açık pozisyon güncel değeri; açık zarar gizlenmez; net K/Z komisyon dahil."),
    ("Kapı 9", "Kayıt / denetim + haftalık özet",
     "ui/state_store.py audit, ui/autonomous_ops.py weekly_metrics",
     "tests/test_p2_state.py, tests/test_kapi8_9.py",
     "Append-only maskeli kayıt; haftalık işlem/ret/net/komisyon/maxDD raporu yerel."),
    ("Kapı 10", "İnsan denetimi",
     "docs/RUNBOOK.md, config.yaml compliance.weekly_human_review",
     "tests/test_p2_drills.py, tests/test_kapi_compliance.py",
     "Haftalık gözden geçirme zorunlu; anormal durumda dur, onay olmadan açma."),
]

RULES = [
    ("Bölüm 2", "Başkasına muhtaç olmama",
     "ui/compliance.py status()/source_scan(), config.yaml compliance.*",
     "tests/test_kapi_compliance.py",
     "Kendi hesap/anahtar, sinyal aboneliği yok, bulutta anahtar yok, global Binance yok, kaldıraç/çekim yok."),
    ("Bölüm 4", "Tek parite + dar spot grid, martingale yok",
     "ui/strategy_mode.py grid_contract(), ui/quick_profit.py martingale gate",
     "tests/test_kapi_compliance.py",
     "BTC_TRY, aralık ≥ 4× komisyon (Meta önerisi: %1,5), max 5 katman (öneri: 4), zararda ek alım YOK."),
]


def main() -> int:
    tests = ["tests/test_kapi1.py", "tests/test_p0_musthave.py", "tests/test_kapi3_5.py",
             "tests/test_p2_drills.py", "tests/test_kapi8_9.py", "tests/test_p2_state.py",
             "tests/test_kapi_compliance.py", "tests/test_validation_stats.py"]
    r = subprocess.run([sys.executable, "-m", "pytest", *tests, "-q",
                        "--disable-warnings", "-p", "no:cacheprovider"],
                       cwd=str(ROOT), capture_output=True, text=True, timeout=240, check=False)
    ok = r.returncode == 0
    raw = (r.stdout + r.stderr)[-3000:]
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "KESIN_LOG.txt").write_text(raw, encoding="utf-8")

    lines = ["# KESİN SİSTEM TANIMI — KAPIT KANIT RAPORU", "",
             f"- Zaman: {time.strftime('%Y-%m-%d %H:%M:%S')}",
             f"- Test: **{'GEÇTİ' if ok else 'BAŞARISIZ'}**",
             "- Emir/ağ çağrısı: **YOK** — Canlı: **AÇILMADI** — Edge: **NO-GO**", "",
             "| Kapı | Tanım | Kod | Test | Beklenen | Sonuç |", "|---|---|---|---|---|---|"]
    for no, desc, code, test, expect in GATES + RULES:
        lines.append(f"| {no} | {desc} | {code} | `{test}` | {expect} | "
                     f"{'PASS' if ok else 'FAIL'} |")
    lines += ["", "Ham çıktı: `reports/KESIN_LOG.txt`", "",
              "NOT: Kapı 1 açık (paper kanıtı yok) — sistem paper-only kalır.",
              "Bu bir hata değil, belgenin öngördüğü güvenli durumdur."]
    (ROOT / "reports" / "KESIN_KANIT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    tab = ["# KESİN TESLİM TABLOSU (Kapı 1-10 + Bölüm 2/4)", "",
           "| # | Madde | Kod | Test | Sonuç |", "|---|---|---|---|---|"]
    for no, desc, code, test, _ in GATES + RULES:
        tab.append(f"| {no} | {desc} | {code} | {test} | {'GEÇTİ' if ok else 'BAŞARISIZ'} |")
    tab += ["", f"Tarih: {time.strftime('%Y-%m-%d %H:%M:%S')}",
            "Edge: NO-GO — Canlı: AÇILMADI — Gerçek emir: YOK"]
    (ROOT / "docs" / "KESIN_TESLIM.md").write_text("\n".join(tab) + "\n", encoding="utf-8")

    print(f"KESIN_TESLIM: {'PASS' if ok else 'FAIL'}")
    print("Raporlar: reports/KESIN_KANIT.md, reports/KESIN_LOG.txt, docs/KESIN_TESLIM.md")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

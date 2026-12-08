"""
P2 TESLİM KANITI — `python tests/p2_dogrula.py`
Bölüm 9-12 için kod + test + log kanıtı üretir.
Çıktı: reports/P2_KANIT.md, reports/P2_LOG.txt, docs/P2_TESLIM.md
HARD RULES: emir YOK, ağ emir çağrısı YOK, secret OKUNMAZ, canlı AÇILMAZ.
"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

ITEMS = [
    ("9.1", "Backtest doğruluğu",
     "borsa_bot/backtest.py:405-628, ui/quant_lab.py:233-263",
     "tests/test_p2_backtest.py",
     "Gerçek tarih + NET metrikler + walk-forward + look-ahead=0 + OOS kilitli + live_approved=false."),
    ("10.1", "Golden fixture + izolasyon",
     "tests/synthetic_fixture.py, tests/golden/THYAO_golden.csv, tests/conftest.py, .github/workflows/ci.yml",
     "tests/test_p2_tests.py",
     "395 iş günü, AL/SAT/stop/TP/kapanış senaryoları; ağ mock; canlı dosyalar izole; CI kritik sayfalar."),
    ("11.1", "Atomik state + audit",
     "ui/state_store.py (yeni), ui/tr_scalper.py, ui/autonomous*.py, ui/risk_brakes.py, ui/check_gate.py",
     "tests/test_p2_state.py",
     "tmp+fsync+replace, file lock, append-only audit (maskeli), TEK merkezi sayaç=2, 30 gün yedek temizliği."),
    ("12.1", "Runbook + drill",
     "docs/RUNBOOK.md, docs/FIRE_DRILL.md, launch_all.py",
     "tests/test_p2_drills.py",
     "6 drill (kill-switch, veri, 429/5xx, UNKNOWN, restart, aşırı emir) paper'da kanıtlı; canlı asla."),
]


def main() -> int:
    r = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_p2_backtest.py",
         "tests/test_p2_tests.py", "tests/test_p2_state.py", "tests/test_p2_drills.py", "-q",
         "--disable-warnings", "-p", "no:cacheprovider"],
        cwd=str(ROOT), capture_output=True, text=True, timeout=180, check=False,
    )
    ok = r.returncode == 0
    raw = (r.stdout + r.stderr)[-3000:]
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "P2_LOG.txt").write_text(raw, encoding="utf-8")

    lines = ["# P2 KANIT RAPORU — Bölüm 9-12", "",
             f"- Zaman: {time.strftime('%Y-%m-%d %H:%M:%S')}",
             f"- Test: **{'GEÇTİ' if ok else 'BAŞARISIZ'}**",
             "- Emir/ağ çağrısı: **YOK** — Canlı: **AÇILMADI**", "",
             "| # | Madde | Kod (dosya:satır) | Test | Beklenen | Sonuç |",
             "|---|---|---|---|---|---|"]
    for no, title, code, test, expect in ITEMS:
        lines.append(f"| {no} | {title} | {code} | `{test}` | {expect} | "
                     f"{'PASS' if ok else 'FAIL'} |")
    lines += ["", "Ham çıktı: `reports/P2_LOG.txt`"]
    (ROOT / "reports" / "P2_KANIT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    tab = ["# P2 TESLİM TABLOSU (Bölüm 9-12 — doldurulmuş)", "",
           "| # | Madde | Dosya:Satır | Test Adı | Sonuç |", "|---|---|---|---|---|"]
    for no, title, code, test, _ in ITEMS:
        tab.append(f"| {no} | {title} | {code} | {test} | {'GEÇTİ' if ok else 'BAŞARISIZ'} |")
    tab += ["", f"Tarih: {time.strftime('%Y-%m-%d %H:%M:%S')}",
            "Kanıt: `reports/P2_KANIT.md`, `reports/P2_LOG.txt`", "Canlı: **AÇILMADI**"]
    (ROOT / "docs" / "P2_TESLIM.md").write_text("\n".join(tab) + "\n", encoding="utf-8")

    print(f"P2_TESLIM: {'PASS' if ok else 'FAIL'}")
    print("Raporlar: reports/P2_KANIT.md, reports/P2_LOG.txt, docs/P2_TESLIM.md")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

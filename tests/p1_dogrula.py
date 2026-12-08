"""
P1 TESLİM KANITI — `python tests/p1_dogrula.py`

OTONOM-ALSAT-OLMADAN-ASLA.md Bölüm 6-8 için kod + test + log kanıtı üretir.
Çıktı: reports/P1_KANIT.md, reports/P1_LOG.txt, docs/P1_TESLIM.md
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
    {
        "no": "6.1", "title": "Risk referansları (kaymayan, fail-closed)",
        "code": ["ui/risk_brakes.py:31-54", "ui/risk_brakes.py:177-180",
                 "ui/risk_brakes.py:225-305", "ui/risk_brakes.py:342-398",
                 "ui/tr_scalper.py:659-667", "ui/risk_engine.py:229-288"],
        "tests": ["tests/test_p1_risk.py"],
        "expect": "day_open gün içinde yükselmez; peak günlük sıfırlanır; limit okunamazsa RED; "
                  "net K/Z esas; veri yoksa çöküş koruması alımı engeller; history kırpılmaz.",
    },
    {
        "no": "7.1", "title": "API anahtar güvenliği / hazırlık",
        "code": ["config.yaml security.*", "ui/notify.py privacy_status()"],
        "tests": ["tests/test_p1_privacy.py"],
        "expect": "withdraw_permission=false, IP allowlist doğrulanmadı uyarısı, "
                  "paper/live anahtar ayrımı; secret değeri log/rapora girmez.",
    },
    {
        "no": "7.2", "title": "Bildirim gizliliği",
        "code": ["ui/notify.py status_only()/send_notification()",
                 "ui/trade_notify.py", "ui/autonomous_ops.py _safe_payload()",
                 "app_pages/otonom_durum.py", "app_pages/ayarlar.py"],
        "tests": ["tests/test_p1_privacy.py"],
        "expect": "Kapalı kanalda gönderim yok; mesajlarda bakiye/K/Z/emir ID/miktar YOK; "
                  "tüm UI test düğmeleri merkezi kanaldan.",
    },
    {
        "no": "8.1", "title": "TR veri kaynağı / fail-closed",
        "code": ["ui/binance_tr_bot.py KLINES_BASE/data_freshness/clock_synced",
                 "ui/quant_lab.py", "ui/micro_engine.py", "ui/order_flow.py",
                 "ui/live_feed.py is_fresh()", "ui/ws_feed.py is_fresh()"],
        "tests": ["tests/test_p1_data.py"],
        "expect": "Global Binance market URL yok; bayat/eksik veri RED; 429→HALT+retry yok; "
                  "-1021→saat senkronu olmadan emir yok.",
    },
]


def main() -> int:
    r = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_p1_risk.py",
         "tests/test_p1_privacy.py", "tests/test_p1_data.py", "-q",
         "--disable-warnings", "-p", "no:cacheprovider"],
        cwd=str(ROOT), capture_output=True, text=True, timeout=180, check=False,
    )
    ok = r.returncode == 0
    raw = (r.stdout + r.stderr)[-3000:]
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "P1_LOG.txt").write_text(raw, encoding="utf-8")

    lines = [
        "# P1 KANIT RAPORU — OTONOM-ALSAT-OLMADAN-ASLA.md Bölüm 6-8", "",
        f"- Zaman: {time.strftime('%Y-%m-%d %H:%M:%S')}",
        f"- Test: **{'GEÇTİ' if ok else 'BAŞARISIZ'}**",
        "- Emir/ağ çağrısı: **YOK** — Canlı: **AÇILMADI**", "",
        "| # | Madde | Kod (dosya:satır) | Test | Beklenen | Sonuç |",
        "|---|---|---|---|---|---|",
    ]
    for it in ITEMS:
        lines.append(
            f"| {it['no']} | {it['title']} | {', '.join(it['code'])} | "
            f"{', '.join('`'+t+'`' for t in it['tests'])} | {it['expect']} | "
            f"{'PASS' if ok else 'FAIL'} |"
        )
    lines += ["", "Ham çıktı: `reports/P1_LOG.txt`"]
    (ROOT / "reports" / "P1_KANIT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    tab = ["# P1 TESLİM TABLOSU (Bölüm 6-8 — doldurulmuş)", "",
           "| # | Madde | Dosya:Satır | Test Adı | Sonuç |", "|---|---|---|---|---|"]
    for it in ITEMS:
        tab.append(f"| {it['no']} | {it['title']} | {', '.join(it['code'])} | "
                   f"{', '.join(it['tests'])} | {'GEÇTİ' if ok else 'BAŞARISIZ'} |")
    tab += ["", f"Tarih: {time.strftime('%Y-%m-%d %H:%M:%S')}",
            "Kanıt: `reports/P1_KANIT.md`, `reports/P1_LOG.txt`", "Canlı: **AÇILMADI**"]
    (ROOT / "docs" / "P1_TESLIM.md").write_text("\n".join(tab) + "\n", encoding="utf-8")

    print(f"P1_TESLIM: {'PASS' if ok else 'FAIL'}")
    print("Raporlar: reports/P1_KANIT.md, reports/P1_LOG.txt, docs/P1_TESLIM.md")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

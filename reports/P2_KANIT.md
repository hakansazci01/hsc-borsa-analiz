# P2 KANIT RAPORU — Bölüm 9-12

- Zaman: 2026-11-24 04:59:43
- Test: **GEÇTİ**
- Emir/ağ çağrısı: **YOK** — Canlı: **AÇILMADI**

| # | Madde | Kod (dosya:satır) | Test | Beklenen | Sonuç |
|---|---|---|---|---|---|
| 9.1 | Backtest doğruluğu | borsa_bot/backtest.py:405-628, ui/quant_lab.py:233-263 | `tests/test_p2_backtest.py` | Gerçek tarih + NET metrikler + walk-forward + look-ahead=0 + OOS kilitli + live_approved=false. | PASS |
| 10.1 | Golden fixture + izolasyon | tests/synthetic_fixture.py, tests/golden/THYAO_golden.csv, tests/conftest.py, .github/workflows/ci.yml | `tests/test_p2_tests.py` | 395 iş günü, AL/SAT/stop/TP/kapanış senaryoları; ağ mock; canlı dosyalar izole; CI kritik sayfalar. | PASS |
| 11.1 | Atomik state + audit | ui/state_store.py (yeni), ui/tr_scalper.py, ui/autonomous*.py, ui/risk_brakes.py, ui/check_gate.py | `tests/test_p2_state.py` | tmp+fsync+replace, file lock, append-only audit (maskeli), TEK merkezi sayaç=2, 30 gün yedek temizliği. | PASS |
| 12.1 | Runbook + drill | docs/RUNBOOK.md, docs/FIRE_DRILL.md, launch_all.py | `tests/test_p2_drills.py` | 6 drill (kill-switch, veri, 429/5xx, UNKNOWN, restart, aşırı emir) paper'da kanıtlı; canlı asla. | PASS |

Ham çıktı: `reports/P2_LOG.txt`

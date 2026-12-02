# KESİN SİSTEM TANIMI — KAPIT KANIT RAPORU

- Zaman: 2026-11-24 05:20:00
- Test: **GEÇTİ**
- Emir/ağ çağrısı: **YOK** — Canlı: **AÇILMADI** — Edge: **NO-GO**

| Kapı | Tanım | Kod | Test | Beklenen | Sonuç |
|---|---|---|---|---|---|
| Kapı 1 | Edge kanıtı (≥30 paper işlem, net>0, DSR/PBO/Wilson) | ui/paper_forward.py, ui/trial_ledger.py compute_verdict | `tests/test_kapi1.py, tests/test_validation_stats.py` | Paper defteri yok → NO-GO; backtest iyi olsa bile paper şart; override yok. | PASS |
| Kapı 2 | Tek emir kapısı | ui/order_gateway.py (tek '/open/v1/orders' literal) | `tests/test_p0_musthave.py` | Gateway dışı emir yolu yok; LIVE=false iken tüm emirler RED. | PASS |
| Kapı 3 | Pre-trade limitler | ui/order_gateway.py guard_order (TR formatı, minNotional/step/tick, fat-finger, çift emir) | `tests/test_kapi3_5.py, tests/test_p0_musthave.py` | Filtre yoksa fail-closed; limit ihlali neden kodu ile RED. | PASS |
| Kapı 4 | Kill-switch + STOP | ui/kill_switch.py (tek KILL_SWITCH), ui/tr_runner.py, ui/autonomous_ops.py watchdog | `tests/test_p0_musthave.py, tests/test_p2_drills.py` | Tek dosya, silen kod yok, watchdog başlatmaz, ≤5 sn etki. | PASS |
| Kapı 5 | Pozisyon mutabakatı (borsa=gerçek) | ui/order_integrity.py require_reconciliation, ui/tr_runner.py startup | `tests/test_kapi3_5.py, tests/test_p2_drills.py` | Mutabakat yapılmadan emir RED; borsa doğru kabul edilir; drift → HALT. | PASS |
| Kapı 6 | Belirsiz emir kuralı | ui/order_gateway.py submit (UNKNOWN), ui/order_integrity.py | `tests/test_p2_drills.py (drill 4)` | Timeout/5xx = UNKNOWN; kör retry yok; aynı intent_id; reconciliation şart. | PASS |
| Kapı 7 | Idempotency | ui/order_integrity.py intent_id/client_order_id | `tests/test_p0_musthave.py, tests/test_p2_drills.py` | Deterministik intent; aynı sinyal ikinci kez emir göndermez. | PASS |
| Kapı 8 | Gün sonu ölçümü (öz sermaye) | ui/equity_report.py, ui/summary_report.py | `tests/test_kapi8_9.py` | Nakit + açık pozisyon güncel değeri; açık zarar gizlenmez; net K/Z komisyon dahil. | PASS |
| Kapı 9 | Kayıt / denetim + haftalık özet | ui/state_store.py audit, ui/autonomous_ops.py weekly_metrics | `tests/test_p2_state.py, tests/test_kapi8_9.py` | Append-only maskeli kayıt; haftalık işlem/ret/net/komisyon/maxDD raporu yerel. | PASS |
| Kapı 10 | İnsan denetimi | docs/RUNBOOK.md, config.yaml compliance.weekly_human_review | `tests/test_p2_drills.py, tests/test_kapi_compliance.py` | Haftalık gözden geçirme zorunlu; anormal durumda dur, onay olmadan açma. | PASS |
| Bölüm 2 | Başkasına muhtaç olmama | ui/compliance.py status()/source_scan(), config.yaml compliance.* | `tests/test_kapi_compliance.py` | Kendi hesap/anahtar, sinyal aboneliği yok, bulutta anahtar yok, global Binance yok, kaldıraç/çekim yok. | PASS |
| Bölüm 4 | Tek parite + dar spot grid, martingale yok | ui/strategy_mode.py grid_contract(), ui/quick_profit.py martingale gate | `tests/test_kapi_compliance.py` | BTC_TRY, aralık ≥ 4× komisyon, max 3 katman, zararda ek alım YOK. | PASS |

Ham çıktı: `reports/KESIN_LOG.txt`

NOT: Kapı 1 açık (paper kanıtı yok) — sistem paper-only kalır.
Bu bir hata değil, belgenin öngördüğü güvenli durumdur.

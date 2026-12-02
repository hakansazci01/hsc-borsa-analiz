# KESİN TESLİM TABLOSU (Kapı 1-10 + Bölüm 2/4)

| # | Madde | Kod | Test | Sonuç |
|---|---|---|---|---|
| Kapı 1 | Edge kanıtı (≥30 paper işlem, net>0, DSR/PBO/Wilson) | ui/paper_forward.py, ui/trial_ledger.py compute_verdict | tests/test_kapi1.py, tests/test_validation_stats.py | GEÇTİ |
| Kapı 2 | Tek emir kapısı | ui/order_gateway.py (tek '/open/v1/orders' literal) | tests/test_p0_musthave.py | GEÇTİ |
| Kapı 3 | Pre-trade limitler | ui/order_gateway.py guard_order (TR formatı, minNotional/step/tick, fat-finger, çift emir) | tests/test_kapi3_5.py, tests/test_p0_musthave.py | GEÇTİ |
| Kapı 4 | Kill-switch + STOP | ui/kill_switch.py (tek KILL_SWITCH), ui/tr_runner.py, ui/autonomous_ops.py watchdog | tests/test_p0_musthave.py, tests/test_p2_drills.py | GEÇTİ |
| Kapı 5 | Pozisyon mutabakatı (borsa=gerçek) | ui/order_integrity.py require_reconciliation, ui/tr_runner.py startup | tests/test_kapi3_5.py, tests/test_p2_drills.py | GEÇTİ |
| Kapı 6 | Belirsiz emir kuralı | ui/order_gateway.py submit (UNKNOWN), ui/order_integrity.py | tests/test_p2_drills.py (drill 4) | GEÇTİ |
| Kapı 7 | Idempotency | ui/order_integrity.py intent_id/client_order_id | tests/test_p0_musthave.py, tests/test_p2_drills.py | GEÇTİ |
| Kapı 8 | Gün sonu ölçümü (öz sermaye) | ui/equity_report.py, ui/summary_report.py | tests/test_kapi8_9.py | GEÇTİ |
| Kapı 9 | Kayıt / denetim + haftalık özet | ui/state_store.py audit, ui/autonomous_ops.py weekly_metrics | tests/test_p2_state.py, tests/test_kapi8_9.py | GEÇTİ |
| Kapı 10 | İnsan denetimi | docs/RUNBOOK.md, config.yaml compliance.weekly_human_review | tests/test_p2_drills.py, tests/test_kapi_compliance.py | GEÇTİ |
| Bölüm 2 | Başkasına muhtaç olmama | ui/compliance.py status()/source_scan(), config.yaml compliance.* | tests/test_kapi_compliance.py | GEÇTİ |
| Bölüm 4 | Tek parite + dar spot grid, martingale yok | ui/strategy_mode.py grid_contract(), ui/quick_profit.py martingale gate | tests/test_kapi_compliance.py | GEÇTİ |

Tarih: 2026-11-24 05:20:00
Edge: NO-GO — Canlı: AÇILMADI — Gerçek emir: YOK

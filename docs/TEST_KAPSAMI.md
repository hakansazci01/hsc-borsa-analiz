# Test kapsamı raporu

- Kaynak modül: 587
- Testi olan: 516
- Kaba kapsam: %87.9
- Testi olmayan: 71

## Testi olmayan ilk 20 (önem: dosya boyutu)

| # | Modül | Satır |
|---|---|---|
| 1 | `ui/amm.py` | 522 |
| 2 | `backend/app/services/optimization.py` | 501 |
| 3 | `ui/learning_engine.py` | 379 |
| 4 | `backend/app/core/security.py` | 486 |
| 5 | `ui/visual.py` | 314 |
| 6 | `backend/app/services/experiment.py` | 423 |
| 7 | `ui/decision_explain.py` | 324 |
| 8 | `ui/components.py` | 323 |
| 9 | `ui/agent.py` | 318 |
| 10 | `ui/intraday.py` | 281 |
| 11 | `backend/app/services/alarm_service.py` | 284 |
| 12 | `ui/performance.py` | 270 |
| 13 | `ui/config_doctor.py` | 258 |
| 14 | `ui/reporting_engine.py` | 259 |
| 15 | `ui/summary_report.py` | 215 |
| 16 | `ui/assistant.py` | 216 |
| 17 | `ui/trade_engine.py` | 235 |
| 18 | `ui/order_ticket.py` | 169 |
| 19 | `ui/scheduler.py` | 215 |
| 20 | `ui/signal_display.py` | 171 |

## Modül başına test dosyaları

| Modül | Test dosyaları |
|---|---|
| `backend/app/core/action_feedback.py` | `app\test\action_feedback_test.dart`, `tests\test_action_feedback.py` |
| `backend/app/core/archive_status.py` | — |
| `backend/app/core/audit_report.py` | `app\test\audit_report_test.dart`, `tests\test_audit_report.py` |
| `backend/app/core/bot_audit.py` | `tests\test_bot_audit.py` |
| `backend/app/core/change_notifier.py` | `tests\test_change_notifier.py` |
| `backend/app/core/chart_service.py` | `app\test\offline_cache_test.dart` |
| `backend/app/core/command_ttl.py` | `tests\test_command_ttl.py`, `tests\test_e2e_two_device_chain.py` |
| `backend/app/core/compliance.py` | `tests\test_faz3_5.py`, `tests\test_kapi_compliance.py` |
| `backend/app/core/config.py` | `tests\test_backend_step1.py`, `tests\test_bybit_endpoints.py`, `tests\test_bybit_venue.py`, `tests\test_contracts.py`, `tests\test_golden.py`, `tests\test_guvenlik_regresyon.py`, `tests\test_islevsel_tur_2026_12_18.py`, `tests\test_olasilik_motor.py`, `tests\test_p0_20_uretim_hatti.py`, `tests\test_p0_49_emir_mutabakat.py`, `tests\test_p2_backtest.py`, `tests\test_p2_tests.py`, `tests\test_risk_cost_stats.py` |
| `backend/app/core/container.py` | — |
| `backend/app/core/daily_digest.py` | `app\test\daily_digest_test.dart`, `tests\test_daily_digest.py` |
| `backend/app/core/data_freshness.py` | `tests\test_data_freshness.py`, `tests\test_data_reliability.py`, `tests\test_global_markets.py`, `tests\test_is3_gozlemlenebilirlik.py`, `tests\test_is3_veri_tazeligi.py` |
| `backend/app/core/database.py` | `tests\test_p0_14_trade_sql.py` |
| `backend/app/core/decision_audit.py` | `tests\test_decision_audit.py`, `tests\test_health_panel.py`, `tests\test_p0_37_maliyet_esigi.py`, `tests\test_run_history.py`, `tests\test_weekly_summary.py` |
| `backend/app/core/decision_journal.py` | `tests\test_decision_journal.py` |
| `backend/app/core/evidence_archive.py` | `tests\test_evidence_archive.py` |
| `backend/app/core/evidence_chain.py` | `tests\test_evidence_chain.py` |
| `backend/app/core/evidence_suggest.py` | `app\test\evidence_suggest_test.dart`, `tests\test_evidence_suggest.py` |
| `backend/app/core/experiment_config.py` | `tests\test_experiment_config.py` |
| `backend/app/core/experiment_log.py` | `app\test\experiment_log_test.dart`, `tests\test_evidence_suggest.py`, `tests\test_experiment_log.py`, `tests\test_go_gap.py` |
| `backend/app/core/experiment_plan.py` | `app\test\experiment_plan_test.dart`, `tests\test_evidence_suggest.py`, `tests\test_experiment_config.py`, `tests\test_experiment_log.py`, `tests\test_experiment_plan.py`, `tests\test_go_gap.py` |
| `backend/app/core/export.py` | `app\test\export_test.dart`, `tests\test_export.py` |
| `backend/app/core/global_markets.py` | `app\test\global_markets_test.dart`, `tests\test_global_markets.py` |
| `backend/app/core/go_gap.py` | `app\test\go_gap_test.dart`, `tests\test_go_gap.py` |
| `backend/app/core/idempotency.py` | `tests\test_orchestrator_lock.py`, `tests\test_real_integration.py` |
| `backend/app/core/install_bridge.py` | `app\test\install_bridge_test.dart`, `tests\test_install_bridge.py`, `tests\test_install_download_flow.py`, `tests\test_mobile_install_wizard.py` |
| `backend/app/core/latency.py` | `tests\test_latency_budget.py` |
| `backend/app/core/lock.py` | `tests\test_orchestrator_lock.py`, `tests\test_real_integration.py` |
| `backend/app/core/middleware.py` | — |
| `backend/app/core/mobil_onay_api.py` | `tests\test_is4_api.py`, `tests\test_p0_66_mobil_onay.py` |
| `backend/app/core/param_versions.py` | `app\test\param_versions_test.dart`, `tests\test_param_versions.py` |
| `backend/app/core/perf_dashboard.py` | `tests\test_perf_dashboard.py` |
| `backend/app/core/performance_panel.py` | `app\test\performance_panel_test.dart`, `tests\test_performance_panel.py` |
| `backend/app/core/pnl.py` | `tests\test_p0_13_tek_pnl.py` |
| `backend/app/core/portfolio.py` | `app\test\offline_cache_test.dart`, `app\test\portfolio_test.dart`, `tests\test_p0_19_signal_contract.py`, `tests\test_portfolio.py`, `tests\test_portfolio_feed.py` |
| `backend/app/core/price_crosscheck.py` | `app\test\price_crosscheck_test.dart`, `tests\test_btc_asistan.py`, `tests\test_fiyat_capraz.py`, `tests\test_price_crosscheck.py` |
| `backend/app/core/protocol.py` | `app\test\protocol_test.dart`, `app\test\ws_client_test.dart`, `tests\test_command_ttl.py`, `tests\test_e2e_two_device_chain.py`, `tests\test_orchestrator_protocol.py`, `tests\test_soak_buffer.py` |
| `backend/app/core/rate_limit.py` | `tests\test_orchestrator_rate_limit.py` |
| `backend/app/core/regression_alerts.py` | `tests\test_regression_alerts.py` |
| `backend/app/core/report_text.py` | `tests\test_report_modules.py`, `tests\test_report_text.py` |
| `backend/app/core/resilience.py` | `tests\test_resilience.py` |
| `backend/app/core/risk_metrics.py` | `tests\test_risk_metrics.py` |
| `backend/app/core/run_history.py` | `app\test\run_history_test.dart`, `tests\test_run_history.py` |
| `backend/app/core/security.py` | — |
| `backend/app/core/services.py` | `tests\test_api_saglamlastirma.py`, `tests\test_data_feeds_bist.py`, `tests\test_emir_kimligi_idempotent.py`, `tests\test_fcm_push.py`, `tests\test_is3_acil_durdurma.py`, `tests\test_is3_backtest_parite.py`, `tests\test_is4_api.py`, `tests\test_koruma_surucusu_atomic.py`, `tests\test_p0_23_paper_motoru.py`, `tests\test_p0_27_fiyat_kaynagi.py`, `tests\test_p0_27_server_stop.py`, `tests\test_p0_27_surucu_dongu.py`, `tests\test_p0_49_emir_mutabakat.py`, `tests\test_p0_51_oco_yoklama.py`, `tests\test_paper_kismi_kar.py`, `tests\test_signal_engine.py` |
| `backend/app/core/setup_code.py` | `app\test\setup_code_cross_test.dart`, `app\test\setup_code_test.dart`, `tests\test_kimlik_yonetimi.py`, `tests\test_setup_code.py` |
| `backend/app/core/suggestions.py` | `app\test\suggestions_test.dart` |
| `backend/app/core/system_overview.py` | `tests\test_system_overview.py` |
| `backend/app/core/timeframe_analysis.py` | `tests\test_timeframe_analysis.py` |
| `backend/app/core/trade_repo.py` | `tests\test_p0_14_trade_sql.py` |
| `backend/app/core/weekly_summary.py` | `tests\test_weekly_summary.py` |
| `backend/app/db/connections.py` | `tests\test_backend_step1.py` |
| `backend/app/main.py` | `app\test\widget_test.dart`, `tests\test_action_feedback.py`, `tests\test_alert_notify.py`, `tests\test_alert_scheduler.py`, `tests\test_api_saglamlastirma.py`, `tests\test_app_version.py`, `tests\test_audit_report.py`, `tests\test_backend_step1.py`, `tests\test_bist_quote.py`, `tests\test_bot_audit.py`, `tests\test_change_notifier.py`, `tests\test_command_ttl.py`, `tests\test_copy_trading.py`, `tests\test_cross_platform_parity.py`, `tests\test_daily_digest.py`, `tests\test_data_freshness.py`, `tests\test_data_reliability.py`, `tests\test_decision_audit.py`, `tests\test_decision_journal.py`, `tests\test_deploy_checklist.py`, `tests\test_e2e_two_device_chain.py`, `tests\test_endpoint_safety_contract.py`, `tests\test_evidence_archive.py`, `tests\test_evidence_chain.py`, `tests\test_evidence_suggest.py`, `tests\test_experiment_config.py`, `tests\test_experiment_log.py`, `tests\test_experiment_plan.py`, `tests\test_export.py`, `tests\test_fcm_push.py`, `tests\test_gate_alerts.py`, `tests\test_global_markets.py`, `tests\test_go_gap.py`, `tests\test_guvenlik_regresyon.py`, `tests\test_health_panel.py`, `tests\test_install_bridge.py`, `tests\test_install_download_flow.py`, `tests\test_is4_api.py`, `tests\test_latency_budget.py`, `tests\test_log_rotation.py`, `tests\test_mcp_server.py`, `tests\test_mobil_surum.py`, `tests\test_mobile_session.py`, `tests\test_orchestrator_protocol.py`, `tests\test_order_gate_kill_switch.py`, `tests\test_p0_13_tek_pnl.py`, `tests\test_p0_14_trade_sql.py`, `tests\test_p0_65_health_version.py`, `tests\test_p0_66_mobil_onay.py`, `tests\test_param_versions.py`, `tests\test_perf_dashboard.py`, `tests\test_performance_panel.py`, `tests\test_portfolio.py`, `tests\test_portfolio_feed.py`, `tests\test_price_crosscheck.py`, `tests\test_regression_alerts.py`, `tests\test_report_modules.py`, `tests\test_report_text.py`, `tests\test_resilience.py`, `tests\test_risk_metrics.py`, `tests\test_run_history.py`, `tests\test_safety_contract.py`, `tests\test_setup_code.py`, `tests\test_sinyal_market.py`, `tests\test_suggestion_engine.py`, `tests\test_system_overview.py`, `tests\test_tax_lot_export.py`, `tests\test_tetikleyici.py`, `tests\test_timeframe_analysis.py`, `tests\test_turkce_metinler.py`, `tests\test_uzak_erisim.py`, `tests\test_watch_alerts.py`, `tests\test_weekly_summary.py`, `tests\test_yasal_sayfa.py` |
| `backend/app/services/alarm_service.py` | — |
| `backend/app/services/data_feeds.py` | `tests\test_data_feeds_bist.py` |
| `backend/app/services/experiment.py` | — |
| `backend/app/services/fcm_push.py` | `tests\test_api_saglamlastirma.py`, `tests\test_fcm_push.py` |
| `backend/app/services/install_bridge.py` | `app\test\install_bridge_test.dart`, `tests\test_install_bridge.py`, `tests\test_install_download_flow.py`, `tests\test_mobile_install_wizard.py` |
| `backend/app/services/koruma_surucusu.py` | `tests\test_koruma_surucusu_atomic.py`, `tests\test_p0_27_fiyat_kaynagi.py`, `tests\test_p0_27_server_stop.py`, `tests\test_p0_27_surucu_dongu.py`, `tests\test_p0_49_emir_mutabakat.py`, `tests\test_p0_51_oco_yoklama.py` |
| `backend/app/services/optimization.py` | — |
| `backend/app/services/paper_engine.py` | `tests\test_emir_kimligi_idempotent.py`, `tests\test_is3_acil_durdurma.py`, `tests\test_is3_backtest_parite.py`, `tests\test_is4_api.py`, `tests\test_p0_23_paper_motoru.py`, `tests\test_paper_kismi_kar.py` |
| `backend/app/services/portfolio.py` | `app\test\offline_cache_test.dart`, `app\test\portfolio_test.dart`, `tests\test_p0_19_signal_contract.py`, `tests\test_portfolio.py`, `tests\test_portfolio_feed.py` |
| `backend/app/services/signal_engine.py` | `tests\test_signal_engine.py` |
| `backend/app/workers/outbox.py` | `tests\test_orchestrator_outbox.py`, `tests\test_real_integration.py` |
| `backend/app/ws/manager.py` | `tests\test_orchestrator_protocol.py` |
| `ui/ab_test.py` | `tests\test_ab_test.py` |
| `ui/access_audit.py` | `tests\test_access_audit.py` |
| `ui/accessibility.py` | `tests\test_accessibility.py` |
| `ui/acil_denetim.py` | `tests\test_acil_denetim.py` |
| `ui/action_feedback.py` | `app\test\action_feedback_test.dart`, `tests\test_action_feedback.py` |
| `ui/action_trace.py` | `tests\test_action_trace.py` |
| `ui/admin_gozlem.py` | `tests\test_admin_gozlem.py` |
| `ui/admin_panel.py` | `tests\test_admin_panel.py`, `tests\test_is4_panel.py` |
| `ui/advanced_market.py` | `tests\test_advanced_market.py` |
| `ui/adverse_integration.py` | `tests\test_adverse_integration.py` |
| `ui/adverse_selection.py` | `tests\test_adverse_selection.py` |
| `ui/ag_durumu.py` | `tests\test_ag_durumu.py` |
| `ui/agent.py` | — |
| `ui/agent_status.py` | `tests\test_agent_status.py` |
| `ui/ai_analyst.py` | — |
| `ui/akilli_giris.py` | `tests\test_akilli_giris.py`, `tests\test_olasilik_motor.py` |
| `ui/akilli_yaptirim.py` | `tests\test_akilli_yaptirim.py`, `tests\test_olasilik_motor.py`, `tests\test_p0_59_ledger_alanlari.py` |
| `ui/alert_feed.py` | `tests\test_alert_feed.py`, `tests\test_alert_scheduler.py` |
| `ui/alert_scheduler.py` | `tests\test_alert_scheduler.py` |
| `ui/alert_text.py` | `tests\test_alert_text.py` |
| `ui/alpha_decay.py` | `tests\test_alpha_decay.py` |
| `ui/amm.py` | — |
| `ui/amm_validation.py` | — |
| `ui/anahtar_kasasi.py` | `tests\test_p0_68_anahtar_kasasi.py` |
| `ui/anomaly_detection.py` | `tests\test_anomaly_detection.py` |
| `ui/api_dogrulama.py` | `tests\test_api_dogrulama.py` |
| `ui/api_keys.py` | `tests\test_p0_68_anahtar_kasasi.py` |
| `ui/arbitraj.py` | `tests\test_grid_ve_arbitraj.py` |
| `ui/assistant.py` | — |
| `ui/audit.py` | `tests\test_p0_19_signal_contract.py`, `tests\test_p0_20_uretim_hatti.py`, `tests\test_p0_21_giris_kilidi.py`, `tests\test_p0_22_gecikme.py`, `tests\test_p0_24_parametre_kaynagi.py` |
| `ui/audit_log.py` | `tests\test_alert_scheduler.py`, `tests\test_audit_cross_lock.py`, `tests\test_cancel_clock.py`, `tests\test_cancel_emergency.py`, `tests\test_maker_iptal_izi.py`, `tests\test_p0_19_signal_contract.py`, `tests\test_p0_20_uretim_hatti.py`, `tests\test_p0_21_giris_kilidi.py`, `tests\test_p0_22_gecikme.py`, `tests\test_p0_24_parametre_kaynagi.py`, `tests\test_p0_27_server_stop.py`, `tests\test_panel_cancel_gate.py` |
| `ui/audit_report.py` | `app\test\audit_report_test.dart`, `tests\test_audit_report.py` |
| `ui/auth.py` | `tests\test_admin_gozlem.py`, `tests\test_alert_scheduler.py`, `tests\test_alert_summary_mobile.py`, `tests\test_app_flow.py`, `tests\test_audit_cross_lock.py`, `tests\test_bot_features.py`, `tests\test_duplicate_alert_ui.py`, `tests\test_experiment_config.py`, `tests\test_faz2_audit.py`, `tests\test_final_integrity.py`, `tests\test_gercek_veri_paper_test.py`, `tests\test_kanit_biriktirme.py`, `tests\test_kimlik_yonetimi.py`, `tests\test_legal_consent.py`, `tests\test_live_guard.py`, `tests\test_maker_iptal_izi.py`, `tests\test_nightly_hyperopt.py`, `tests\test_p0_21_giris_kilidi.py`, `tests\test_p0_23_paper_motoru.py`, `tests\test_p0_54_parola_sayaci.py`, `tests\test_p2_state.py`, `tests\test_p2_tests.py`, `tests\test_qa_sweep.py`, `tests\test_sinyal_market.py`, `tests\test_strateji_pazari.py`, `tests\test_telegram_control.py`, `tests\test_telegram_feed.py`, `tests\test_tetikleyici.py`, `tests\test_watch_symbol_ui.py`, `tests\test_webhook_receiver.py` |
| `ui/auto_open.py` | `tests\test_live_guard.py` |
| `ui/auto_optimize.py` | `tests\test_live_guard.py` |
| `ui/auto_refresh.py` | `tests\test_auto_refresh.py` |
| `ui/autonomous.py` | `tests\test_health_report_diagnostics.py`, `tests\test_live_guard.py`, `tests\test_sistem_sagligi.py`, `tests\test_user_labels.py` |
| `ui/autonomous_ops.py` | `tests\test_health_report_diagnostics.py`, `tests\test_kapi8_9.py`, `tests\test_live_guard.py`, `tests\test_p0_27_server_stop.py`, `tests\test_p0_27_surucu_dongu.py`, `tests\test_p0_musthave.py`, `tests\test_p1_privacy.py`, `tests\test_p1_risk.py`, `tests\test_p2_drills.py` |
| `ui/autonomous_runner.py` | — |
| `ui/autonomous_scheduler.py` | `tests\test_faz2_audit.py`, `tests\test_islevsel_tur_2026_12_18.py`, `tests\test_scheduler_retry.py`, `tests\test_sistem_sagligi.py` |
| `ui/aylik_ozet.py` | `tests\test_aylik_ozet.py` |
| `ui/backtest_parite.py` | `tests\test_is3_backtest_parite.py` |
| `ui/backtest_scorecard.py` | `tests\test_backtest_scorecard.py` |
| `ui/backup_crypto.py` | `tests\test_geri_yukleme_dogrula.py`, `tests\test_p0_18_sifreli_yedek.py`, `tests\test_p0_68_anahtar_kasasi.py`, `tests\test_parola_degistir.py`, `tests\test_yedek_yeniden_paketle.py` |
| `ui/backup_recovery.py` | `tests\test_backup_recovery.py`, `tests\test_p0_18_sifreli_yedek.py`, `tests\test_p0_54_parola_sayaci.py`, `tests\test_p0_68b_sir_izinleri.py`, `tests\test_yedek_otomasyonu.py`, `tests\test_yedek_yeniden_paketle.py` |
| `ui/bar_replay.py` | `tests\test_bar_replay.py` |
| `ui/basari_analizi.py` | `tests\test_basari_analizi.py` |
| `ui/batch_analysis.py` | — |
| `ui/benchmark.py` | — |
| `ui/bildirim_tercihleri.py` | `tests\test_bildirim_tercihleri.py` |
| `ui/bildirimler.py` | `tests\test_bildirimler.py`, `tests\test_is3_bildirim_ozet.py`, `tests\test_is3_mutabakat.py`, `tests\test_is3_risk_limitleri.py`, `tests\test_takilma_uyarisi.py` |
| `ui/binance_tr_bot.py` | `tests\test_alert_feed.py`, `tests\test_app_version.py`, `tests\test_btc_asistan.py`, `tests\test_bybit_endpoints.py`, `tests\test_bybit_venue.py`, `tests\test_cancel_clock.py`, `tests\test_cancel_emergency.py`, `tests\test_fee_guard.py`, `tests\test_gercek_veri_paper_test.py`, `tests\test_live_guard.py`, `tests\test_maker_iptal_izi.py`, `tests\test_otonom_durum_paneli.py`, `tests\test_p0_19_signal_contract.py`, `tests\test_p0_20_uretim_hatti.py`, `tests\test_p0_22_gecikme.py`, `tests\test_p0_musthave.py`, `tests\test_p1_data.py`, `tests\test_p2_drills.py`, `tests\test_panel_cancel_gate.py`, `tests\test_profit_engine.py` |
| `ui/bist_maliyet.py` | `tests\test_bist_maliyet.py` |
| `ui/bist_tarama.py` | `tests\test_bist_tarama.py` |
| `ui/bist_universe.py` | — |
| `ui/bnb_public_data.py` | `tests\test_bnb_public_data.py`, `tests\test_quote_currency.py`, `tests\test_tr_book.py` |
| `ui/bnb_try_donusum.py` | `tests\test_bnb_try_donusum.py`, `tests\test_otonom_fonlama.py` |
| `ui/borsa_adapter.py` | `tests\test_borsa_adapter.py` |
| `ui/bot_audit.py` | `tests\test_bot_audit.py` |
| `ui/breadth.py` | — |
| `ui/broker.py` | `tests\test_live_guard.py` |
| `ui/btc_asistan.py` | `tests\test_btc_asistan.py` |
| `ui/btc_asistan_runner.py` | `tests\test_btc_asistan.py` |
| `ui/capacity_impact.py` | `tests\test_capacity_impact.py` |
| `ui/capital_preservation.py` | `tests\test_capital_preservation.py` |
| `ui/change_notifier.py` | `tests\test_change_notifier.py` |
| `ui/changelog.py` | `tests\test_changelog.py` |
| `ui/chart_alarm.py` | `tests\test_chart_alarm.py` |
| `ui/chart_drawings.py` | `tests\test_chart_drawings.py` |
| `ui/check_gate.py` | `tests\test_haftalik_zarar.py`, `tests\test_live_guard.py`, `tests\test_p0_musthave.py`, `tests\test_p2_drills.py` |
| `ui/cikis_fiyati.py` | `tests\test_p0_40_cikis_fiyati.py` |
| `ui/clipboard.py` | `tests\test_mobile_install_wizard.py` |
| `ui/coklu_test.py` | `tests\test_coklu_test.py` |
| `ui/compliance.py` | `tests\test_faz3_5.py`, `tests\test_kapi_compliance.py`, `tests\test_meta_bridge.py` |
| `ui/components.py` | — |
| `ui/config.py` | `tests\test_backend_step1.py`, `tests\test_bybit_endpoints.py`, `tests\test_bybit_venue.py`, `tests\test_contracts.py`, `tests\test_golden.py`, `tests\test_guvenlik_regresyon.py`, `tests\test_islevsel_tur_2026_12_18.py`, `tests\test_olasilik_motor.py`, `tests\test_p0_20_uretim_hatti.py`, `tests\test_p0_49_emir_mutabakat.py`, `tests\test_p2_backtest.py`, `tests\test_p2_tests.py`, `tests\test_risk_cost_stats.py` |
| `ui/config_audit.py` | `tests\test_config_audit.py` |
| `ui/config_changelog.py` | `tests\test_config_changelog.py` |
| `ui/config_doctor.py` | — |
| `ui/config_sema.py` | `tests\test_config_sema.py`, `tests\test_kaos.py` |
| `ui/connors.py` | — |
| `ui/consent_guard.py` | `tests\test_consent_guard.py`, `tests\test_on_yetki.py`, `tests\test_p0_12_tek_yetki.py` |
| `ui/control_merge.py` | `tests\test_control_merge.py` |
| `ui/copy_trading.py` | `tests\test_copy_trading.py` |
| `ui/core.py` | `app\test\accessibility_prefs_test.dart`, `app\test\action_feedback_test.dart`, `app\test\activity_badge_test.dart`, `app\test\app_update_test.dart`, `app\test\audit_report_test.dart`, `app\test\changes_test.dart`, `app\test\connection_timeout_test.dart`, `app\test\daily_digest_test.dart`, `app\test\data_dir_test.dart`, `app\test\data_reliability_test.dart`, `app\test\decisions_test.dart`, `app\test\deep_link_test.dart`, `app\test\disconnect_guide_test.dart`, `app\test\e2e_chain_test.dart`, `app\test\evidence_suggest_test.dart`, `app\test\experiment_log_test.dart`, `app\test\experiment_plan_test.dart`, `app\test\export_test.dart`, `app\test\freshness_test.dart`, `app\test\gercek_varliklar_test.dart`, `app\test\global_markets_test.dart`, `app\test\go_gap_test.dart`, `app\test\health_panel_test.dart`, `app\test\help_content_test.dart`, `app\test\host_config_test.dart`, `app\test\install_bridge_test.dart`, `app\test\install_wizard_test.dart`, `app\test\journal_test.dart`, `app\test\l10n_runtime_test.dart`, `app\test\mobil_onay_test.dart`, `app\test\mobile_auth_test.dart`, `app\test\offline_cache_test.dart`, `app\test\offline_queue_test.dart`, `app\test\onboarding_test.dart`, `app\test\overview_test.dart`, `app\test\param_versions_test.dart`, `app\test\perf_test.dart`, `app\test\performance_panel_test.dart`, `app\test\portfolio_test.dart`, `app\test\price_crosscheck_test.dart`, `app\test\protocol_test.dart`, `app\test\quick_actions_test.dart`, `app\test\regressions_test.dart`, `app\test\report_copy_test.dart`, `app\test\risk_test.dart`, `app\test\run_history_test.dart`, `app\test\safety_banner_test.dart`, `app\test\setup_code_cross_test.dart`, `app\test\setup_code_test.dart`, `app\test\status_badge_test.dart`, `app\test\suggestions_test.dart`, `app\test\suggestions_v2_test.dart`, `app\test\theme_prefs_test.dart`, `app\test\timeframes_test.dart`, `app\test\touch_targets_test.dart`, `app\test\weekly_test.dart`, `app\test\ws_client_test.dart`, `tests\test_app_flow.py`, `tests\test_backend_step1.py`, `tests\test_bot_features.py`, `tests\test_command_ttl.py`, `tests\test_daily_digest.py`, `tests\test_data_freshness.py`, `tests\test_e2e_two_device_chain.py`, `tests\test_export.py`, `tests\test_guvenlik_regresyon.py`, `tests\test_is4_api.py`, `tests\test_latency_budget.py`, `tests\test_live_guard.py`, `tests\test_olasilik_portfoyu.py`, `tests\test_orchestrator_lock.py`, `tests\test_orchestrator_protocol.py`, `tests\test_orchestrator_rate_limit.py`, `tests\test_p0_13_tek_pnl.py`, `tests\test_p0_14_trade_sql.py`, `tests\test_p0_66_mobil_onay.py`, `tests\test_perf_dashboard.py`, `tests\test_qa_sweep.py`, `tests\test_real_integration.py`, `tests\test_report_modules.py`, `tests\test_report_text.py`, `tests\test_resilience.py`, `tests\test_soak_buffer.py`, `tests\test_system_overview.py` |
| `ui/correlation_guard.py` | `tests\test_live_guard.py` |
| `ui/cost_aware_strategy.py` | `tests\test_cost_aware_strategy.py` |
| `ui/cost_deviation_guard.py` | `tests\test_cost_deviation_guard.py` |
| `ui/cost_regime.py` | `tests\test_cost_regime.py` |
| `ui/crash_bid.py` | — |
| `ui/crash_report.py` | `tests\test_crash_report.py` |
| `ui/cycle_robustness.py` | `tests\test_cycle_robustness.py` |
| `ui/daily_drawdown_cap.py` | `tests\test_daily_drawdown_cap.py` |
| `ui/data_freshness.py` | `tests\test_data_freshness.py`, `tests\test_data_reliability.py`, `tests\test_global_markets.py`, `tests\test_is3_gozlemlenebilirlik.py`, `tests\test_is3_veri_tazeligi.py` |
| `ui/data_integrity.py` | `tests\test_data_integrity.py`, `tests\test_invariants.py`, `tests\test_risk_cost_stats.py` |
| `ui/data_provider_comparison.py` | `tests\test_data_provider_comparison.py` |
| `ui/data_quality.py` | `tests\test_data_quality.py`, `tests\test_validation_stats.py` |
| `ui/data_source_failover.py` | `tests\test_data_source_failover.py` |
| `ui/dca_strategy.py` | `tests\test_dca_strategy.py` |
| `ui/decision_audit.py` | `tests\test_decision_audit.py`, `tests\test_health_panel.py`, `tests\test_p0_37_maliyet_esigi.py`, `tests\test_run_history.py`, `tests\test_weekly_summary.py` |
| `ui/decision_explain.py` | — |
| `ui/decision_fatigue.py` | `tests\test_decision_fatigue.py` |
| `ui/decision_help.py` | `tests\test_decision_help.py` |
| `ui/decision_journal.py` | `tests\test_decision_journal.py` |
| `ui/decision_ledger.py` | `tests\test_decision_ledger.py`, `tests\test_evidence_contracts.py` |
| `ui/dependency_audit.py` | `tests\test_dependency_audit.py` |
| `ui/deploy_checklist.py` | `tests\test_deploy_checklist.py` |
| `ui/deprecation.py` | `tests\test_deprecation.py` |
| `ui/derin_arastirma.py` | `tests\test_derin_arastirma.py` |
| `ui/dis_hiz_siniri.py` | `tests\test_dis_hiz_siniri.py` |
| `ui/disaster_recovery.py` | `tests\test_live_guard.py`, `tests\test_p2_state.py` |
| `ui/disclosure.py` | — |
| `ui/docs_generator.py` | `tests\test_docs_generator.py` |
| `ui/dosya_izni.py` | `tests\test_p0_18_sifreli_yedek.py`, `tests\test_p0_68b_sir_izinleri.py` |
| `ui/duygu_analizi.py` | `tests\test_duygu_analizi.py` |
| `ui/dynamic_slippage.py` | `tests\test_dynamic_slippage.py` |
| `ui/economic_calendar.py` | `tests\test_global_context.py` |
| `ui/economic_health.py` | — |
| `ui/economics.py` | — |
| `ui/edge_senkron.py` | `tests\test_edge_metrics.py`, `tests\test_edge_senkron.py`, `tests\test_edge_sign.py`, `tests\test_p0_70_trend_dogrulama.py`, `tests\test_p0_70c_trend_12fold.py` |
| `ui/edge_sign.py` | `tests\test_edge_gate_no_exemption.py`, `tests\test_edge_sign.py`, `tests\test_order_gate_kill_switch.py`, `tests\test_otonom_yetki.py`, `tests\test_p0_12_tek_yetki.py`, `tests\test_yetki_imza.py` |
| `ui/emir_defteri.py` | `tests\test_bybit_venue.py`, `tests\test_emir_kimligi_idempotent.py`, `tests\test_kaos.py`, `tests\test_p0_16_idempotent_emir.py`, `tests\test_p0_49_emir_mutabakat.py` |
| `ui/emir_kurallari.py` | `tests\test_p0_15_bist_kurallari.py`, `tests\test_sembol_kurallari.py` |
| `ui/engagement.py` | `tests\test_engagement.py` |
| `ui/engine.py` | `tests\test_p0_71_maker_giris.py`, `tests\test_p0_72_kismi_dolum.py`, `tests\test_p2_backtest.py` |
| `ui/entry_orders.py` | `tests\test_fiyat_capraz.py`, `tests\test_islevsel_tur_2026_12_18.py`, `tests\test_limit_takip_gorunurluk.py`, `tests\test_p0_71_maker_giris.py`, `tests\test_p0_71b_limit_takip.py`, `tests\test_p0_72_kismi_dolum.py` |
| `ui/equalizer.py` | `tests\test_equalizer.py` |
| `ui/equity_egrisi.py` | `tests\test_p0_34_equity.py`, `tests\test_p0_35_tutarli_net.py`, `tests\test_p0_36_tl_equity.py`, `tests\test_p0_38_strateji_atfi.py`, `tests\test_p0_58_defter_alanlari.py`, `tests\test_p0_59_ledger_alanlari.py` |
| `ui/equity_report.py` | `tests\test_faz2_audit.py` |
| `ui/error_budget.py` | `tests\test_error_budget.py` |
| `ui/error_dashboard.py` | `tests\test_faz4_hata.py` |
| `ui/error_isolation.py` | `tests\test_error_isolation.py` |
| `ui/error_log.py` | `tests\test_faz4_hata.py`, `tests\test_is3_gozlemlenebilirlik.py` |
| `ui/event_risk.py` | `tests\test_event_blackout.py` |
| `ui/evidence.py` | `tests\test_evidence_engine.py` |
| `ui/evidence_archive.py` | `tests\test_evidence_archive.py` |
| `ui/evidence_chain.py` | `tests\test_evidence_chain.py` |
| `ui/evidence_suggest.py` | `app\test\evidence_suggest_test.dart`, `tests\test_evidence_suggest.py` |
| `ui/exchange_probe.py` | — |
| `ui/exchange_protective.py` | `tests\test_exchange_protective.py` |
| `ui/execution_algo.py` | `tests\test_execution_algo.py` |
| `ui/execution_comparison.py` | `tests\test_execution_comparison.py` |
| `ui/execution_quality.py` | `tests\test_execution_quality.py` |
| `ui/experiment_config.py` | `tests\test_experiment_config.py` |
| `ui/experiment_log.py` | `app\test\experiment_log_test.dart`, `tests\test_evidence_suggest.py`, `tests\test_experiment_log.py`, `tests\test_go_gap.py` |
| `ui/experiment_plan.py` | `app\test\experiment_plan_test.dart`, `tests\test_evidence_suggest.py`, `tests\test_experiment_config.py`, `tests\test_experiment_log.py`, `tests\test_experiment_plan.py`, `tests\test_go_gap.py` |
| `ui/fast_maker.py` | `tests\test_islevsel_tur_2026_12_18.py` |
| `ui/fee_calibration.py` | `tests\test_fee_calibration.py` |
| `ui/fee_corrected.py` | `tests\test_fee_corrected.py`, `tests\test_meta_tasks_batch13.py` |
| `ui/fee_guard.py` | `tests\test_fee_guard.py`, `tests\test_kar_planlamasi.py`, `tests\test_pazar_korumasi.py` |
| `ui/fee_model.py` | `tests\test_fee_model.py`, `tests\test_maker_cikis_muhafazakar.py`, `tests\test_olasilik_motor.py`, `tests\test_p0_67_basabas_maliyet.py`, `tests\test_p0_71_maker_giris.py` |
| `ui/fee_sensitivity.py` | `tests\test_fee_sensitivity.py` |
| `ui/feed_latency.py` | `tests\test_feed_latency.py` |
| `ui/feedback_loop.py` | `tests\test_feedback_loop.py` |
| `ui/financial_analytics.py` | `tests\test_financial_analytics.py` |
| `ui/finnhub.py` | — |
| `ui/firsat_avcilari.py` | `tests\test_firsat_avcilari.py`, `tests\test_kapi3_5.py`, `tests\test_olasilik_motor.py`, `tests\test_otonom_yetki.py` |
| `ui/format_tr.py` | — |
| `ui/funding_cost.py` | `tests\test_funding_cost.py` |
| `ui/gate_alerts.py` | `tests\test_cancel_emergency.py`, `tests\test_event_blackout.py`, `tests\test_gate_alerts.py` |
| `ui/gecikme.py` | `tests\test_p0_22_gecikme.py` |
| `ui/gercek_mod_hazirlik.py` | `tests\test_gercek_mod_hazirlik.py` |
| `ui/gercek_varliklar.py` | `app\test\gercek_varliklar_test.dart`, `tests\test_gercek_varliklar.py` |
| `ui/gercek_veri_paper_test.py` | `tests\test_gercek_veri_paper_test.py` |
| `ui/giris_kilidi.py` | `tests\test_p0_21_giris_kilidi.py`, `tests\test_p0_54_parola_sayaci.py`, `tests\test_p0_68b_sir_izinleri.py`, `tests\test_p0_74_2fa.py`, `tests\test_yedek_otomasyonu.py` |
| `ui/global_context.py` | `tests\test_global_context.py` |
| `ui/global_markets.py` | `app\test\global_markets_test.dart`, `tests\test_global_markets.py` |
| `ui/glossary.py` | — |
| `ui/go_gap.py` | `app\test\go_gap_test.dart`, `tests\test_go_gap.py` |
| `ui/go_watchdog.py` | `tests\test_go_watchdog.py` |
| `ui/gozlem.py` | `tests\test_is3_gozlemlenebilirlik.py` |
| `ui/grid_attribution.py` | `tests\test_backtest_scorecard.py`, `tests\test_grid_attribution.py` |
| `ui/grid_research.py` | `tests\test_grid_recenter.py`, `tests\test_profit_engine.py` |
| `ui/grid_state_machine.py` | `tests\test_cost_deviation_guard.py`, `tests\test_grid_state_machine.py` |
| `ui/grid_strategy.py` | `tests\test_faz3_5.py`, `tests\test_meta_bridge.py` |
| `ui/grid_strateji.py` | `tests\test_grid_ve_arbitraj.py` |
| `ui/guide_summary.py` | `tests\test_guide_summary.py` |
| `ui/guide_ui.py` | `tests\test_is4_panel.py`, `tests\test_otonom_kilavuz.py` |
| `ui/gun_simulasyonu.py` | `tests\test_gun_simulasyonu.py` |
| `ui/gunici_meanrev.py` | `tests\test_gunici_meanrev.py` |
| `ui/guvenlik_denetimi.py` | `tests\test_guvenlik_denetimi.py` |
| `ui/guvenlik_esikleri.py` | `tests\test_guvenlik_esikleri.py` |
| `ui/hard_stop.py` | — |
| `ui/health_panel.py` | `app\test\health_panel_test.dart`, `tests\test_health_panel.py` |
| `ui/health_report.py` | `tests\test_health_report_diagnostics.py`, `tests\test_live_guard.py` |
| `ui/help_texts.py` | `tests\test_i18n.py` |
| `ui/hyperopt.py` | `tests\test_hyperopt.py` |
| `ui/i18n.py` | `tests\test_durum_metinleri.py`, `tests\test_global_context.py`, `tests\test_i18n.py`, `tests\test_i18n_butunluk.py`, `tests\test_i18n_kapsama.py`, `tests\test_i18n_serbest_metin.py`, `tests\test_is4_panel.py`, `tests\test_kar_zarar_yazim.py` |
| `ui/independent_audit.py` | `tests\test_independent_audit.py` |
| `ui/inference_client.py` | `tests\test_inference_client.py` |
| `ui/insights.py` | `tests\test_evidence_engine.py` |
| `ui/install_bridge.py` | `app\test\install_bridge_test.dart`, `tests\test_install_bridge.py`, `tests\test_install_download_flow.py`, `tests\test_mobile_install_wizard.py` |
| `ui/intraday.py` | — |
| `ui/islem_boyut_kapisi.py` | `tests\test_p0_58_defter_alanlari.py`, `tests\test_p0_58_islem_boyutu.py` |
| `ui/islem_gecmisi.py` | `tests\test_islem_gecmisi.py` |
| `ui/izleme_modu.py` | `tests\test_izleme_modu.py` |
| `ui/journey_tracking.py` | `tests\test_journey_tracking.py` |
| `ui/kagit_emir.py` | `tests\test_kagit_emir.py` |
| `ui/kanit_biriktirme.py` | `tests\test_kanit_biriktirme.py` |
| `ui/kanit_ilerleme.py` | `tests\test_kanit_ilerleme.py` |
| `ui/kapsamli_tarama.py` | `tests\test_kapsamli_tarama.py` |
| `ui/kar_atifi.py` | `tests\test_kar_atifi.py` |
| `ui/kar_donus.py` | `tests\test_kar_donus.py` |
| `ui/kar_odakli.py` | `tests\test_kar_odakli.py` |
| `ui/kar_odakli_strateji.py` | `tests\test_kar_odakli_strateji.py`, `tests\test_olasilik_motor.py` |
| `ui/kar_planlamasi.py` | `tests\test_kar_planlamasi.py`, `tests\test_olasilik_motor.py` |
| `ui/kar_politikasi.py` | `tests\test_kar_politikasi.py` |
| `ui/kar_tahmini.py` | `tests\test_kar_tahmini.py`, `tests\test_net_edge.py` |
| `ui/kill_switch.py` | `tests\test_cancel_clock.py`, `tests\test_cancel_emergency.py`, `tests\test_event_blackout.py`, `tests\test_faz3_5.py`, `tests\test_haftalik_zarar.py`, `tests\test_is3_acil_durdurma.py`, `tests\test_is3_bildirim_ozet.py`, `tests\test_is3_mutabakat.py`, `tests\test_is3_risk_limitleri.py`, `tests\test_is4_api.py`, `tests\test_kapi3_5.py`, `tests\test_p0_15_bist_kurallari.py`, `tests\test_p0_17_oco.py`, `tests\test_p0_23_paper_motoru.py`, `tests\test_p0_27_server_stop.py`, `tests\test_p0_51_oco_yoklama.py`, `tests\test_p0_66_mobil_onay.py`, `tests\test_p0_musthave.py`, `tests\test_p1_data.py`, `tests\test_p1_risk.py`, `tests\test_p2_drills.py`, `tests\test_p2_tests.py`, `tests\test_panel_cancel_gate.py` |
| `ui/kill_switch_test.py` | `tests\test_kill_switch_test.py` |
| `ui/kimlik_yonetimi.py` | `tests\test_kimlik_yonetimi.py` |
| `ui/kiymetli_maden.py` | `tests\test_kiymetli_maden.py` |
| `ui/kullanici_emir.py` | `tests\test_consent_guard.py`, `tests\test_kapi3_5.py`, `tests\test_kar_odakli_strateji.py`, `tests\test_kar_planlamasi.py`, `tests\test_kullanici_emir.py`, `tests\test_maker_emir.py`, `tests\test_olasilik_motor.py`, `tests\test_otonom_durum_paneli.py`, `tests\test_otonom_yetki.py`, `tests\test_p0_12_tek_yetki.py`, `tests\test_p0_59_ledger_alanlari.py`, `tests\test_p1_risk.py`, `tests\test_rotasyon.py`, `tests\test_truth_engine.py`, `tests\test_yetki_imza.py` |
| `ui/kullanici_kurallari.py` | `tests\test_kullanici_kurallari.py` |
| `ui/learning_engine.py` | — |
| `ui/ledger_chain.py` | — |
| `ui/legal_consent.py` | `tests\test_legal_consent.py` |
| `ui/liquidity_depth.py` | `tests\test_liquidity_depth.py` |
| `ui/live_bot.py` | `tests\test_live_guard.py` |
| `ui/live_data.py` | — |
| `ui/live_feed.py` | `tests\test_live_guard.py`, `tests\test_p1_data.py` |
| `ui/live_guard.py` | `tests\test_live_guard.py` |
| `ui/live_readiness.py` | `tests\test_live_guard.py` |
| `ui/live_transition.py` | `tests\test_faz3_5.py` |
| `ui/locale_format.py` | `tests\test_locale_format.py` |
| `ui/localization_audit.py` | `tests\test_localization_audit.py` |
| `ui/locked_holdout.py` | `tests\test_locked_holdout.py` |
| `ui/log_bakim.py` | `tests\test_log_bakim.py` |
| `ui/log_rotation.py` | `tests\test_log_rotation.py` |
| `ui/log_store.py` | `tests\test_invariants.py`, `tests\test_kaos.py`, `tests\test_log_store_dayaniklilik.py`, `tests\test_p2_state.py` |
| `ui/maintenance_cost.py` | `tests\test_maintenance_cost.py` |
| `ui/maker_emir.py` | `tests\test_kullanici_emir.py`, `tests\test_maker_emir.py`, `tests\test_maker_iptal_izi.py` |
| `ui/maker_spread.py` | `tests\test_maker_spread.py` |
| `ui/maliyet_esigi.py` | `tests\test_p0_37_maliyet_esigi.py` |
| `ui/manual_log.py` | `tests\test_live_guard.py` |
| `ui/market_maker.py` | `tests\test_market_maker.py` |
| `ui/market_regime.py` | `tests\test_atr_stop_guard.py`, `tests\test_live_guard.py`, `tests\test_p0_24_parametre_kaynagi.py`, `tests\test_p0_25_ilk_yayin.py`, `tests\test_p0_26_pbo.py` |
| `ui/market_session.py` | `tests\test_p0_23_paper_motoru.py` |
| `ui/market_ticker.py` | `tests\test_global_context.py` |
| `ui/maruziyet.py` | `tests\test_maruziyet.py` |
| `ui/mcp_server.py` | `tests\test_mcp_server.py` |
| `ui/meta_bridge.py` | `tests\test_meta_bridge.py` |
| `ui/meta_labeling_audit.py` | `tests\test_meta_labeling_audit.py`, `tests\test_purged_cv.py` |
| `ui/meta_loop.py` | `tests\test_meta_loop.py` |
| `ui/meta_loop_detector.py` | `tests\test_meta_loop_detector.py` |
| `ui/meta_tasks_batch10.py` | `tests\test_meta_tasks_batch10.py`, `tests\test_meta_tasks_batch16.py` |
| `ui/meta_tasks_batch11.py` | `tests\test_meta_tasks_batch11.py` |
| `ui/meta_tasks_batch13.py` | `tests\test_meta_tasks_batch13.py` |
| `ui/meta_tasks_batch14.py` | `tests\test_meta_tasks_batch14.py` |
| `ui/meta_tasks_batch17.py` | `tests\test_meta_tasks_batch17.py` |
| `ui/meta_tasks_batch18.py` | `tests\test_meta_tasks_batch18.py` |
| `ui/meta_tasks_batch19.py` | `tests\test_meta_tasks_batch19.py` |
| `ui/meta_tasks_batch20.py` | `tests\test_meta_tasks_batch20.py` |
| `ui/meta_tasks_batch21.py` | `tests\test_meta_tasks_batch21.py` |
| `ui/meta_tasks_batch22.py` | `tests\test_meta_tasks_batch22.py` |
| `ui/meta_tasks_batch23.py` | `tests\test_meta_tasks_batch23.py` |
| `ui/meta_tasks_batch24.py` | `tests\test_meta_tasks_batch24.py` |
| `ui/meta_tasks_batch25.py` | `tests\test_meta_tasks_batch25.py` |
| `ui/meta_tasks_batch26.py` | `tests\test_meta_tasks_batch26.py` |
| `ui/meta_tasks_batch27.py` | `tests\test_meta_tasks_batch27.py` |
| `ui/meta_tasks_batch28.py` | `tests\test_meta_tasks_batch28.py` |
| `ui/meta_tasks_batch29.py` | `tests\test_meta_tasks_batch29.py` |
| `ui/meta_tasks_batch3.py` | `tests\test_meta_tasks_batch3.py` |
| `ui/meta_tasks_batch30.py` | `tests\test_meta_tasks_batch30.py` |
| `ui/meta_tasks_batch31.py` | `tests\test_meta_tasks_batch31.py` |
| `ui/meta_tasks_batch32.py` | `tests\test_meta_tasks_batch32.py` |
| `ui/meta_tasks_batch33.py` | `tests\test_meta_tasks_batch33.py` |
| `ui/meta_tasks_batch34.py` | `tests\test_meta_tasks_batch34.py` |
| `ui/meta_tasks_batch35.py` | `tests\test_meta_tasks_batch35.py` |
| `ui/meta_tasks_batch36.py` | `tests\test_meta_tasks_batch36.py` |
| `ui/meta_tasks_batch37.py` | `tests\test_meta_tasks_batch37.py` |
| `ui/meta_tasks_batch38.py` | `tests\test_meta_tasks_batch38.py` |
| `ui/meta_tasks_batch39.py` | `tests\test_meta_tasks_batch39.py` |
| `ui/meta_tasks_batch4.py` | `tests\test_meta_tasks_batch4.py` |
| `ui/meta_tasks_batch40.py` | `tests\test_meta_tasks_batch40.py` |
| `ui/meta_tasks_batch5.py` | `tests\test_meta_tasks_batch5.py` |
| `ui/meta_tasks_batch6.py` | `tests\test_meta_tasks_batch6.py` |
| `ui/meta_tasks_batch7.py` | `tests\test_meta_tasks_batch7.py` |
| `ui/meta_tasks_batch8.py` | `tests\test_meta_tasks_batch8.py` |
| `ui/meta_tasks_batch9.py` | `tests\test_meta_tasks_batch9.py` |
| `ui/methodology.py` | — |
| `ui/mfe_mae.py` | `tests\test_mfe_mae.py` |
| `ui/micro_engine.py` | `tests\test_p1_data.py` |
| `ui/mini_hud.py` | `tests\test_mini_hud.py` |
| `ui/mirror_sequence.py` | `tests\test_alert_notify_queue.py`, `tests\test_alert_scheduler.py`, `tests\test_mirror_sequence.py` |
| `ui/ml_filtre.py` | `tests\test_ml_filtre.py` |
| `ui/ml_pipeline.py` | — |
| `ui/mobil_onay.py` | `app\test\mobil_onay_test.dart`, `tests\test_is4_api.py`, `tests\test_islevsel_tur_2026_12_18.py`, `tests\test_p0_66_mobil_onay.py` |
| `ui/mobil_surum.py` | `tests\test_mobil_surum.py` |
| `ui/mobile_install_panel.py` | `tests\test_is4_panel.py`, `tests\test_main_entry_install.py`, `tests\test_mobile_install_wizard.py` |
| `ui/mobile_layout.py` | `tests\test_mobile_layout.py` |
| `ui/mobile_session.py` | `tests\test_mobile_session.py`, `tests\test_watch_alerts.py` |
| `ui/mobile_view.py` | `tests\test_mobile_view.py` |
| `ui/model_risk.py` | `tests\test_model_risk.py` |
| `ui/monitor_loop.py` | `tests\test_meta_tasks_batch16.py`, `tests\test_monitor_loop.py` |
| `ui/monte_carlo.py` | — |
| `ui/monthly_backtest.py` | `tests\test_live_guard.py` |
| `ui/motion.py` | — |
| `ui/motor_guard.py` | — |
| `ui/motor_ledger.py` | — |
| `ui/multi_timeframe.py` | — |
| `ui/net_edge.py` | `tests\test_net_edge.py`, `tests\test_olasilik_motor.py` |
| `ui/net_hesabi.py` | `tests\test_p0_30_net_hesabi.py`, `tests\test_p0_31_baslangic_kaydi.py`, `tests\test_p0_32_iki_getiri.py`, `tests\test_p0_35_tutarli_net.py` |
| `ui/net_kar_plani.py` | `tests\test_net_kar_plani.py` |
| `ui/net_profit_engine.py` | `tests\test_risk_cost_stats.py`, `tests\test_tr_book.py` |
| `ui/nightly_hyperopt.py` | `tests\test_nightly_hyperopt.py` |
| `ui/nightly_strategy_scan.py` | `tests\test_nightly_strategy_scan.py` |
| `ui/notify.py` | `tests\test_alarm_drill.py`, `tests\test_is3_bildirim_ozet.py`, `tests\test_meta_bridge.py`, `tests\test_p1_privacy.py` |
| `ui/observed_signal_gate.py` | `tests\test_observed_signal_gate.py` |
| `ui/oco.py` | `tests\test_oco_emir.py`, `tests\test_p0_17_oco.py`, `tests\test_p0_20_uretim_hatti.py`, `tests\test_p0_27_fiyat_kaynagi.py`, `tests\test_p0_27_server_stop.py`, `tests\test_p0_49_emir_mutabakat.py`, `tests\test_p0_51_oco_yoklama.py` |
| `ui/oco_emir.py` | `tests\test_oco_emir.py` |
| `ui/oco_orders.py` | — |
| `ui/olasilik_motor.py` | `tests\test_hacim_onayi.py`, `tests\test_olasilik_motor.py`, `tests\test_p0_38_strateji_atfi.py`, `tests\test_p0_39_izleyen_stop.py`, `tests\test_p0_58_azami_zarar.py`, `tests\test_p0_58_defter_alanlari.py`, `tests\test_p0_59_ledger_alanlari.py`, `tests\test_p0_67_basabas_maliyet.py`, `tests\test_sistem_sagligi.py` |
| `ui/olasilik_portfoy.py` | `tests\test_olasilik_portfoy.py` |
| `ui/opportunity_cost.py` | `tests\test_opportunity_cost.py` |
| `ui/order_flow.py` | `tests\test_akilli_giris.py`, `tests\test_live_guard.py`, `tests\test_p1_data.py` |
| `ui/order_gate.py` | `tests\test_basari_analizi.py`, `tests\test_btc_asistan.py`, `tests\test_cancel_clock.py`, `tests\test_cancel_emergency.py`, `tests\test_consent_guard.py`, `tests\test_cost_aware_strategy.py`, `tests\test_deploy_checklist.py`, `tests\test_derin_arastirma.py`, `tests\test_e2e_two_device_chain.py`, `tests\test_edge_gate_no_exemption.py`, `tests\test_edge_metrics.py`, `tests\test_edge_sign.py`, `tests\test_endpoint_safety_contract.py`, `tests\test_event_blackout.py`, `tests\test_fee_calibration.py`, `tests\test_grid_ve_arbitraj.py`, `tests\test_gunici_meanrev.py`, `tests\test_is3_acil_durdurma.py`, `tests\test_is4_api.py`, `tests\test_kanit_biriktirme.py`, `tests\test_kanit_ilerleme.py`, `tests\test_kapsamli_tarama.py`, `tests\test_kar_donus.py`, `tests\test_kar_odakli.py`, `tests\test_kiymetli_maden.py`, `tests\test_kullanici_emir.py`, `tests\test_kullanici_kurallari.py`, `tests\test_live_guard.py`, `tests\test_maker_emir.py`, `tests\test_maker_spread.py`, `tests\test_meta_bridge.py`, `tests\test_ml_filtre.py`, `tests\test_no_go_negative.py`, `tests\test_olasilik_motor.py`, `tests\test_olasilik_portfoy.py`, `tests\test_olasilik_portfoyu.py`, `tests\test_order_gate_kill_switch.py`, `tests\test_order_gate_yetki.py`, `tests\test_order_token_intent.py`, `tests\test_otonom_durum_paneli.py`, `tests\test_otonom_yetki.py`, `tests\test_p0_12_tek_yetki.py`, `tests\test_p0_20_uretim_hatti.py`, `tests\test_p0_22_gecikme.py`, `tests\test_p0_23_paper_motoru.py`, `tests\test_p0_59_ledger_alanlari.py`, `tests\test_p0_66_mobil_onay.py`, `tests\test_p1_data.py`, `tests\test_p2_drills.py`, `tests\test_panel_cancel_gate.py`, `tests\test_profit_engine.py`, `tests\test_purged_validation.py`, `tests\test_regime_strategy.py`, `tests\test_sermaye_rotasyonu.py`, `tests\test_sistem_sagligi.py`, `tests\test_trailing_strategy.py`, `tests\test_truth_engine.py`, `tests\test_validation_stats.py`, `tests\test_yetki_imza.py`, `tests\test_yukselis_takibi.py` |
| `ui/order_gateway.py` | `tests\test_bybit_endpoints.py`, `tests\test_bybit_venue.py`, `tests\test_cancel_clock.py`, `tests\test_cancel_emergency.py`, `tests\test_emir_kimligi_idempotent.py`, `tests\test_event_blackout.py`, `tests\test_is3_mutabakat.py`, `tests\test_is3_risk_limitleri.py`, `tests\test_kapi3_5.py`, `tests\test_kullanici_emir.py`, `tests\test_otonom_durum_paneli.py`, `tests\test_p0_12_tek_yetki.py`, `tests\test_p0_15_bist_kurallari.py`, `tests\test_p0_16_idempotent_emir.py`, `tests\test_p0_17_oco.py`, `tests\test_p0_19_signal_contract.py`, `tests\test_p0_20_uretim_hatti.py`, `tests\test_p0_22_gecikme.py`, `tests\test_p0_27_server_stop.py`, `tests\test_p0_49_emir_mutabakat.py`, `tests\test_p0_51_oco_yoklama.py`, `tests\test_p0_musthave.py`, `tests\test_p2_drills.py`, `tests\test_panel_cancel_gate.py`, `tests\test_profit_engine.py` |
| `ui/order_guard.py` | `tests\test_live_guard.py`, `tests\test_p0_20_uretim_hatti.py`, `tests\test_p0_66_mobil_onay.py` |
| `ui/order_idempotency.py` | `tests\test_order_idempotency.py` |
| `ui/order_integrity.py` | `tests\test_bybit_endpoints.py`, `tests\test_bybit_venue.py`, `tests\test_cancel_clock.py`, `tests\test_cancel_emergency.py`, `tests\test_is3_mutabakat.py`, `tests\test_is3_risk_limitleri.py`, `tests\test_kapi3_5.py`, `tests\test_otonom_durum_paneli.py`, `tests\test_p0_15_bist_kurallari.py`, `tests\test_p0_17_oco.py`, `tests\test_p0_22_gecikme.py`, `tests\test_p0_27_server_stop.py`, `tests\test_p0_49_emir_mutabakat.py`, `tests\test_p0_51_oco_yoklama.py`, `tests\test_p0_musthave.py`, `tests\test_p2_drills.py`, `tests\test_panel_cancel_gate.py` |
| `ui/order_rehearsal.py` | `tests\test_execution_algo.py`, `tests\test_order_rehearsal.py` |
| `ui/order_ticket.py` | — |
| `ui/order_timeout.py` | `tests\test_order_timeout.py` |
| `ui/order_types.py` | `tests\test_order_types.py` |
| `ui/ortam_kontrolu.py` | `tests\test_ortam_kontrolu.py` |
| `ui/otomatik_baslatma.py` | `tests\test_otomatik_baslatma.py` |
| `ui/otonom_durum.py` | `tests\test_otonom_durum_paneli.py` |
| `ui/otonom_fonlama.py` | `tests\test_consent_guard.py`, `tests\test_otonom_fonlama.py` |
| `ui/otonom_kontrol.py` | `tests\test_otonom_kontrol.py` |
| `ui/otonom_yetki.py` | `tests\test_kapi3_5.py`, `tests\test_olasilik_motor.py`, `tests\test_on_yetki.py`, `tests\test_order_gate_yetki.py`, `tests\test_otonom_durum_paneli.py`, `tests\test_otonom_yetki.py`, `tests\test_p0_12_tek_yetki.py`, `tests\test_yetki_imza.py` |
| `ui/oturum_guvenligi.py` | `tests\test_oturum_guvenligi.py` |
| `ui/panel_gerceklik.py` | `tests\test_p0_30_net_hesabi.py`, `tests\test_p0_31_baslangic_kaydi.py`, `tests\test_p0_32_iki_getiri.py`, `tests\test_p0_33_tek_kasa.py`, `tests\test_p0_35_tutarli_net.py`, `tests\test_p0_36_tl_equity.py` |
| `ui/paper.py` | `tests\test_bot_features.py`, `tests\test_islevsel_tur_2026_12_18.py`, `tests\test_kapi1.py`, `tests\test_meta_bridge.py`, `tests\test_p0_23_paper_motoru.py`, `tests\test_paper_kismi_kar.py`, `tests\test_paper_report.py` |
| `ui/paper_forward.py` | `tests\test_edge_senkron.py`, `tests\test_kapi1.py`, `tests\test_meta_bridge.py`, `tests\test_olasilik_motor.py`, `tests\test_paper_report.py`, `tests\test_validation_stats.py` |
| `ui/paper_loop.py` | `tests\test_paper_loop.py` |
| `ui/paper_report.py` | `tests\test_paper_report.py` |
| `ui/parallel_verify.py` | `tests\test_parallel_verify.py` |
| `ui/param_versions.py` | `app\test\param_versions_test.dart`, `tests\test_param_versions.py` |
| `ui/parameter_sensitivity.py` | `tests\test_parameter_sensitivity.py` |
| `ui/parametre_kaynagi.py` | `tests\test_atr_stop_guard.py`, `tests\test_live_guard.py`, `tests\test_p0_24_parametre_kaynagi.py`, `tests\test_p0_25_ilk_yayin.py`, `tests\test_p0_26_pbo.py` |
| `ui/params.py` | `tests\test_live_guard.py`, `tests\test_olasilik_motor.py`, `tests\test_p0_59_ledger_alanlari.py` |
| `ui/password_tools.py` | — |
| `ui/pazar_korumasi.py` | `tests\test_btc_asistan.py`, `tests\test_olasilik_motor.py`, `tests\test_otonom_yetki.py`, `tests\test_pazar_korumasi.py` |
| `ui/perf_profiler.py` | `tests\test_perf_profiler.py` |
| `ui/performance.py` | — |
| `ui/performance_budget.py` | `tests\test_performance_budget.py` |
| `ui/performance_export.py` | `tests\test_live_guard.py` |
| `ui/performance_panel.py` | `app\test\performance_panel_test.dart`, `tests\test_performance_panel.py` |
| `ui/pnl_reconciliation.py` | `tests\test_pnl_reconciliation.py` |
| `ui/pnl_source.py` | `tests\test_p0_13_tek_pnl.py`, `tests\test_p0_14_trade_sql.py` |
| `ui/pnl_tracker.py` | — |
| `ui/portfolio.py` | `app\test\offline_cache_test.dart`, `app\test\portfolio_test.dart`, `tests\test_p0_19_signal_contract.py`, `tests\test_portfolio.py`, `tests\test_portfolio_feed.py` |
| `ui/portfolio_diversification.py` | `tests\test_portfolio_diversification.py` |
| `ui/portfolio_feed.py` | `tests\test_portfolio_feed.py` |
| `ui/portfolio_risk.py` | — |
| `ui/portfoy_riski.py` | `tests\test_is3_risk_limitleri.py`, `tests\test_portfoy_riski.py` |
| `ui/position_thesis.py` | `tests\test_olasilik_motor.py`, `tests\test_p0_59_ledger_alanlari.py`, `tests\test_position_thesis.py` |
| `ui/post_merge_accessibility.py` | `tests\test_post_merge_accessibility.py` |
| `ui/post_merge_backup.py` | `tests\test_post_merge_backup.py` |
| `ui/post_merge_docs.py` | `tests\test_post_merge_docs.py` |
| `ui/post_merge_errors.py` | `tests\test_evidence_contracts.py`, `tests\test_post_merge_errors.py` |
| `ui/post_merge_fatigue.py` | `tests\test_post_merge_fatigue.py` |
| `ui/post_merge_language.py` | `tests\test_post_merge_language.py` |
| `ui/post_merge_perf.py` | `tests\test_post_merge_perf.py` |
| `ui/post_merge_scale.py` | `tests\test_evidence_contracts.py`, `tests\test_post_merge_scale.py` |
| `ui/post_merge_security.py` | `tests\test_post_merge_security.py` |
| `ui/post_merge_tco.py` | `tests\test_evidence_contracts.py`, `tests\test_post_merge_tco.py` |
| `ui/post_merge_trust.py` | `tests\test_post_merge_trust.py` |
| `ui/post_merge_value.py` | `tests\test_evidence_contracts.py`, `tests\test_post_merge_value.py` |
| `ui/post_retirement_value.py` | `tests\test_post_retirement_value.py` |
| `ui/predictive_maintenance.py` | `tests\test_predictive_maintenance.py` |
| `ui/premarket.py` | — |
| `ui/preregistration.py` | `tests\test_preregistration.py` |
| `ui/price_alerts.py` | `tests\test_bot_features.py` |
| `ui/price_crosscheck.py` | `app\test\price_crosscheck_test.dart`, `tests\test_btc_asistan.py`, `tests\test_fiyat_capraz.py`, `tests\test_price_crosscheck.py` |
| `ui/profit_engine.py` | `tests\test_profit_engine.py` |
| `ui/public_klines.py` | `tests\test_olasilik_motor.py`, `tests\test_public_klines.py` |
| `ui/purged_cv.py` | `tests\test_purged_cv.py` |
| `ui/purged_validation.py` | `tests\test_purged_validation.py` |
| `ui/python_launcher.py` | `tests\test_p0_73_python_launcher.py` |
| `ui/qr_display.py` | `tests\test_qr_display.py` |
| `ui/quant_lab.py` | `tests\test_contracts.py`, `tests\test_evidence_engine.py`, `tests\test_golden.py`, `tests\test_is3_backtest_parite.py`, `tests\test_live_guard.py`, `tests\test_p1_data.py`, `tests\test_p2_backtest.py`, `tests\test_quant_lab_safe_params.py` |
| `ui/queue_fill_model.py` | `tests\test_queue_fill_model.py` |
| `ui/quick_profit.py` | `tests\test_kapi_compliance.py`, `tests\test_live_guard.py`, `tests\test_p0_67_basabas_maliyet.py`, `tests\test_p0_71_maker_giris.py` |
| `ui/quote_currency.py` | `tests\test_quote_currency.py` |
| `ui/real_chart.py` | — |
| `ui/reconciliation.py` | `tests\test_is3_mutabakat.py`, `tests\test_reconciliation.py` |
| `ui/regime_strategy.py` | `tests\test_regime_strategy.py` |
| `ui/regime_transitions.py` | `tests\test_regime_transitions.py` |
| `ui/regression_alerts.py` | `tests\test_regression_alerts.py` |
| `ui/regression_check.py` | `tests\test_regression_check.py` |
| `ui/replay_fingerprint.py` | `tests\test_replay_fingerprint.py` |
| `ui/report_export.py` | `tests\test_report_export.py` |
| `ui/reporting_engine.py` | — |
| `ui/research_panel.py` | `tests\test_research_panel.py` |
| `ui/research_panel_mobile.py` | `tests\test_research_panel_mobile.py` |
| `ui/research_validation.py` | `tests\test_research_validation.py` |
| `ui/resource_usage.py` | `tests\test_resource_usage.py` |
| `ui/ret_gunlugu.py` | `tests\test_kaos.py`, `tests\test_ret_gunlugu.py` |
| `ui/retention_policy.py` | `tests\test_retention_policy.py` |
| `ui/retirement_apply.py` | `tests\test_retirement_apply.py` |
| `ui/retirement_floor.py` | `tests\test_retirement_floor.py` |
| `ui/retirement_nth.py` | `tests\test_retirement_nth.py` |
| `ui/retirement_scan.py` | `tests\test_retirement_scan.py` |
| `ui/retirement_second.py` | `tests\test_retirement_second.py` |
| `ui/retirement_third.py` | `tests\test_retirement_third.py` |
| `ui/risk_brakes.py` | `tests\test_bot_fail_closed_brakes.py`, `tests\test_daily_drawdown_cap.py`, `tests\test_haftalik_zarar.py`, `tests\test_is3_gozlemlenebilirlik.py`, `tests\test_is3_mutabakat.py`, `tests\test_is3_risk_limitleri.py`, `tests\test_live_guard.py`, `tests\test_otonom_yetki.py`, `tests\test_p1_risk.py`, `tests\test_risk_cost_stats.py` |
| `ui/risk_engine.py` | `tests\test_p1_risk.py`, `tests\test_risk_cost_stats.py` |
| `ui/risk_metrics.py` | `tests\test_risk_metrics.py` |
| `ui/risk_reward.py` | — |
| `ui/robustness_matrix.py` | `tests\test_robustness_matrix.py` |
| `ui/rotasyon.py` | `tests\test_rotasyon.py` |
| `ui/rotation_policy.py` | `tests\test_rotation_policy.py` |
| `ui/rsi2_rev.py` | `tests\test_olasilik_motor.py`, `tests\test_p0_59_ledger_alanlari.py`, `tests\test_rsi2_rev.py` |
| `ui/rtl.py` | `tests\test_rtl.py` |
| `ui/run_history.py` | `app\test\run_history_test.dart`, `tests\test_run_history.py` |
| `ui/safety_guards.py` | `tests\test_live_guard.py` |
| `ui/saglik_metrikleri.py` | `tests\test_saglik_metrikleri.py` |
| `ui/saglik_seridi.py` | `tests\test_saglik_seridi.py` |
| `ui/scalability.py` | `tests\test_evidence_contracts.py`, `tests\test_scalability.py` |
| `ui/scheduled_verify.py` | `tests\test_scheduled_verify.py` |
| `ui/scheduler.py` | — |
| `ui/scientific.py` | `tests\test_validation_stats.py` |
| `ui/screener.py` | — |
| `ui/secret_policy.py` | — |
| `ui/secrets_access.py` | `tests\test_p0_68_anahtar_kasasi.py` |
| `ui/security_audit.py` | `tests\test_security_audit.py` |
| `ui/sembol_katalogu.py` | `tests\test_bnb_try_donusum.py`, `tests\test_olasilik_motor.py`, `tests\test_p1_risk.py`, `tests\test_sembol_katalogu.py` |
| `ui/sermaye_rotasyonu.py` | `tests\test_sermaye_rotasyonu.py` |
| `ui/session_mirror.py` | `tests\test_alert_notify_queue.py`, `tests\test_session_mirror.py` |
| `ui/session_persistence.py` | `tests\test_is4_panel.py`, `tests\test_session_persistence.py` |
| `ui/session_timeout.py` | `tests\test_session_timeout.py` |
| `ui/setup_code.py` | `app\test\setup_code_cross_test.dart`, `app\test\setup_code_test.dart`, `tests\test_kimlik_yonetimi.py`, `tests\test_setup_code.py` |
| `ui/sifre_kasasi.py` | `tests\test_admin_gozlem.py`, `tests\test_p0_21_giris_kilidi.py`, `tests\test_p0_54_parola_sayaci.py` |
| `ui/signal_display.py` | — |
| `ui/signal_feed.py` | — |
| `ui/signal_quality.py` | `tests\test_signal_quality.py` |
| `ui/signal_quality_hac.py` | `tests\test_signal_quality_hac.py` |
| `ui/sinyal_market.py` | `tests\test_sinyal_market.py` |
| `ui/sinyal_sozlesmesi.py` | `tests\test_bnb_try_donusum.py`, `tests\test_p0_19_signal_contract.py`, `tests\test_p0_20_uretim_hatti.py` |
| `ui/slippage_engine.py` | — |
| `ui/smart_basket.py` | `tests\test_live_guard.py` |
| `ui/smart_guide.py` | — |
| `ui/source_attestation.py` | — |
| `ui/state_store.py` | `tests\test_event_blackout.py`, `tests\test_faz2_audit.py`, `tests\test_kaos.py`, `tests\test_p0_12_tek_yetki.py`, `tests\test_p2_state.py` |
| `ui/statistiksel_edge.py` | `tests\test_kar_planlamasi.py`, `tests\test_olasilik_motor.py`, `tests\test_otonom_yetki.py`, `tests\test_p0_59_ledger_alanlari.py`, `tests\test_statistiksel_edge.py` |
| `ui/strategy_comparison.py` | `tests\test_strategy_comparison.py` |
| `ui/strategy_mode.py` | `tests\test_faz3_5.py`, `tests\test_kapi_compliance.py`, `tests\test_live_guard.py`, `tests\test_meta_bridge.py`, `tests\test_p2_state.py` |
| `ui/strateji_karnesi.py` | `tests\test_olasilik_motor.py`, `tests\test_strateji_karnesi.py` |
| `ui/strateji_pazari.py` | `tests\test_strateji_pazari.py` |
| `ui/stream.py` | — |
| `ui/stress_test.py` | `tests\test_stress_test.py` |
| `ui/style.py` | — |
| `ui/suggestion_engine.py` | `tests\test_suggestion_engine.py` |
| `ui/suggestion_engine_v2.py` | `tests\test_suggestion_engine_v2.py` |
| `ui/summary_report.py` | — |
| `ui/support_tracking.py` | `tests\test_support_tracking.py` |
| `ui/surum_bilgisi.py` | `tests\test_surum_bilgisi.py` |
| `ui/takilma_uyarisi.py` | `tests\test_is3_gozlemlenebilirlik.py`, `tests\test_kaos.py`, `tests\test_takilma_uyarisi.py` |
| `ui/tanilama.py` | `tests\test_tanilama.py` |
| `ui/tax_accounting.py` | `tests\test_tax_accounting.py` |
| `ui/tax_lot_export.py` | `tests\test_tax_lot_export.py` |
| `ui/tco.py` | `tests\test_tco.py` |
| `ui/telegram_control.py` | `tests\test_telegram_control.py` |
| `ui/telegram_feed.py` | `tests\test_telegram_feed.py` |
| `ui/tetikleyici.py` | `tests\test_tetikleyici.py` |
| `ui/theme_prefs.py` | `app\test\theme_prefs_test.dart`, `tests\test_theme_prefs.py` |
| `ui/tiered_brakes.py` | — |
| `ui/timeframe_analysis.py` | `tests\test_timeframe_analysis.py` |
| `ui/totp_2fa.py` | `tests\test_p0_74_2fa.py` |
| `ui/tp_proof.py` | — |
| `ui/tr_book.py` | `tests\test_olasilik_motor.py`, `tests\test_tr_book.py` |
| `ui/tr_candles.py` | `tests\test_cost_regime.py`, `tests\test_data_quality.py`, `tests\test_grid_attribution.py`, `tests\test_is3_veri_tazeligi.py`, `tests\test_meta_labeling_audit.py`, `tests\test_p1_data.py`, `tests\test_p1_risk.py`, `tests\test_paper_loop.py`, `tests\test_purged_cv.py`, `tests\test_robustness_matrix.py`, `tests\test_tr_candles_retry.py` |
| `ui/tr_journal.py` | — |
| `ui/tr_monitor.py` | `tests\test_live_guard.py`, `tests\test_p0_13_tek_pnl.py` |
| `ui/tr_runner.py` | `tests\test_kapi3_5.py`, `tests\test_live_guard.py`, `tests\test_p0_61_app_alive.py`, `tests\test_sistem_sagligi.py` |
| `ui/tr_scalper.py` | `tests\test_bot_fail_closed_brakes.py`, `tests\test_is3_backtest_parite.py`, `tests\test_is3_gozlemlenebilirlik.py`, `tests\test_kapi_compliance.py`, `tests\test_kullanici_emir.py`, `tests\test_live_guard.py`, `tests\test_maker_cikis_muhafazakar.py`, `tests\test_maker_emir.py`, `tests\test_maker_iptal_izi.py`, `tests\test_olasilik_motor.py`, `tests\test_otonom_durum_paneli.py`, `tests\test_p0_20_uretim_hatti.py`, `tests\test_p0_66_mobil_onay.py`, `tests\test_p1_risk.py`, `tests\test_p2_state.py`, `tests\test_panel_cancel_gate.py`, `tests\test_rotasyon.py` |
| `ui/tr_ui.py` | — |
| `ui/trade_engine.py` | — |
| `ui/trade_log_integrity.py` | `tests\test_trade_log_integrity.py` |
| `ui/trade_notify.py` | `tests\test_p1_privacy.py` |
| `ui/trade_repo.py` | `tests\test_p0_14_trade_sql.py` |
| `ui/trade_stats.py` | `tests\test_tax_lot_export.py` |
| `ui/trailing_strategy.py` | `tests\test_trailing_strategy.py` |
| `ui/training_tour.py` | `tests\test_training_tour.py` |
| `ui/trend_edge_test.py` | `tests\test_trend_edge_test.py` |
| `ui/trial_ledger.py` | `tests\test_evidence_engine.py`, `tests\test_kapi1.py`, `tests\test_otonom_yetki.py`, `tests\test_p0_12_tek_yetki.py`, `tests\test_profit_engine.py`, `tests\test_validation_stats.py`, `tests\test_yetki_imza.py` |
| `ui/trust_display.py` | `tests\test_trust_display.py` |
| `ui/trust_gate.py` | `tests\test_invariants.py`, `tests\test_is3_veri_tazeligi.py` |
| `ui/trust_measurement.py` | `tests\test_trust_measurement.py` |
| `ui/truth_engine.py` | `tests\test_truth_engine.py`, `tests\test_windows_safety.py` |
| `ui/ulke_vergi.py` | `tests\test_ulke_vergi.py` |
| `ui/update_checker.py` | `tests\test_update_checker.py` |
| `ui/user_labels.py` | `tests\test_qa_sweep.py`, `tests\test_user_labels.py` |
| `ui/ux_states.py` | `tests\test_ux_states.py` |
| `ui/validation.py` | `tests\test_live_guard.py`, `tests\test_p2_backtest.py`, `tests\test_validation_stats.py` |
| `ui/value_improvement.py` | `tests\test_value_improvement.py` |
| `ui/value_measurement.py` | `tests\test_value_measurement.py` |
| `ui/var_cvar.py` | `tests\test_var_cvar.py` |
| `ui/viop_view.py` | `tests\test_viop_view.py` |
| `ui/visual.py` | — |
| `ui/vol_position.py` | `tests\test_live_guard.py` |
| `ui/vwap_obi.py` | — |
| `ui/walk_forward.py` | — |
| `ui/watch_alerts.py` | `tests\test_alert_feed.py`, `tests\test_alert_scheduler.py`, `tests\test_chart_alarm.py`, `tests\test_duplicate_alert_ui.py`, `tests\test_watch_alerts.py`, `tests\test_watch_symbol_ui.py` |
| `ui/watchdog_runner.py` | `tests\test_sistem_sagligi.py` |
| `ui/webhook_idempotency.py` | `tests\test_webhook_receiver.py` |
| `ui/webhook_receiver.py` | `tests\test_webhook_receiver.py` |
| `ui/weekly_audit.py` | `tests\test_faz2_audit.py`, `tests\test_kapi1.py`, `tests\test_meta_bridge.py`, `tests\test_profit_engine.py`, `tests\test_validation_stats.py` |
| `ui/weekly_summary.py` | `tests\test_weekly_summary.py` |
| `ui/wfo_integration.py` | — |
| `ui/whale_guard.py` | `tests\test_live_guard.py` |
| `ui/windows_safety.py` | `tests\test_global_context.py`, `tests\test_windows_safety.py` |
| `ui/ws_feed.py` | `tests\test_p1_data.py` |
| `ui/yardim_merkezi.py` | `tests\test_yardim_merkezi.py` |
| `ui/yasal_sayfa.py` | `tests\test_yasal_sayfa.py` |
| `ui/yedek_otomasyonu.py` | `tests\test_yedek_otomasyonu.py` |
| `ui/yedek_provasi.py` | `tests\test_is3_yedek.py` |
| `ui/yetki_sign.py` | `tests\test_kapi3_5.py`, `tests\test_yetki_imza.py` |
| `ui/yol_guvenligi.py` | `tests\test_yol_guvenligi.py` |
| `ui/yukselis_takibi.py` | `tests\test_yukselis_takibi.py` |

# API dokümanı

Kaynak: `backend/app/main.py` dekoratörleri (otomatik çıkarım). Yalnız gerçek uçlar vardır.
Kimlik: uzak erişimde token zorunlu; yerel ağda serbest (main.py ara katmanı).
Gerçek emir uçları yok; `live_allowed` daima `false`.

Toplam uç: 144

| Yöntem | Yol | Fonksiyon | Giriş alanları | Başarılı yanıt alanları | Hata kodları | Açıklama |
|---|---|---|---|---|---|---|
| GET | `/` | `root` | — | `docs`, `service`, `status`, `version` | — | — |
| GET | `/action/feedback` | `action_feedback` | `action`, `ok` | — | — | — |
| GET | `/alarms` | `get_alarms` | `symbol` | `alarms`, `ok` | — | Get all alarms, optionally filtered by symbol. |
| POST | `/alarms` | `create_alarm` | `req` | `alarm`, `ok` | — | Create a new price/indicator alarm. |
| GET | `/alarms/active` | `get_active_alarms` | — | `alarms`, `ok` | — | Get all active (enabled, not triggered) alarms. |
| GET | `/alarms/triggered` | `get_triggered_alarms` | — | `alarms`, `ok` | — | Get all triggered alarms. |
| DELETE | `/alarms/{alarm_id}` | `delete_alarm` | `alarm_id` | `ok` | — | Delete an alarm. |
| POST | `/alarms/{alarm_id}/reset` | `reset_alarm` | `alarm_id` | `ok` | — | Reset a triggered alarm. |
| POST | `/alarms/{alarm_id}/toggle` | `toggle_alarm` | `alarm_id`, `enabled` | `enabled`, `ok` | — | Enable or disable an alarm. |
| GET | `/alerts/scheduler-status` | `alerts_scheduler_status` | — | — | — | — |
| GET | `/apk` | `get_apk_direct` | `request` | — | — | Doğrudan APK indirme (token/TTL yok; defalarca indirilebilir). |
| GET | `/app/version` | `app_version` | — | `apk_sha256`, `apk_size`, `apk_url`, `live_allowed`, `min_supported`, `not`, `ok`, `verdict`, `version` | — | Mobil APK sürüm bilgisi — uygulama içi güncelleme kontrolü için. |
| GET | `/archive/status` | `archive_status` | — | — | — | — |
| GET | `/audit_report` | `get_audit_report` | `limit` | — | — | — |
| POST | `/auth/login` | `auth_login` | `username`, `password` | `live_allowed`, `ok`, `token`, `verdict` | — | Mobil giriş — kimlik ui.auth defterinden doğrulanır (kodda gömülü yok). |
| GET | `/auth/verify` | `auth_verify` | `token` | `live_allowed`, `ok`, `verdict` | — | — |
| GET | `/bist/quote/{symbol}` | `bist_quote` | `symbol` | `error`, `live_allowed`, `ok`, `verdict` | — | BIST hisse anlık fiyatı (gerçek veri, salt okunur; emir göndermez). |
| GET | `/bot/audit` | `bot_audit_endpoint` | — | — | — | Meta ::DEV73 — bot emir güvenliği denetimi (salt okunur). |
| GET | `/btc/assistant` | `get_btc_assistant` | `symbol` | `aleyhte`, `decision`, `gecersizlestiren`, `lehte`, `live_allowed`, `ok`, `paper_only`, `symbol`, `verdict` | — | BTC akıllı asistanı — yalnızca danışmanlık çıktısı (emir ucu değildir). |
| GET | `/budget_panel` | `get_budget_panel` | — | `breaches`, `budgetSeconds`, `live_allowed`, `ok`, `pytestCount`, `verdict`, `verifySeconds` | — | — |
| GET | `/changes` | `get_changes` | `limit` | — | — | — |
| GET | `/chart/data` | `get_chart_data` | `symbol`, `timeframe`, `limit` | `data`, `indicators`, `ok`, `symbol`, `timeframe` | — | Get chart data for symbol. |
| POST | `/chart/symbol` | `set_chart_symbol` | `symbol` | `ok`, `symbol` | — | Set current chart symbol. |
| POST | `/chart/timeframe` | `set_chart_timeframe` | `timeframe` | `ok`, `timeframe` | — | Set current chart timeframe. |
| POST | `/copy/paper` | `copy_paper` | `govde` | — | — | Lider sinyallerini kâğıt takipçiye uygula (emir göndermez). |
| GET | `/data/freshness/check` | `data_freshness_check` | `interval`, `age_sec` | — | — | — |
| GET | `/data/freshness/policy` | `data_freshness_policy` | — | `live_allowed`, `max_delay_sec`, `ok`, `timeframes`, `verdict` | — | Veri tazelik politikası (Dart DataReliabilityClient sözleşmesi). |
| GET | `/data_reliability` | `get_data_reliability` | — | `maxDelaySec`, `ok`, `problems`, `symbolsChecked`, `timeframes` | — | — |
| GET | `/decisions` | `get_decisions` | `limit` | `decisions` | — | — |
| GET | `/deploy/checklist` | `deploy_checklist` | — | — | — | — |
| POST | `/device/command` | `device_command` | `data` | `action`, `live_allowed`, `ok`, `reason`, `target`, `verdict` | — | Cihaz komutu: yalnızca ALLOWED_ACTIONS; emir eylemleri reddedilir. |
| GET | `/digest` | `get_digest` | `limit` | — | — | — |
| GET | `/evidence-archive` | `evidence_archive_snapshot` | — | — | — | — |
| POST | `/evidence-archive/build` | `evidence_archive_build` | — | — | — | — |
| GET | `/evidence-chain` | `evidence_chain_verify` | — | — | — | — |
| POST | `/evidence-chain/report` | `evidence_chain_report` | — | — | — | — |
| GET | `/evidence/suggest` | `get_evidence_suggest` | `criterion` | — | — | — |
| GET | `/evidence_suggest` | `get_evidence_suggest` | `criterion` | — | — | — |
| GET | `/experiment-config` | `experiment_config_build` | `criterion` | — | — | — |
| POST | `/experiment-config` | `experiment_config_save` | `data` | — | — | — |
| GET | `/experiment-config/load` | `experiment_config_load` | `criterion` | — | — | — |
| GET | `/experiment-config/nearest` | `experiment_config_nearest` | — | — | — | — |
| GET | `/experiment-log` | `get_experiment_log` | `limit` | — | — | — |
| POST | `/experiment-log` | `post_experiment_log` | `data` | — | — | — |
| GET | `/experiment-log/audit` | `experiment_log_audit` | — | — | — | — |
| GET | `/experiment-plan` | `get_experiment_plan` | — | — | — | — |
| GET | `/experiment_log` | `get_experiment_log` | `limit` | — | — | — |
| POST | `/experiment_log` | `post_experiment_log` | `data` | — | — | — |
| GET | `/experiment_plan` | `get_experiment_plan` | — | — | — | — |
| GET | `/export` | `export_data` | `format`, `limit` | — | — | Dışa aktarım: ?format=json → JSON (tek kaynak), varsayılan CSV metni. |
| GET | `/freshness` | `get_freshness` | — | `ageSec`, `evidence`, `live_allowed`, `ok`, `stale`, `verdict` | — | — |
| GET | `/gate/alerts` | `gate_alerts_endpoint` | — | — | — | Meta + Gemini ::DEV89 — kilit alarm/log kuralları (salt okunur). |
| GET | `/gate/status` | `gate_status_endpoint` | — | — | — | Meta + Gemini ::DEV86 — merkezi emir kapısı durumu (salt okunur). |
| GET | `/global/fetch` | `global_fetch` | `symbol` | — | — | — |
| GET | `/global/markets` | `get_global_markets` | — | `live_allowed`, `ok`, `verdict` | — | — |
| GET | `/global/validate` | `global_validate` | — | — | — | Küresel sembol evreni doğrulaması — çekirdek motor (core.global_markets). |
| GET | `/go-gap` | `go_gap_endpoint` | — | — | — | Meta ::DEV43 — GO eşik açığı (salt okunur, GO vermez). |
| GET | `/go_gap` | `get_go_gap` | — | — | — | — |
| GET | `/health` | `health` | — | `live_allowed`, `ok`, `paper_only`, `started_at`, `status`, `timestamp`, `version` | — | — |
| GET | `/health/panel` | `health_panel` | — | — | — | Health panel for mobile dashboard — gerçek panel bileşimi (mock YOK). |
| GET | `/health/resilient` | `health_resilient` | — | `ok` | — | — |
| GET | `/history` | `get_history` | `limit` | — | — | — |
| GET | `/install/bridge` | `install_bridge_snapshot` | `limit` | — | — | — |
| GET | `/install/download` | `install_download_page` | `t` | — | — | Önizleme sayfası — token'ı TÜKETMEZ (yalnızca doğrular). |
| POST | `/install/download` | `install_download_post` | `t` | `live_allowed`, `ok`, `reason`, `verdict` | — | Kodu tüketir, kısa ömürlü dosya anahtarına 303 yönlendirir. |
| GET | `/install/file/{key}` | `install_file` | `key`, `request` | `live_allowed`, `ok`, `reason`, `verdict` | — | Dosya anahtarıyla APK sunar (Range destekli, fail-closed JSON). |
| POST | `/install/link` | `create_install_link` | `target`, `phone`, `ttl_sec`, `port` | — | — | Kurulum bağlantısı — tek kaynak ui.install_bridge (SMS gönderilmez). |
| GET | `/install/manifest` | `install_manifest` | — | — | — | — |
| GET | `/install/status` | `install_status` | `limit` | — | — | Kurulum köprüsü durumu — tek kaynak ui.install_bridge defteri. |
| GET | `/install/verify` | `install_verify` | `t` | — | — | Bağlantıyı doğrular ama TÜKETMEZ. |
| POST | `/install_bridge` | `create_install_bridge` | `target`, `phone` | `ok` | — | — |
| GET | `/install_bridge/status` | `get_install_status` | — | `ok` | — | — |
| GET | `/journal` | `get_journal` | `limit` | — | — | — |
| POST | `/mcp` | `mcp_jsonrpc` | `msg` | — | — | MCP stdio sunucusunun HTTP köprüsü (salt okunur araçlar, emir yok). |
| GET | `/metrics` | `metrics` | — | `budget_ms`, `live_allowed`, `ok`, `p95_ms`, `samples`, `verdict`, `within_budget` | — | Sistem gecikme ölçümleri (perf defteri; ever solmaz, canlı emir yok). |
| POST | `/mobile/actions/kill-switch` | `mobile_kill_switch` | `request` | `live_allowed`, `verdict` | — | — |
| GET | `/mobile/onaylar` | `mobile_onay_list` | `request` | `flags`, `gate`, `kill_switch`, `limit_takip`, `live_allowed`, `ok`, `proposals`, `user`, `verdict` | — | — |
| POST | `/mobile/onaylar/{pid}/onayla` | `mobile_onay_approve` | `pid`, `request` | `live_allowed`, `proposal`, `verdict` | — | — |
| POST | `/mobile/onaylar/{pid}/reddet` | `mobile_onay_reject` | `pid`, `request` | `live_allowed`, `verdict` | — | — |
| POST | `/mobile_auth/login` | `mobile_login` | `req` | `token` | — | — |
| POST | `/mobile_auth/logout` | `mobile_logout` | `token` | `ok` | — | — |
| POST | `/mobile_auth/verify` | `mobile_verify` | `token` | `valid` | — | — |
| GET | `/order/rehearsal` | `order_rehearsal` | `symbol`, `side`, `notional_try`, `post_only`, `algo` | — | — | Canlı fiyat+filtrelerle emir provası — asla gönderim yapmaz. |
| GET | `/orders/open` | `get_open_orders` | — | `count`, `dolan`, `durum`, `live_allowed`, `mutabakat`, `not`, `oco`, `ok`, `orders`, `verdict` | — | Borsadaki açık emirler (salt okunur) + niyet defteriyle mutabakat. |
| GET | `/orders/query/{order_id}` | `get_order_query` | `order_id`, `symbol` | `data`, `live_allowed`, `ok`, `verdict` | — | Tek emrin borsadaki durumu (salt okunur). |
| GET | `/overview` | `get_overview` | — | `drawdown`, `freshness`, `health`, `last_decision`, `last_net`, `last_reason`, `live_allowed`, `ok`, `regressions`, `risk`, `verdict` | — | — |
| GET | `/param_versions` | `get_param_versions` | `limit` | `live_allowed`, `ok`, `verdict`, `versions` | — | — |
| POST | `/param_versions/rollback` | `rollback_param_version` | `target_version` | `ok`, `reason` | — | — |
| POST | `/params/rollback/{version}` | `rollback_param_version_path` | `version` | — | — | Flutter yolu: POST /params/rollback/{version} (ui defteri). |
| POST | `/params/snapshot` | `params_snapshot` | `data` | — | — | — |
| GET | `/params/versions` | `get_param_versions` | `limit` | `live_allowed`, `ok`, `verdict`, `versions` | — | — |
| GET | `/perf` | `get_perf` | — | — | — | — |
| GET | `/performance/panel` | `performance_panel` | — | — | — | Performans bütçe paneli — gerçek ölçümler (core.performance_panel). |
| GET | `/pnl` | `get_pnl` | — | — | — | Tek P&L kaynağı (P0-13/14) — SQL önce, boşsa açık json_fallback. |
| GET | `/portfolio` | `get_portfolio` | — | `pnl` | — | — |
| POST | `/portfolio/refresh` | `refresh_portfolio` | — | — | — | — |
| GET | `/price/check` | `price_check_endpoint` | `symbol` | — | — | Çoklu borsa çapraz fiyat (salt okunur, emir yok, NO-GO). |
| GET | `/privacy` | `privacy` | `dil` | — | — | Gizlilik politikası (mağaza için barındırılan URL). |
| POST | `/push/register` | `push_register` | `govde` | — | — | Cihaz FCM token'ını kaydet. |
| POST | `/push/send` | `push_send` | `govde` | `gonderilmedi`, `ok`, `reason`, `tekrar` | — | Kayıtlı tüm cihazlara bildirim gönder (gerçek gönderim; emir değil). |
| GET | `/push/status` | `push_status` | — | `analiz`, `cihaz`, `hazir`, `ok` | — | FCM hazırlığı ve kayıtlı cihaz sayısı (sır göstermez). |
| GET | `/regressions` | `get_regressions` | `limit` | — | — | — |
| POST | `/replay/data` | `set_replay_data` | `symbol`, `timeframe` | — | — | Replay verisi istemcide yüklenir; sunucu durumu tutmaz. |
| POST | `/replay/pause` | `replay_pause` | — | — | — | — |
| POST | `/replay/play` | `replay_play` | — | — | — | — |
| POST | `/replay/seek` | `replay_seek` | `progress` | — | — | — |
| POST | `/replay/speed` | `replay_speed` | `speed` | — | — | — |
| GET | `/replay/status` | `replay_status` | — | `note`, `ok` | — | — |
| POST | `/replay/step` | `replay_step` | `direction` | — | — | — |
| POST | `/replay/stop` | `replay_stop` | — | — | — | — |
| GET | `/report` | `get_audit_report` | `limit` | — | — | — |
| GET | `/report/modules` | `report_modules` | — | — | — | — |
| GET | `/report/text` | `report_text` | `limit` | — | — | — |
| GET | `/report_copy` | `get_report_copy` | — | — | — | — |
| GET | `/risk` | `get_risk` | `limit` | — | — | — |
| GET | `/setup-code` | `setup_code` | `port` | — | — | — |
| POST | `/signal/follow` | `signal_follow` | `govde` | — | — | Abone olunan sinyalleri kâğıt takip et (copy trading ölçümü). |
| GET | `/signal/market` | `signal_market` | `limit` | — | — | Sinyal marketi: yayıncılar ve son sinyaller (salt okunur). |
| POST | `/signal/publish` | `signal_publish` | `govde` | — | — | Sinyal yayınla (kâğıt; emir üretmez). |
| POST | `/signal/subscribe` | `signal_subscribe` | `govde` | — | — | Sağlayıcıya abone ol / takibi bırak. |
| GET | `/state` | `get_state` | — | `connected`, `events`, `head_seq`, `live_allowed`, `ok`, `verdict` | — | Bağlı cihazlar + seq defteri özeti (salt okunur). |
| POST | `/strategies` | `create_strategy` | `req` | `ok`, `strategy` | — | Strateji tanımını saklar (kalıcı kayıt). |
| GET | `/strategies/{strategy_id}` | `get_strategy` | `strategy_id` | `ok`, `strategy` | — | Saklanan strateji tanımını okur; yoksa 404. |
| POST | `/strategies/{strategy_id}/code` | `generate_strategy_code` | `strategy_id` | — | — | Kod üretimi mobil uygulamada yereldir; backend bunu taklit etmez. |
| GET | `/suggestions` | `get_suggestions` | `limit` | `ok` | — | — |
| GET | `/suggestions/v2` | `get_suggestions_v2` | — | `actions`, `count`, `live_allowed`, `ok`, `verdict` | — | — |
| GET | `/suggestions_v2` | `get_suggestions_v2` | — | `actions`, `count`, `live_allowed`, `ok`, `verdict` | — | — |
| GET | `/sync` | `get_sync` | `after_seq` | `events`, `head_seq`, `live_allowed`, `ok`, `verdict` | — | Seq açığı kurtarma: after_seq sonrası olaylar. |
| GET | `/tax/lots` | `tax_lots` | `method`, `format`, `ulke` | — | — | Kapalı işlemlerden FIFO/LIFO/HIFO maliyet bazı + CSV (salt okunur). |
| GET | `/terms` | `terms` | `dil` | — | — | Kullanım koşulları (TR/EN). |
| GET | `/timeframes` | `get_timeframes` | — | `live_allowed`, `ok`, `rows`, `source`, `verdict` | — | — |
| GET | `/trades` | `get_trades` | `limit`, `symbol`, `status` | `pending` | — | P0-14 — işlem geçmişi SQL `trades` tablosundan sorgulanır. |
| GET | `/triggers` | `triggers_list` | — | `analiz`, `kurallar`, `ok` | — | Kullanıcı tetikleyici kuralları (bildir/duraklat; emir yok). |
| POST | `/triggers` | `triggers_add` | `govde` | — | — | — |
| DELETE | `/triggers/{kural_id}` | `triggers_delete` | `kural_id` | — | — | — |
| POST | `/tv/webhook` | `tv_webhook` | `request` | — | — | TradingView Webhook Endpoint. |
| GET | `/varliklar` | `get_varliklar` | — | `ok` | — | — |
| GET | `/watchlist` | `watchlist_snapshot` | `token` | `live_allowed`, `ok`, `verdict` | — | — |
| POST | `/watchlist/alert` | `watchlist_add_alert` | `data` | `live_allowed`, `message`, `ok`, `reason`, `verdict` | — | — |
| GET | `/watchlist/export` | `watchlist_export` | `token` | `csv`, `live_allowed`, `ok`, `verdict` | — | — |
| GET | `/watchlist/history` | `watchlist_history` | `token` | `history`, `live_allowed`, `ok`, `verdict` | — | — |
| GET | `/weekly` | `get_weekly` | `limit` | — | — | — |
| WEBSOCKET | `/ws` | `websocket_echo_endpoint` | `websocket` | — | — | Basit echo ucu (test/iskelet): gelen metni JSON olarak geri yollar. |
| WEBSOCKET | `/ws/seq` | `websocket_endpoint` | `websocket`, `device` | — | — | Seq'li WS: komutlar _tracker'a yayınlanır, her bağlı cihaza fan-out olur. |

# Ölü kod raporu

Not: **doğrulama gerekli** — dinamik çağrı (getattr, callback, CLI, dekoratör) olabilir.
Bu raporda kod silinmez; yalnız aday listesi verilir.

Toplam aday: 580

| Fonksiyon | Dosya:satır | Kısa açıklama |
|---|---|---|
| `safe_summary` | `backend/app/core/config.py:186` | Sır İÇERMEYEN yapılandırma özeti (bağlantı değerleri asla dönülmez). |
| `get_latest_decisions` | `backend/app/core/database.py:404` | — |
| `get_history_points` | `backend/app/core/database.py:414` | — |
| `get_portfolio_snapshot` | `backend/app/core/database.py:424` | — |
| `get_weekly_snapshot` | `backend/app/core/database.py:489` | — |
| `get_daily_digest` | `backend/app/core/database.py:540` | — |
| `state_for` | `backend/app/core/resilience.py:59` | — |
| `hash_password` | `backend/app/core/security.py:57` | Hash a password using Argon2 |
| `verify_password` | `backend/app/core/security.py:62` | Verify a password against its hash |
| `ping_timescale` | `backend/app/db/connections.py:13` | — |
| `ping_redis` | `backend/app/db/connections.py:32` | — |
| `_govde_siniri` | `backend/app/main.py:219` | Çok büyük gövdeyi işleme almadan 413 + tutarlı Türkçe JSON döndür. |
| `_guvenlik_basliklari` | `backend/app/main.py:234` | Standart sertleştirme başlıkları (OWASP önerisi). |
| `websocket_echo_endpoint` | `backend/app/main.py:280` | Basit echo ucu (test/iskelet): gelen metni JSON olarak geri yollar. |
| `websocket_endpoint` | `backend/app/main.py:296` | Seq'li WS: komutlar _tracker'a yayınlanır, her bağlı cihaza fan-out olur. |
| `get_state` | `backend/app/main.py:374` | Bağlı cihazlar + seq defteri özeti (salt okunur). |
| `get_sync` | `backend/app/main.py:385` | Seq açığı kurtarma: after_seq sonrası olaylar. |
| `get_history` | `backend/app/main.py:516` | — |
| `get_changes` | `backend/app/main.py:539` | — |
| `get_portfolio` | `backend/app/main.py:552` | — |
| `get_pnl` | `backend/app/main.py:561` | Tek P&L kaynağı (P0-13/14) — SQL önce, boşsa açık json_fallback. |
| `get_trades` | `backend/app/main.py:567` | P0-14 — işlem geçmişi SQL `trades` tablosundan sorgulanır. |
| `refresh_portfolio` | `backend/app/main.py:578` | — |
| `export_data` | `backend/app/main.py:601` | Dışa aktarım: ?format=json → JSON (tek kaynak), varsayılan CSV metni. |
| `get_risk` | `backend/app/main.py:617` | — |
| `get_weekly` | `backend/app/main.py:632` | — |
| `get_param_versions` | `backend/app/main.py:643` | — |
| `rollback_param_version` | `backend/app/main.py:652` | — |
| `rollback_param_version_path` | `backend/app/main.py:669` | Flutter yolu: POST /params/rollback/{version} (ui defteri). |
| `get_perf` | `backend/app/main.py:692` | — |
| `price_check_endpoint` | `backend/app/main.py:743` | Çoklu borsa çapraz fiyat (salt okunur, emir yok, NO-GO). |
| `get_journal` | `backend/app/main.py:751` | — |
| `get_audit_report` | `backend/app/main.py:763` | — |
| `get_report_copy` | `backend/app/main.py:775` | — |
| `get_timeframes` | `backend/app/main.py:795` | — |
| `get_suggestions_v2` | `backend/app/main.py:813` | — |
| `get_btc_assistant` | `backend/app/main.py:826` | BTC akıllı asistanı — yalnızca danışmanlık çıktısı (emir ucu değildir). |
| `get_digest` | `backend/app/main.py:882` | — |
| `bot_audit_endpoint` | `backend/app/main.py:906` | Meta ::DEV73 — bot emir güvenliği denetimi (salt okunur). |
| `gate_status_endpoint` | `backend/app/main.py:912` | Meta + Gemini ::DEV86 — merkezi emir kapısı durumu (salt okunur). |
| `gate_alerts_endpoint` | `backend/app/main.py:924` | Meta + Gemini ::DEV89 — kilit alarm/log kuralları (salt okunur). |
| `go_gap_endpoint` | `backend/app/main.py:932` | Meta ::DEV43 — GO eşik açığı (salt okunur, GO vermez). |
| `get_experiment_plan` | `backend/app/main.py:945` | — |
| `post_experiment_log` | `backend/app/main.py:969` | — |
| `get_evidence_suggest` | `backend/app/main.py:985` | — |
| `create_install_bridge` | `backend/app/main.py:1001` | — |
| `get_install_status` | `backend/app/main.py:1010` | — |
| `auth_login` | `backend/app/main.py:1016` | Mobil giriş — kimlik ui.auth defterinden doğrulanır (kodda gömülü yok). |
| `auth_verify` | `backend/app/main.py:1024` | — |
| `data_freshness_policy` | `backend/app/main.py:1030` | Veri tazelik politikası (Dart DataReliabilityClient sözleşmesi). |
| `global_validate` | `backend/app/main.py:1040` | Küresel sembol evreni doğrulaması — çekirdek motor (core.global_markets). |
| `get_open_orders` | `backend/app/main.py:1137` | Borsadaki açık emirler (salt okunur) + niyet defteriyle mutabakat. |
| `get_order_query` | `backend/app/main.py:1184` | Tek emrin borsadaki durumu (salt okunur). |
| `mcp_jsonrpc` | `backend/app/main.py:1201` | MCP stdio sunucusunun HTTP köprüsü (salt okunur araçlar, emir yok). |
| `triggers_list` | `backend/app/main.py:1216` | Kullanıcı tetikleyici kuralları (bildir/duraklat; emir yok). |
| `triggers_add` | `backend/app/main.py:1224` | — |
| `triggers_delete` | `backend/app/main.py:1231` | — |
| `push_status` | `backend/app/main.py:1238` | FCM hazırlığı ve kayıtlı cihaz sayısı (sır göstermez). |
| `push_register` | `backend/app/main.py:1247` | Cihaz FCM token'ını kaydet. |
| `push_send` | `backend/app/main.py:1263` | Kayıtlı tüm cihazlara bildirim gönder (gerçek gönderim; emir değil). |
| `signal_market` | `backend/app/main.py:1291` | Sinyal marketi: yayıncılar ve son sinyaller (salt okunur). |
| `signal_publish` | `backend/app/main.py:1299` | Sinyal yayınla (kâğıt; emir üretmez). |
| `signal_subscribe` | `backend/app/main.py:1309` | Sağlayıcıya abone ol / takibi bırak. |
| `signal_follow` | `backend/app/main.py:1319` | Abone olunan sinyalleri kâğıt takip et (copy trading ölçümü). |
| `copy_paper` | `backend/app/main.py:1331` | Lider sinyallerini kâğıt takipçiye uygula (emir göndermez). |
| `tax_lots` | `backend/app/main.py:1345` | Kapalı işlemlerden FIFO/LIFO/HIFO maliyet bazı + CSV (salt okunur). |
| `get_apk_direct` | `backend/app/main.py:1401` | Doğrudan APK indirme (token/TTL yok; defalarca indirilebilir). |
| `install_download_page` | `backend/app/main.py:1414` | Önizleme sayfası — token'ı TÜKETMEZ (yalnızca doğrular). |
| `install_download_post` | `backend/app/main.py:1447` | Kodu tüketir, kısa ömürlü dosya anahtarına 303 yönlendirir. |
| `install_file` | `backend/app/main.py:1459` | Dosya anahtarıyla APK sunar (Range destekli, fail-closed JSON). |
| `get_budget_panel` | `backend/app/main.py:1472` | — |
| `get_global_markets` | `backend/app/main.py:1484` | — |
| `bist_quote` | `backend/app/main.py:1530` | BIST hisse anlık fiyatı (gerçek veri, salt okunur; emir göndermez). |
| `get_data_reliability` | `backend/app/main.py:1541` | — |
| `_alert_scheduler_startup` | `backend/app/main.py:1580` | Fiyat alarmı zamanlayıcısını başlatır (testlerde yan etki YOK). |
| `_alert_scheduler_shutdown` | `backend/app/main.py:1591` | — |
| `device_command` | `backend/app/main.py:1610` | Cihaz komutu: yalnızca ALLOWED_ACTIONS; emir eylemleri reddedilir. |
| `alerts_scheduler_status` | `backend/app/main.py:1621` | — |
| `data_freshness_check` | `backend/app/main.py:1631` | — |
| `evidence_archive_snapshot` | `backend/app/main.py:1653` | — |
| `evidence_archive_build` | `backend/app/main.py:1663` | — |
| `evidence_chain_verify` | `backend/app/main.py:1673` | — |
| `evidence_chain_report` | `backend/app/main.py:1683` | — |
| `experiment_config_nearest` | `backend/app/main.py:1693` | — |
| `experiment_config_build` | `backend/app/main.py:1703` | — |
| `experiment_config_save` | `backend/app/main.py:1713` | — |
| `experiment_config_load` | `backend/app/main.py:1723` | — |
| `experiment_log_audit` | `backend/app/main.py:1733` | — |
| `global_fetch` | `backend/app/main.py:1743` | — |
| `install_bridge_snapshot` | `backend/app/main.py:1754` | — |
| `install_manifest` | `backend/app/main.py:1764` | — |
| `create_install_link` | `backend/app/main.py:1774` | Kurulum bağlantısı — tek kaynak ui.install_bridge (SMS gönderilmez). |
| `install_verify` | `backend/app/main.py:1785` | Bağlantıyı doğrular ama TÜKETMEZ. |
| `install_status` | `backend/app/main.py:1796` | Kurulum köprüsü durumu — tek kaynak ui.install_bridge defteri. |
| `archive_status` | `backend/app/main.py:1822` | — |
| `params_snapshot` | `backend/app/main.py:1833` | — |
| `health_resilient` | `backend/app/main.py:1845` | — |
| `watchlist_snapshot` | `backend/app/main.py:1872` | — |
| `watchlist_add_alert` | `backend/app/main.py:1885` | — |
| `watchlist_history` | `backend/app/main.py:1908` | — |
| `watchlist_export` | `backend/app/main.py:1919` | — |
| `report_modules` | `backend/app/main.py:1930` | — |
| `get_chart_data` | `backend/app/main.py:1959` | Get chart data for symbol. |
| `set_chart_symbol` | `backend/app/main.py:1995` | Set current chart symbol. |
| `set_chart_timeframe` | `backend/app/main.py:2002` | Set current chart timeframe. |
| `create_alarm` | `backend/app/main.py:2031` | Create a new price/indicator alarm. |
| `get_alarms` | `backend/app/main.py:2049` | Get all alarms, optionally filtered by symbol. |
| `delete_alarm` | `backend/app/main.py:2091` | Delete an alarm. |
| `create_strategy` | `backend/app/main.py:2146` | Strateji tanımını saklar (kalıcı kayıt). |
| `get_strategy` | `backend/app/main.py:2163` | Saklanan strateji tanımını okur; yoksa 404. |
| `generate_strategy_code` | `backend/app/main.py:2174` | Kod üretimi mobil uygulamada yereldir; backend bunu taklit etmez. |
| `set_replay_data` | `backend/app/main.py:2205` | Replay verisi istemcide yüklenir; sunucu durumu tutmaz. |
| `replay_play` | `backend/app/main.py:2211` | — |
| `replay_pause` | `backend/app/main.py:2216` | — |
| `replay_stop` | `backend/app/main.py:2221` | — |
| `replay_speed` | `backend/app/main.py:2226` | — |
| `replay_seek` | `backend/app/main.py:2231` | — |
| `replay_step` | `backend/app/main.py:2236` | — |
| `replay_status` | `backend/app/main.py:2241` | — |
| `mobile_login` | `backend/app/main.py:2255` | — |
| `mobile_verify` | `backend/app/main.py:2263` | — |
| `mobile_logout` | `backend/app/main.py:2269` | — |
| `mobile_onay_list` | `backend/app/main.py:2303` | — |
| `mobile_onay_approve` | `backend/app/main.py:2332` | — |
| `mobile_onay_reject` | `backend/app/main.py:2344` | — |
| `mobile_kill_switch` | `backend/app/main.py:2354` | — |
| `kilit_birak` | `backend/app/services/koruma_surucusu.py:856` | Kendi kilidimizi sil (temiz çıkış). |
| `sma_indicator` | `backend/app/services/signal_engine.py:34` | Simple Moving Average fallback. |
| `macd_indicator` | `backend/app/services/signal_engine.py:54` | MACD fallback. |
| `stochastic_indicator` | `backend/app/services/signal_engine.py:63` | Stochastic Oscillator fallback. |
| `adx_indicator` | `backend/app/services/signal_engine.py:79` | Average Directional Index fallback. |
| `williams_r` | `backend/app/services/signal_engine.py:84` | Williams %R fallback. |
| `cci_indicator` | `backend/app/services/signal_engine.py:90` | Commodity Channel Index fallback. |
| `obv_indicator` | `backend/app/services/signal_engine.py:97` | On Balance Volume fallback. |
| `vwap_indicator` | `backend/app/services/signal_engine.py:102` | VWAP fallback. |
| `keltner_channel` | `backend/app/services/signal_engine.py:108` | Keltner Channel fallback. |
| `ichimoku` | `backend/app/services/signal_engine.py:116` | Ichimoku Cloud fallback (simplified). |
| `sma_indicator` | `backend/app/services/signal_engine.py:131` | Simple Moving Average fallback. |
| `macd_indicator` | `backend/app/services/signal_engine.py:151` | MACD fallback. |
| `publish_pending` | `backend/app/workers/outbox.py:101` | Tek tur yayın. Başarısız olay outbox'ta kalır, sonraki turda tekrar denenir. |
| `assign` | `ui/ab_test.py:29` | Deterministik, stabil varyant ataması (kullanıcı bazlı). |
| `format_status` | `ui/accessibility.py:33` | — |
| `rapor_72s` | `ui/acil_denetim.py:122` | 72 saatlik inceleme özeti: durum, kanıt, K/Z, öneri. |
| `record_action` | `ui/action_trace.py:27` | Tek kullanıcı eylemini append-only deftere yaz. |
| `yetki_matrisi` | `ui/admin_gozlem.py:99` | Kimin ne yapabildiği — net, denetlenebilir. |
| `ensure_admin` | `ui/admin_panel.py:60` | İlk yerel hesap yönetici değilse otomatik ata (bootstrap). |
| `regime_hysteresis` | `ui/advanced_market.py:43` | Dur-kalk önleyen hysteresis: yüksek olasılıkla dur, düşükle geri dön. |
| `poll_cadence` | `ui/advanced_market.py:63` | Poll cadence strateji parametresi — veri gecikmesinin altina inmez. |
| `hmm_regime_bic` | `ui/advanced_market.py:75` | Basitleştirilmiş BIC ile K seçimi (gerçek HEM için gozlem matrisi). |
| `bocpd_alarm` | `ui/advanced_market.py:102` | Basitleştirilmiş change-point alarmı — ani rejim kırılması tespiti. |
| `apply_to_backtests` | `ui/adverse_integration.py:19` | — |
| `maker_edge_panel` | `ui/adverse_integration.py:38` | — |
| `guide_with_adverse` | `ui/adverse_integration.py:45` | — |
| `auto_update_adverse` | `ui/adverse_integration.py:51` | — |
| `full_checks` | `ui/adverse_integration.py:57` | — |
| `build_plan` | `ui/agent.py:173` | — |
| `pretrade_checks` | `ui/agent.py:246` | — |
| `build_digest` | `ui/ai_analyst.py:40` | — |
| `gemini_commentary` | `ui/ai_analyst.py:60` | Gemini'den kısa yorum alır. (yorum, hata) döndürür; hata varsa yorum None. |
| `hizli_kontrol` | `ui/akilli_giris.py:139` | KÂR ODAKLI HIZLI GİRİŞ (tam rejim yerine döngü mantığı). |
| `note_local_error` | `ui/alert_scheduler.py:24` | ::DEV178 — sessiz `except: pass` yerine gözlemlenebilir hata kaydı. |
| `reconcile_from_exchange` | `ui/amm.py:199` | Geçmişte kaçan dolumları işlem geçmişinden deftere işle. |
| `dogrula_sayi` | `ui/api_dogrulama.py:21` | — |
| `dogrula_metin` | `ui/api_dogrulama.py:37` | — |
| `dogrula_alanlar` | `ui/api_dogrulama.py:51` | — |
| `render_guide` | `ui/api_keys.py:122` | Servis servis kayıt adresi, amaç ve yapılandırma durumu gösterir. |
| `render_editor` | `ui/api_keys.py:228` | Tarayıcıdan anahtar güncelleme (değerler maskelenir, boş bırakılan değişmez). |
| `render_gateio_editor` | `ui/api_keys.py:269` | Gate.io API anahtarı için maskeli yerel giriş formu. |
| `render_binance_tr_editor` | `ui/api_keys.py:291` | Binance TR anahtarları için maskeli yerel giriş formu ([binance_tr]). |
| `render_binance_editor` | `ui/api_keys.py:326` | Binance API anahtarını doğrudan bot panelinden girmek için küçük form. |
| `detect_intent` | `ui/assistant.py:78` | Kullanıcı cümlesini basit, deterministik bir niyete eşler. |
| `guard_check` | `ui/assistant.py:95` | Yanıt verilmeden önce uygulanması gereken güvenlik uyarısını döndürür. |
| `backtest_report` | `ui/audit.py:32` | — |
| `data_quality_report` | `ui/audit.py:91` | — |
| `signal_quality_report` | `ui/audit.py:134` | — |
| `readiness_check` | `ui/audit.py:176` | Gerçek para kullanımı için kontrol listesi. Varsayılan sonuç: ONAYLANMADI. |
| `delete_account` | `ui/auth.py:153` | Hesabı ve tüm kullanıcı verilerini siler. |
| `reset_user_data` | `ui/auth.py:166` | Ayarlar, portföy, geçmiş ve performans defterini siler; hesabı korur. |
| `bar_signature` | `ui/auto_refresh.py:15` | Son barın fiyatı + bar sayısı → imza. |
| `api_resilience` | `ui/autonomous_ops.py:336` | Binance TR API bakım koruması: 5 dk arayla 3 deneme, sonra bildir. |
| `record_run` | `ui/backtest_scorecard.py:52` | — |
| `son_konum` | `ui/bar_replay.py:19` | Oynatılabilecek en son adım. |
| `analyze_batch` | `ui/batch_analysis.py:80` | — |
| `render_batch` | `ui/batch_analysis.py:101` | — |
| `batch_text` | `ui/batch_analysis.py:146` | — |
| `gosterilsin_mi` | `ui/bildirim_tercihleri.py:61` | Kayıt kullanıcıya gösterilsin mi? (önem + kaynak + sessiz saat) |
| `okunmamis_sayi` | `ui/bildirimler.py:93` | — |
| `kritik_okunmamis` | `ui/bildirimler.py:97` | — |
| `require_fresh` | `ui/binance_tr_bot.py:115` | Emir öncesi tazelik kapısı — yaş yoksa/eskiyse False (fail-closed). |
| `set_local_armed` | `ui/binance_tr_bot.py:151` | — |
| `endeks_sembolleri` | `ui/bist_tarama.py:74` | Endeks bileşen sembolleri (borsapy). Hata durumunda boş liste. |
| `search_symbols` | `ui/bist_universe.py:73` | Sembol veya şirket adına göre hızlı filtreleme. |
| `company_info` | `ui/bist_universe.py:91` | — |
| `compute` | `ui/breadth.py:18` | — |
| `place_paper_order` | `ui/broker.py:58` | YALNIZCA paper ortamında emir oluşturur. |
| `live_account_status` | `ui/broker.py:115` | Canlı hesap durumunu okur (anahtar yoksa başarısız). |
| `capacity_limit` | `ui/capacity_impact.py:51` | Alpha'yı yiyen katılım oranı: Q/V = (A/(Y·sigma))^2. |
| `small_capital_check` | `ui/capacity_impact.py:65` | ₺506 için piyasa etkisi ihmal edilebilir mi? |
| `fib_seviyeleri` | `ui/chart_drawings.py:11` | bas→son aralığı için geri çekilme seviyeleri (0=bas, 1=son). |
| `seviye_ekle` | `ui/chart_drawings.py:20` | Yatay seviye ekler; liste fiyata göre sıralı döner. |
| `seviye_sil` | `ui/chart_drawings.py:30` | Verilen indeksteki seviyeyi siler (aralık dışıysa aynen döner). |
| `trend_gecerli` | `ui/chart_drawings.py:38` | İki nokta aynı değilse ve fiyatlar pozitifse trend geçerlidir. |
| `satir_dogrula` | `ui/cikis_fiyati.py:73` | Ledger SAT satırı tutarlı mı? |
| `halt_on_violation` | `ui/compliance.py:206` | F5: ihlal varsa ve canlı istenmişse HALT, paper'da yalnızca log. |
| `render_read_only` | `ui/components.py:30` | — |
| `render_empty_state` | `ui/components.py:34` | — |
| `render_error_state` | `ui/components.py:38` | — |
| `render_offline` | `ui/components.py:46` | — |
| `render_loading` | `ui/components.py:54` | — |
| `real_money_warning` | `ui/components.py:58` | Gerçek para kullanımı için görünür uyarı (bot ve canlı işlem sayfalarında). |
| `signal_badge` | `ui/components.py:72` | — |
| `confidence_gauge` | `ui/components.py:78` | — |
| `price_chart` | `ui/components.py:121` | Fiyat, SMA'lar, Bollinger bantları ve backtest işlem noktaları. |
| `oscillator_charts` | `ui/components.py:196` | Hacim, RSI ve MACD panelleri. |
| `equity_comparison` | `ui/components.py:240` | Seçili hisselerin backtest sermaye eğrilerini karşılaştırır. |
| `score_chart` | `ui/components.py:263` | Hisselerin sinyal puanlarını yön renkleriyle gösterir. |
| `trades_table` | `ui/components.py:298` | — |
| `gecmis_kaydet` | `ui/config_sema.py:141` | Config değiştiyse alan ADLARINI (değer ve sır adı olmadan) kaydet. |
| `son_degisiklikler` | `ui/config_sema.py:175` | — |
| `exit_signal` | `ui/connors.py:52` | Fiyat SMA5 üstüne çıkınca sat. |
| `exit_decision` | `ui/crash_bid.py:66` | Dolduktan sonra: +%2 hedef veya 4 saat timeout. |
| `record_crash` | `ui/crash_report.py:28` | İzole edilmiş bir kontrol hatasını kaydet. |
| `freshness_badges` | `ui/data_freshness.py:90` | Uyumluluk API'si — akilli_panel'deki rozet satırını çizer. |
| `gap_analysis` | `ui/data_quality.py:27` | Beklenen bar aralığına göre eksik bar / boşluk oranı. |
| `delay_distortion` | `ui/data_quality.py:70` | Gecikmeli sinyalin ileri getiriyle ilişkisinin bozulması. |
| `fetch_with_failover` | `ui/data_source_failover.py:53` | Önce birincil kaynak, yoksa disk snapshot (bayat uyarılı). |
| `motor_turu` | `ui/dca_strategy.py:133` | Geriye uyumlu sarmalayıcı: (eylem, kapanan). |
| `render_explanation` | `ui/decision_explain.py:198` | — |
| `collect` | `ui/derin_arastirma.py:93` | — |
| `recover` | `ui/disaster_recovery.py:74` | Son yedeği yükle; bozuksa önceki yedeği dene. |
| `render_once` | `ui/disclosure.py:23` | İlk girişte bir kez gösterilir; 'Anladım' ile kabul kaydedilir. |
| `mevcut_sirlari_sikilastir` | `ui/dosya_izni.py:44` | Bir kerelik: mevcut sır dosyalarının izinlerini daralt (içerik okunmaz). |
| `onedrive_uyarisi` | `ui/dosya_izni.py:50` | Ana anahtar OneDrive içindeyse uyarı metni; değilse boş. |
| `best_round_trip` | `ui/economics.py:40` | — |
| `panel_satirlari` | `ui/edge_senkron.py:396` | Panele basılacak satırlar — HER sayının yanında kaynak + pencere. |
| `etiket_satiri` | `ui/edge_senkron.py:425` | — |
| `kural_tablosu` | `ui/emir_kurallari.py:264` | Panel için sembol kuralı özeti (tanım; borsa değeri değil). |
| `record_view` | `ui/engagement.py:28` | — |
| `_size` | `ui/engine.py:91` | — |
| `active_for` | `ui/engine.py:151` | — |
| `_takip_sil` | `ui/entry_orders.py:339` | — |
| `takipler_yukle` | `ui/entry_orders.py:542` | Diskte kalan yarım takipleri sürece geri yükle (yeniden başlatma). |
| `render_html` | `ui/equalizer.py:207` | Barları HTML olarak üret (tüm metin kaçışlı, üzerine gelince açıklama). |
| `tl_seri` | `ui/equity_egrisi.py:101` | TL cinsinden bakiye serisi; TL alani yoksa None. |
| `reason_gruplari` | `ui/equity_egrisi.py:172` | SAT satirlarini grup adina gore say ve ortalama net hesapla. |
| `strateji_turet` | `ui/equity_egrisi.py:188` | Bos strateji alanini reason'dan turet; yoksa bilinmiyor. |
| `grafik_olustur` | `ui/equity_egrisi.py:198` | Equity grafigini (altair Chart) uret; veri yoksa None. |
| `isolate` | `ui/error_isolation.py:29` | [(label, callable), ...] listesini bağımsız çalıştır. |
| `summarize_fills` | `ui/execution_quality.py:42` | Dolum kayıtlarından TCA özeti. Her kayıt: arrival, fill, side, maker?, level? |
| `compare_to_assumption` | `ui/execution_quality.py:82` | Gözlenen kısayı backtest varsayımıyla karşılaştır — ÖNERİ, otomatik değişiklik YOK. |
| `scenario_compare` | `ui/fee_corrected.py:45` | — |
| `corrected_net` | `ui/fee_corrected.py:58` | — |
| `fee_assumption_guard` | `ui/fee_corrected.py:73` | — |
| `r_value` | `ui/format_tr.py:47` | +2,15R biçiminde R çarpanı. |
| `olc_cagri` | `ui/gecikme.py:252` | Fonksiyonu ölçerek çağır (istisna yukarı gider, kayıt yine yazılır). |
| `run_live` | `ui/gercek_veri_paper_test.py:89` | Gerçek (salt okunur) fiyatları topla, kağıt emirleri kaydet. |
| `fetch_safe` | `ui/global_markets.py:96` | Ağ okumasını üstel geri çekilme ile yapar (ban/storm riskine karşı). |
| `render_glossary` | `ui/glossary.py:97` | Sade dil sözlüğünü katlanabilir panel olarak gösterir. |
| `cycle_result` | `ui/grid_research.py:237` | — |
| `record_cycle` | `ui/grid_state_machine.py:62` | Döngüyü fee-dahil net ile kaydet; zarar serisini güncelle (Meta: brüt sayılmaz). |
| `record_shadow_cycle` | `ui/grid_state_machine.py:82` | Meta Tur-11: DURAKLAT'ta GÖLGE paper döngüsü — gerçek emir YOK. |
| `render_global_guide` | `ui/guide_ui.py:217` | Her sayfada görünen kompakt rehber düğmesi + kullanıcı bilgisi popup'ı. |
| `allocation_plan` | `ui/insights.py:244` | Profile uygun AL sinyallerinden kurgusal (paper) dağılım planı oluşturur. |
| `csv_metni` | `ui/islem_gecmisi.py:86` | UTF-8 (BOM'lu) CSV; başlıklar Türkçe, alanlar csv kurallarıyla kaçışlı. |
| `cikis_serbest` | `ui/izleme_modu.py:45` | — |
| `panel_metni` | `ui/izleme_modu.py:49` | — |
| `record_step` | `ui/journey_tracking.py:28` | — |
| `emir_ekle` | `ui/kagit_emir.py:28` | — |
| `onayli_iptal` | `ui/kagit_emir.py:67` | — |
| `disengage` | `ui/kill_switch.py:115` | Kaldırma için 2 insan adımı: env onayı + açık ifade. Kısmi onay RED. |
| `clear_halt` | `ui/kill_switch.py:189` | HALT kaldırma da 2 insan adımı ister. |
| `check_breakers` | `ui/kill_switch.py:202` | Devre kesicileri değerlendir. İlk tetikleyen neden döner. |
| `sifre_sifirla` | `ui/kimlik_yonetimi.py:43` | Şifreyi güvenli sıfırlar (düz metin kaydedilmez). |
| `mobil_yetkiler` | `ui/kimlik_yonetimi.py:55` | Telefondan PC'ye gönderilebilecek komutlar — emir YOK. |
| `dis_erisim_rehberi` | `ui/kimlik_yonetimi.py:75` | Dışarıdan (ev dışı) erişim için gereken adımlar ve mevcut durum. |
| `save_limits` | `ui/kullanici_emir.py:60` | — |
| `recent_orders` | `ui/live_bot.py:89` | — |
| `refresh_book` | `ui/live_feed.py:106` | Order book'u gerçek Binance TR REST'ten çek (WS depth alternatifi). |
| `first_unknown_halt` | `ui/live_transition.py:147` | Bilinmeyen durumda dur: bayrak eksik/bozuksa da halt (fail-closed). |
| `first_drift_halt` | `ui/live_transition.py:155` | Mutabakat sapmasında dur: bayrak eksik/bozuksa da halt (fail-closed). |
| `advance` | `ui/live_transition.py:164` | Aşama ilerletme TALEBİ — hiçbir şey yazmaz, hiçbir şey açmaz. |
| `create_manifest` | `ui/locked_holdout.py:31` | Tarama/test verisini ayıran kilitli manifest (yazmaz, döndürür). |
| `request_test` | `ui/locked_holdout.py:53` | Test verisine erişim izni — tarama aşamasında ASLA verilmez. |
| `mark_used` | `ui/locked_holdout.py:66` | Test bir kez kullanılır; sonrasında aynı veri tekrar açılamaz. |
| `split_indices` | `ui/locked_holdout.py:74` | Zamansal ayırım: önce tarama, sonra test (karıştırılmaz). |
| `iptal_ozeti` | `ui/maker_emir.py:75` | Son maker iptallerinin sayısı ve neden dağılımı (panel için). |
| `grid_levels` | `ui/market_regime.py:158` | Grid kademeleri: her %1 düşüşte AL, her %1 yükselişte SAT. |
| `loss_streak_count` | `ui/market_regime.py:208` | Panel için: üst üste kaç zarar var (0-3). |
| `render_sidebar_ticker` | `ui/market_ticker.py:95` | Sidebar'da canlı piyasa şeridini ve seans durumunu gösterir. |
| `record_hypothesis` | `ui/meta_loop.py:103` | Meta hipotezini kaydet. Bozuk girdi RED (durum değişmez). |
| `record_result` | `ui/meta_loop.py:179` | Tur sonucunu kaydet, kabul/red kurallarını uygula, sonraki eylemi döndür. |
| `detect_repetition` | `ui/meta_loop_detector.py:29` | Son N liste aynı imzaysa döngü uyarısı verir. |
| `redundant_module_guard` | `ui/meta_loop_detector.py:52` | Aynı işi yapan yeni modül eklenmesini engeller. |
| `relative_performance` | `ui/meta_tasks_batch10.py:28` | — |
| `stress_btc_drop` | `ui/meta_tasks_batch10.py:63` | — |
| `system_summary` | `ui/meta_tasks_batch10.py:88` | — |
| `secret_free_scan` | `ui/meta_tasks_batch11.py:37` | — |
| `startup_guard` | `ui/meta_tasks_batch11.py:50` | — |
| `maker_comparison` | `ui/meta_tasks_batch11.py:73` | — |
| `v12_backlog` | `ui/meta_tasks_batch11.py:88` | — |
| `leftover_scan` | `ui/meta_tasks_batch13.py:32` | — |
| `slippage_validation` | `ui/meta_tasks_batch13.py:42` | — |
| `updated_guide` | `ui/meta_tasks_batch13.py:54` | — |
| `full_audit` | `ui/meta_tasks_batch13.py:63` | — |
| `condition_monitor` | `ui/meta_tasks_batch14.py:64` | — |
| `todo_scan` | `ui/meta_tasks_batch14.py:81` | — |
| `stable_backup` | `ui/meta_tasks_batch14.py:97` | — |
| `final_summary` | `ui/meta_tasks_batch14.py:107` | — |
| `guest_access` | `ui/meta_tasks_batch17.py:28` | — |
| `hodl_chart_data` | `ui/meta_tasks_batch17.py:39` | — |
| `integration_check` | `ui/meta_tasks_batch17.py:56` | — |
| `alert_badges` | `ui/meta_tasks_batch17.py:65` | — |
| `navigation_proof` | `ui/meta_tasks_batch17.py:80` | — |
| `guest_write_guard` | `ui/meta_tasks_batch18.py:32` | — |
| `design_consistency` | `ui/meta_tasks_batch18.py:42` | — |
| `daily_report_card` | `ui/meta_tasks_batch18.py:56` | — |
| `hourly_refresh` | `ui/meta_tasks_batch18.py:65` | — |
| `e2e_flow` | `ui/meta_tasks_batch18.py:80` | — |
| `login_error_message` | `ui/meta_tasks_batch19.py:28` | — |
| `weekly_card` | `ui/meta_tasks_batch19.py:40` | — |
| `icon_consistency` | `ui/meta_tasks_batch19.py:53` | — |
| `health_badge` | `ui/meta_tasks_batch19.py:66` | — |
| `search_filter` | `ui/meta_tasks_batch20.py:20` | — |
| `fee_table` | `ui/meta_tasks_batch20.py:38` | — |
| `chart_consistency` | `ui/meta_tasks_batch20.py:48` | — |
| `alert_panel` | `ui/meta_tasks_batch20.py:61` | — |
| `final_flow` | `ui/meta_tasks_batch20.py:70` | — |
| `mobile_panel` | `ui/meta_tasks_batch21.py:21` | — |
| `export_report` | `ui/meta_tasks_batch21.py:31` | — |
| `loading_consistency` | `ui/meta_tasks_batch21.py:42` | — |
| `backup_button` | `ui/meta_tasks_batch21.py:52` | — |
| `full_regression` | `ui/meta_tasks_batch21.py:58` | — |
| `card_tips` | `ui/meta_tasks_batch22.py:26` | — |
| `settings_card` | `ui/meta_tasks_batch22.py:35` | — |
| `empty_state_check` | `ui/meta_tasks_batch22.py:42` | — |
| `log_viewer` | `ui/meta_tasks_batch22.py:55` | — |
| `tip_card` | `ui/meta_tasks_batch23.py:20` | — |
| `log_filter` | `ui/meta_tasks_batch23.py:30` | — |
| `error_message_sane` | `ui/meta_tasks_batch23.py:39` | — |
| `health_refresh` | `ui/meta_tasks_batch23.py:46` | — |
| `full_flow_and_return` | `ui/meta_tasks_batch23.py:57` | — |
| `plugin_descriptions` | `ui/meta_tasks_batch24.py:29` | — |
| `works_hodl` | `ui/meta_tasks_batch24.py:38` | — |
| `works_daily` | `ui/meta_tasks_batch24.py:45` | — |
| `works_fee` | `ui/meta_tasks_batch24.py:52` | — |
| `all_plugins_work` | `ui/meta_tasks_batch24.py:59` | — |
| `plugin_info` | `ui/meta_tasks_batch25.py:25` | — |
| `health_badge_ok` | `ui/meta_tasks_batch25.py:35` | — |
| `log_viewer_ok` | `ui/meta_tasks_batch25.py:42` | — |
| `settings_guest` | `ui/meta_tasks_batch26.py:34` | — |
| `same_doc_style` | `ui/meta_tasks_batch26.py:48` | — |
| `guest_login_works` | `ui/meta_tasks_batch27.py:34` | — |
| `search_works` | `ui/meta_tasks_batch27.py:40` | — |
| `backup_intent` | `ui/meta_tasks_batch27.py:50` | — |
| `mobile_cards_sade` | `ui/meta_tasks_batch27.py:56` | — |
| `catalog` | `ui/meta_tasks_batch28.py:33` | — |
| `catalog_works` | `ui/meta_tasks_batch28.py:37` | — |
| `locked_in_monitoring` | `ui/meta_tasks_batch28.py:56` | — |
| `catalog_display` | `ui/meta_tasks_batch29.py:19` | — |
| `evidence_panel` | `ui/meta_tasks_batch29.py:28` | — |
| `chart_validation` | `ui/meta_tasks_batch29.py:37` | — |
| `zero_order_lock` | `ui/meta_tasks_batch29.py:50` | — |
| `spread_gate_ok` | `ui/meta_tasks_batch3.py:29` | — |
| `out_of_range` | `ui/meta_tasks_batch3.py:43` | — |
| `cost_split` | `ui/meta_tasks_batch3.py:63` | — |
| `hodl_compare_capital` | `ui/meta_tasks_batch3.py:80` | — |
| `main_screen` | `ui/meta_tasks_batch3.py:107` | — |
| `mobile_catalog` | `ui/meta_tasks_batch30.py:33` | — |
| `detail_evidence` | `ui/meta_tasks_batch30.py:41` | — |
| `catalog_lock` | `ui/meta_tasks_batch30.py:58` | — |
| `evidence_desc` | `ui/meta_tasks_batch31.py:24` | — |
| `chart_desc` | `ui/meta_tasks_batch31.py:33` | — |
| `lock_desc` | `ui/meta_tasks_batch31.py:41` | — |
| `final_audit_report` | `ui/meta_tasks_batch32.py:19` | — |
| `final_mobile` | `ui/meta_tasks_batch32.py:30` | — |
| `final_login` | `ui/meta_tasks_batch32.py:46` | — |
| `report_display` | `ui/meta_tasks_batch33.py:26` | — |
| `final_mobile_visual` | `ui/meta_tasks_batch33.py:34` | — |
| `hourly_lock` | `ui/meta_tasks_batch33.py:41` | — |
| `full_login` | `ui/meta_tasks_batch33.py:49` | — |
| `package_audit` | `ui/meta_tasks_batch34.py:32` | — |
| `catalog_report` | `ui/meta_tasks_batch34.py:40` | — |
| `file_catalog` | `ui/meta_tasks_batch35.py:31` | — |
| `plugin_catalog_check` | `ui/meta_tasks_batch35.py:39` | — |
| `daily_monitor_log` | `ui/meta_tasks_batch35.py:57` | — |
| `audit_catalog` | `ui/meta_tasks_batch36.py:35` | — |
| `final_plugin_catalog` | `ui/meta_tasks_batch36.py:43` | — |
| `file_list_plugin` | `ui/meta_tasks_batch37.py:25` | — |
| `catalog_plugin` | `ui/meta_tasks_batch37.py:34` | — |
| `visual_plugin` | `ui/meta_tasks_batch37.py:43` | — |
| `daily_monitor_plugin` | `ui/meta_tasks_batch37.py:52` | — |
| `audit_plugin` | `ui/meta_tasks_batch38.py:24` | — |
| `lock_plugin` | `ui/meta_tasks_batch38.py:53` | — |
| `file_desc` | `ui/meta_tasks_batch39.py:26` | — |
| `catalog_desc` | `ui/meta_tasks_batch39.py:34` | — |
| `visual_desc` | `ui/meta_tasks_batch39.py:43` | — |
| `daily_desc` | `ui/meta_tasks_batch39.py:52` | — |
| `delayed_fill_allowed` | `ui/meta_tasks_batch4.py:31` | — |
| `is_duplicate` | `ui/meta_tasks_batch4.py:53` | — |
| `gap_combined` | `ui/meta_tasks_batch4.py:61` | — |
| `stays_paused` | `ui/meta_tasks_batch4.py:86` | — |
| `audit_updated` | `ui/meta_tasks_batch40.py:24` | — |
| `lock_updated` | `ui/meta_tasks_batch40.py:49` | — |
| `walk_forward_proof` | `ui/meta_tasks_batch5.py:30` | — |
| `pbo_gate` | `ui/meta_tasks_batch5.py:49` | — |
| `secret_scan` | `ui/meta_tasks_batch5.py:70` | — |
| `decision_latency` | `ui/meta_tasks_batch5.py:86` | — |
| `screen_perf` | `ui/meta_tasks_batch5.py:101` | — |
| `paper_run` | `ui/meta_tasks_batch6.py:29` | — |
| `transition_notice` | `ui/meta_tasks_batch6.py:50` | — |
| `recovery_plan` | `ui/meta_tasks_batch6.py:63` | — |
| `dead_code_report` | `ui/meta_tasks_batch6.py:81` | — |
| `mobile_screen` | `ui/meta_tasks_batch6.py:94` | — |
| `zero_balance_state` | `ui/meta_tasks_batch7.py:29` | — |
| `price_jump_guard` | `ui/meta_tasks_batch7.py:39` | — |
| `coverage_report` | `ui/meta_tasks_batch7.py:55` | — |
| `user_guide` | `ui/meta_tasks_batch7.py:78` | — |
| `visual_audit` | `ui/meta_tasks_batch7.py:83` | — |
| `backup_restore` | `ui/meta_tasks_batch8.py:52` | — |
| `comparison_report` | `ui/meta_tasks_batch8.py:72` | — |
| `paper_30day` | `ui/meta_tasks_batch8.py:78` | — |
| `release_lock` | `ui/meta_tasks_batch8.py:96` | — |
| `version_guard` | `ui/meta_tasks_batch9.py:19` | — |
| `flaky_detector` | `ui/meta_tasks_batch9.py:31` | — |
| `no_profit_report` | `ui/meta_tasks_batch9.py:58` | — |
| `health_line` | `ui/meta_tasks_batch9.py:62` | — |
| `v11_backlog` | `ui/meta_tasks_batch9.py:76` | — |
| `simulation_notes` | `ui/methodology.py:14` | — |
| `overfit_check` | `ui/micro_engine.py:39` | Backtest iyi, canlı kötüyse parametreleri büyüt — canlıya güven. |
| `opportunity_exit` | `ui/micro_engine.py:171` | Motor 2 çıkış: %0.8-1.5 hedef, 1 saatte gelmezse breakeven kilidi. |
| `write_reply` | `ui/mirror_sequence.py:102` | Durum isteğine yanıt yaz (seq başına TEK — idempotent). |
| `read_replies` | `ui/mirror_sequence.py:128` | Cihaza gelen durum yanıtlarını oku (yeni→eski). |
| `apply_notify` | `ui/mirror_sequence.py:349` | ::DEV108 — yalnızca SIRADAKİ komut bildirimse teslim et. |
| `heartbeat_status` | `ui/mirror_sequence.py:440` | Son heartbeat yaşını döndürür; 6 sn'den eskiyse çevrimdışı. |
| `persist_device` | `ui/mirror_sequence.py:453` | Cihaz kimliğini kullanıcı başına diskde sakla — tam yenilemede kaybolmaz. |
| `queue_resume_state` | `ui/mirror_sequence.py:482` | Yeniden başlatmada kuyruğun kaldığı yer — seq kaybolmaz. |
| `create_proposal` | `ui/mobil_onay.py:119` | Bekleyen emir/öneri kaydı oluştur (emir gönderilmez). |
| `guncel_surum` | `ui/mobil_surum.py:13` | — |
| `inject` | `ui/mobile_layout.py:104` | Yalnızca mobil oturumda çağrılır; masaüstü etkilenmez. |
| `revoke` | `ui/mobile_session.py:69` | Çıkışta oturumu SUNUCUDA iptal eder (yeniden kullanılamaz). |
| `hourly_sample` | `ui/monitor_loop.py:29` | — |
| `daily_net_vs_hodl` | `ui/monitor_loop.py:42` | — |
| `official_fee_change` | `ui/monitor_loop.py:52` | — |
| `all_conditions_alert` | `ui/monitor_loop.py:65` | — |
| `inject_motion_tokens` | `ui/motion.py:76` | Hareket token'larını ve erişilebilirlik korumalarını yükler. |
| `set_enabled` | `ui/net_edge.py:64` | — |
| `last_report` | `ui/nightly_hyperopt.py:145` | — |
| `test_notification` | `ui/notify.py:154` | Test düğmeleri için TEK kanal kontrolü. Kapalı kanalda AĞA ÇIKMAZ. |
| `detect_chat_id` | `ui/notify.py:262` | Botunuza gönderilen son mesajdan chat id'yi otomatik bulur. |
| `new_topic` | `ui/notify.py:285` | ntfy için tahmin edilemez, benzersiz bir konu adı üretir. |
| `save_credentials` | `ui/notify.py:443` | — |
| `observed_signal` | `ui/observed_signal_gate.py:16` | Sinyali GOzlemlenen olarak kaydet — HICBIR karari degistirmez. |
| `decision_gate` | `ui/observed_signal_gate.py:26` | 4 kapi birden gecmezse karar etkisi RED (fail-closed). |
| `apply_or_observe` | `ui/observed_signal_gate.py:39` | GO yoksa mevcut karar korunur; sinyal yalnizca gozlemlenir. |
| `_otonom_kanit_denetimi` | `ui/order_gate.py:310` | P0-46 — yetki kanıt zinciri TEK yerde: ui.otonom_yetki.kanit_denetimi. |
| `retry_order` | `ui/order_guard.py:96` | Emri gönder, dolum kontrolü yap; dolmazsa 3 kez dene, sonra iptal. |
| `log_fill_to_csv` | `ui/order_guard.py:128` | Gerçek dolumu trades.csv'ye beklenen/gerçek/slippage ile kaydet. |
| `mark_reconciled` | `ui/order_integrity.py:120` | Borsa anlık görüntüsünü doğru kabul edip mutabakatı KAYDEDER. |
| `build_ticket` | `ui/order_ticket.py:21` | — |
| `render_ticket` | `ui/order_ticket.py:124` | Taslağı arayüzde gösterir; kopyalanabilir metin ve CSV indirme sunar. |
| `mark_stale` | `ui/order_timeout.py:61` | Bayat istekleri append-only denetim defterine 'expired' yazar. |
| `on_yetki_olustur` | `ui/otonom_yetki.py:652` | İnsan GİTMEDEN ÖNCE tek kullanımlık HUMAN_ARM ön yetkisi bırakır. |
| `on_yetki_iptal` | `ui/otonom_yetki.py:700` | Bekleyen ön yetkiyi sil (insan eylemi). |
| `cerez_ayristir` | `ui/oturum_guvenligi.py:52` | — |
| `run_live_step` | `ui/paper_loop.py:98` | Akış için tek canlı-adım: gecikmeli veriyi çek → gözlem yaz → denetle. |
| `geri_al` | `ui/parametre_kaynagi.py:253` | Önceki sürüme tek çağrıda dön (aktif sürümü at). |
| `generate_password` | `ui/password_tools.py:18` | Kriptografik olarak güvenli, karmaşık bir şifre üretir. |
| `_tr_name` | `ui/pazar_korumasi.py:83` | — |
| `read_records` | `ui/performance.py:141` | Performans kayıtlarını en eskiden en yeniye doğru döndürür. |
| `breakdown` | `ui/performance.py:254` | Hisse veya yön bazında performans dökümü. |
| `panel_mapping` | `ui/post_merge_trust.py:22` | — |
| `new_registry` | `ui/preregistration.py:25` | — |
| `data_fingerprint` | `ui/preregistration.py:42` | Test verisinin kimliği — aynı verinin tekrar kullanılmasını engeller. |
| `preregister` | `ui/preregistration.py:57` | Test öncesi kayıt — aynı veri daha önce kullanıldıysa RED. |
| `check_test` | `ui/preregistration.py:125` | Test öncesi şart doğrulaması — kayıtla sapma varsa test GEÇERSİZ. |
| `finalize` | `ui/preregistration.py:154` | Kayıtlı çürütme koşulunu uygula — esneklik YOK, canlı YOK. |
| `giris_denetimi` | `ui/price_crosscheck.py:205` | İki MEVCUT kaynağı çağır: tr_scalper.price + sembol_katalogu.guncel_fiyat. |
| `cycle_expectancy` | `ui/profit_engine.py:105` | Grid çevrimi maliyete değer mi? — kenar > maliyet × çarpan (vars. 3). |
| `compound_size` | `ui/profit_engine.py:145` | Bileşik pozisyon boyutu — yalnızca kanıt + imza varsa büyür. |
| `python_cmd` | `ui/python_launcher.py:52` | (yorumlayıcı, ortam). Windows'ta launcher yerine taban exe + venv ortamı. |
| `pop_kwargs` | `ui/python_launcher.py:64` | Windows'ta penceresiz/detached; diğer platformlarda yeni oturum. |
| `qr_for_setup_code` | `ui/qr_display.py:43` | — |
| `buy_signal` | `ui/quick_profit.py:334` | — |
| `sell_signal` | `ui/quick_profit.py:360` | Geriye uyumlu basit kontrol (backtest/eskiler). Canlıda sell_decision kullanılır. |
| `borsa_sembolu` | `ui/quote_currency.py:74` | Kanonik sembolü borsanın biçimine çevir. |
| `usdtry_kaynaktan` | `ui/quote_currency.py:93` | Gerçek USD/TRY kurunu tek kaynaktan oku (halka açık Binance Global). |
| `startup_check` | `ui/reconciliation.py:83` | — |
| `eod_check` | `ui/reconciliation.py:87` | — |
| `export_bundle` | `ui/report_export.py:56` | Markdown + CSV + SHA256 manifest yaz. |
| `summary_panel` | `ui/research_panel.py:17` | — |
| `method_descriptions` | `ui/research_panel.py:26` | — |
| `auto_rerun` | `ui/research_panel.py:35` | — |
| `full_summary` | `ui/research_panel.py:51` | — |
| `mobile_descriptions` | `ui/research_panel_mobile.py:15` | — |
| `auto_update_on_data` | `ui/research_panel_mobile.py:29` | — |
| `daily_lock_log` | `ui/research_panel_mobile.py:35` | — |
| `full_research_checks` | `ui/research_panel_mobile.py:42` | — |
| `pbo_report` | `ui/research_validation.py:15` | ML4T PBO/CSCV: yüksek PBO -> NO-GO. |
| `overlapping_return_correction` | `ui/research_validation.py:29` | Hansen-Hodrick: örtüşen h-bar return -> etkin örneklem n/h, t/sqrt(h). |
| `rolling_ic_panel` | `ui/research_validation.py:41` | — |
| `multiple_testing_report` | `ui/research_validation.py:46` | — |
| `research_summary` | `ui/research_validation.py:56` | — |
| `apply_first` | `ui/retirement_apply.py:45` | Taramadaki ilk adayı arşive taşı. |
| `apply_with_floor` | `ui/retirement_floor.py:43` | — |
| `apply_second` | `ui/retirement_second.py:39` | — |
| `apply_third` | `ui/retirement_third.py:37` | — |
| `portfolio_risk` | `ui/risk_engine.py:392` | Getiri matrisinden korelasyon, risk katkısı ve çeşitlendirme skoru üretir. |
| `run_matrix` | `ui/robustness_matrix.py:97` | Tüm kombinasyonları tara; tek bir hücre bile GO döndürmez. |
| `cikis_sinyali` | `ui/rsi2_rev.py:153` | — |
| `daily_check` | `ui/scheduled_verify.py:55` | Hafif günlük doğrulama kaydı. |
| `auto_check_fragment` | `ui/scheduler.py:128` | Arayüz açıkken zamanı kontrol eder; seans öncesi hazırlığı ve taramayı yapar. |
| `render_scheduler` | `ui/scheduler.py:186` | Hesabım sayfasında zamanlayıcı ayarlarını gösterir. |
| `permutation_test` | `ui/scientific.py:202` | Getiriler için şans dağılımı. Otokorelasyonlu serilerde block/stationary bootstrap. |
| `purged_walk_forward` | `ui/scientific.py:260` | Çakışmasız fold'lar + purge + embargo'lu walk-forward. |
| `calibration_report` | `ui/scientific.py:349` | Brier, Brier skill, Wilson aralıkları ve güvenilirlik diyagramı verisi. |
| `symbol_signal` | `ui/screener.py:89` | Tek sembol için günlük teknik öneriyi döndürür (AL/SAT/NÖTR). |
| `fiyat_serisi` | `ui/sembol_katalogu.py:80` | Olasılık/grafik için gerçek kapanış serisi (TRY). |
| `session_device` | `ui/session_mirror.py:62` | Oturum için cihaz adı — query param yoksa masaüstü varsayılır. |
| `send_command` | `ui/session_mirror.py:101` | — |
| `apply_command` | `ui/session_mirror.py:131` | Komutu cihazda gerçekten uygula (salt okunur yönlendirme/isteğ). |
| `all_commands` | `ui/session_mirror.py:185` | Denetim için tüm komutlar (pending/seen/done dahil). |
| `mirror_state` | `ui/session_mirror.py:205` | Tek çağrıda ayna durumu: olaylar + bekleyen komutlar. |
| `persist` | `ui/session_persistence.py:68` | — |
| `restore` | `ui/session_persistence.py:79` | Oturumu geri yükler; başarılıysa True (session_state.user dolu). |
| `render_signal_panel` | `ui/signal_display.py:119` | Trafik lambası + gauge + oy dökümü + doğrulama kontrolü. |
| `evaluate_watchlist` | `ui/signal_feed.py:40` | — |
| `detect_and_record` | `ui/signal_feed.py:50` | — |
| `newey_west_stats` | `ui/signal_quality_hac.py:36` | Ortalama IC için Newey-West HAC t/p (Bartlett çekirdeği, lag=h-1). |
| `block_bootstrap_ci` | `ui/signal_quality_hac.py:87` | Blok bootstrap %95 CI — blok uzunluğu = horizon (otokorelasyonu korur). |
| `reason_kodlari` | `ui/sinyal_sozlesmesi.py:491` | Sabit ret kodu listesi (panel/denetim tek kaynaktan okur). |
| `guide_for` | `ui/smart_guide.py:76` | Rejime uygun yöntem önerisini döndürür. |
| `top_pick` | `ui/smart_guide.py:107` | İzleme listesinden 'Bugün ne yapmalı?' sorusuna tek bir öneri üretir. |
| `_as_float` | `ui/strategy_mode.py:86` | — |
| `_as_int` | `ui/strategy_mode.py:94` | — |
| `grid_symbol_ok` | `ui/strategy_mode.py:115` | Grid fonksiyonlarına yalnızca BTC_TRY girişi kabul edilir. |
| `is_stream_alive` | `ui/stream.py:44` | — |
| `inject_modern_style` | `ui/style.py:48` | — |
| `paket_olustur` | `ui/tanilama.py:141` | Maskelenmiş tek Markdown metni üret (diske yazmaz). |
| `annual_liability` | `ui/tax_accounting.py:48` | Yıllık toplam vergi yükü — sadece pozitif net işlemlerden. |
| `etkinlestir` | `ui/totp_2fa.py:243` | Authenticator'dan gelen kodla kurulumu doğrula; kurtarma kodlarını bir kez döndür. |
| `deep_bids` | `ui/tr_book.py:112` | İlk 5 seviyenin toplam alış derinliği (TRY). |
| `append_snapshot` | `ui/tr_monitor.py:27` | — |
| `recent_snapshots` | `ui/tr_monitor.py:33` | — |
| `get_secret` | `ui/tr_scalper.py:1449` | — |
| `filter_valid` | `ui/trade_log_integrity.py:60` | Eksik loglu işlemleri testten çıkar; sayıları ve nedenleri döndür. |
| `_topic` | `ui/trade_notify.py:20` | — |
| `trend_backtest` | `ui/trend_edge_test.py:39` | — |
| `compare_with_hodl` | `ui/trend_edge_test.py:72` | — |
| `ledger_return_series` | `ui/trial_ledger.py:300` | Defterdeki getiri serilerini (varsa) zaman etiketine göre hizalama için döner. |
| `format_value` | `ui/trust_display.py:12` | Eksik/NaN değeri ASLA 0 göstermez — 'N/A' döndürür. |
| `freshness_label` | `ui/trust_display.py:25` | Fiyatın yanında görünür tazelik etiketi. |
| `connection_badge` | `ui/trust_display.py:45` | WS bağlantı durumu — kopukken bağlı gösterilmez. |
| `device_badge` | `ui/trust_display.py:57` | Her ekranda kalıcı kimlik + hedef cihaz (Meta ::DEV3). |
| `apply_gate` | `ui/trust_gate.py:204` | Fail-closed: kritik doğrulama hatasında kararı BEKLE'ye çeker. |
| `_active_user` | `ui/truth_engine.py:61` | — |
| `record_install` | `ui/update_checker.py:34` | Kurulu sürümü yerel deftere yaz. |
| `error_state` | `ui/ux_states.py:26` | — |
| `from_feed_status` | `ui/ux_states.py:34` | — |
| `crypto_walk_forward` | `ui/validation.py:152` | MEVCUT kripto stratejisiyle, sızıntısız walk-forward (yeni strateji YOK). |
| `grid_trials` | `ui/validation.py:341` | Parametre ızgarasındaki her denemenin günlük getiri dizisi (DSR/PBO için). |
| `micro_walk_forward` | `ui/validation.py:431` | — |
| `micro_report` | `ui/validation.py:452` | — |
| `parametric_var` | `ui/var_cvar.py:60` | Normal dağılım varsayımıyla VaR (karşılaştırma için). |
| `en_hacimli` | `ui/viop_view.py:40` | İşlem hacmine göre en büyük n sözleşme. |
| `kategori_ozet` | `ui/viop_view.py:48` | Kategori başına sözleşme sayısı ve toplam hacim. |
| `opsiyon_ozet` | `ui/viop_view.py:75` | Opsiyon zinciri özeti: call/put sayıları ve en hacimli dayanaklar. |
| `inject_visual_css` | `ui/visual.py:185` | Görsel katmanın CSS'ini enjekte eder (her sayfada güvenle çağrılabilir). |
| `brand_panel` | `ui/visual.py:212` | Giriş ekranının solunda marka/istatistik paneli. |
| `login_feature_panel` | `ui/visual.py:258` | Formun altındaki boşluğu adım rehberi ve özellik kartlarıyla doldurur. |
| `auth_footer` | `ui/visual.py:295` | Giriş sayfasının altındaki geniş şeffaflık şeridi. |
| `add_symbol` | `ui/watch_alerts.py:105` | — |
| `remove_symbol` | `ui/watch_alerts.py:187` | — |
| `remove_alert` | `ui/watch_alerts.py:200` | — |
| `update_alert` | `ui/watch_alerts.py:211` | ::DEV125 — eşiği günceller ve alarmı yeniden silahlandırır. |
| `clear_triggered` | `ui/watch_alerts.py:239` | Tetiklenmiş alarmları temizler; bekleyenler korunur (fail-closed). |
| `_kill_other_runners` | `ui/watchdog_runner.py:35` | Kalıcı süreçleri TEK kopyaya indir — global/.venv ayrımı yok. |
| `konu_sayisi` | `ui/yardim_merkezi.py:52` | — |
| `kasa_uyarisi` | `ui/yedek_otomasyonu.py:81` | Son oto yedek kasayı içermiyorsa kısa Türkçe uyarı; sorun yoksa ''. |
| `dogrula_yedek` | `ui/yedek_otomasyonu.py:96` | Son yedeğin hafif bütünlük kontrolü: manifest + zarf başlığı + hash. |
| `guvenli_yol` | `ui/yol_guvenligi.py:10` | `ad` yalnız tek dosya adı olabilir; izinli kök dışına çıkarsa ValueError. |

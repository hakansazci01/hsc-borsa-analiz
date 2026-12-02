# P1 TESLİM TABLOSU (Bölüm 6-8 — doldurulmuş)

| # | Madde | Dosya:Satır | Test Adı | Sonuç |
|---|---|---|---|---|
| 6.1 | Risk referansları (kaymayan, fail-closed) | ui/risk_brakes.py:31-54, ui/risk_brakes.py:177-180, ui/risk_brakes.py:225-305, ui/risk_brakes.py:342-398, ui/tr_scalper.py:659-667, ui/risk_engine.py:229-288 | tests/test_p1_risk.py | GEÇTİ |
| 7.1 | API anahtar güvenliği / hazırlık | config.yaml security.*, ui/notify.py privacy_status() | tests/test_p1_privacy.py | GEÇTİ |
| 7.2 | Bildirim gizliliği | ui/notify.py status_only()/send_notification(), ui/trade_notify.py, ui/autonomous_ops.py _safe_payload(), app_pages/otonom_durum.py, app_pages/ayarlar.py | tests/test_p1_privacy.py | GEÇTİ |
| 8.1 | TR veri kaynağı / fail-closed | ui/binance_tr_bot.py KLINES_BASE/data_freshness/clock_synced, ui/quant_lab.py, ui/micro_engine.py, ui/order_flow.py, ui/live_feed.py is_fresh(), ui/ws_feed.py is_fresh() | tests/test_p1_data.py | GEÇTİ |

Tarih: 2026-11-24 04:36:49
Kanıt: `reports/P1_KANIT.md`, `reports/P1_LOG.txt`
Canlı: **AÇILMADI**

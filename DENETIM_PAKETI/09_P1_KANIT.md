# P1 KANIT RAPORU — OTONOM-ALSAT-OLMADAN-ASLA.md Bölüm 6-8

- Zaman: 2026-11-24 04:36:49
- Test: **GEÇTİ**
- Emir/ağ çağrısı: **YOK** — Canlı: **AÇILMADI**

| # | Madde | Kod (dosya:satır) | Test | Beklenen | Sonuç |
|---|---|---|---|---|---|
| 6.1 | Risk referansları (kaymayan, fail-closed) | ui/risk_brakes.py:31-54, ui/risk_brakes.py:177-180, ui/risk_brakes.py:225-305, ui/risk_brakes.py:342-398, ui/tr_scalper.py:659-667, ui/risk_engine.py:229-288 | `tests/test_p1_risk.py` | day_open gün içinde yükselmez; peak günlük sıfırlanır; limit okunamazsa RED; net K/Z esas; veri yoksa çöküş koruması alımı engeller; history kırpılmaz. | PASS |
| 7.1 | API anahtar güvenliği / hazırlık | config.yaml security.*, ui/notify.py privacy_status() | `tests/test_p1_privacy.py` | withdraw_permission=false, IP allowlist doğrulanmadı uyarısı, paper/live anahtar ayrımı; secret değeri log/rapora girmez. | PASS |
| 7.2 | Bildirim gizliliği | ui/notify.py status_only()/send_notification(), ui/trade_notify.py, ui/autonomous_ops.py _safe_payload(), app_pages/otonom_durum.py, app_pages/ayarlar.py | `tests/test_p1_privacy.py` | Kapalı kanalda gönderim yok; mesajlarda bakiye/K/Z/emir ID/miktar YOK; tüm UI test düğmeleri merkezi kanaldan. | PASS |
| 8.1 | TR veri kaynağı / fail-closed | ui/binance_tr_bot.py KLINES_BASE/data_freshness/clock_synced, ui/quant_lab.py, ui/micro_engine.py, ui/order_flow.py, ui/live_feed.py is_fresh(), ui/ws_feed.py is_fresh() | `tests/test_p1_data.py` | Global Binance market URL yok; bayat/eksik veri RED; 429→HALT+retry yok; -1021→saat senkronu olmadan emir yok. | PASS |

Ham çıktı: `reports/P1_LOG.txt`

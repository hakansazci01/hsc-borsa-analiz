# P0 KANIT RAPORU — OTONOM-ALSAT-OLMADAN-ASLA.md

- Üretim zamanı: 2026-11-24 04:18:08
- Test sonucu: **GEÇTİ**
- Ağ/emir çağrısı: **YOK** (monkeypatch ile engellendi)
- Canlı anahtar: **AÇILMADI** (`config.yaml trading.live=false`)

| # | Madde | Kod (dosya:satır) | Test | Beklenen | Sonuç |
|---|---|---|---|---|---|
| 1.1 | Tek emir kapısı | ui/order_gateway.py:19-24, ui/order_gateway.py:262-330, ui/tr_scalper.py:369-410, ui/binance_tr_bot.py:295 | `test_p0_1_single_order_gateway_literal`, `test_p0_1_gateway_rejects_when_not_armed` | Literal yalnızca gateway'de; LIVE=false iken tüm emirler RED, ağ çağrısı yok. | PASS |
| 2.1 | Pre-trade limitleri | config.yaml:104-132, ui/order_gateway.py:76-190 | `test_p0_2_pretrade_reason_codes` | Whitelist/tutar/collar/referans/sayı/pozisyon/hız ihlalleri neden kodu ile RED. | PASS |
| 3.1 | Otomatik onay kaldırıldı | ui/tr_scalper.py:94-97, ui/auto_open.py:75-130, ui/kill_switch.py:78-110 | `test_p0_3_two_step_human_approval` | Kod içi onay fonksiyonu yok; kaldırma için env + açık ifade (2 adım) şart. | PASS |
| 4.1 | Gerçek kill-switch | ui/kill_switch.py:31-110, ui/tr_runner.py:105-113, ui/autonomous_ops.py:426-433, ui/check_gate.py:73-82 | `test_p0_4_kill_switch_and_breakers` | Tek dosya, silen kod yok; watchdog motoru başlatmaz; gate #3 RED. | PASS |
| 4.2 | Devre kesiciler | ui/kill_switch.py:150-205, config.yaml:124-130 | `test_p0_4_kill_switch_and_breakers` | Günlük zarar / DD / ardışık stop / red patlaması / veri kesintisi → HALT neden kodu. | PASS |
| 5.1 | Idempotency | ui/order_integrity.py:38-58, ui/order_gateway.py:224-263 | `test_p0_5_order_integrity` | intent_id deterministik; newClientOrderId aynı kalır; retry yeni ID üretmez. | PASS |
| 5.2 | Reconciliation | ui/order_integrity.py:96-120, ui/order_gateway.py:283-320 | `test_p0_5_order_integrity` | Borsa doğru kabul edilir; sapma varsa drift=True → yeni emir engellenir. | PASS |
| 5.3 | Dolum takibi | ui/order_integrity.py:123-140, ui/order_gateway.py:264-282 | `test_p0_5_order_integrity` | executedQty/cumQty esas alınır; durum makinesi geçersiz geçişi reddeder. | PASS |

Ham test çıktısı: `reports/P0_LOG.txt`

## NOT

Bu kanıtlar paper modda üretilmiştir. Canlıya geçiş için P0 + P1 + P2
kanıtları, lisanslı veri, yeterli sermaye ve ileri paper test sonucu gerekir.

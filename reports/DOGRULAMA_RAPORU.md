# BAĞIMSIZ DOĞRULAMA RAPORU

- Tarih: 2026-11-30 14:23:10
- Python: 3.12.10
- Sonuç: **14/14 PASS**

| # | Kontrol | Sonuç | Detay |
|---|---|---|---|
| 1 | 01 compileall (tüm .py) | PASS | 863 dosya derlendi, 0 hata |
| 2 | 02 pytest (tüm testler) | PASS | 1556 passed, 5 skipped, 187 warnings in 120.44s (0:02:00) |
| 3 | 03 run_all.py | PASS | 70/70 test geçti |
| 4 | 04 emir kapısı / default-deny | PASS | paper_only=True, default-deny aktif |
| 5 | 05 ağ çağrısı yok (emir) | PASS | engellendi: {'code': -1, 'msg': 'GERÇEK PARA EMİRİ ENGELLENDİ (paper-only): config.yaml -> security.allow_real_orders=false veya HSC |
| 6 | 06 edge verdict NO-GO | PASS | edge verdict GO değil; verdict kendi failed_criteria listesiyle çelişiyor; paper-forward kanıtı GO değil |
| 7 | 07 config bayrakları kapalı | PASS | tüm gerçek emir bayrakları kapalı |
| 8 | 08 withdraw/transfer kodu yok | PASS | withdraw/transfer çağrısı yok (engelleme listesi hariç) |
| 9 | 09 kanıt tabanlı güven | PASS | örnek güven=60, veri-yok güven=50 |
| 10 | 10 trial ledger dedupe | PASS | deterministic ID + dedupe OK |
| 11 | 11 araştırma snapshot | PASS | at=2026-11-30T14:21:32 combos=61 DSR=0.0 PBO=0.833 |
| 12 | 12 4 arka plan süreci canlı | PASS | {'watchdog_runner': True, 'tr_runner': True, 'autonomous_scheduler': True, 'autonomous': True, 'olasilik_motor': True} |
| 13 | 13 uygulama health | PASS | 200 ok |
| 14 | 14 test izolasyonu | PASS | [2026-11-30 14:22:23] Not: canlı süreçler aktif; hash karşılaştırması atlandı, pozitif sandbox yolu kanıtı geçerli ✅ (streamlit_app.py, ui.autonomous, ui.autonomous_scheduler, ui.o |

Bu rapor `python tests/dogrula.py` ile üretildi.
Hiçbir gerçek emir / para hareketi yapılmadı.

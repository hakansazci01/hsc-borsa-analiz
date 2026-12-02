# BAĞIMSIZ DOĞRULAMA RAPORU

- Tarih: 2026-11-25 08:41:13
- Python: 3.12.10
- Sonuç: **14/14 PASS**

| # | Kontrol | Sonuç | Detay |
|---|---|---|---|
| 1 | 01 compileall (tüm .py) | PASS | 580 dosya derlendi, 0 hata |
| 2 | 02 pytest (tüm testler) | PASS | 965 passed, 92 warnings in 222.10s (0:03:42) |
| 3 | 03 run_all.py | PASS | 70/70 test geçti |
| 4 | 04 emir kapısı / default-deny | PASS | paper_only=True, default-deny aktif |
| 5 | 05 ağ çağrısı yok (emir) | PASS | engellendi: {'code': -1, 'msg': 'GERÇEK PARA EMİRİ ENGELLENDİ (paper-only): config.yaml -> security.allow_real_orders=false veya HSC |
| 6 | 06 edge verdict NO-GO | PASS | edge verdict GO değil; DSR 0.000 < 0.95 eşiği; PBO 0.333 ≥ 0.1 eşiği |
| 7 | 07 config bayrakları kapalı | PASS | tüm gerçek emir bayrakları kapalı |
| 8 | 08 withdraw/transfer kodu yok | PASS | withdraw/transfer çağrısı yok (engelleme listesi hariç) |
| 9 | 09 kanıt tabanlı güven | PASS | örnek güven=60, veri-yok güven=50 |
| 10 | 10 trial ledger dedupe | PASS | deterministic ID + dedupe OK |
| 11 | 11 araştırma snapshot | PASS | at=2026-11-25T08:02:26 combos=88 DSR=0.0 PBO=0.333 |
| 12 | 12 4 arka plan süreci canlı | PASS | {'watchdog_runner': True, 'tr_runner': True, 'autonomous_scheduler': True, 'autonomous': True} |
| 13 | 13 uygulama health | PASS | 200 ok |
| 14 | 14 test izolasyonu | PASS | [2026-11-25 08:40:25] Not: canlı süreçler aktif; hash karşılaştırması atlandı, pozitif sandbox yolu kanıtı geçerli ✅ (streamlit_app.py, ui.autonomous, ui.autonomous_scheduler, ui.t |

Bu rapor `python tests/dogrula.py` ile üretildi.
Hiçbir gerçek emir / para hareketi yapılmadı.

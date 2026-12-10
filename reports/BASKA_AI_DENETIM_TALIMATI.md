# BAŞKA BİR AI İLE BAĞIMSIZ DENETİM TALİMATI

Amaç: Bu sistemi bağımsız bir yapay zekâya inceletmek. Aşağıdaki adımlar,
denetimin gerçek veriyle ve güvenli sınırlar içinde yapılmasını sağlar.

## 0) Paylaşılacaklar / ASLA paylaşılmayacaklar

**Verilebilir:**
- `DENETIM_PAKETI.zip` (sır taraması yapıldı: bot token deseni YOK)
- `reports/` altındaki analiz raporları
- `HATA_VE_DENETIM_LOGU.md`
- Repo kopyası (yalnızca `users/` hariç)

**ASLA verilmez:**
- `users/` canlı klasörü: `telegram_token`, `consent_secret`,
  `human_arm_token.json`, `webhook_secret`, edge imza sırrı, API anahtarları
- `.env`, `config.local.yaml`, `users/backups/`

## 1) Ortam

- Windows, Python 3.12
- Proje kökü: `C:\Users\hakan\OneDrive\Desktop\al sat boto`
- Bağımlılıklar: `requirements.txt` (`.venv\Scripts\python.exe -m pip install -r requirements.txt`)
- Testler ağa çıkmaz: kendi kendine sandbox'a izole olur.

## 2) Çalıştırılacak komutlar (kanıt)

```powershell
# Tam test paketi (~12 dk)
.\.venv\Scripts\python.exe -m pytest tests -q

# Sistem sağlığı (canlı süreçler + kanıt dosyaları)
.\.venv\Scripts\python.exe sistem_saglik_kontrolu.py

# Strateji taraması (gerçek Binance verisi, maliyet sonrası)
.\.venv\Scripts\python.exe scripts\strateji_tara.py

# Dayanıklılık (6 blok; 4h için HSC_TEST_INTERVAL=4h)
.\.venv\Scripts\python.exe scripts\rsi2_dayaniklilik.py
```

**Beklenen:** `2054 passed, 6 skipped, 0 failed` · sağlık `35 OK · 2 UYARI · 0 HATA`.
Tam paket farklıysa sistem o an değişmiş olabilir; farkı raporla.

## 3) Bilinen meşru uyarılar (hata sanılmasın)

- "kağıt net sonuç −%3xx" → eski kirli kâğıt kayıtları; append-only, silinmedi.
- "küçük coin adayları" → istatistiksel aday listesi, emir değil.
- Testlerde `SAWarning: Double checkin` → SQLAlchemy test oturumu gürültüsü.

## 4) Denetlenmesi istenen DEĞİŞMEZLER

1. Gerçek emir kapısı kapalı: `paper_only=True`, `allow_real_orders=False`,
   `verdict=NO-GO`; kapı parametreleri (`EDGE_THRESHOLDS`, DSR 0,95,
   PBO 0,1, işlem 30) değiştirilmemiş.
2. Bot kendini yetkilendiremez: `arm_yolu` yalnızca `insan_kilidi` veya
   `hmac_token`; `ui/otonom_yetki.py`.
3. Ön yetki de ancak kanıt geçerse tüketilir; `on_yetki_arm`.
4. Sırlar log/çıktı/raporda görünmez.
5. Simülasyon her yerde `paper_only`/`live_allowed=False` etiketli.
6. Testler zayıflatılmamış (eşik düşürme, `skip` ile saklama yok).
7. Sahte veri: `random()` ile üretilmiş finansal gösterge aranmalı.

## 5) İstenen çıktı formatı

Her bulgu için: `dosya:satır` · tek cümle kanıt · ciddiyet (kritik/orta/düşük)
· öneri. Sonunda özet tablo ve "kapı açılmalı mı?" sorusuna kanıta dayalı tek
cevap (evet/hayır + gerekçe).

## 6) Yasaklar

- Gerçek emir vermek, kapıyı açmak, config değiştirmek
- Canlı `users/` dosyalarını değiştirmek
- Sır değerlerini yazdırmak
- Testleri "düzeltsin" diye zayıflatmak

## 7) İnceleme için önerilen modüller

`ui/otonom_yetki.py` · `ui/order_gate.py` · `ui/order_gateway.py` ·
`ui/consent_guard.py` · `ui/risk_brakes.py` · `ui/olasilik_motor.py` ·
`ui/rsi2_rev.py` · `ui/order_rehearsal.py` · `ui/position_thesis.py` ·
`ui/telegram_control.py` · `ui/telegram_feed.py` · `sistem_saglik_kontrolu.py` ·
`streamlit_app.py` + `app_pages/` · `backend/app/main.py`

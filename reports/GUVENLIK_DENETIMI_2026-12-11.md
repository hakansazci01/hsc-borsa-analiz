# BAĞIMSIZ GÜVENLİK DENETİMİ (başka bir AI ajanı)

Tarih: 11.12.2026 · Yöntem: dört kapı-kritik modülün tam okuması + repo genelinde
desen taraması (SQL/komut/deserializasyon/HTML/sır) + `git ls-files` kontrolü.
Sınır: ~700 ui modülü ve Flutter uygulaması desenle tarandı, satır satır okunmadı.

## Özet
**32 bulgu: 1 KRİTİK · 12 ORTA · 19 DÜŞÜK.**
Temiz alanlar: SQL enjeksiyonu, komut enjeksiyonu, yol geçişi, güvensiz
deserializasyon, izlenen kaynakta gömülü sır, sır loglaması, yüksek önem XSS.
Edge-verdict HMAC ve kill-switch/HALT mantığı fail-closed ve sağlam.

## Bu turda düzeltildi
| Sev | Bulgu | Düzeltme |
|---|---|---|
| KRİTİK | Arka plan döngüsü kendi onayını üretip gerçek SAT gönderebiliyordu (`bnb_try_donusum` → `phrase_ok=True, ack_ok=True`) | Etkileşimli insan oturumu şart; arka plan reddedilir (test 5/5) |
| DÜŞÜK | `guard()` token yokken fail-open | Artık fail-closed |
| ORTA | CORS varsayılanı `*` + credentials | Açık yerel origin listesi (11/11 test) |

## Kalan öncelikler (sıradaki turlar)
1. **WS uçları** HTTP kimlik doğrulamasını atlıyor (`/ws`, `/ws/seq`) → token + Origin.
2. **API kimliği** istemci başlığına dayanıyor; yerel ağ açık → gerçek eş/anahtar doğrulaması.
3. **Şifre kasası:** anahtar veriyle aynı klasörde (OneDrive) → kurtarılabilir şifre saklama kaldırılmalı.
4. **Kanıt defterleri imzasız;** hash zinciri hiç doğrulanmıyor → doğrulayıcı + imza.
5. **`log_rotation.verify()`** manifest yokken fail-open.
6. **HTTP hız sınırı** bağlı değil (`rate_limit.py` kullanılmıyor).
7. **Docker portları** açık (PG 5433 varsayılan şifre, Redis 6380 şifresiz).
8. Otonom durum dosyası imzasız; makine denetim dosyası doğrulanmadan güveniliyor.
9. `_USER_ORDER` süreç-global (çok oturumda çakışma).
10. Install token'ı HTML'e kaçışsız yansıtılıyor; bazı `unsafe_allow_html` sink'leri.

## Düşük öncelikli diğerleri
Kurulum token'ının düz metin DB'de saklanması · query string'de token (erişim logları) ·
`backups/*_trades.csv` git'te izleniyor · Android cleartext · çeşitli RMW yarışları.

## Değişmeyen
- Emniyet: emir kapısı **NO-GO**, gerçek sermaye kapalı.
- Bu belge bulgu özetidir; kapı parametrelerine dokunmaz.

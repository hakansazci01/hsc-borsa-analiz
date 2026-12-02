# SON 30 DAKİKALIK ÇALIŞMA — NİHAİ RAPOR

Gerçek fiyatlarla test yapıldı; gerçek emir gönderilmedi. Gemini ile ortak karar: **NO-GO**.

## Doğrulama ve kalite

- Kesin doğrulama: 14/14 · hepsi geçti mi: True
- QA: # TAM QA TARAMASI RAPORU (::DEV63) | Tarih: 2026-11-27T17:00:49 · Süre: 238.5 sn | Sayfa: 31 · hatalı: 0 | Endpoint: 61 · hatalı: 0
- Dağıtım kontrolü: 9/9 · hazır: True

## 30 dakikalık gerçek veri / kağıt emir testi

# GERÇEK FİYAT / KAĞIT EMİR TESTİ

 Süre: 1800 saniye · döngü: 60 · fiyat örneği: 120

- Simüle işlem: 0 · kazanç: 0 · kayıp: 0
- Her işlemde maliyet: %0.600
- Maliyet sonrası net: **%0.0000** (₺100 üzerinden ₺0.0000)
- Sembol bazında:
  - BTC_TRY: örnek 60 · işlem 0 · net %0
  - ETH_TRY: örnek 60 · işlem 0 · net %0
  - BTC_TRY fiyat aralığı 3105327.0–3113612.0 · en büyük 30 sn hareket %0.111 · maliyeti aşan fırsat 0
  - ETH_TRY fiyat aralığı 87162.0–87406.0 · en büyük 30 sn hareket %0.185 · maliyeti aşan fırsat 0

## Güvenlik ve kanıt

- Kağıt üstü mod: True · gerçek emir: False · karar: **NO-GO**
- Edge kanıtı GO mu: False
  - edge verdict GO değil
  - verdict kendi failed_criteria listesiyle çelişiyor
  - paper-forward kanıtı GO değil
  - insan denetimi onaylı değil
  - DSR 0.000 < 0.95 eşiği
- Gerçek mod hazırlığı: 5/6 · hazır: False
- Kanıt: 18 oturum · 111 işlem · net beklenti %0.001571
- Geniş tarama: 240 adayın hiçbiri DSR ≥ 0,95 / PBO < 0,1 eşiklerini geçmedi.
- Purged holdout: eğitimdeki +%10–25 sonuçların çoğu kayboldu.

## Ortak karar

Teknik altyapı çalışıyor; ancak istatistiksel kanıt ve sermaye derinliği gerçek emir için yeterli değil. Bu yüzden **gerçek para ile işlem açılmadı**. Bu bir bahane değil, ölçülmüş sonuçtur: kanıt eşikleri geçilmediği sürece gerçek risk alınmaz.

Karar: **NO-GO** — `live_allowed=false`.


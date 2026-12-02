# ÖNERİ TESTİ: "KÂRA GEÇİNCE İLK DÜŞÜŞTE SAT, BAŞKA COİNE GEÇ"

Kullanıcının önerisi gerçek BTC/ETH fiyatlarında simüle edildi. Giriş: trend
istatistiği eşiği aşan coin. Çıkış: kâra geçtikten sonra ilk düşüş kıpırtısı
(veya ATR stop / hedef). Maliyet %0,6 tur başına bir kez. Gerçek emir yok.

| Zaman | Çıkış kuralı | İşlem | Kazanç | Net % |
|---|---|---|---|---|
| 1 saat | Hedef (%1,8) | 28 | 8 | -16,00 |
| 1 saat | **Kâr sonrası ilk düşüş** | 35 | 11 | -20,52 |
| 4 saat | Hedef (%1,8) | 181 | 68 | -146,94 |
| 4 saat | **Kâr sonrası ilk düşüş** | 212 | 84 | -142,20 |

## Yorum
Öneri kulağa mantıklı geliyor ama gerçek veride tutmadı: ilk düşüş
kıpırtısı çoğu zaman gürültüdür; pozisyonu erken kapatıp tekrar giriş
yapmak maliyeti katlıyor. 1 saatlikte 28 işlem yerine 35 işlem ve
getiri -%16'dan -%20,5'e kötüleşti.

Doğru yöntem: girişte **kanıtlanmış kenar**, çıkışta önceden tanımlı
risk/stop, maliyet eşiği ve uzun veride doğrulama. Bunlar olmadan rotasyon
sadece işlem sayısını artırır.

Karar: **NO-GO** — gerçek emir kapalı, `live_allowed=false`.

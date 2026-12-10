# Telegram Kurulumu — adım adım (5 dakika)

Telefonunuzdan Telegram botunuzu oluşturup HSC'ye bağlayacaksınız.
Token'ı **bana yazmayın**; yalnızca bu makinedeki panele girin.

## 1) Bot oluşturun (telefonda)

1. Telegram uygulamasını açın, arama çubuğuna `@BotFather` yazıp sohbeti açın.
2. `/start` yazın, sonra `/newbot` yazın.
3. Botunuza bir **isim** verin (örn. `HSC Asistan`).
4. Bir **kullanıcı adı** seçin; `bot` ile bitmeli (örn. `hsc_asistan_bot`).
5. BotFather size uzun bir **token** verir (sayılar ve harfler, arada `:` var).
   Bu token botunuzun anahtarıdır — kimseyle paylaşmayın.

## 2) Botunuza ilk mesajı gönderin

1. Botunuzun sohbetini açın (BotFather'ın verdiği linkten).
2. `/start` yazıp gönderin. (Panel, chat ID'nizi bu mesajdan bulur.)

## 3) HSC panelinde kaydedin

1. Tarayıcıda **Ayarlar** sayfasını açın → **Bildirim kanalları** bölümü.
2. **Bot token** alanına token'ı yapıştırın.
3. **Chat ID'yi otomatik algıla** düğmesine basın → ID kendiliğinden dolar.
4. **Telegram bilgilerini kaydet** düğmesine basın.
5. **Telegram bildirimlerini etkinleştir** anahtarını açın.
6. **Telegram test bildirimi** düğmesine basın → telefonunuza bildirim gelmeli.

> Alternatif: token'ı `users/telegram_token` dosyasına (ilk satır),
> chat ID'yi `users/telegram_allowed.txt` dosyasına (satır başına bir ID)
> yazabilirsiniz. Panel yolu önerilir (bilgiler şifreli saklanır).

## 4) Kontrol komutlarını deneyin

Botunuza yazın:

| Komut | Ne yapar |
|---|---|
| `/bakiye` | Canlı portföy bakiyeniz |
| `/durum` | Merkezi kapı özeti (NO-GO/GO, HALT durumu) |
| `/islem` | Anlık nakit, varlık değeri, açık/gerçekleşen K/Z, komisyon |
| `/ozet` | Bakiyeli sistem özeti + günlük net + son karar |
| `/kar` | Gerçek dolumlardan kâr özeti (tahmin, garanti değil) |
| `/pozisyon` | Açık varlıklar (ilk 5, canlı fiyatla K/Z) |
| `/btc` / `/eth` | BTC/ETH akıllı asistanın son gözlemi (danışmanlık) |
| `/durdur` | HALT yazar (24 saat) — kaldırma panelden onaylı akışla |
| `/yardim` | Komut listesi |

Canlı işlem akışı (`users/telegram_feed.json`) arka planda **15 saniyede bir**
tazelenir; komutlar bu önbelleği okur (her mesajda borsaya ayrı istek atılmaz).
Veri kaynağı yoksa komutlar fail-closed yanıt verir, tahmin üretmez.

Kontrol işçileri her `launch_all.py` başlangıcında devreye girer.
Durumu görmek için: **Sistem Durumu → 6) Webhook ve gece taraması**
("Telegram kontrolü: yapılandırılmış" yazmalıdır).

## Güvenlik notları

- Token'ı bilen botu kontrol edebilir; paylaşmayın, ekranda göstermeyin.
- Yalnızca izin listesindeki sohbet (siz) komut kullanabilir.
- Bot; emir gönderemez, HALT kaldıramaz. `/durdur` yalnızca durdurur.

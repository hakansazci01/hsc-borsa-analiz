# KURAL VERME KILAVUZU — "Şu olursa al, bu olursa bekle, şuna gelirse sat"

## Nerede?
Sol menüden **Kurallarım** sayfasını açın. Ekranın üst kısmı "Yeni kural"
formu, alt kısmı kayıtlı kurallar ve tetiklenen sinyallerdir.

## Nasıl verilir? (4 adım)
1. **Coin** seçin: katalogda **530 gerçek coin** var (Binance TR'deki 30
   parite + global borsadaki tüm TRADING USDT pariteleri). Arama yapmak
   için kutuya coin adı yazabilirsiniz. Fiyatlar 1 dakikalık gerçek
   mumlardan okunur ve 60 saniyede bir yenilenir; popup'da son güncelleme
   saati gösterilir.
2. **Koşul** seçin ve **eşik değeri** yazın.
3. **Aksiyon** seçin: AL / SAT / BEKLE / HATIRLAT.
4. İsterseniz **limit sapması %**, **adet**, **tek seferlik** ve
   **bildirim** seçeneklerini işaretleyip **KURAL EKLE** tuşuna basın.

Arka plandaki kağıt motor kuralları **her 5 dakikada** gerçek fiyat ve
olasılıklarla değerlendirir. Tetiklenenler "Son tetiklenen sinyaller"
tablosuna yazılır. Hemen denemek için **ŞİMDİ DEĞERLENDİR** düğmesi var.

## Koşul seçenekleri
| Koşul | Ne demek? | Eşik birimi |
|---|---|---|
| Fiyat şu değerin altına inerse | Fiyat ≤ eşik | ₺ |
| Fiyat şu değerin üstüne çıkarsa | Fiyat ≥ eşik | ₺ |
| Yükseliş olasılığı şu % değerin üstündeyse | Olasılık ≥ eşik | % |
| Yükseliş olasılığı şu % değerin altındaysa | Olasılık ≤ eşik | % |
| Öngörü AL (50) / SAT (49) / BEKLE | Öngörü yönü | 50 / 49 / 0 |

## Sizin istediğiniz üç örnek

**1) "Şu fiyata gelirse al"**
- Coin: `BTC_TRY`
- Koşul: `Fiyat şu değerin altına inerse`
- Eşik: `58000`
- Aksiyon: `AL`
- Limit sapması: `0,1` · Adet: `0,0001`
- "Tek seferlik" ve "Tetiklenince bildirim gönder" işaretli
- **KURAL EKLE**

**2) "Böyle olursa bekle"**
- Coin: `ETH_TRY`
- Koşul: `Yükseliş olasılığı şu % değerin altındaysa`
- Eşik: `45`
- Aksiyon: `BEKLE`
- **KURAL EKLE** → olasılık %45'in altına düşünce "BEKLE" sinyali düşer.

**3) "Şuna gelirse sat"**
- Coin: `ETH_TRY`
- Koşul: `Fiyat şu değerin üstüne çıkarsa`
- Eşik: `105000`
- Aksiyon: `SAT`
- **KURAL EKLE**

**4) "Öngörü ne gösteriyorsa ona sat"**
- Koşul: `Öngörü AL (50) / SAT (49) / BEKLE`
- Eşik: `49` → öngörü SAT olduğunda tetiklenir; Aksiyon: `SAT`.

## Kuralları yönetme
- **AÇ / KAPALI** düğmesi kuralı geçici olarak durdurur/açar.
- **SİL** kuralı kaldırır.
- **SİNYAL GÖSTER** son tetiklemeleri işaret eder.

## Aynı sayfada coin verisi (yeni)
"Yeni kural" formundaki **Bu coinin gerçek verisi** popup'ını açın ve
**GERÇEK VERİYİ GETİR** tuşuna basın. Seçili coin için aynı ekranda:
- gerçek fiyat, son 24 saatlik değişim,
- güncel yükseliş olasılığı ve model önerisi (AL / BEKLE / SAT),
- kapanan işlem sayısı, net beklenti, kazanma oranı, güven aralığı,
  yaptırım seviyesi ve son 48 saatlik fiyat grafiği görünür.

Aynı bilgilerin kısa özeti formun hemen altında da durur; başka sayfaya
geçmenize gerek yok. Veriler gerçektir; hiçbir emir gönderilmez.

## Seçtiğim coinin verisini nerede görürüm?

| Sayfa | Ne gösterir? |
|---|---|
| **Anlık sinyal** | Seçtiğiniz coinin 1 dakikalık gerçek mumları, EMA/RSI/VWAP/ATR göstergeleri, **AL / BEKLE / SAT** kararı ve "en yakın tetikleyici" |
| **Olasılık Portföyü** | 5 coinin **güncel yükseliş olasılığı** ve kurgusal motorun açık pozisyonları |
| **Akıllı Yaptırımlar** | Coin bazında maliyet sonrası net beklenti, **%95 güven aralığı**, kazanma oranı, drawdown ve KÜÇÜLT/SOĞUT/DURDUR kararı |
| **Sinyal kalitesi** | Sinyalin bilgi taşıyıp taşımadığı (Rank IC, isabet, bozunma) |
| **CANLI İŞLEM AKIŞI** | Gerçek fiyatlarla açılan/kapanan kurgusal işlemler ve net K/Z |
| **Hisse detayı / Piyasa analizi** | BIST hisseleri için grafik, göstergeler ve backtest |

## Olasılığı nasıl belirleyeceğim?

Olasılığı siz tahmin etmezsiniz; sistem geçmiş fiyatlardan ölçer:
- Son getiriler, momentum ve oynaklık özellikleriyle basit bir model eğitilir;
- çıkışı "gelecek 6 barda fiyat pozitif mi?" sorusuna **0–1 arası olasılık** olarak çevrilir;
- sonuç **Olasılık Portföyü** sayfasında coin başına yüzde olarak gösterilir
  (örneğin BNB %65, BTC %60, XRP %59).

Bu yüzdeyi doğrudan **Kurallarım** sayfasındaki eşik olarak kullanabilirsiniz:
- "%60'ın üstündeyse AL" → Koşul: olasılık üstü, Eşik: `60`, Aksiyon: `AL`
- "%50'nin altına düşerse SAT" → Koşul: olasılık altı, Eşik: `50`, Aksiyon: `SAT`
- "Öngörü SAT gösterirse sat" → Koşul: öngörü, Eşik: `49`, Aksiyon: `SAT`

**Kritik uyarı:** olasılığın %50'den büyük olması **kâr** demek değildir.
Her al-satın maliyeti var (BIST ~%0,21, kripto ~%0,5–0,6 tur). Fiyatın
bu maliyeti aşacak kadar hareket etmesi gerekir. **Akıllı Yaptırımlar**
sayfasındaki güven aralığı tamamen negatifse, o coin için istatistiksel
olarak kâr kanıtı yoktur — olasılık yüksek görünse bile dikkatli olun.

## Önemli sınır
Kurallar **hatırlatma ve kurgusal sinyal** üretir; **otomatik gerçek emir
göndermez**. Gerçek emir vermek isterseniz **Kullanıcı Kararı** sayfasına
gidip onayınızla emri siz gönderirsiniz. Varsayılan kapı `PAPER-ONLY`,
karar **NO-GO**; hiçbir emir sistem tarafından kendiliğinden iletilmez.

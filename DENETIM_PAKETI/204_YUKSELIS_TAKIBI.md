# YÜKSELİŞTE TUT / DÜŞÜŞ ÖNGÖRÜSÜNDE SAT — ::DEV220

Kullanıcı isteği birebir uygulandı: kâr olasılığı en yüksek coine
yatırım yap, yükseliş sürerken elleme, düşüş öngörüsü oluşunca sat.

## Kurulan mantık (`ui/yukselis_takibi.py`)
- Giriş: yukarı olasılığı ≥ 0,56 olan ilk 2 coin (5 coin arasından sıralama).
- Tutma: küçük olasılık dalgalanmaları satış tetiklemez; ATR tabanlı
  izleyen stop ile yükseliş korunur ("yükseliş yapıyorsa elleme").
- Çıkış: yumuşatılmış yukarı olasılığı 0,49 altına düşerse (düşüş
  öngörüsü) veya izleyen stop kırılırsa satılır.
- Maliyet her turda bir kez.

## Gerçek veri (BTC/ETH/SOL/XRP/BNB 1s, 4000 bar)

| Tur maliyeti | Net | İşlem | Kazanan | DSR | PBO | Karar |
|---|---|---|---|---|---|---|
| %0,6 (mevcut) | **-%339,75** | 413 | 72 | 0,000 | 0,171 | NO-GO |
| %0,5 (gerçek taker) | **-%298,45** | 413 | 78 | 0,000 | 0,171 | NO-GO |
| %0,2 (maker/iyimser) | **-%174,55** | 413 | 109 | 0,057 | 0,286 | NO-GO |

## Yorum
Mekanik istendiği gibi çalışıyor: sabırlı çıkış agresife göre daha az
işlem üretiyor (sentetik veride 69 vs 161) — yani "yükselişte elleme"
kuralı gerçekten uygulanıyor. Fakat gerçek veride **bütün maliyet
senaryolarında büyük net zarar** var. DSR sıfıra yakın, PBO 0,17–0,29;
sonuçlar şansla uyumlu ve aşırı uyumlu. İyimser maker maliyetiyle bile
zarar %174.

Bu, "boş duran işlemden iyidir" varsayımının gerçek veride tutmadığını
gösteriyor: sık işlem + maliyet, küçük kârları yutuyor.

## Önemli uyarı
Bu, aynı fikrin beşinci bağımsız denemesi (DEV216/DEV219/DEV220 + önceki
taramalar). Parametreleri değiştirip birinin "kârlı" görünmesini beklemek,
PBO'nun tam olarak ölçtüğü **aşırı uyum** tuzağıdır. Kanıt üretmeyen bir
adayı canlıya almak, kullanıcının küçük bakiyesini gerçekten riske atmak
anlamına gelir.

## Karar
**NO-GO** · `live_allowed=false` · gerçek emir kapalı.
Yöntem kağıt üstü araştırma olarak korundu. Gerçek mod yalnızca
DSR ≥ 0,95 ve PBO < 0,1 ile tekrarlanabilir net pozitif sonuç üreten
bir aday için değerlendirilecek.

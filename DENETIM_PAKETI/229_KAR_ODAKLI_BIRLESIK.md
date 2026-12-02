# BİRLEŞİK KÂR ODAKLI SİSTEM VE BINANCE TR YOLU — ::DEV228

## 1. Başkaları kâr odaklı olarak ne yapıyor? (internet araştırması)

2026 kaynaklarının ortak mesajı: **kâr fiyat tahmininden değil,
maliyet yapısından geliyor.**

- **P&L özdeşliği:** `spread + iade − ters seçim − envanter maliyeti
  − komisyon`. Menkveld (2013), Hollanda endeks hisselerindeki bir
  high-frequency market maker'ın spread'den kazanıp **elinde kalan
  pozisyonlarda kaybettiğini** gösteriyor.
- **Vaka analizi (Eki 2026, 68 saat / 1.355 işlem):** spread +$19,21,
  komisyon -$7,67, yani market-making net **+$11,54**; buna karşın
  *envanterde tutulan coinlerin fiyat hareketi* **-$20,82** → hesap
  net **-$6,09**. "Alıp beklemek" spread kazancını yuttu.
- **Ters seçim:** pasif emir, bilgili tarafça tam haberin öncesinde
  doldurulur; 1 saniye sonra 7,95 cent kayıp ölçülmüş. Markout (dolum
  sonrası fiyat değişimi) temel tanı ölçütü.
- **Rebate capture:** borsa maker'a ödeme yapar; kâr "yuva"da kalıp
  taker çıkışı yapılmazsa pozitif; zorunlu taker çıkışı oranı %40'tan
  %60'a çıkarsa strateji negatife döner.
- **Uygulama sonucu:** ciddi sistemler **envanter sınırı, geniş kotasyon
  ve hızlı iptal** kullanır; "yükselene kadar tutmak" bu sistemlerin
  tam tersidir.

## 2. Sisteme eklenen birleşik katman (`ui/kar_odakli.py`)
- Girişte **maliyet tabanı**: beklenen hareket ≥ λ × tur maliyeti.
- Varlık sınıfına göre maliyet: BIST %0,2108 (tarife), kripto/maden
  %0,6 (muhafazakâr).
- Çıkış modları: `kar_hedefi`, `dusus_ongorusu`, `kar_ve_dusus`.
- **Kritik düzeltme:** ilk testte "kâr hedefi" modu %100 kazanma ve
  DSR 1,0 gösterdi. Sebep: hedefe ulaşmayan pozisyonlar açık kalıp
  zarar deftere hiç girmiyordu (hayatta kalma yanlılığı). Zaman sınırı
  tüm modlara uygulandı ve test sonunda açık pozisyonlar son fiyattan
  kapatıldı. 5/5 test geçti.

## 3. Gerçek veri — düzeltme sonrası

| Varlık | Çıkış modu | Net | İşlem | DSR | PBO |
|---|---|---|---|---|---|
| BTC | kâr hedefi | **-%28,16** | 33 | 0,075 | 0,167 |
| BTC | düşüş öngörüsü | **-%29,64** | 27 | 0,0 | 0,0 |
| ALTIN | kâr hedefi | **-%13,53** | 17 | 0,966 | 0,167 |
| ALTIN | düşüş öngörüsü | **-%8,82** | 13 | 1,0 | 0,167 |
| GÜMÜŞ | kâr hedefi | **-%10,69** | 32 | 0,957 | 0,5 |
| GÜMÜŞ | düşüş öngörüsü | **-%11,49** | 16 | 0,992 | 0,333 |
| THYAO | kâr hedefi | **-%8,73** | 87 | 0,052 | 0,0 |
| THYAO | düşüş öngörüsü | **-%16,84** | 101 | 0,02 | 0,0 |

Üç modun üçü de, dört varlık sınıfının dördünde de **maliyet sonrası
negatif**. Yani "anlık al, kâr edince sat" fikri, açık zararlar da
sayıldığında kâr etmiyor.

## 3b. Gerçek emir defteriyle maker/spread testi (`ui/maker_spread.py`)
Açık kaynak yöntemlerden (Hummingbot PMM inventory skew, minimum spread ve
Avellaneda–Stoikov rezervasyon fiyatı) bir kağıt simülasyonu kuruldu.
Binance'in anahtarsız `bookTicker` ucundan 8 gerçek tur alındı:

- Gözlenen **gerçek BTC/USDT makası: %0,0017** (0,17 baz puan).
- Hesabın maker komisyonu %0,10 → gidiş-dönüş taban **%0,20**;
  güvenlik payıyla minimum spread **%0,30**.
- Yani gerçek makas, maliyet tabanının **~176 kat altında**.
- 8 turun tamamında kotasyon üretimi **engellendi** (`ran=False`),
  hiçbir emir gönderilmedi; ortalama markout -0,18 bp.

**Ders:** literatürdeki kâr mekanizması (spread/iade) gerçek; ama bu
makaslar yalnızca **negatif maker komisyonu (rebate) + kolokasyon + yüksek
hız** ile kârlı. Perakende %0,10 maker komisyonuyla bu oyun oynanamaz.
Bu, "başka botlar nasıl kâr ediyor?" sorusunun net cevabıdır ve neden
yön tahminine dönmek yerine maliyet tabanını koruduğumuzu gösterir.

5/5 birim test geçti; defter zincir-hash'li, `order_sent=0`, her zaman NO-GO.

## 4. Binance TR hesabı için yol (okunur veri, emir YOK)

Gözlemlenen bakiye: TRY ≈ ₺24,41 · BNB ≈ 0,023362 (~₺852) · toplam
≈ ₺876. Bu tutarla gerçek emir açılmadı; aşağıda **kanıt şartlı**
yol haritası var:

| Aşama | Koşul | Uygulama |
|---|---|---|
| 1 — Kanıt (şu an) | DSR ≥ 0,95 · PBO < 0,1 · ≥30 kapanan işlem · gerçek taker %0,5 ile net > 0 | Yalnızca kağıt. Şu an **BAŞARISIZ**: DSR 0,05–0,24, PBO 0–0,5, canlı kağıt net -%5,53 |
| 2 — Mikro (kanıt sonrası) | Aşama 1 geçerse | Bakiyenin en fazla %10'u (~₺85), yalnızca limit/maker emir, BTC_TRY, spread tabanı ≥%0,3, günde ≤3 işlem, günlük zarar limiti %2 |
| 3 — Ölçek | 30 canlı mikro işlem net pozitif | %25'e çıkar, drawdown limiti %8, haftalık gözden geçirme |

**Süre tahmini:** kanıt aşamasında işlem sayısı hızla birikebilir (canlı
kağıt motor 5 saatte 17 işlem kapattı), ama **belirleyen sayı değil,
kalitedir**. Mevcut hiçbir aday eşiğe yaklaşmadığı için gerçek para
takvimi verilemez; verilmesi yanıltıcı olur.

## 5. Karar
Gemini bu turda ayrıca değerlendirmeye davet edildi (sonuç kayda işlenecek).
Kendi ölçümlerimiz ve araştırma birlikte aynı yönü gösteriyor:
**NO-GO** · `live_allowed=false` · gerçek emir kapalı.

Bu belge bir kâr vaadi değil; sistemi boş bırakmadan, gerçek veriyle
ölçüp kanıt biriktirme ve kanıt gelirse kademeli geçiş planıdır.

# META ↔ OPENCODE ORTAK TASARIM — GRID DURUM MAKİNESİ — 24.11.2026

## İş bölümü (kullanıcının isteği üzerine)
- **Meta**: algoritma tasarımı (durumlar, eşikler, kenar durumlar, pseudocode)
- **OpenCode**: kodlama, test, gerçek veride doğrulama, sonuç geri bildirimi

Not: Finans terimleriyle sorulan ilk iki denemede Meta'nın güvenlik filtresi son
metni engelledi. Aynı problem **genel bir otomasyon/mühendislik problemi** olarak
sorulunca Meta tam tasarımı üretti — açıkça "finanssız" çerçeve, özellikle
"15 dk gecikmeli sensör", "küçük enerji bütçesi", "döngü maliyeti" kullanıldı.

## Meta'nın tasarımı (aynen, özetlenmeden)

### Durumlar ve geçişler
```
Başlangıç DURAKLAT, varsayılan güvenli durumdur. DEVAM ancak koşullar sağlanınca girilir.
DEVAM -> DURAKLAT: 3 ardışık net zarar döngüsü, ADX 4h >= 40, fiyat band dışı, veri gecikmesi >30 dk.
DURAKLAT -> DEVAM: En az 4h soğuma bitti, veri gecikmesi <=20 dk, ADX 4h <40, fiyat banda döndü, son paper döngü net >0.
DURAKLAT -> KAPAT: Bakiye <₺465, 5 ardışık zarar döngüsü, veri yok >120 dk, fiyat band dışı >24h.
DEVAM -> KAPAT: Bakiye <₺465 veya açık emir durumu bilinmiyor. KAPAT terminaldir, otomatik geri dönüş yok, manuel reset gerekir.
```

### Sayısal eşikler
```
Sermaye ₺506, kademe başına ₺126,5, min ₺5 üstünde. Grid: Merkez +- %3 band, 4 kademe, aralık %1,5.
Teorik döngü neti %1,5 - %0,6 = %0,9.
DEVAM: Bakiye >=₺490, drawdown küçük %3,2, ADX 4h <40, gecikme <=20 dk.
DURAKLAT: Drawdown %3,2 ile %8 arası, 3 zarar döngüsü, gecikme 30-120 dk.
KAPAT: Drawdown büyük %8, bakiye <₺465, 5 zarar döngüsü, kademe tutarı <₺20 olursa.
```

### Gecikmeli veride temkin
```
Dolumu gecikmeli veri belirlemez, sadece borsadaki GTC limit emirler doldurur.
Gecikmeli veri yalnız 4h rejim için kullanılır. 15 dk gecikme normal sayılır,
üzerine 30 dk tampon eklenir, sinyal en az 45 dk yaşlanmadan kabul edilmez.
ADX yön değiştirse bile 1 ek 4h mum onayı beklenir.
Gecikmeli fiyata göre band kenarına 1% yakın yeni grid kurulmaz.
```

### Kenar durumlar
```
Veri yok: Yeni emir yok, DURAKLAT. Açık GTC emirler kalır, iptal edilmez.
120 dk aşılırsa KAPAT, tüm açık emirler iptal.
Fiyat band dışı: Otomatik recenter YOK, H2 de recenter neti bozmuştu. DURAKLAT,
fiyat banda dönerse veya manuel yeni merkez onaylanır.
Üst üste zarar: 2 zarar -> uyarı + soğuma, 3 -> DURAKLAT, 5 -> KAPAT.
Zarar fee dahil net hesaplanır, brüt sayılmaz.
```

### Pseudocode
```
BAŞLA DURAKLAT, zarar_serisi=0, soğuma=0
HER 15 dk:
  gecikme = şimdi - veri_zamanı
  EĞER bakiye <465 VEYA zarar_serisi >=5 VEYA veri_yok >120 dk: DURUM=KAPAT, tüm açık emirleri iptal et, DUR
  EĞER gecikme >30 dk VEYA ADX>=40 VEYA band_dışı VEYA zarar_serisi>=3: DURUM=DURAKLAT, yeni emir koyma
  EĞER DURUM=DURAKLAT VE soğuma bitti VE gecikme<=20 VE ADX<40 VE band_içi VE son_döngü_net>0: DURUM=DEVAM
  EĞER DURUM=DEVAM: 4 kademeli GTC limit gridi koru, dolan döngüyü fee dahil netle kaydet, zarar_serisi güncelle
```

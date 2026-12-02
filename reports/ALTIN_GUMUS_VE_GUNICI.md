# ALTIN / GÜMÜŞ VE GÜN İÇİ HİSSE ARAŞTIRMASI — ::DEV225/226

Kullanıcı sordu: "Aynı al-tut-sat kuralını altın/gümüşte yapabilir misin?
Türkiye ve dünya hisselerinde anlık alım-satım sistemi nasıl kurulur?"

## 1. Altın / gümüş (kağıt test)
Önceden yalnızca salt-okunur fiyat şeridi vardı (XAU/USD, gram altın);
geçmiş veri yoktu. Yahoo Finance'in anahtarsız kamusal serisiyle
**GC=F (altın)** ve **SI=F (gümüş)** için 2 yıllık 502'er günlük bar
bulundu (`ui/kiymetli_maden.py`). User-Agent başlığı olmadan istek
engelleniyordu; düzeltildi.

Aynı "yükselişte tut / düşüş öngörüsünde sat" kuralı:

| Risk | Tur maliyeti | Net | İşlem | DSR |
|---|---|---|---|---|
| Dengeli | %0,6 | **-%123,95** | 62 | 0,211 |
| Dengeli | %0,2 | **-%99,15** | 62 | 0,338 |
| Atak | %0,6 | **-%133,55** | 78 | 0,184 |
| Atak | %0,2 | **-%102,35** | 78 | 0,351 |

Sonuç: kural çalışıyor ama **net negatif**; kanıt yok. Madenler için
gerçek komisyon/spread bilgimiz olmadığından maliyet kripto tarafından
alınan %0,6 ile modellendi — bu bir KAĞIT araştırmadır, emir YOK.

## 2. Gün içi hisse al-sat nasıl çalışır? (araştırma)
2026 BIST tarifeleri ve gün içi işlem incelemesinden:

| Maliyet kalemi | Oran |
|---|---|
| Aracı kurum komisyonu | Kurum tarifesi (örn. %0,05) |
| BSMV | Komisyonun %5'i |
| Borsa payı | İşlem hacminin 0,25 baz puanı |
| Takas komisyonu | Milyonda 4 |
| Makas + kayma (örtük) | ~%0,05 |

**Gidiş-dönüş maliyet ≈ %0,2108** (`ui/bist_maliyet.py` ile hesaplandı,
3/3 test geçti). Gerçek kişilerde BIST pay kazancı tevkifatı %0 — yani
asıl yük vergiden değil **masraftan** geliyor.

Başa baş kazanma oranı `(kayıp + maliyet) / (kazanç + kayıp)`:

| Ort. kazanç / kayıp | Maliyetsiz | Maliyetle |
|---|---|---|
| %0,3 / %0,3 | %50 | **%85,1** |
| %0,6 / %0,6 | %50 | **%67,6** |
| %0,9 / %0,6 | %40 | **%54,1** |

Akademik bulgular (Tayvan, Brezilya): gün içi işlemcilerin **%1'inden
azı** maliyet sonrası tutarlı pozitif getiri elde ediyor; Brezilya
örneğinde %97'si zarar etti. Bu veriler BIST'e doğrudan tahmin değil,
ortak nokta maliyetin sonucu belirgin biçimde kötüleştirmesi.

## 3. Gün içi kural gerçek BIST verisinde (`ui/gunici_meanrev.py`)
5 dakikalık gerçek mumlar (60 gün) üzerinde aynı ortalama-geri dönüş
kuralı, BIST maliyeti %0,2108 ile:

| Hisse | Bar | Net | İşlem | DSR | PBO | Son sinyal |
|---|---|---|---|---|---|---|
| THYAO | 3.060 | **-%8,41** | 53 | 0,017 | 0,167 | SAT |
| GARAN | 5.749 | **-%19,12** | 104 | 0,039 | 0,333 | BEKLE |
| ASELS | 5.744 | **-%34,68** | 119 | 0,002 | 0,500 | BEKLE |

4/4 birim test geçti. Karar motoruna ve emir kapısına dokunulmadı;
çıktı yalnızca kağıt sinyal/analiz.

## 4. Sonuç
- Altın/gümüş için kural uygulanabilir durumda; sonuç negatif.
- BIST/gün içi için maliyet modeli kuruldu; küçük hedeflerde başa baş
  oranı gerçekçi olmayan seviyelere (%85) çıkıyor.
- Gemini bu turda yanıt alınamadı; denetim kaydına işlendi, onay sayılmadı.

Karar: **NO-GO** · `live_allowed=false` · gerçek emir kapalı.
Bunlar kağıt araştırmadır; gerçek maden/hisse emri gönderilmez.
Sistem mevcut kurgusal motorları çalıştırmaya ve defter tutmaya devam eder.

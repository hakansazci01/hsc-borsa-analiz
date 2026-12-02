# OLASILIK SIRALAMALI PARÇALI ROTASYON — ::DEV219

Kullanıcı önerisi: sabit duran sermaye yerine, yükseliş olasılığı en
yüksek coini araştırıp parçalı al; olasılık düşünce satıp başka işleme
geç. Bu mantık `ui/olasilik_portfoy.py` içinde kuruldu:

- Her sembol için "gelecek 6 barda pozitif getiri" olasılığı, eğitim/test
  ayrımıyla ridge regresyon + sigmoid tahmin edilir.
- En yüksek olasılıklı ilk 2 coin'e parçalı sermaye (3 dilim) ayrılır.
- Olasılık giriş eşiğinin (0,58) altına düşen veya ilk 2'den çıkan
  pozisyon kapatılır; boşalan dilim yeni liderlere aktarılır.
- Maliyet her turda **bir kez** düşülür (çift sayılmaz).

## Gerçek veri sonucu (BTC/ETH 1s, 4000 bar)

| Tur maliyeti | Net | İşlem | DSR | PBO | Karar |
|---|---|---|---|---|---|
| %0,6 (mevcut) | **-%106,83** | 95 | 0,045 | 0,50 | NO-GO |
| %0,5 (gerçek taker) | **-%97,33** | 95 | 0,069 | 0,50 | NO-GO |
| %0,2 (maker/iyimser) | **-%68,83** | 95 | 0,236 | 0,50 | NO-GO |

## Yorum
Fikir uygulandı ve gerçek veride çalıştırıldı: parçalı alış, olasılık
düşünce satış ve rotasyon mekanik olarak işliyor (95 işlem üretildi).
Ancak **bütün maliyet senaryolarında net negatif**. DSR 0,045–0,236
(eşik 0,95), PBO 0,50 (eşik <0,1) — yani sonuçlar tamamen şansla
uyumlu, aşırı uyumlu. Olasılık sinyali bu veride kâr edecek güçte
değil; maliyet düşürüldüğünde zarar küçülüyor ama hâlâ yüksek.

## Karar
**NO-GO** · `live_allowed=false` · gerçek emir kapalı.
Rotasyon fikri kanıt üretmediği için canlı moda alınmadı; kağıt üstü
araştırma olarak korundu. Yeni bir aday DSR ≥ 0,95 ve PBO < 0,1 ile
tekrarlanabilir net pozitif sonuç verirse yeniden değerlendirilecek.

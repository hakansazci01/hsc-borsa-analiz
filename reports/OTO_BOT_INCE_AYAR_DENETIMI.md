# OTO AL/SAT BOTU İNCE AYAR DENETİMİ

Tarih: 09.12.2026 · Kapsam: `ui/olasilik_motor.py` (kâğıt + kanıta bağlı gerçek satış yolu)
ve `users/olasilik_motor_config.json` · **Kapı NO-GO; gerçek emir yolu değiştirilmedi.**

## 1) Yürürlükteki ayarlar

| Ayar | Değer | Kaynak |
|---|---|---|
| Motor | açık (`enabled=true`) | config |
| Mod / risk | Yükselişte tut / Atak | config |
| Tur aralığı | 300 sn | config |
| Sermaye (gerçek yol) | ₺100 | config |
| Maks tutma | 6 saat (21.600 sn) | config (edge ufku: 6×1h) |
| Yeniden giriş bekleme | 30 dk | varsayılan |
| Maks açık GERÇEK pozisyon | 2 | kod |
| Kâğıt dilim | 5 (Atak) | RISK |
| Giriş olasılığı | ≥0,52 | RISK |
| Düşüş eşiği | <0,51 | RISK |
| Trailing ATR çarpanı | 1,5 | RISK |

## 2) Özellik matrisi (ne var, ne yok)

| Özellik | Durum | Kanıt |
|---|---|---|
| Kill-switch / HALT üstünlüğü | ✅ | `motor_acik()` `order_gate.trip_reason()` |
| ATR tabanlı çok kademeli stop (1,5 ATR → başabaş +1R → trailing +1,5R) | ✅ | `pozisyon_stopu()` |
| Zaman aşımı çıkışı (6 sa) | ✅ | `max_hold_sec` |
| Kısmi kâr (%5'te %50) | ✅ düzeltildi | Bkz. bölüm 3 |
| Kâğıt RSI(2) 4h kanıtlı giriş/çıkış | ✅ | `rsi2_rev` |
| Maliyet sonrası net kayıt | ✅ | `fee_model.from_config()` |
| Edge zorunluluğu: beklenen ≥ 2× maliyet | ✅ | girişte `statistiksel_edge` |
| Günlük churn freni | ⚠️ kısmi | Yalnızca GERÇEK emir defterini okur; kâğıt zararı freni tetiklemez |
| Akıllı yaptırım (DURDUR) uygulaması | ⚠️ bilgilendirme | `block_on_stop=False` (kullanıcı tercihi) |
| Korelasyon sınırı | ❌ | `corr_limit` bu motorda kullanılmıyor |
| Kâğıt sermaye drawdown freni | ❌ | Günlük fren dışında yok |
| Maker maliyet modeli | ❌ | Kâğıt her zaman taker (%0,5) varsayar |
| Veri tazeliği denetimi (sembol bazlı) | ⚠️ | Seri her turda çekilir; yaş kontrolü yok |
| Panik/sahte fiyat koruması | ✅ | `fiyat_saglikli()` |
| Hash zincirli defter + pozisyon tezi | ✅ | `_append_ledger`, `position_thesis` |

## 3) Bulunan gerçek hata (DÜZELTİLDİ)

`_prob` değişkeni kısmi kâr bloğunda (satır ~928) kullanılıyor ama satır ~953'te
atanıyordu. Sonuç: kısmi kâr tetiklendiğinde `UnboundLocalError` oluşuyor,
`except Exception: pass` bunu yutuyor ve **kısmi kâr satışı hiç yapılamıyordu**.
`_prob` artık kullanımdan önce hesaplanıyor. Hedefli testler: **29/29**.

## 4) Açık riskler ve öneriler (öncelik sırası)

1. **Kâğıt zararını fren görmüyor.** `gunluk_gerceklesten_net()` yalnızca
   `kullanici_emir.LEDGER` (gerçek) okur. Kâğıt defterdeki günlük net ayrı
   ölçülmeli; istenirse fren kararına eklenmeli. (Şu an kâğıt motor kümülatif
   negatif: −%322,73, 174 kapanış.)
2. **DURDUR yaptırımı uygulanmıyor.** İstatistikle "DURDUR" seviyesinde olan
   sembollere hâlâ kâğıt giriş açılabiliyor. Bu bilinçli kullanıcı tercihi ama
   performansı doğrudan etkiliyor.
3. **Korelasyon sınırı yok.** Atak modunda 5 dilim çoğu zaman birbirine yüksek
   korelasyonlu kripto pozisyonu olabilir; `corr_limit=0,85` uygulanmıyor.
4. **Kâğıt maliyeti taker (%0,5).** Gerçek ölçüm: maker %0,1, taker %0,2 (tek
   yön). Maker-only senaryo ölçülmeli ki edge olduğundan küçük görünmesin.
5. **`net_pct_cum` bir toplamdır**, bileşik portföy getirisi değil. "−%322"
   hesabın %322 kaybettiği anlamına gelmez; işlem yüzdelerinin toplamıdır.
   Bileşik metrik ayrıca raporlanmalı.
6. **`MAX_ACIK_POZISYON=2` yalnızca gerçek yol için**; kâğıtta dilim sayısı (5)
   geçerli. Kanıt biriktirme için tasarım, ama k��ğıt sonucu gerçek motordan
   farklı davranır.

## 5) Uygulanan iyileştirmeler (09.12, bu tur)

| Açık nokta | Karar | Neden |
|---|---|---|
| Korelasyon sınırı | ✅ UYGULANDI | `params.corr_limit` (varsayılan 0,85; **0 = kapalı**). Yeni giriş, açık pozisyonlarla pozitif korelasyonu > sınır ise açılmaz; ters yön (çeşitlendiren) engellenmez. |
| Kâğıt günlük freni | ✅ UYGULANDI | Bugün ≥3 kâğıt kapanış ve net < 0 ise **yalnızca zayıf genel yol** yeni alım açmaz; RSI(2) kanıtlı yol ve tüm koruma (satış/stop) serbesttir. |
| `net_pct_cum` toplam | ✅ DÜZELTİLDİ | `snapshot().net_bilesik` bileşik getiriyi ayrıca verir; ≤ −%100 kayıt varsa hesap "geçersiz" bildirilir (uydurma yok). |
| DURDUR yaptırımı | ⚠️ BİLİNÇLİ KAPALI | Yaptırım listesi eski kirli defterden geliyor; engeli açmak **tek OOS-pozitif stratejiyi** (RSI2 BTC/ETH) de kapatırdı. Doğru çözüm strateji kapsamlı yaptırımdır; ayrı tasarım. |
| Maker maliyet modeli | ⚠️ BİLİNÇLİ | Kâğıt taker %0,5 ile muhafazakâr kalır; maker ile edge'i şişirmek kanıtı kirletir. Maker senaryosu ayrı prova olarak ölçülüyor. |
| Gerçek 2 / kâğıt 5 pozisyon | ⚠️ TASARIM | Gerçek sermaye 2 pozisyonla korunur; kâğıt 5 dilimle örneklem biriktirir. |

## 6) Sonuç

Motorun koruma zinciri (stop, zaman aşımı, HALT, sahte fiyat koruması,
maliyet, hash defteri, tez kaydı) sağlam; **bir gerçek hata bulundu ve
düzeltildi**. Kâr tarafındaki en büyük açıklar: kâğıt freninin eksik kapsamı,
yaptırımların uygulanmaması ve korelasyon sınırı. Hiçbiri bu raporla
değiştirilmedi; öneri olarak listelendi. Gerçek emir kapısı NO-GO kaldı.

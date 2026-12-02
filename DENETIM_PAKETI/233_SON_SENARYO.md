# SON SENARYO — 17:00 / 18:00 BRİFİNGİ

Bu belge, siz yokken sistemin ne yaptığını ve gerçek para için hangi
koşulların gerektiğini tek sayfada özetler.

## 1. Sistem ayakta mı? (EVET)
- Bilgisayar çöktükten sonra Startup kısa yolu 5 arka plan modülünü
  (gözetleyici, işlem motoru, zamanlayıcı, yönetici, kağıt olasılık
  motoru) ve arayüzü yeniden başlattı. Düşen backend de yeniden
  ayağa kaldırıldı; `/gate/status` yanıtı: `paper_only=True`,
  `live_allowed=False`, karar **NO-GO**.
- `HSC_KeepAlive` her 5 dakikada süreçleri ve arayüz sağlığını kontrol
  eder; düşeni kendiliğinden başlatır. Son çökmede bu mekanizma
  çalıştı (logda RESTART kayıtları var).
- Arayüz `127.0.0.1:8501` üzerinden erişilebilir (health 200 ok).

## 2. Canlı kağıt defter (anlık)
- Olasılık motoru: **22 alış / 17 satış**, kapanan işlemlerin maliyet
  sonrası neti **-%5,53**, 5 açık pozisyon.
- Her 5 dakikada kalp atışı kaydı düşüyor; 2 saatlik bekleme sınırı
  pozisyonları kapatıyor; işlem olmasa da sistem tur atıyor.
- Defter zincir-hash'li; her kayıt doğrulanabilir.

## 3. Ne öğrendik? (araştırma + test)
| Yaklaşım | Gerçek veri sonucu |
|---|---|
| Kâr gelince sat / ilk düşüşte sat (DEV216) | net negatif |
| Olasılık sıralamalı rotasyon (DEV219) | net -%68…-107, DSR <0,24, PBO 0,5 |
| Yükselişte tut / düşüşte sat (DEV220/223) | 22 AL/17 SAT, net -%5,53 |
| Altın + gümüş (DEV225) | net -%99…-133, DSR <0,36 |
| BIST gün içi mean-rev (DEV226/227) | THYAO -%8,4 / GARAN -%19,1 / ASELS -%34,7, DSR ~0 |
| Birleşik kâr odaklı, 3 çıkış modu (DEV228) | 12 senaryonun 12'si net negatif |
| Gerçek emir defteri maker/spread (DEV229) | makas %0,0017 < %0,30 maliyet tabanı → kotasyon yok |

**En önemli ders:** kâr odaklı botlar fiyat tahminiyle değil
spread/maker komisyonuyla kazanıyor; ama o makaslar yalnızca **negatif
komisyon (iade) + kolokasyon + yüksek hız** ile kârlı. Bizim hesabımızda
maker komisyonu %0,10 ve gözlenen makas %0,0017 — bu oyun perakende
olarak oynanamaz. Bir diğer derste "kâr hedefi" modunda görünen %100
kazanma oranı, **kapanmayan zararlı pozisyonların hayatta kalma
yanlılığıydı**; düzeltildiğinde sonuç negatif çıktı.

## 4. Binance TR hesabı için yol (bakiyeye dokunulmadı)
Gözlemlenen: TRY ≈ ₺24,41 · BNB ≈ 0,023362 (~₺852) · toplam ≈ ₺876.

| Aşama | Koşul / uygulama | Durum |
|---|---|---|
| 1 — Kanıt | DSR ≥ 0,95 · PBO < 0,1 · ≥30 kapanan işlem · gerçek taker %0,5 ile net > 0 | **BAŞARISIZ** (DSR 0,05–0,24, PBO 0–0,5, net negatif) |
| 2 — Mikro | Kanıt geçerse: bakiye %10'u (~₺85), yalnızca maker/limit BTC_TRY, spread ≥%0,3, günde ≤3 işlem, günlük zarar %2 | Kapalı |
| 3 — Ölçek | 30 canlı mikro işlem net pozitif → %25, drawdown %8 | Kapalı |

Süre tahmini verilemez: belirleyen işlem sayısı değil **kanıt
kalitesidir**. Mevcut hiçbir aday eşiğe yaklaşmadı; kanıt gelirse kademeli
geçiş hazır.

## 5. Doğrulama ve bütünlük
- `tests/dogrula.py`: **14/14 PASS**
- Tam pytest: **1419+ passed**, 0 hata
- QA: **32 sayfa / 61 endpoint, 0 hatalı**
- Denetim paketi: 137 dosya + SHA256 manifest
- EXE: 108.451.284 byte, kurulum güncel
- Karar: **NO-GO** · `live_allowed=false` · gerçek emir kapalı

## 6. Sırada ne var?
Sistem kendiliğinden çalışmaya devam eder: fiyat okur, olasılık üretir,
kurgusal parça açar/kapatır, deftere yazar, sağlığını kontrol eder.
Yeni bir aday DSR ≥ 0,95 / PBO < 0,1 / tekrarlanabilir net pozitif
verirse aşama 2 gündeme gelir. O ana kadar bakiyeniz korunur.

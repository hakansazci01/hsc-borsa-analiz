# ULUSLARARASILAŞMA PLANI

Tarih: 12.12.2026 · Yöntem: mevcut sistem envanteri + Flutter i18n kaynakları
(intl + ARB + localization delegates) + kripto/vadeli mevzuat bilgisi.
**Emir kapısı ve eşikler bu planla değişmez.**

## 1) Bugünkü durum
- Arayüz tamamen Türkçe (Streamlit 48 sayfa, Flutter uygulaması, HUD, Telegram metinleri).
- Para/tarih biçimi Türkçe (`1.234,56 ₺`), tek quote para birimi ağırlıklı **TRY**.
- Gerçek borsa bağlantısı yalnız **Binance TR** (yerel Türkiye borsası); Bybit salt-okunur.
- Dağıtım: yerel EXE + APK (mağaza dışı) + HTTPS tünelleri.
- Güvenlik: uzak erişimde token, OWASP başlıkları, emir kapısı fail-closed (NO-GO).

## 2) Dört eksen

### A. Dil ve yerelleştirme (i18n / l10n)
1. **Flutter**: `intl` + `flutter_localizations`, ARB dosyaları (`app_en.arb`,
   `app_tr.arb`), `l10n.yaml`; tüm sabit metinler ARB'ye taşınır.
2. **Streamlit/panel**: merkezî çeviri sözlüğü (veya gettext) + dil seçici; tüm
   sayfa metinleri anahtara bağlanır.
3. **Biçimler**: para, yüzde, tarih/saat ve **saat dilimi** kullanıcı yereline göre.
4. **Dil seçici + kalıcı tercih** (uygulama, panel, Telegram yanıtları).
5. **RTL hazırlığı** (ileride Arapça): yön bağımsız yerleşim ve ikonlar.
6. Hata mesajları ve yardım metinleri dahil her metin; İngilizce dokümantasyon.

Kabul: Türkçe ve İngilizce arayüzde aynı işlev; biçim testleri iki locale için geçer.

### B. Piyasa ve para soyutlaması
1. TRY bağımlılığını kaldır: `sembol + quote para birimi` modeli, USD/TRY çevrimi, tek kaynak.
2. Global borsa adapterleri (Binance Global, Bybit, OKX, Kraken) — OKX/Kraken iskeletleri
   mevcut, gerçek bağlantı eklenmeli.
3. İşlem saatleri: kripto 7/24, BIST seansı; kullanıcı saat dilimine göre gösterim.
4. Sembol normalizasyonu (`BTC/USDT`, `BTCUSDT`, `BTC_TRY` tek model).
5. Vergi/lot raporu: FIFO/LIFO/HIFO (modül var), ülkeye göre para birimi.
6. Komisyon/kayma modelleri borsa başına.

Kabul: aynı strateji en az 2 borsada aynı motorla kâğıt çalışır; kur çevrimi testlidir.

### C. Yasal ve uyum
1. **Kullanım Koşulları + Gizlilik Politikası + Risk Uyarısı** (TR ve EN).
2. **KVKK/GDPR**: veri envanteri, saklama süresi, silme/taşıma hakkı, açık rıza;
   veriler cihazda kalıyorsa bu açıkça yazılmalı.
3. **MiCA (AB)** ve yerel VASP düzenlemeleri: gerçek parayla aracılık/lisans konusu;
   bugünkü hali "kişisel kullanım, paper-only, NO-GO" olarak konumlanmalı.
4. KYC/AML yalnız gerçek müşteri saklanacaksa gerekir; şimdi şart değil.
5. "Yatırım tavsiyesi değildir" her dilde; yaş sınırı bildirimi.
6. Ülke bazlı vergi sorumluluğu uyarısı.

Kabul: hukuk incelemesinden geçebilecek TR/EN metin seti; gizlilik formu doldurulmuş.

### D. Dağıtım ve ürünleşme
1. **İmzalı APK/AAB** (release keystore, güvenli saklama) + Play Store gereksinimleri
   (gizlilik politikası URL'si, veri güvenliği formu, ekran görüntüleri).
2. İmzalı Windows EXE (kod imzası sertifikası) ve sürüm notları.
3. Sürümleme + otomatik güncelleme (APK içi kontrol var).
4. Opsiyonel abonelik/fiyatlandırma; destek kanalı.
5. EN README ve kurulum kılavuzu.

Kabul: mağaza dışı kurulum EN/TR dokümanlı; imzalı paketler.

## 3) Faz planı
| Faz | İçerik | Süre (tahmini) | Bağımlılık |
|---|---|---|---|
| F0 | i18n altyapısı (Flutter ARB + panel sözlüğü) + dil seçici | 1–2 hafta | yok |
| F1 | Tüm metinlerin İngilizceye çevrilmesi + biçim testleri | 1 hafta | F0 |
| F2 | Para/quote soyutlaması + USD dönüşümü + 2. borsa adapteri | 2–3 hafta | F0 |
| F3 | Yasal metinler (TR/EN), gizlilik/KVKK, risk uyarıları | 1 hafta | F1 |
| F4 | İmzalı dağıtım, Play Store hazırlığı, EN dokümantasyon | 1 hafta | F2 |
| F5 | RTL + ek diller (de/ar), ülke bazlı vergi | 2+ hafta | F2–F3 |

## 4) Değişmemesi gerekenler
- Emir kapısı: kanıt + insan arm anahtarı, varsayılan **NO-GO**.
- Gerçek para yolu, lisans ve açık rıza olmadan açılmaz.
- Sırlar repoya girmez; kullanıcı verisi cihazda/kasada kalır.

## 5) Test stratejisi
- İki locale için biçim birim testleri (para, tarih, saat dilimi).
- Çeviri kapsamı testi: eksik anahtar varsa kırılsın.
- Çoklu borsa adapterleri için sahte istemci testleri.
- Yasal metin kontrol listesi (hukuk incelemesi ayrı).
- Mobil: cihazda dil değiştirme + yeniden başlatma sonrası kalıcılık.

# ÜCRETSİZ YOLLAR — plan ve sıra

> Amaç: yayına çıkışı **mümkün olduğunca ücretsiz** yapmak. Ücretli olan tek
> şeyler gerçekten kaçınılmaz olanlar (aşağıda ⚠️). Emir kapısı NO-GO kalır.

## 1) Dagitim
| Yol | Ücret | Not |
|---|---|---|
| **GitHub Releases + APK** | Ücretsiz | APK'yı doğrudan indir; uygulama içi güncelleme zaten var. En hızlı ücretsiz yol. |
| **Obtainium** (Android) | Ücretsiz | GitHub Releases'i otomatik günceller. |
| **F-Droid** | Ücretsiz | Kaynak deposu herkese açık olmalı; inceleme süreci var. |
| **Huawei AppGallery** | Ücretsiz | Bölgesel mağaza. |
| Google Play | ⚠️ tek seferlik ücret | Zorunlu değil; yalnızca geniş kitle istiyorsan. |

**Öneri:** Ücretsiz yoldan başla: GitHub Releases (+ Obtainium). Play'i sonra isterseniz.

## 2) EXE kod imzası
| Yol | Ücret | Not |
|---|---|---|
| İmzasız + SHA256 yayınla | Ücretsiz | SmartScreen "bilinmeyen yayıncı" uyarısı verir. |
| **SignPath.io / SignPath Foundation** | Ücretsiz (açık kaynak) | Repo herkese açıksa başvuru yapılabilir; gerçek imza üretir. |
| Azure Trusted Signing | ⚠️ aylık ücret | Yalnızca bütçe varsa. |
| Self-signed sertifika | Ücretsiz | Yalnızca kendi makinende güvenilir; dağıtımda uyarı sürer. |

**Öneri:** SignPath Foundation başvurusu (ücretsiz) + imzasız sürümde SHA256 yayınlama.

## 3) Gizlilik politikası URL'si
- **GitHub Pages (ücretsiz):** `docs/site/` klasöründeki hazır HTML dosyalarını
  (privacy_tr/en, terms_tr/en) yükle → `https://<kullanici>.github.io/<repo>/privacy_tr.html`.
- Alternatif: Cloudflare Quick Tunnel (ücretsiz) + backend `/privacy`.

## 4) İkinci borsa
- OKX/Kraken/Binance Global **halka açık fiyat**: ücretsiz, anahtar yok (hazır).
- Canlı bağlantı için borsanın ücretsiz API anahtarı yeterli (salt okuma izniyle başla).

## 5) Hukuk
- Ücretli tek ciddi kalem. Ücretsiz alternatif: taslak metinler (hazır) + açık kaynak şablonlar;
  yayın öncesi uzman incelemesi şiddetle önerilir.
- KVKK/GDPR veri envanteri: `docs/YASAL_METINLER.md` (hazır).

## 6) Keystore yedeği
- Ücretsiz: USB / başka cihaz / ücretsiz bulut kotası. `C:\Users\hakan\HSC_YEDEK`.

## 7) Çeviri incelemesi
- Ücretsiz: topluluk veya LLM destekli gözden geçirme; sözlük `locales/GLOSSARY.md`.

---

# SIRALI PLAN (önce ücretsizler)

1. **(Sen, 5 dk, ücretsiz)** Gizlilik URL'si: `docs/site/` klasörünü GitHub Pages'e yükle.
   ✅ **OTONOM TAMAMLANDI:** https://hakansazci01.github.io/hsc-borsa-analiz/privacy_tr.html
2. **(Ben, otonom)** Mobil arayüz çevirilerini tamamla (kalan büyük iş).
3. **(Sen, ücretsiz)** GitHub Releases'e imzalı APK'yı yükle
   (`app/build/app/outputs/flutter-apk/app-release.apk`).
   ✅ **OTONOM TAMAMLANDI:** https://github.com/hakansazci01/hsc-borsa-analiz/releases/tag/v1.0.0
4. **(Sen, ücretsiz)** SignPath Foundation başvurusu (EXE imzası için).
   🟡 Taslak hazır: `docs/SIGNPATH_BASVURU.md` (başvuru senin kimliğinle yapılır).
5. **(Sen, ücretsiz)** Firewall UAC onayı: `scripts\guvenlik_duvari.ps1`.
   ✅ **OTONOM TAMAMLANDI:** kurallar doğrulandı (yerel ağ izinli, genel ağ bloklu).
6. **(Sen, ücretsiz)** İkinci borsa API anahtarı (salt okuma) → panelde kasaya gir.
   🟡 Halka açık fiyat adapteri hazır (OKX çapraz doğrulamada); canlı bağlantı için anahtar gerekir.
7. **(Sen, ücretli/ops.)** Google Play hesabı ve hukuk incelemesi.

## Benden istediklerin (sırayla)
- Şu an **1. adım için senden bir şey gerekmiyor**: `docs/site/` hazır; yalnızca GitHub Pages'e yüklemen yeterli.
- 4. adımda sertifika/başvuru referansı gelirse build betiğine imza adımını ekleyebilirim.
- 6. adımda borsa seçimini söyle; adapteri ona göre genişletirim.

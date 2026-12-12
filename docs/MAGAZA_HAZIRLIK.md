# MAĞAZA HAZIRLIĞI (F4)

Durum: teknik dağıtım hazır; mağaza hesabı ve metinler aşağıdaki gibi.
Emir kapısı politikası bu belgeden etkilenmez (NO-GO).

## 1) Derleme ve imza
- APK: `flutter build apk --release` (release keystore ile imzalanır)
- Play için AAB: `flutter build appbundle --release`
- İmza doğrulama: `apksigner verify --print-certs build\app\outputs\flutter-apk\app-release.apk`
  - Beklenen: `CN=HSC Borsa Analiz, O=HSC, C=TR`
- ⚠️ `keys/release.keystore` + `keys/release.properties` yedeği şart
  (yedek: `C:\Users\hakan\HSC_YEDEK\...`)

## 2) Play Store listesi (taslak)
**Kısa açıklama (TR, ≤80):**
> BIST ve kripto için analiz, risk ve kanıt odaklı karar desteği. Yatırım tavsiyesi değildir.

**Kısa açıklama (EN, ≤80):**
> Analysis, risk and evidence-based decision support. Not investment advice.

**Uzun açıklama (TR, taslak):**
> HSC Borsa Analiz; Borsa İstanbul ve kripto piyasaları için teknik analiz,
> portföy takibi ve risk yönetimi sunar. Gerçek emir yetkisi varsayılan olarak
> KAPALIdır (NO-GO); yalnızca ölçülmüş kanıt eşikleri geçildiğinde ve kullanıcı
> onayıyla açılabilir. Kâğıt (paper) işlem modu ücretsizdir.
> **Yatırım tavsiyesi değildir.**

## 3) Veri güvenliği formu (cevaplar)
| Soru | Cevap |
|---|---|
| Veri topluyor mu? | Evet: hesap adı, şifre özeti (geri çevrilemez), uygulama içi işlem verisi |
| Konum / kişiler / kamera / mikrofon | Hayır |
| Reklam kimliği | Hayır |
| Veriler şifreli iletiliyor mu? | Evet (HTTPS; LAN'da kullanıcı ağı) |
| Veriler üçüncü taraflarla paylaşılıyor mu? | Hayır (satış/aktarım yok) |
| Silme talebi | Yerel hesap yönetimi ekranından |
| Gizlilik politikası | `docs/YASAL_METINLER.md` (bölüm 3) — yayın için URL gerekir |

## 4) Ekran görüntüleri / görseller
- Telefon: giriş ekranı, ana panel, varlıklarım, radar/HUD, emir provası
- Boyut: en az 2, çoğu için 1080×2400 (portre), 320–3840 px aralığı
- Uygulama simgesi: mevcut `ic_launcher` (512×512 PNG ayrıca gerekir)
- Kısa video (opsiyonel): 30 sn panel turu

## 5) Sürümleme
- `pubspec.yaml` `version: 1.0.0+N` → Play `versionCode = N`
- Her yayında N artırılır; APK içi güncelleme kontrolü `/app/version` ile çalışır

## 6) Yapılması gereken hesap işleri (sende)
- [ ] Google Play geliştirici hesabı (tek seferlik ücret)
- [ ] Gizlilik politikası URL'si (ör. GitHub Pages)
- [ ] İmzalı AAB yükleme + form doldurma
- [ ] (Opsiyonel) Windows EXE için kod imzalama sertifikası
- [ ] Kripto düzenlemeleri için bulunduğun ülkenin konumu (MiCA/VASP) hukuk kontrolü

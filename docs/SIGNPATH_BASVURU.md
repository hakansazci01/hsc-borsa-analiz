# SIGNPATH FOUNDATION BAŞVURUSU (TASLAK)

> Ücretsiz kod imzalama için başvuru metni. Başvuru https://signpath.org
> üzerinden senin kimliğinle yapılır (hesap/e-posta doğrulaması gerekir).
> Bu belge yalnızca hazır metni içerir; otonom gönderilemez.

## Proje bilgileri
| Alan | Değer |
|---|---|
| Proje adı | HSC Borsa Analiz |
| Depo | https://github.com/hakansazci01/hsc-borsa-analiz |
| Lisans / görünürlük | Herkese açık depo |
| Ürün | Windows masaüstü analiz terminali (Python/Streamlit + PyInstaller EXE) |
| İmzalanacak dosya | `dist_windows/HSC_Borsa_Analiz.exe` |

## Neden imza?
- EXE, PyInstaller ile paketlenmiş bir Python uygulamasıdır.
- İmza, kullanıcıların dosyanın gerçekten bu projeden geldiğini doğrulamasını
  sağlar ve SmartScreen "bilinmeyen yayıncı" uyarısını azaltır.
- Uygulama **paper-only** çalışır; gerçek emir yetkisi varsayılan olarak
  KAPALIdır (NO-GO).

## Başvuru metni (İngilizce taslak)
> HSC Borsa Analiz is an open-source, paper-only market analysis terminal for
> Windows, packaged as a PyInstaller executable. We would like to sign releases
> so users can verify that the binary comes from our public repository. The
> application never places real orders by default; the real-order gate is
> closed (NO-GO) and requires explicit evidence thresholds and human
> authorization. The repository is public:
> https://github.com/hakansazci01/hsc-borsa-analiz

## Başvurudan sonra bende gerekenler
- SignPath proje/aktivasyon referansı gelirse build betiğine imza adımını eklerim
  (`signtool` veya SignPath PowerShell modülü).
- Sertifika/anahtar asla repoya girmez.

---

## Form alanları için hazır cevaplar (14.12.2026)

Form JavaScript ile yüklendiği için alan adları değişebilir; aşağıdakileri
ilgili alanlara yapıştır:

| Alan | Değer |
|---|---|
| Ad / Soyad | Hakan Çabuk |
| E-posta | hakansazci@gmail.com |
| Proje adı | HSC Borsa Analiz |
| Proje sitesi / GitHub | https://github.com/hakansazci01/hsc-borsa-analiz |
| Kaynak deposu | https://github.com/hakansazci01/hsc-borsa-analiz |
| Lisans | MIT |
| GitHub kullanıcısı | hakansazci01 |
| Derleme sistemi | GitHub Actions (Windows, PyInstaller) |
| İmzalanacak ürün | `dist_windows/HSC_Borsa_Analiz.exe` |
| Daha önce kod imzalama | Hayır |
| Kime yönelik | Bireysel yatırımcılar ve algoritmik işlem geliştiricileri |

**Proje açıklaması (EN, yapıştır):**
> HSC Borsa Analiz is an open-source, paper-only market analysis terminal for
> Borsa İstanbul and crypto markets, written in Python and packaged for
> Windows with PyInstaller. It provides technical analysis, portfolio
> tracking and risk management, and it never places real orders by default:
> the real-order gate is closed (NO-GO) and requires measured evidence
> thresholds plus explicit human authorization.

**Neden imza gerekiyor (EN, yapıştır):**
> Users download and run a Windows executable. A trusted signature lets them
> verify that the binary really comes from this public repository and reduces
> SmartScreen "unknown publisher" warnings. We do not have a commercial
> certificate budget for this open-source project.

**Ne imzalanacak (EN):**
> Windows x64 executable (PyInstaller one-file) for desktop use on Windows 10/11.

**Ek bilgi (EN):**
> The application is privacy-first: user data stays on the device, and no
> telemetry is collected. Real trading is disabled by default (paper mode).

---

## Canlı formdaki alanlar için değerler (14.12.2026 ekran görüntüsünden)

| Alan | Yazılacak |
|---|---|
| İndirme/proje sayfası (üstteki alan) | `https://github.com/hakansazci01/hsc-borsa-analiz/releases` |
| Privacy Policy URL | `https://hakansazci01.github.io/hsc-borsa-analiz/privacy_en.html` |
| Wikipedia URL | boş bırak |
| Tagline | `Paper-only market analysis and risk cockpit for Borsa İstanbul and crypto.` |
| Category | Açılır listede en yakını: **Finance / Trading / Cryptocurrency** (varsa "Other" yerine bunlar) |
| Description | Aşağıdaki paragraf |
| Reputation | Aşağıdaki üç satır |

**Description (yapıştır):**
> HSC Borsa Analiz is an open-source, paper-only market analysis terminal for
> Borsa İstanbul and crypto markets, written in Python and packaged for Windows
> with PyInstaller. It provides technical analysis, portfolio tracking and risk
> management, and it never places real orders by default: the real-order gate is
> closed (NO-GO) and requires measured evidence thresholds plus explicit human
> authorization. User data stays on the device; no telemetry is collected.

**Reputation (yapıştır):**
> Public source repository: https://github.com/hakansazci01/hsc-borsa-analiz
> Releases (signed Android APK/AAB): https://github.com/hakansazci01/hsc-borsa-analiz/releases/tag/v1.0.1
> Documentation (TR/EN): https://github.com/hakansazci01/hsc-borsa-analiz/blob/main/docs/README_EN.md

Not: Formdaki sayfa "SignPath Foundation kullanıldığını" anmalıdır. README'ye bu
bölüm eklendi (yerel commit); GitHub'da görünmesi için push gerekiyor.



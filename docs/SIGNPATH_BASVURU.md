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

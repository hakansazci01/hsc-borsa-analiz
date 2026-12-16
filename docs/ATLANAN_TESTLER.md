# Atlanan testler (7) ve nedenleri

Kaynak: `pytest ... -q -rs` çıktısı (2026-12-16). Hepsi ortam/ platform koşullu; hiçbiri gizli bir hata için atlanmıyor.

| # | Test | Neden | Nasıl çalışır |
|---|---|---|---|
| 1 | `tests/test_real_disconnect.py:45` | Canlı backend testi | `HSC_REAL_DISCONNECT=1` ortam değişkeni ile |
| 2 | `tests/test_real_integration.py:26` | Gerçek servis testi | `HSC_REAL_INTEGRATION=1` |
| 3 | `tests/test_real_integration.py:55` | Gerçek servis testi | `HSC_REAL_INTEGRATION=1` |
| 4 | `tests/test_real_integration.py:95` | Gerçek servis testi | `HSC_REAL_INTEGRATION=1` |
| 5 | `tests/test_real_integration.py:137` | Gerçek servis testi | `HSC_REAL_INTEGRATION=1` |
| 6 | `tests/test_p0_18_sifreli_yedek.py:156` | Windows'ta POSIX izin biti yok | Linux/POSIX ortamda otomatik |
| 7 | `tests/test_p0_68b_sir_izinleri.py:105` | Windows'ta chmod atlanır | Linux/POSIX ortamda otomatik |

Gerçek servis testleri bilinçli olarak opt-in: canlı süreçlere bağlanırlar ve normal pakette koşmamaları gürültüyü önler. Windows'ta POSIX izin testleri atlanır; `test_p0_68b_sir_izinleri.py:115` Windows davranışını ayrıca doğrular. Atlanan test sayısı 6'dan 7'ye `a2fc195` (14:56) ile eklenen `tests/test_p0_68b_sir_izinleri.py` içindeki Windows chmod testiyle çıktı; gerekçesi `2294115` belgesinde yazılı. Sonraki testlerde ek skip yok (güncel toplam 7).

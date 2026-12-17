# Atlanan testler (2026-12-17 kapanış)

## Bu turda çözülen izin atlamaları (C / Madde 13)

| Dosya:satır (önce) | Neden atlanıyordu | Şimdi |
|---|---|---|
| `tests/test_p0_68b_sir_izinleri.py:105` | `skipif(os.name == "nt")` — `chmod` Windows'ta izin vermez; `sikilastir` sessizce atlanıyordu | Kaldırıldı. `ui/dosya_izni.py` Windows'ta `icacls` ile ACL sıkılaştırır (kalıtım kaldırılır, yalnız kullanıcı + SYSTEM). Test Windows'ta `izin_dar_mi` + `icacls` çıktısını doğrular. |
| `tests/test_p0_68b_sir_izinleri.py:115` | Yukarıdaki Windows davranışını ("sessizce atlanır") doğrulayan eski test | Yeni anlamlı `test_izinler_sikilastirilir` ile birleştirildi; "atlandi" davranışı kaldırıldı. |
| `tests/test_p0_18_sifreli_yedek.py:156` | `skipif(os.name == "nt")` — geri yüklenen sırlarda POSIX 0600 kontrolü | Kaldırıldı. `_atomik_yaz` (0600) artık her platformda `dosya_izni.sikilastir` çağırır; test Windows'ta ACL, POSIX'te 0600 doğrular. |

Davranış değişikliği: Windows'ta sır dosyası izinleri artık atlanmaz; gerçek ACL sıkılaştırması yapılır.
Doğrulama: `tests/test_p0_68b_sir_izinleri.py` + `tests/test_p0_18_sifreli_yedek.py` → 24 passed, 0 skipped.

## Duruma/ortama bağlı bilinçli atlamalar

- `tests/test_real_disconnect.py:17` — canlı backend ister; `HSC_REAL_DISCONNECT=1` yoksa atlanır.
- `tests/test_real_integration.py:16` — gerçek servis (Postgres/Redis) ister; `HSC_REAL_INTEGRATION=1` yoksa atlanır.
- `tests/test_exe_embedding.py` ve `tests/test_final_integrity.py` — tam suite komutunda bilinçli `--ignore` ile hariç tutulur (EXE gömme / paket bütünlüğü, yavaş ve ortama bağlı).
- `tests/test_p0_73_python_launcher.py` — Windows venv launcher davranışını sınar; POSIX'te atlanır (Windows'ta çalışır).

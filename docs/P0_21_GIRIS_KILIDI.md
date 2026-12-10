# P0-21 — GİRİŞ DENEME KİLİDİ (envanter + politika)

Repo: `C:\Users\hakan\OneDrive\Desktop\al sat boto`, dal `p0-edge-gate`, commit YOK.
Taban: 445 passed / 1 skipped (P0-20 sonrası).

## 1) Gerçek giriş yolları (dosya:satır)

| Yüzey | Kanıt | Parolayı doğrulayan yer | P0-21 kapsamı |
|-------|-------|-------------------------|----------------|
| Streamlit panel giriş formu | `streamlit_app.py:190-209` (form), `:206` `auth.login(username, password)` | `ui/auth.py:95-121` (PBKDF2, `:117` `compare_digest`) | ✅ kilit `auth.login` içinde |
| Mobil oturum | `ui/mobile_session.py:109` `auth.login(...)` | aynı yer | ✅ aynı kilit |
| FastAPI `/auth/login` | `backend/app/main.py:838` → `mobile_auth_service.login` | `backend/app/services/install_bridge.py:217` `ui.auth.login` | ✅ `ui.auth.login` üzerinden; ayrıca DB kilidi `install_bridge.py:205-223` (kendi `_is_locked`) |
| FastAPI `/mobile_auth/login` | `backend/app/main.py:1727` | aynı servis | ✅ aynı |
| Yedek parolası (merge/panel) | `ui/backup_recovery.py` `create_backup(password=)`, `restore_test(password=)` | AES-GCM zarf çözümü (`ui/backup_crypto.py`) | ❌ kilit YOK — parola denemesi sayılmaz (açık madde) |
| Şifre kasası | `ui/sifre_kasasi.py:79` `compare_digest` | anahtar bütünlüğü | ❌ giriş yüzeyi değil |

Not: FastAPI hizmeti **önce kendi DB kilidine** bakar (`install_bridge.py:213`), kilitliyse
`ui.auth.login` hiç çağrılmaz; yani o denemeler P0-21 sayacına yazılmaz, DB sayacına yazılır.

## 2) Politika (`ui/giris_kilidi.py`)

| Öğe | Değer | Kanıt |
|-----|-------|-------|
| Kullanıcı eşikleri | 5 → 60 sn, 10 → 300 sn, 20 → 900 sn | `ui/giris_kilidi.py:43`, `:65` |
| Süreç geneli | 30 başarısız → 300 sn (tüm kullanıcılar) | `:45`, `:196-201` (`:198` sayaç) |
| Kilitliyken doğru parola | RED (kontrol parola karşılaştırmasından önce) | `ui/auth.py:105-107` |
| Sayaç kalıcılığı | `users/giris_kilidi.json`, atomik yazım | `:39`, `:99-110` |
| Dosyada sır | YOK: yalnız kullanıcı adı, sayaç, zaman | `:104-110` (alanlar), test `test_durum_dosyasinda_parola_yok` |
| Bozuk/okunamaz durum | fail-closed (`kilit_durumu_okunamadi`) | `:132-141` |
| Denetim | `LOGIN_GUARD_DECISION` (kod + sayaç), parola YOK | `:112-130` |
| Zaman enjeksiyonu | `simdi=` her fonksiyonda | `:57-63` |

## 3) Değişen dosyalar
- `ui/giris_kilidi.py` (yeni, 236 satır; `:43` politika, `:79` `_oku`, `:99` `_yaz`,
  `:112` `_denetim`, `:132` `durum`, `:154` `kontrol`, `:182` `basarisiz`, `:213` `basarili`)
- `ui/auth.py:95-121` — `login` kilitten geçer (`:103-107`), başarısızda sayaç artar (`:112`, `:118`), başarılıda sıfırlanır (`:120`)
- `tests/conftest.py:369` — kilit durumu sandbox'a yönlendirilir
- `tests/test_p0_21_giris_kilidi.py` (14 test)
- `docs/P0_21_GIRIS_KILIDI.md` (bu belge)

## 4) Test sonucu
- Yeni dosya: **14 passed**
- Tam regresyon (+`test_kimlik_yonetimi`, `test_mobile_session`): **469 passed, 1 skipped, 0 failed**

## 5) Açık maddeler
1. Yedek parolası denemeleri (`restore_test`) sayılmıyor. Ayrı bir sayaç anahtarı
   (`__yedek__`) ile eklenebilir; P0-18 testlerinin akışını değiştirir, karar bekliyor.
2. FastAPI'nin kendi DB kilidi (`install_bridge.py:205`) ile P0-21 sayacı iki ayrı yerde.
   Tek kaynağa indirmek ayrı bir iş.
3. Kilit durumu dosyası `users/` altında; yedek şifreli paketine (`secrets.enc`) dahil
   değil, sır olmadığı için bilinçli.

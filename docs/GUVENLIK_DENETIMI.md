# Güvenlik öz denetimi — 2026-12-17

Kaynak: `python scripts/guvenlik_denetimi.py --rapor` (salt okunur; sır değeri okunmaz/yazılmaz).

- Genel durum: **KRİTİK BULGU**
- Kritik bulgu: 1
- Düz metin sır taraması: 50 bulgu

| Kontrol | Durum | Not |
|---|---|---|
| allow_real_orders | ok | false — gerçek emir kapalı |
| mobile_actions | ok | hepsi kapalı |
| KILL_SWITCH | ok | yok |
| aktif_parametreler | ok | yok |
| admin_master.key | uyari | yerinde; OneDrive klasöründe (bulut senkronu riski) |
| duz_metin_sir_taramasi | hata | 385 bulgu |

## Sır taraması bulguları (değer yok, yalnız yol:satır:tür)

- `.github\workflows\ci.yml:328` — parola_atama
- `app\ios\Runner.xcodeproj\project.pbxproj:204` — yuksek_entropi
- `app\ios\Runner.xcodeproj\project.pbxproj:633` — yuksek_entropi
- `backend\tests\test_security.py:23` — parola_atama
- `backend\tests\test_security.py:29` — parola_atama
- `docs\GERCEK_PARA_YOL_HARITASI.md:207` — api_key
- `docs\GERCEK_PARA_YOL_HARITASI.md:208` — api_key
- `firecrawl-main\firecrawl-main\README.md:84` — api_key
- `firecrawl-main\firecrawl-main\README.md:96` — api_key
- `firecrawl-main\firecrawl-main\README.md:140` — api_key
- `firecrawl-main\firecrawl-main\README.md:152` — api_key
- `firecrawl-main\firecrawl-main\README.md:193` — api_key
- `firecrawl-main\firecrawl-main\README.md:209` — api_key
- `firecrawl-main\firecrawl-main\README.md:282` — api_key
- `firecrawl-main\firecrawl-main\README.md:335` — api_key
- `firecrawl-main\firecrawl-main\README.md:348` — api_key
- `firecrawl-main\firecrawl-main\README.md:411` — api_key
- `firecrawl-main\firecrawl-main\README.md:440` — api_key
- `firecrawl-main\firecrawl-main\apps\api\src\__tests__\routes\auth-retry-after.routes.test.ts:78` — bearer
- `firecrawl-main\firecrawl-main\apps\api\src\__tests__\routes\auth-retry-after.routes.test.ts:94` — bearer
- `firecrawl-main\firecrawl-main\apps\api\src\__tests__\snips\v2\agent-auth-discovery.test.ts:8` — bearer
- `firecrawl-main\firecrawl-main\apps\api\src\__tests__\snips\v2\idmux.test.ts:42` — api_key
- `firecrawl-main\firecrawl-main\apps\api\src\__tests__\snips\v2\parse-formats.test.ts:166` — bearer
- `firecrawl-main\firecrawl-main\apps\api\src\__tests__\snips\v2\parse.test.ts:27` — yuksek_entropi
- `firecrawl-main\firecrawl-main\apps\api\src\__tests__\snips\v2\safe-mode.test.ts:232` — bearer
- `firecrawl-main\firecrawl-main\apps\api\src\__tests__\snips\v2\safe-mode.test.ts:377` — bearer
- `firecrawl-main\firecrawl-main\apps\api\src\__tests__\snips\v2\scrape-skip-tls.test.ts:12` — private_key
- `firecrawl-main\firecrawl-main\apps\api\src\lib\model-prices.ts:1691` — yuksek_entropi
- `firecrawl-main\firecrawl-main\apps\api\src\lib\model-prices.ts:1823` — yuksek_entropi
- `firecrawl-main\firecrawl-main\apps\api\src\lib\model-prices.ts:1836` — yuksek_entropi
- `firecrawl-main\firecrawl-main\apps\api\src\lib\model-prices.ts:3080` — yuksek_entropi
- `firecrawl-main\firecrawl-main\apps\api\src\lib\model-prices.ts:3363` — yuksek_entropi
- `firecrawl-main\firecrawl-main\apps\api\src\lib\model-prices.ts:4139` — yuksek_entropi
- `firecrawl-main\firecrawl-main\apps\api\src\lib\model-prices.ts:4174` — yuksek_entropi
- `firecrawl-main\firecrawl-main\apps\api\src\lib\model-prices.ts:4267` — yuksek_entropi
- `firecrawl-main\firecrawl-main\apps\api\src\lib\model-prices.ts:4318` — yuksek_entropi
- `firecrawl-main\firecrawl-main\apps\api\src\lib\model-prices.ts:4502` — yuksek_entropi
- `firecrawl-main\firecrawl-main\apps\api\src\lib\model-prices.ts:6236` — yuksek_entropi
- `firecrawl-main\firecrawl-main\apps\api\src\lib\model-prices.ts:6481` — yuksek_entropi
- `firecrawl-main\firecrawl-main\apps\api\src\lib\model-prices.ts:6531` — yuksek_entropi
- `firecrawl-main\firecrawl-main\apps\api\src\lib\model-prices.ts:6639` — yuksek_entropi
- `firecrawl-main\firecrawl-main\apps\api\src\lib\model-prices.ts:6649` — yuksek_entropi
- `firecrawl-main\firecrawl-main\apps\api\src\lib\model-prices.ts:6867` — yuksek_entropi
- `firecrawl-main\firecrawl-main\apps\api\src\lib\model-prices.ts:6880` — yuksek_entropi
- `firecrawl-main\firecrawl-main\apps\api\src\lib\model-prices.ts:6893` — yuksek_entropi
- `firecrawl-main\firecrawl-main\apps\api\src\lib\model-prices.ts:6907` — yuksek_entropi
- `firecrawl-main\firecrawl-main\apps\api\src\lib\model-prices.ts:6920` — yuksek_entropi
- `firecrawl-main\firecrawl-main\apps\api\src\lib\model-prices.ts:6933` — yuksek_entropi
- `firecrawl-main\firecrawl-main\apps\api\src\lib\model-prices.ts:6946` — yuksek_entropi
- `firecrawl-main\firecrawl-main\apps\api\src\lib\model-prices.ts:6959` — yuksek_entropi

Not: Bu denetim gerçek emir değiştirmez; `allow_real_orders: false` korunur.

## "Dikkat" maddeleri — öncelik sırası (2026-12-17 incelemesi)

1. **Düz metin sır taraması (385 bulgu, yalnız yol:satır:tür):** çoğu test/doküman/örnek
   metinlerdeki parola örnekleri ve yüksek entropili dizeler (ör. `.github/workflows/ci.yml`,
   `backend/tests/test_security.py`, `firecrawl-main/...README.md`). Gerçek sır değeri
   rapora yazılmadı. Öneri: test/örnek dosyalarını istisna listesine ekleyip kalanları gözden geçirin.
2. **`keys/admin_master.key` OneDrive klasöründe:** bulut senkronu şifreli kasayı ve anahtarı
   birlikte kopyalayabilir. Hakan'ın kararı bekleniyor; bu turda taşınmadı.
3. **Sır dosyası izinleri (POSIX 0600) testleri:** Windows'ta atlanıyor (`test_p0_68b_sir_izinleri.py:105`,
   `test_p0_18_sifreli_yedek.py:156`); Linux'ta otomatik koşar. Windows'ta ayrı doğrulama mevcut.
4. **KILL_SWITCH / aktif_parametreler:** bu turda yok; oluşturulmadı/silinmedi.
5. **A.2b yedek arşivi yeniden paketleme:** kod yok, bekliyor (Kuyruk 18).

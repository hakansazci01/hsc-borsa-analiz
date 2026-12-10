# P0-22 — EMİR / API GECİKME ÖLÇÜMÜ (envanter + politika)

Repo: `C:\Users\hakan\OneDrive\Desktop\al sat boto`, dal `p0-edge-gate`, commit YOK.
Taban: 469 passed / 1 skipped (P0-21 sonrası). Süreler ÇAĞIRANDAN gelen gerçek
saat farkıdır; uydurma süre üretilmez.

## 1) Gerçek çağrı noktaları (dosya:satır)

| # | Nokta | Kanıt | Ne kapsıyor | Ölçülüyor mu |
|---|-------|-------|-------------|--------------|
| 1 | Binance TR HTTP | `ui/binance_tr_bot.py:163` `_request` | emir, iptal, bakiye, mum, sorgu — TR'nin tek ağ noktası | ✅ `tr_api:<path>` |
| 2 | TR adaptör okuma | `borsa_bot/exchanges/binance_tr.py:202` `_request` (sarmalayıcı `:43`) | klines/account doğrudan okumaları | ✅ `tr_adapter:<path>` |
| 3 | Emir yolu (tam) | `ui/order_gateway.py:907` `send_payload` → `_defterli_gonder` (`:800`) → `emir_defteri.gonder` → `request_fn` | guard + niyet defteri + ağ; Bybit emri de buradan | ✅ `emir:<strateji>:<path>` |
| 4 | Bybit HTTP | `borsa_bot/exchanges/bybit.py:212` `_request` | Bybit okuma/yazma | ❌ dosya kirli — dokunulmadı; emirler #3 ile toplam süre olarak ölçülür |
| 5 | FastAPI istemci | `backend/app/core/price_crosscheck.py:18` | çapraz fiyat okuması | ✅ `fapi:price_crosscheck` |

`ui/order_gateway.py` içinde ayrıca `cancel` (`:883`), `read_query`, `submit`
(`:517`) yolları vardır; hepsi #1 ve/veya #3 üzerinden ağa çıkar, yani ayrı
sarmalayıcı gerekmez.

## 2) Ölçüm modülü (`ui/gecikme.py`, 300 satır)

| Öğe | Kanıt |
|-----|-------|
| Kayıt dosyası (sınırlı ring) | `:37` `DOSYA`, `:40` `MAKS_KAYIT = 200` |
| Eşik ayarı | `:42` `latency_slow_ms`, `:43` varsayılan 1500 ms, `:60`/`:84` okuyucular |
| Kayıt | `:132` `kaydet(uc, sure_ms, sonuc, simdi=, esik=)`; sonuç: `basarili/hata/zaman_asimi` |
| Sınırlı yazım | `:99` `_ekle` (eski satırlar atılır, atomik replace) |
| Eşik aşımı uyarısı | `:114` `_uyari` → log + `ui.audit_log` `LATENCY_SLOW` |
| Okuma / p95 | `:151` `kayitlar`, `:165` `_yuzdelik` (nearest-rank), `:174` `ozet` |
| Panel verisi | `:196` `status()` — eşik, uç özeti (adet/ortalama/p95/max/hata/zaman aşımı), en yavaş uç, son 5 |
| Ölçüm bağlamı | `:208` `Olcum`, `:235` `olc(uc, saat=, simdi=)`, `:252` `olc_cagri`, `:273` `olculu` |
| Sonuç sınıflandırma | `:260` `ikili_sonuc` — `(ok, veri)`; metinde `timeout/timed out` → `zaman_asimi` |

Saat enjeksiyonu: `olc(..., saat=)` süreyi ölçer (varsayılan `time.perf_counter`),
`kaydet(..., simdi=)` zaman damgasını yazar. Testlerde gerçek bekleme yok.

Kayıt alanları: `surum, at, uc, ms, sonuc`. Parola/anahtar/adet/fiyat YOK.

## 3) Değişen dosyalar
- `ui/gecikme.py` (yeni)
- `ui/binance_tr_bot.py:163` — `@gecikme.olculu("tr_api", sonuc_fn=gecikme.ikili_sonuc)`
- `borsa_bot/exchanges/binance_tr.py:43` sarmalayıcı, `:202` `@_gecikme_olc("tr_adapter")`
- `ui/order_gateway.py:907` — `with _gecikme.olc(f"emir:{strategy}:{path}")`
- `backend/app/core/price_crosscheck.py:18` — `with gecikme.olc("fapi:price_crosscheck")`
- `config.yaml:62` `latency_slow_ms: 1500`
- `tests/conftest.py:371` — `ui.gecikme.DOSYA` sandbox'a
- `tests/test_p0_22_gecikme.py` (14 test)

## 4) Test sonucu
- Yeni dosya: **14 passed**
- Tam regresyon (+ `test_kimlik_yonetimi`, `test_mobile_session`): **483 passed, 1 skipped, 0 failed**

## 5) Açık maddeler
1. Bybit `_request` ölçülmüyor (dosya kirli). Temizlenince aynı sarmalayıcı eklenebilir;
   o zamana kadar Bybit süresi yalnız `emir:<strateji>:<path>` toplamında görünür.
2. Panel görünümü hazır (`status()`), sayfaya bağlanmadı — bu turda istenmedi.
3. `MAKS_KAYIT=200` sabit. Config'e taşınması gerekirse ayrı iş.

# P0-19 — SİNYAL ZİNCİRİ ENVANTERİ (kanıt: `dosya:satır`)

Bu belge **gerçek kodla** çıkarıldı; çağrılmayan adım sözleşmeye yazılmadı.
Satır numaraları P0-19 değişikliklerinden **sonraki** hâli gösterir.
Repo: `C:\Users\hakan\OneDrive\Desktop\al sat boto`, dal: `p0-edge-gate`.

## 1. Adım adım zincir

| # | Adım | Fonksiyon (kanıt) | Girdi | Çıktı |
|---|------|-------------------|-------|-------|
| 1 | Gösterge/sınıflandırma (ham) | `borsa_bot/signals.py:254` `generate_signal()` | OHLCV DataFrame + cfg | `dict` (`signal`, `score`, `last_close`…) |
| 2 | **Üretici (tipli uç)** | `borsa_bot/signals.py:197` `sinyal_olustur()` | ham dict + symbol/qty/price/strategy | `Sinyal` (doğrulanmış) |
| 3 | **Portföy kapısı** | `borsa_bot/portfolio.py:47` `niyet_kontrol()` | `Sinyal`, `max_positions` | `{ok, reason_code, alan, sinyal}` |
| 3b | Pozisyon limiti (eski çağrı) | `borsa_bot/portfolio.py:37` `can_open()` | `str` **veya** `Sinyal` | `bool` |
| 4 | **Risk/boyut kapısı** | `borsa_bot/risk.py:61` `boyutlandir()` → gövde `borsa_bot/risk.py:86` `_boyutlandir()` | `Sinyal`, capital, risk_pct, stop, mevcut_qty | `Sinyal` (qty yeniden hesaplanmış) |
| 4b | Boyut formülü | `borsa_bot/risk.py:12` `position_size()` | capital, risk_pct, entry, stop | `float` adet |
| 5 | **Borsa yükü** | `borsa_bot/exchanges/binance_tr.py:465` `sinyal_yuku()` | `Sinyal` | Binance TR yükü (`symbol`, `side` 0/1, `type`, `quantity`, `price`) |
| 5b | **Gönderim (adapter)** | `borsa_bot/exchanges/binance_tr.py:472` `submit_signal()` | `Sinyal` + filters | `OrderResult` |
| 6 | **Tek emir kapısı** | `ui/order_gateway.py:834` `send_payload()` → `ui/order_gateway.py:297` `guard_order()` | yük + strateji/sembol | `(ok, data)` / `(ok, reason, detail)` |
| 6b | Sinyalden gönderim | `ui/order_gateway.py:517` `submit(..., sinyal=)` | `Sinyal` | `dict` (`ok`, `reason_code`, `alan`) |
| 7 | Denetim kaydı | `ui/order_gateway.py:178` `_audit()` → `ui/audit_log.append` | kod/alan/kaynak | append-only jsonl |

## 2. Sözleşme (tek modül)

`ui/sinyal_sozlesmesi.py`

| Öğe | Kanıt |
|-----|-------|
| Şema sürümü `hsc.signal/1` (bilinmeyen sürüm fail-closed) | `ui/sinyal_sozlesmesi.py:47`, kontrol `:257` |
| Zorunlu alan listesi | `ui/sinyal_sozlesmesi.py:51` |
| Sabit ret kodları (sıralı) | `ui/sinyal_sozlesmesi.py:56` |
| Alan → ret kodu tablosu | `ui/sinyal_sozlesmesi.py:74` |
| Tek ondalık sınırı (8 hane, sessiz kırpma yok) | `ui/sinyal_sozlesmesi.py:88`, `:212` |
| Veri tazeliği sınırı 120 sn / gelecek toleransı 30 sn | `ui/sinyal_sozlesmesi.py:92`, `:94`; kontrol `:279-293` |
| `Sinyal` (frozen dataclass) + `emir_niyetine()` | `ui/sinyal_sozlesmesi.py:161`, `:185` |
| Doğrulama (istisnasız) / (istisnalı) | `ui/sinyal_sozlesmesi.py:235`, `:248` |
| Eski sözlük uyarlaması (tek nokta, varsayılan uydurmaz) | `ui/sinyal_sozlesmesi.py:313` |
| Borsa yükü üretimi | `ui/sinyal_sozlesmesi.py:352` |
| Ret → log + denetim günlüğü | `ui/sinyal_sozlesmesi.py:370` |
| Panel görünümü (`status()`) | `ui/sinyal_sozlesmesi.py:411` |

## 3. Tüketicilerin fail-closed davranışı

- `Portfolio.niyet_kontrol`: doğrulanmamış sinyali kabul etmez; ret `denetime_yaz` ile
  kaydedilir (`borsa_bot/portfolio.py:62`, `:69`).
- `risk.boyutlandir`: sarmalayıcı istisnayı denetime yazar ve yeniden fırlatır
  (`borsa_bot/risk.py:80`) — emir üretilmez.
- `BinanceTRExchange.submit_signal`: doğrulama başarısızsa `OrderResult(success=False)`,
  ağa çıkmaz (`borsa_bot/exchanges/binance_tr.py:484-490`).
- `order_gateway.submit(sinyal=)`: ağa çıkmadan `reason_code` + `alan` döner,
  `_audit` yazar (`ui/order_gateway.py:553`).

## 4. Gerçek (üretim) emir yolu — sözleşme dışında kalan kısım

Panel/canlı yol bugün tipli `Sinyal` taşımıyor:

- `ui/core.py:190` ve `borsa_bot/scanner.py:31` yalnız `generate_signal()` (ham dict) çağırır.
- Emir yolu doğrudan `send_payload` üzerinden işler:
  `ui/tr_scalper.py:461`, `ui/tr_scalper.py:800`, `ui/binance_tr_bot.py:445`,
  `ui/oco.py:344`, `ui/oco.py:501`.
- `borsa_bot/signals.sinyal_olustur`, `Portfolio.niyet_kontrol`, `risk.boyutlandir`,
  `BinanceTRExchange.submit_signal` için **üretim çağıranı yok** (yalnız testler).

Sonuç: sözleşme, tipli girişi olan çağıranlar için zorunlu; panel orkestrasyonunun
`ui/tr_scalper` → `sinyal_olustur` hattına bağlanması **P0-19 dışı açık madde**
(bu belge uydurma adım eklemez).

## 5. Bilinen sınırlar

- `ui/bot_audit.py` bir AST tarayıcısıdır; karar kaydı yazmaz. Karar günlüğü
  `ui/audit_log`tur ve `denetime_yaz` onu kullanır (`ui/sinyal_sozlesmesi.py:370`).
  Günlük hedefi mutlak yol değilse (canlı `users/`) dosya açılmaz; canlıda dosya
  kaydını emir kapısındaki `_audit` yazar.
- `reason` (gerekçe) bugün üretici tarafından boş bırakılabilir; zorunlu alan
  değildir (tipi ve uzunluğu denetlenir).

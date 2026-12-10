# P0-20 — ÜRETİM HATTI BAĞLANTISI (ilerleme + envanter)

Repo: `C:\Users\hakan\OneDrive\Desktop\al sat boto`, dal `p0-edge-gate`, commit YOK.
Kanıtlar P0-20 değişikliklerinden **önceki** hâli gösterir (taban: `419 passed / 1 skipped`).

## 1) Mevcut üretim akışı (dosya:satır)

### A. `ui/tr_scalper.py`
| Yer | Ne yapıyor | Sözleşmede karşılığı | Eksik |
|-----|-----------|----------------------|-------|
| `ui/tr_scalper.py:407` `_order()` | paneli/motoru besleyen tek alım-satım yolu; `side` 0/1, step'e yuvarlanmış `qty`, `price_limit`, `post_only` | `symbol`, `side`, `qty`, `price` | `strategy` sabit ("tr_scalper"), `ts` yok, `reason` yok (çağırandan gelmiyor), `confidence` YOK (bu yolda skor yok — uydurulmaz) |
| `ui/tr_scalper.py:461` | `order_gateway.send_payload(...)` — doğrudan ağ | — | sözleşme doğrulaması yok |
| `ui/tr_scalper.py:781` `sell()` | pozisyon kapatma/azaltma; `reason`, `partial`, `price_limit` | `symbol`, `side=SELL`, `qty`, `price`, `reason` | `strategy`, `ts` yok |
| `ui/tr_scalper.py:800` | `order_gateway.send_payload(...)` | — | sözleşme doğrulaması yok |

### B. `ui/binance_tr_bot.py`
| Yer | Ne yapıyor | Sözleşmede karşılığı | Eksik |
|-----|-----------|----------------------|-------|
| `ui/binance_tr_bot.py:408` `execute()` | panelden manuel emir; `username`, `symbol`, `side`, `qty`, `price` (limit), `phrase`, `session_armed` | `symbol`, `side`, `qty`, `price` | `strategy` sabit ("manual_panel"), `ts` yok, `reason` yok, `confidence` yok |
| `ui/binance_tr_bot.py:445` | `order_gateway.send_payload(...)` | — | sözleşme doğrulaması yok |

### C. `ui/oco.py`
| Yer | Ne yapıyor | Sözleşmede karşılığı | Eksik |
|-----|-----------|----------------------|-------|
| `ui/oco.py:297` `bracket_kur()` | giriş sonrası stop+hedef; `_ss.dogrula` (kendi doğrulaması), `deger` = giris/stop/hedef/qty | `symbol`, `side=SELL`, `qty`, `price=hedef` | `strategy` sabit, `ts` yok; stop ayrı alan (sözleşmede karşılığı `meta`) |
| `ui/oco.py:344` | `gw.send_payload(... path=OCO_PATH, kapatma=True, koruma=True)` | — | sinyal sözleşmesi doğrulaması yok |
| `ui/oco.py:497` `_yerel_kapat()` | stop tetiklendi → piyasa SELL | `symbol`, `side=SELL`, `qty`, `price` (None olabilir) | `strategy`, `ts` yok |

`oco` OCO gövdesi (`price`+`stopPrice`+`stopLimitPrice`) sözleşmede YOK; sözleşme
genişletilmedi, bacak bilgisi `meta` içinde taşınır (alan listesi P0-19'da sabitlendi).

## 2) Sözleşme genişletmeleri (gerekçeli)
1. `borsa_bot/signals.py` `sinyal_olustur(ham=None, ...)`: skor/sınıf olmayan üretim
   yolları (manuel panel, kapatma) için. `confidence=None` — uydurulmaz.
2. `ui/sinyal_sozlesmesi.py` `maks_yas_sec()/tazelik_ayari()`: config
   `signal_max_age_sec`; yok → 120, geçersiz → 0.0 (fail-closed: her sinyal bayat).
3. `ui/sinyal_sozlesmesi.py` `uretim_hatti()`: sözleşme → portföy (`niyet_kontrol`) →
   risk (`boyutlandir(qty_korunur=True)`) tek çağrıda; ret ağa çıkmadan + denetim.
4. `borsa_bot/risk.py` `boyutlandir(..., qty_korunur=True)`: üretim çağıranı adedi
   kendi step/tick/pozisyon kuralıyla hesaplar; hat adedi DEĞİŞTİRMEZ, yalnız doğrular.

## 3) Durum
- [x] Envanter (bu belge)
- [x] Sözleşme + config: `ui/sinyal_sozlesmesi.py:96` (`SINYAL_YAS_ANAHTARI`),
      `:99` `tazelik_ayari()`, `:126` `maks_yas_sec()`, `:329` fail-closed RED,
      `:445` `uretim_hatti()`; `config.yaml:59` `signal_max_age_sec: 120`
- [x] tr_scalper: `ui/tr_scalper.py:446` (`_order`), `:808` (`sell`)
- [x] binance_tr_bot: `ui/binance_tr_bot.py:435` (`execute`)
- [x] oco: `ui/oco.py:351` (`bracket_kur`), `:542` (`_yerel_kapat`)
- [x] `tests/test_p0_20_uretim_hatti.py` (26 test)
- [x] tam regresyon: **445 passed, 1 skipped, 0 failed** (96 sn)

## 4) Davranış notları (bilinçli)
- Gövde biçimi artık sözleşmeden: `quantity`/`price` sondaki sıfırlar atılmış
  ondalık (`"2"`, `"100"`). Önce: `str(2.0)` → `"2.0"` (yalnız `binance_tr_bot`).
  Binance TR iki biçimi de kabul eder; testler güncellendi.
- Tazelik ayarı BOZUKSA sinyal hiç kabul edilmez (`veri_bayat`). 0 sn sınırı
  "aynı saniyede üretilen" sinyali geçirirdi (Windows `time.time()` çözünürlüğü).
- OCO gövdesi (`stopPrice`/`stopLimitPrice`) sözleşmede YOK; bacak bilgisi
  `meta` ile taşınır, gövde oco tarafından kurulur. Doğrulama yine `uretim_hatti`.
- `boyutlandir(qty_korunur=True)` adedi değiştirmez: `_order`/`sell` adedi
  step/tick/pozisyon kuralıyla zaten hesaplar (davranış değişmedi).

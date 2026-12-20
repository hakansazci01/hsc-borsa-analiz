# Backtest–canlı/paper paritesi (İş 3/8)

## Amaç ve sabit veri
Backtest motoru (`borsa_bot/backtest.py::run_backtest`) ile paper/karar yolunun
(`paper_engine.calistir` + `ui/tr_scalper.py::signal`) aynı mum, parametre,
komisyon ve kayma varsayımıyla **aynı sinyal ve işlem listesini** üretmesi.

- Sabit veri: `results/THYAO_IS_2y_1d_yfinance.csv` — **503 gerçek günlük THYAO
  mumu** (2024-12-18 → 2026-12-18, Open/High/Low/Close/Volume).
  Not: `results/` altında OHLC mum dosyası yoktu (yalnız signals/araştırma
  JSON'ları vardı); mevcut gerçek `.cache/THYAO_IS_2y_1d_yfinance.csv` dosyası
  birebir kopyalandı, veri uydurulmadı.
- Sabit parametre: `kind="pullback", p=(50,)`, `maxhold=30`, `commission_pct=0.001`
  (`quant_lab.FEE`, tek yön), `slippage_pct=0.001`, `spread_pct=0`, başlangıç
  sermayesi 1.000.000 TL, pozisyon %90, tek pozisyon, sinyal barı kapanışı →
  ertesi bar kapanışında dolum (`next_close`).
- Test: `tests/test_is3_backtest_parite.py`; karşılaştırma toleransı yalnız
  kayan nokta için **1e-9** (`rel=0`).

## Tek ortak hesap hattı (kopya kaldırıldı)
| Hesap | Tek kaynak | Kullanan yollar |
|---|---|---|
| Sinyal | `ui.quant_lab.signal_series` / `signal_at` | backtest planı + `tr_scalper.signal` |
| Dolum fiyatı (kayma + makas) | `borsa_bot.backtest.execution_price` | `run_backtest`, `paper_engine.calistir` |
| Komisyon | `borsa_bot.backtest.commission_fee`, `entry_notional`, `exit_proceeds` | `run_backtest`, `paper_engine.calistir`, `tr_scalper.sell/commission_gate` |
| Pozisyon büyüklüğü | `borsa_bot.backtest.position_qty` | backtest + paper kancası |
| Yürütme döngüsü (stop/hedef/sinyal/maxhold) | `borsa_bot.backtest.run_backtest` | backtest yolu + `ui.backtest_parite.paper_yolu` (`paper=` kancası ile `paper_engine.calistir`'e gerçek dolum) |

`ui/backtest_parite.py` iki yolu aynı plan/config ile çalıştırır:
`backtest_yolu` (kancasız) ve `paper_yolu` (aynı motor + `paper_engine` dolum
defteri). `karsilastir` farkı alan + kaynakla raporlar (komisyon, emir
fiyatı/yuvarlama, bar kapanışı/zaman dilimi).

## Karşılaştırma tablosu (sabit veri, deterministik)
| Senaryo | Veri dilimi | İşlem | Kapanış nedenleri | Backtest = Paper | Komisyon (tam) |
|---|---|---|---|---|---|
| Tek işlem | ilk 100 bar | 1 | Son Gün | Evet (fark 0, ≤1e-9) | 1.798,2008 TL |
| Art arda 3 işlem | ilk 250 bar | 3 | Sinyal, MaxHold, Sinyal | Evet (fark 0, ≤1e-9) | 5.511,2848 TL |
| Stop + hedef | 503 bar, %5 stop / %4 hedef | 10 | Sinyal, Take-Profit, Stop-Loss, … | Evet (fark 0, ≤1e-9) | 18.385,2923 TL |
| Komisyonlu | ilk 200 bar | 3 | Sinyal, MaxHold, Son Gün | Evet (fark 0, ≤1e-9) | 5.486,2409 TL |
| Varsayılan tam | 503 bar (ATR stop) | 8 | Sinyal/MaxHold/Stop-Loss/Son Gün | Evet (fark 0, ≤1e-9) | — |

Ek doğrulamalar: paper kasası = backtest `final_equity_exact` (1e-9); paper
dolum komisyon toplamı = backtest `total_commission_exact` (1e-9); komisyon
0'a göre net getiriyi düşürür; `tr_scalper.signal` kararı sabit dilimlerde
backtest sinyaliyle aynı (bar 99 = AL/BUY, bar 102 = SAT/SELL). Parite
bozulduğunda (`entry_price` veya `commission` +1e-6) test kırılır ve kaynak
raporlanır.

## Bulunan farklar ve düzeltmeler
1. **Komisyon:** `paper_engine.calistir` komisyon almıyordu; `tr_scalper.sell`
   ayrı `(entry+px)*qty*fee` formülü kullanıyordu; `commission_gate` ayrı
   çarpıyordu. Düzeltme: tek `commission_fee` / `entry_notional` /
   `exit_proceeds`; paper motoruna isteğe bağlı `commission_pct` eklendi
   (varsayılan 0, eski panel davranışı korunur); alışta maliyet komisyon dahil
   kasadan düşülür, satışta net hasılat eklenir, dolum kaydında komisyon tutulur.
2. **Emir fiyatı (kayma/makas):** paper motoru ham fiyatı uyguluyordu. Düzeltme:
   `execution_price` ortak fonksiyonu; paper `slippage_pct/spread_pct` ile aynı
   alış/satış dolum fiyatını hesaplar.
3. **Yuvarlama:** backtest işlem kaydı fiyatı 4 hane, özet metrikler 2 haneydi;
   paper tam float tutuyordu. Düzeltme: işlem kayıtlarına `price_exact`,
   `commission`; sonuçlara `final_equity_exact`, `total_commission_exact`;
   paper özetine `nakit_exact` eklendi. Parite yalnız tam alanları 1e-9 ile
   karşılaştırır; mevcut yuvarlanmış alanlar geriye uyumluluk için korunur.
4. **Sinyal:** `tr_scalper.signal` koşulu ayrıca hesaplıyordu; `quant_lab.backtest`
   override listesini döngüyle yeniden kuruyordu. Düzeltme: `signal_series` ve
   `signal_at` tek kaynak; `tr_scalper.signal` son bar kararını `signal_at`'ten
   alır; backtest planı `signal_series`'i kullanır.
5. **Bar kapanışı / zaman dilimi:** iki yol da aynı `next_close` günlük bar
   döngüsünü ve aynı tarih indeksini kullanır; paper dolumlarına `bar_time`
   (bar tarihi) yazılır; sinyal barı kapanışında üretilir, dolum ertesi bar
   kapanışındadır.
6. **Net getiri kopyası:** `quant_lab.backtest` içindeki yerel `- 2*FEE` yedek
   formülü kaldırıldı; net getiri tek motorun `net_pnl_pct` alanından gelir.

## Kalan bilinen farklar
- **Borsa mikro yapısı:** canlı `entry_orders` (limit/maker, 20-check gate,
  min notional/adım, gerçek borsa reddi) ve `live_commission()` API'den gelen
  oran backtest'te yoktur; parite karar + fiyat/komisyon modeli düzeyindedir.
- **Kısmi kâr:** `paper_engine.kismi_kapat` (panel otomatik kısmi satış) eski
  davranışla komisyon uygulamaz; parite testi tam kapanış işlemlerini kapsar.
- **Parametre kaynağı:** `quant_lab.FEE` varsayılanı 0.001, `config.yaml`
  komisyonu 0.0015, canlı oran API'den gelir. Parite testi iki yola da aynı
  açık oranı verir; fark hesap değil parametre seçimidir.
- **Veri dosyası:** `results/` altında hazır OHLC dosyası olmadığı için gerçek
  önbellek dosyası `results/THYAO_IS_2y_1d_yfinance.csv` olarak eklendi.
- **`tr_scalper.signal` kapsamı:** canlı karar yalnız son barı verir; test sabit
  dilimlerde son barı `quant_lab.fetch` taklidiyle doğrular; tam işlem listesi
  paritesi aynı `signal_series` üzerinden koşar.

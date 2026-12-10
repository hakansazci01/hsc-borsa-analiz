# SABAH RAPORU — 09.12.2026 (gece otonom çalışma)

> Bu rapor, kullanıcı uyurken yapılan araştırma ve kod değişikliklerinin
> kanıtlı özetidir. **Gerçek emir kapısına dokunulmadı**: `paper_only=True`,
> `allow_real_orders=False`, verdict **NO-GO**. Hiçbir bakiye/skkor uydurulmadı.

## 1) Internet araştırması (Firecrawl)

`websearch` HTTP 402 verdi; Firecrawl ile 3 arama + 3 detaylı sayfa okundu.

| Kaynak | Öne çıkan bulgu |
|---|---|
| [Iron Mind — Safe Autonomous LLM Trading Agent Architecture (2026)](https://iron-mind.ai/blog/autonomous-llm-trading-agent-architecture-2026) | Güvenli ajan **karar ile icrayı tam ayırır**: model pozisyon büyüklüğü geçemez (parametre yok); sayıları deterministik kod üretir. Her saat **stateless** yeni oturum; diskte vardiya-devir notu, pozisyon başına tez/geçersizleştirme, ek defter, kapalı pozisyon arşivi. Broker API "ne var", dosyalar "neden var" kaynağı; uyuşmazlık = HALT. |
| [Algotrader.ch — Agentic Trading 2026](https://algotrader.ch/ai-trading/agentic-trading/) | "Agentic trading" 2026'da **kârlılığı kanıtlanmış değil**. En iyi 10 ajandan biri 548 günde %85 getirmiş ama bunun neredeyse tamamı piyasa yükselişi (beta), hisse seçme becerisi (alfa) değil. Çoğu broker kullanıcı onayı ister, kayıp kullanıcıya aittir. |
| [Quantpedia — Trend & Mean Reversion in Bitcoin (2024)](https://quantpedia.com/revisiting-trend-following-and-mean-reversion-strategies-in-bitcoin/) | Both trend-following (MAX) ve mean-reversion (MIN)策略 2015–2024 verisinde hâlâ çalışıyor; rejime göre değişiyor. Tek bir yönteme bağlı kalmak risksiz değil. |
| [Deflated Sharpe / backtest overfitting](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7350238) | Kripto faktör stratejilerinde raporlanan performansın büyük kısmı full-sample optimizasyon, sürtünmesiz maliyet ve çoklu deneme (multiplicity) artefaktı. DSR + PBO + walk-forward zorunlu. |

**Sonuç:** Ajanların çoğu "AI" olduğu için değil, piyasa yükseldiği için para kazandırıyor. Gerçek üstünlük = **alfa**, ve alfa ancak maliyet sonrası OOS + DSR/PBO ile kanıtlanır. Bizim kapı mimarimiz bu yönde zaten doğruydu.

## 2) Onlardan farkımız / eksiklerimiz

| Boyut | Diğer AI ajanlar | Bizdeki durum | Gece yapılan |
|---|---|---|---|
| Karar/icranın ayrımı | Örnek mimaride model pozisyon boyu geçemez | Merkezi kapı + HMAC token + izin listesi + fail-closed; bot tek başına arm edemez | Değişmedi (korundu) |
| Hafıza/süreklilik | Vardiya-devir dosyası, pozisyon tezi, kapanış arşivi | ledger, karar defteri, otonom yetki kaydı var; **pozisyon başına tez** eksik | Dokümanda not; kodda ledger `reason` alanı mevcut |
| Uyuşmazlık davranışı | Broker vs dosya uyuşmazlığı = HALT | Mutabakat kontrolü + kill-switch var | Korundu |
| Alfa ölçümü | Çoğu total return raporlar, benchmark'siz | Eksikti: OOS net vardı ama BTC tutma karşılaştırması yoktu | ✅ `scripts/strateji_tara.py` artık **BTC buy&hold karşılaştırması** yazıyor |
| Sürekli keşif | Ajanlar LLM ile her vardiya hipotez üretir | Gece hyperopt vardı ama strateji taraması elleydi | ✅ `ui/nightly_strategy_scan.py` + **03:30** scheduler jobu eklendi |
| Çoklu deneme cezası | Genelde loglanmaz | DSR/PBO kapıda var | ✅ 31 deneme sayısı rapora yazılıyor |
| Gece yarısı risk penceresi | Çoğu sistem gün sınırında olay kaçırır | `event_risk` olayı `now.date()`'e sabitliyordu; 23:55'te 00:20 olayı kayboluyordu | ✅ dün/bugün/yarın adaylarından en yakını seçiliyor; yeni test eklendi |
| Strateji kalitesi | Karma (çoğu beta) | Atak modu, negative expectancy | ✅ RSI(2) mean-reversion bulundu ve paper motora bağlandı |

## 3) Yapılan somut işler

1. **Gerçek veri taraması:** Binance public 1h, 1000 bar BTC+ETH, %0,2 tur maliyeti, %70/%30 zaman bölmesi.
   - EMA trend, 24s momentum, Bollinger dip → OOS negatif.
   - RSI(2) dip dönüş → OOS pozitif ve **BTC tutmadan üstün**.
2. **Parametre ızgarası:** 31 deneme; ortak muhafazakâr seçim `RSI<10 / hedef %2 / 8 bar`.
   - BTC OOS **+%18,57** (alfa +%40,39) · ETH OOS **+%15,77** (alfa +%31,27).
3. **Kod entegrasyonu (paper-only):**
   - `ui/rsi2_rev.py`, `ui/olasilik_motor.py` (öncelikli slot + özel çıkış), `ui/nightly_strategy_scan.py`, `ui/autonomous_scheduler.py` (03:30), `scripts/strateji_tara.py`, `sistem_saglik_kontrolu.py`.
   - 5 yeni test; sağlıkta "strateji taraması (ÖNERİ)" satırı.
4. **Kapı parametreleri değişmedi.** Strateji raporları `verdict=ONERI`, `live_allowed=false`.

## 4) Sayısal kanıt

- `users/strategy_research.json` — 31 deneme, benchmark dahil tüm OOS metrikleri.
- Sağlık: **33 OK · 2 UYARI · 0 HATA**
- Tam test: **1922 passed, 6 skipped, 0 failed** (gece yarısı olay takvimi hatası da düzeltildi)
- Uyarılar: kâğıt kümülatif −%313,18 (eski bozuk veri kaydı, geriye dönük silinmedi) ve istatistiksel küçük-coin adayları.

## 5) Sabah kontrol listesi (senin için)

1. `sistem_saglik_kontrolu.py` → "strateji taraması (ÖNERİ)" satırına bak.
2. `users/strategy_research.json` → `rsi2_grid_top5` ve `benchmark_bh_oos_pct`.
3. Panel → **BTC Akıllı Asistan**, **ANA PANEL** (BTC kartı), **Sistem Durumu**.
4. Telegram → `/islem`, `/ozet`, `/kar`, `/pozisyon`, `/btc`, `/eth`.

## 6) Yetki devri (kullanıcı 23:50'de onayladı)

"Her şey senin elinde, takip sende, senin yetkilerinle ilerle" talimatıyla:

- `ui/otonom_kontrol.py` → **`users/otonom_kontrol.json`**: 5 sürecin canlılık/PID durumu, 13 kritik durum dosyasının varlık/boyut/yaşı, merkezi kapı durumu. Saatlik `autonomous_scheduler` turunda otomatik yenilenir.
- Sağlık panelinde **"otonom kontrol envanteri"** satırı (süreç=5, dosya=13).
- Sır içermez: token/chat ID/API anahtarı bu dosyaya yazılmaz (testle sabitlendi).
- Döngü tamamen bende: araştırma → kod → test → dağıtım → izleme → rapor. Kullanıcıdan ek bilgi/aksiyon gerekmiyor.
- **Tek sabit sınır:** kanıt eşikleri geçilmeden gerçek kapıyı açmam. Bu, yetki devrinin değil kanıtın konusudur.

## 7) Hâlâ eksik / sonraki adım

- Pozisyon başına "tez + geçersizleştirme" dosyası (literatürdeki vardiya-devir mimarisi) henüz yok; kâğıt defterde `reason` var ama tez alanı yok.
- 31 deneme → DSR/PBO cezası kapıda uygulanır; OOS örneklemi büyütmek için tarama her gece tekrarlanacak.
- Gerçek kapı ancak kanıt eşikleri (DSR ≥0,95, PBO <0,1, OOS >0, işlem ≥30) geçilirse açılır; **ben açmam**.

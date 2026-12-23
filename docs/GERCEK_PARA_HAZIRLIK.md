# Gerçek Para Hazırlığı (GO Yol Haritası)

> **Durum: NO-GO.** Bu belge, gerçek emir yetkisini AÇMAZ; kriterleri kanıtla
> kapatma sırasını tanımlar. Yetki yalnızca aşağıdaki tüm kanıtlar sağlandığında,
> kullanıcı onayıyla, üç kilit birlikte açılarak verilir.

## Mevcut Durum (2026-12-21)

| Kriter | Mevcut | Hedef | Durum |
|--------|--------|-------|-------|
| DSR | 0.000 | ≥ 0.95 | ❌ |
| PBO | 0.833 | < 0.10 | ❌ |
| OOS net beklenti | -0.036 | > 0 | ❌ |
| İşlem sayısı | 12 | ≥ 30 | ❌ |
| Maks drawdown | %40.9 | ≤ %20 | ❌ |
| Veri taze | TAZE | TAZE | ✅ |
| Regresyon alarmı | 1 | 0 | ❌ |

Ek NO-GO nedenleri: `paper_net_nonpositive` (komisyon+spread+kayma sonrası
paper kâr ≤ 0), `weekly_human_audit` (imzalı haftalık denetim kaydı yok).

## Üç Kilit (hepsi kapalı olmalı; biri bile kapalıysa canlı emir imkânsız)

1. `config.yaml → security.allow_real_orders` (varsayılan `false`)
2. `HSC_ALLOW_REAL_ORDERS` ortam değişkeni (varsayılan tanımsız)
3. `ui/order_gate.edge_status()` → `edge_go=true` (istatistiksel kanıt)

Hiçbir adım bu kilitlerden birini kanıtsız açmaz.

## Kapatma Sırası (önerilen)

### 1) Sinyal/strateji kalitesi (OOS > 0, PBO ↓, DSR ↑)
- Walk-forward ile OOS penceresini genişlet; aynı veride tekrar optimizasyon YAPMA.
- Deneme sayısını kaydeden defter (`users/trial_ledger.jsonl`) artmalı; DSR çoklu-test düzeltmesi kullanır.
- Overfitting'i azalt: parametre sayısını küçült, komşu parametrelerde dayanıklılık (`strategy_robustness.json`) kontrol et.
- Doğrulama: `users/edge_verdict.json` → `dsr`, `pbo`, `oos_expectancy`.

### 2) Risk ve drawdown (≤ %20)
- ATR tabanlı stop, Kelly boyutunu küçült, `users/risk_brakes_state.json` kademelerini doğrula.
- Maks drawdown kaynağını bul: `curl /risk` ve `curl /regressions`.
- Doğrulama: `max_drawdown_pct` ≤ 20.

### 3) Yeterli paper işlem (≥ 30, 2+ rejim)
- Otonom motor paper modda çalışsın; işlem sayısı gerçek işlemlerle birikmeli (uydurma YOK).
- Doğrulama: `trades` ≥ 30 ve `paper_reason_codes` boş.

### 4) Regresyon temizliği
- `curl http://127.0.0.1:8010/regressions` → alarm 0 olmalı.
- NET kötüleşmesi/drawdown alarmı çözülmeden GO yok.

### 5) İnsan denetimi
- Haftalık imzalı denetim kaydı; `human_audit_ok=true` ya da makine denetimi
  (`ui/otonom_yetki.makine_denetimi`) onayı.

## Kontrol Komutları

```powershell
curl http://127.0.0.1:8010/go-gap          # açık hesap tablosu
curl http://127.0.0.1:8010/gate/status     # üç kilit durumu
curl http://127.0.0.1:8010/order/rehearsal?symbol=BTC_TRY&side=BUY&notional_try=100  # gönderimsiz prova
curl http://127.0.0.1:8010/regressions     # regresyon alarmları
```

## Yetki Açma Prosedürü (yalnızca tüm kriterler yeşilken)

1. `go-gap` → `gap_count=0` doğrula.
2. `gate/status` → `edge_go=true` doğrula.
3. Kullanıcı onayı al; tek seferde YALNIZCA bir kilit açılır.
4. İlk canlı deneme: minimum notional, tek emir, manuel gözetim.
5. Kill-switch (`users/KILL_SWITCH`) test edilmiş olmalı.

## Bilinen Sorunlar / Notlar

### Teşhis (2026-12-21, scripts/strateji_teshis.py + paper defteri)
- 251 kapanışın **144'ü brütte bile zararda** (-457 net) → asıl sorun giriş kalitesi.
- 56 işlem brüt kârda ama maliyet sonrası negatif → küçük kârlar komisyonu karşılamıyor.
- `izleyen_stop` en büyük zarar kaynağı (ort. 7012 sn tutma); kazananlar 31 bar,
  kaybedenler 44 bar tutuluyor → kayıplar uzatılıyor.
- Paper defterinde 1 imkânsız kayıt var: ALGOUSDT net_pnl_pct = -101.01 (spot'ta imkânsız;
  veri hatası olabilir). `net_pnl` alanı tüm satırlarda yüzde değeri taşıyor.
- En iyi kombinasyon aynı veride seçildi (dokunulmamış holdout yok).
- Günlük pullback(50) doğrulaması (research/validate_daily.py, 9 coin, 1000 gün):
  7/9 coin pozitif, ortalama işlem getirisi %3.78 - ANCAK kazanma oranı %15-33 ve
  coin başına maks drawdown %17-63 → %20 dd hedefiyle uyumsuz, yüksek varyans.
- Giriş filtresi deneyi (research/deney_giris_filtresi.py, aynı veri, 7 varyant):
  taban +138.8% (dd -88%), düşük volatilite filtresi +190.3% (dd -89%), EMA200 trend
  filtresi KÖTÜLEŞTİRDİ (-94%). Sonuç: giriş filtreleri drawdown'ı çözmüyor;
  asıl çözüm pozisyon boyutu + risk yönetimi + daha iyi çıkış kuralları.
- Çıkış/risk deneyi (research/deney_cikis_risk.py, %1 risk/işlem, en çok 3 eşzamanlı):
  taban portföy 1.89x maksDD -14.3% | ATR stop 1.89x -15.6% | ATR+1R başabaş 1.06x
  -13.9% | 30 bar 1.78x -13.5% | ATR+30 bar 1.78x -14.8%.
  SONUÇ: risk bazlı boyutlandırma tek başına drawdown'ı %88 → ~%14'e indirdi
  (hedef %20'nin altında). Kalan iş: getiriyi artırmak ve holdout ile doğrulamak.
- HOLDOUT doğrulaması (son 300 gün, dokunulmamış): taban 39 işlem, kazanma %28.2,
  ort +2.81%, portföy 1.10x, maksDD -4.1% | ATR stop aynı 1.10x -4.2%.
  SONUÇ: risk bazlı boyutlandırmayla strateji holdout'ta da pozitif ve drawdown
  bütçesi içinde. Ancak 39 işlem küçük örnek; daha uzun test ve daha çok coin gerek.
- GENİŞ EVREN (30 coin, 537 işlem): portföy 1.03x, ort işlem +%0.38, kazanma %19;
  holdout 0.99-1.07x. SONUÇ: 9-coin'deki 1.89x küçük örnek şansıydı - geniş evrende
  strateji fiilen başabaş. Edge kanıtı YOK; bu yüzden NO-GO doğru karardır.
- MOMENTUM deneyi (research/deney_momentum.py, 30 coin, haftalık): yatay kesit momentum
  ve tersi tüm varyantlarda 0.2-0.8x (dönem ağır ayı: al-tut ort -%55, medyan -%74,
  3/30 coin pozitif). BTC>EMA200 rejim filtresiyle en iyi varyant 1.31x (yıllık +%26)
  ama maksDD -%56. SONUÇ: rejim filtresi yardımcı; drawdown hâlâ bütçe dışı.
  Likidite (hacim) filtresi momentumu iyileştirmedi (1.31x → 1.11x).
- BİRLEŞİK deney (pullback + rejim + ATR stop + %1 risk, 30 coin): tam dönem
  ATR+REJİM 1.24x maksDD -%8.9 | holdout 1.12x maksDD -%4.5, kazanma %37,
  ort işlem +%5.66. En iyi yapılandırma: rejim filtresi hem getiriyi hem
  drawdown'ı iyileştiriyor. Mütevazı ama tutarlı; daha uzun veri ve farklı
  piyasa dönemleriyle doğrulanmalı.
- HACİM ONAYI (OBV>EMA20) eklendi: ATR+REJİM+HACİM tam dönem 1.62x, HOLDOUT
  1.16x maksDD yalnız -%1.7, kazanma %39.5, ort işlem +%6.71 → bugüne kadarki en
  iyi holdout yapılandırması. Hacim tek başına işe yaramıyor (holdout 0.94x).
- DÖNEM DİLİMLERİ (ATR+REJİM+HACİM): 200-450 → 1.43x (-%9.6); 450-700 → 1.10x
  (-%3.2); 700-1000 → 1.16x (-%1.7). Üç dilimin HEPSİ pozitif → en tutarlı yapı.
- 4 SAATLİK doğrulama (canlı motora daha yakın tf): tam dönem taban 0.76x (-%49.9)
  vs REJİMLİ 1.43x (-%18.6); ATR+REJİM 1.22x (-%19.3). Holdout (ayı): rejimli
  varyantlar 9 işlemle ~0.97x (çoğunlukla NAKİT - sermaye korundu) vs taban 0.64x.
  SONUÇ: rejim filtresi zaman diliminden bağımsız olarak kazandırıyor; ayı
  piyasasında nakitte kalmak en büyük koruma.
- RSI(2) ortalamaya dönüş (research/deney_rsi2.py, 30 coin): kazanma %62-72 (yüksek!)
  ama portföy ~1.0x (1658 işlemde 0.73x, ATR stopla 1.01x). Holdout+rejim:
  1.02-1.12x, maksDD -%1.2..-%8.5. SONUÇ: kazanma oranı yüksek olsa da ortalama
  kâr maliyeti zar zor karşılıyor; yüksek isabet ≠ edge.
- VOLATİLİTE GENİŞLEMESİ (ATR% 5 bar öncesinden yüksek): ATR+REJİM+HACİM+VOLGENİŞ
  tam dönem 1.81x, holdout 1.18x, maksDD -%1.2 (26 işlem - örnek küçük). En iyi
  toplam profili; daha çok işlemle doğrulanmalı.
- STD TABANLI VOLATİLİTE GENİŞLEMESİ (yalnız kapanıştan hesaplanabilir - motora
  taşındı): tam dönem 1.86x, holdout 1.19x, maksDD -%0.5, kazanma %41.9 (31 işlem).
  Anlamlı oynaklık yoksa filtre engellemez (fail-open).
- BİRLEŞİK ALFA (pullback + kırılım aynı portföyde): pullback tek 1.87x/-%7.2 (holdout
  1.19x/-%0.5); kırılım 1.35x (holdout 0.97x); birleşik 1.58x/-%13.7 (holdout 1.14x/-%3.6).
  SONUÇ: çeşitlendirme fayda vermedi (kırılım OOS edge'siz olduğu için seyreltti);
  çekirdek pullback kalmalı.
- EMA PARAMETRE TARAMASI (20/30/50/70/100): yalnız 50 tepe (tam 1.87x, holdout
  1.19x); komşular ~1.0x. SONUÇ: 50 izole bir tepe → parametre kırılganlığı;
  edge şans olabilir, daha fazla coin/zaman dilimiyle teyit edilmeli.
- EMA50 TEKRAR TESTİ: farklı 30 coin evreninde holdout EMA50 = 1.01x (edge YOK;
  en iyi EMA20 1.20x). 4h'de işlem 4-8 (yetersiz, ~0.97x). SONUÇ: EMA50 sonucu
  TEKRARLANMADI → seçim yanlılığı/kırılganlık doğrulandı; "en iyi yapı" henüz
  kanıtlanmış edge DEĞİLDİR. Tüm strateji bulguları bu uyarıyla okunmalı.
- IZGARA TARAMASI (EMA 20/30/50/70 × çıkış 0.97/0.98 × ATR 1.5/2/3, holdout):
  evren1 24/24 pozitif (medyan 1.05x, en iyi EMA50/ATR1.5 1.26x);
  evren2 22/24 pozitif (medyan 1.01x, en iyi EMA20/ATR1.5 1.27x).
  SONUÇ: geniş ama ZAYIF pozitif eğilim; en iyi parametre evrene göre değişiyor
  → spesifik bir "edge" yok, maliyetlere karşı kırılgan küçük bir avantaj var.
- PBO OYNAKLIĞI: ardışık araştırma koşularında PBO 0.833 → 0.167 → 0.0 (dilim/örneklem
  değişince). DSR ise tutarlı: ~0.001 (SR 0.14 vs engel 1.02). En iyi kombinasyon
  train +6.26% → test -2.36% (klasik overfit izi). SONUÇ: tek PBO sayısına güvenme;
  DSR ve holdout getirisi tutarlı biçimde NO-GO diyor.
- ÇOKLU AİLE TARAMASI (holdout, 2 evren): iki evrende de ≥1.0x kalanlar: pullback50
  (1.17/1.02), pullback50+hac+vol (1.24/1.02), pullback20+hac+vol (1.04/1.03),
  bollinger_dip (1.04/1.01). Tek evrende kalanlar: kırılım10/20, pullback20, rsi2<5/10.
  SONUÇ: en tutarlı aile pullback + hacim + volatilite, ama üst sınır ~1.24x;
  büyük, tekrarlanabilir edge hâlâ YOK.
- AİLE İÇİ IZGARA (pullback50+hac+vol; çıkış 0.96-0.99 × ATR 1.5-3 × 30-90 bar):
  EV1 36/36 pozitif medyan 1.22x (en iyi ATR1.5/60bar 1.38x); EV2 34/36 pozitif
  medyan 1.05x (en iyi ATR1.5/90bar 1.16x). SONUÇ: en sağlam pozitif bölge;
  ATR1.5 iki evrende de önde. Mütevazı ama tekrarlanabilir - DSR için hâlâ yetersiz.
- ZAMAN DİLİMİ SINIRI: aynı yapı 4h'de 0/36 pozitif (medyan 0.98x); 1h'de işlem
  yetersiz. SONUÇ: pozitif bölge GÜNLÜK veriye özgü; her zaman diliminde
  tekrarlanmıyor. Canlı motor 1h çalıştığı için bu kritik bir uyarıdır.
- 1h TAM TARAMA: tüm aileler ≤0.95x (ızgara medyan 0.83-0.89x, 0/36 pozitif).
  SONUÇ: günlük veride iyi çalışan kurallar 1h'ye taşınmıyor - yüksek gürültü ve
  görece maliyet. 1h için ayrı tasarım gerekir (daha kısa ufuk, maker execution
  veya motorun kendi zengin mantığı).
- ZAMAN DİLİMİNE UYGUN UFUK: tutma süresi zaman dilimine uyarlanınca (4h'de 6-24 bar):
  4h ızgarası 33/36 ve 36/36 pozitif, medyan 1.14x/1.23x (en iyi 1.69x, DD -%19.5).
  1h hâlâ zayıf (0/36, 2/36; medyan 0.86-0.96x). SONUÇ: aynı aile doğru ufukla
  4h'de güçlü; 1h için henüz çözüm yok.
- 4h HOLDOUT: 24/36 pozitif, medyan yalnız 1.02x (en iyi 1.06x). SONUÇ: tam
  dönemdeki güçlü 4h sonucu holdout'ta inceliyor - pozitif ama zayıf; edge
  hâlâ kanıtlanmadı.
- 4h UZUN GEÇMİŞ TEYİDİ (~500 gün): son 300 bar holdout aynı (24/36, medyan 1.02x);
  ESKİ pencere (200-2700) ise zayıf: EV1 16/36 medyan 0.94x, EV2 4/36 medyan 0.84x.
  SONUÇ: 4h pozitif bölgesi son döneme özgü; kalıcı edge olarak doğrulanmadı.
- 1h MAKER MALİYETİ: %0.15/yan ile bile 0/36 pozitif (medyan 0.85-0.94x). SONUÇ:
  1h'deki sorun yalnız maliyet değil, sinyalin kendisi - bu aile 1h'de çalışmıyor;
  farklı bir sinyal tasarımı gerekir.
- ORDER-FLOW (taker alım oranı - klines'ta hazır, ek kaynak gerekmez): 1h RSI2 dip
  girişi taban 0.45x; akış>0.52 → 0.58x; akış>0.55 → 0.66x; akış artıyor → 0.61x.
  SONUÇ: order-flow belirgin iyileştirir (0.45→0.66) ama 1h hâlâ negatif.
  Alıcı baskısı faydalı bir sinyal ama tek başına yeterli değil.
- 1h KOMBİNASYON: akış>0.55+rejim → 0.97x (yalnız 22 işlem); akış+rejim+vol → 4 işlem
  (yetersiz). SONUÇ: 1h'de filtre yığmak işlem sayısını tüketiyor, edge üretmiyor;
  1h için farklı mikro-yapı verisi (order book, funding) veya maker market-making
  gerekir. Odak 4h/günlük pozitif bölgede kalmalı.
- KISA VADELİ REVERSAL (1-3 günde en çok düşenleri al, günlük dengeleme):
  0.26-0.43x. SONUÇ: düşen piyasada başarısız; yön ne olursa olsun sağlam
  değil. Momentum 120g da 0.97x'e düştü → sonuçlar döneme göre oynak.
- WALK-FORWARD (eğitimde seç, sonraki pencerede test - gerçek kullanım akışı):
  2 geçerli pencere, medyan 1.00x, pozitif 1/2. SONUÇ: seçim yanlılığı dahil
  edildiğinde bile kanıtlanmış edge yok; bu, gerçek para kararının hâlâ HAYIR
  olması gerektiğinin en gerçekçi (deploy edilebilir) ölçümüdür.
- ENSEMBLE (pullback50+hac+vol + bollinger_dip + rsi2<10 birlikte): EV1 1.29x
  (DD -%0.6) ama EV2 0.90x; 4h 0.97/0.91x. SONUÇ: evrenler arasında tutarsız,
  çeşitlendirme kanıtı tekrarlanmadı.
- COİN'E ÖZGÜ TREND (EMA200) filtresi: EV1 0.88-0.94x, EV2 0.94-1.19x →
  BTC rejiminden daha iyi değil, tutarsız.
- MEVSİMSELLİK (haftanın günü, 2 evren): Perşembe iki evrende de en kötü
  (-%0.54/-%0.54); Cuma iki evrende de pozitif (+%0.26/+%0.65). Diğer günler
  tutarsız. UYARI: 7 gün × 2 evren çoklu test → tesadüf olasılığı yüksek; fark
  0.5% düzeyinde ve maliyet 0.6% - tek başına kullanılamaz. Merak notu olarak
  kayıtlı, filtre olarak önerilmez.
- SIKIŞMA KIRILIMI (volatilite daralması + 20g yüksek kırılımı): EV1 1.17x (DD -%4.5);
  EV2'de işlem yetersiz → çapraz evren doğrulanamadı. ADAY DEĞİL, izlenecek.
- IZGARAYA DSR/PBO HESABI BAĞLANDI (ui.scientific, holdout, pullback50+hac+vol):
  EV1 DSR=0.994 (eşiği GEÇTİ), PBO=0.167; EV2 DSR=0.189, PBO=0.667.
  SONUÇ: tek evrende DSR eşiği aşılabiliyor ama diğerinde aşılmıyor → tekrar
  edilebilirlik yok; çapraz evren kuralı NO-GO'yu korur. Yine de bu, hedefe en
  yakın ölçümdür (sistem snapshot'ı DSR 0.001'dir, farklı veri/deneme seti).
- TEMİZ İKİNCİ EVREN (hacme göre sıralı, stablecoin/tokenize hisse hariç 29 coin):
  EV1 DSR=0.994 / PBO=0.167 / medyan 1.22x; EV2L DSR=0.704 / PBO=0.167 /
  medyan 0.99x. SONUÇ: kirli evrendeki (DSR 0.189 veya absürt 7x) sonuçlar veri
  kalitesinden kaynaklanıyormuş. Temiz karşılaştırmada EV1 güçlü, EV2L nötr -
  DSR iki evrende birden 0.95'i hâlâ geçmiyor ama açık belirgin biçimde daraldı.
- REJİM HATASI DÜZELTİLDİ: EV2 evrenlerinde BTC yokken kod rejim için ilk coini
  (ör. ZEC) kullanıyordu. BTC her zaman ayrıca çekilir. Düzeltme sonrası EV2L
  DSR=0.885 (0.704'ten yükseldi), PBO=0.167, medyan 0.99x. ÖNCEKİ EV2 sayıları
  yanlış rejimle hesaplanmıştı - genel sonuç değişmez ama şüpheyle okunmalı.
- ÜÇÜNCÜ EVREN (25 coin) denemesi: holdout'ta yetersiz işlem → DSR hesaplanamadı.
  EV1'in 0.994'ü bağımsız olarak DOĞRULANMADI. Rejim filtresi ayı piyasasında
  işlem sayısını çok kısıyor (bu, sermaye koruma açısından iyi ama istatistik için kötü).
- 4h UZUN HOLDOUT (3000 bar, 900 bar test): EV1 DSR=1.0 / PBO=0.057 (İKİ eşik de
  geçti!) ; EV2L DSR=0.816 / PBO=0.386. SONUÇ: EV1'de mükemmel ama ikinci evrende
  tekrarlanmıyor; çapraz evren kuralı NO-GO'yu korur. Hedefe en yakın ölçüm budur.
- ÜÇÜNCÜ EVREN 4h (25 coin): DSR=0.954 (geçti) ama PBO=1.0 (en yüksek aşırı-uyum).
  Üç evrende PBO 0.0 / 0.386 / 1.0 gibi uç uca oynuyor → örneklem küçük, PBO
  güvenilmez. DSR de 1.0 / 0.816 / 0.954 → hiçbir evrende İKİ kriter birden
  istikrarlı geçmiyor. Gerçek para için hâlâ yetersiz.
- DERİN GEÇMİŞ (4h, 6000 bar ≈ 1000 gün, holdout 1800 bar): EV1 DSR=0.91
  (medyan 0.95x), EV2L DSR=0.093 (medyan 0.86x), PBO 0.029/0.0. SONUÇ: daha çok
  veriyle DSR DÜŞTÜ (1.0→0.91 ve 0.816→0.093). Yani önceki yüksek sonuçlar küçük
  örneklem iyimserliğiydi. Edge yok; NO-GO kesin.
- ML FİLTRE DENEYİ (research/deney_ml.py, sklearn RandomForest, walk-forward 500/100,
  12 özellik, etiket 5g ileri getiri): AUC=0.512 (0.5=bilgi yok). ML seçili 2492
  işlem ort -%0.53 vs tümü -%0.76 ama portföy 0.88x vs 1.00x. SONUÇ: fiyat
  özellikleriyle ML de edge üretmiyor; daha zengin veri (order book, haber,
  zincir üstü) gerekmeden ML faydalı değil.
- ML GENİŞLETİLDİ (16 özellik - bb_pos, macd, obv_slope, rsi6 eklendi; RF vs
  GradientBoosting): AUC 0.509 / 0.507. İki modelde de öngörü yok. SONUÇ: mevcut
  fiyat özellikleriyle ML pipeline'ı kâr üretmez; zengin veri gerekir.
- ORDER-FLOW + EN İYİ YAPI: dikenli filtre yığını (rejim+hac+vol+akış) holdout'ta
  işlem sayısını 20'nin altına düşürdü (ölçülemedi); tam dönemde EV1 1.16x
  (22 işlem). SONUÇ: akış onayı bu yapıya eklenince örnek tükeniyor, iyileşme
  kanıtlanamadı. En iyi yapı pullback50+hac+vol olarak kalıyor (DSR 0.994/0.885).
- PORTFÖY KURULUMU taraması (holdout, pullback50+hac+vol, risk × eşzamanlı):
  1%×3 = 1.24x/-%0.7 | 2%×5 = 1.72x/-%2.4 | 2%×10 = 1.86x/-%4.6 |
  5%×5 = 3.21x/-%5.9 | 5%×10 = 3.85x/-%11.1. SONUÇ: risk ve çeşitlendirme
  ölçeklenince getiri artıyor, DD bütçe içinde kalıyor. UYARI: bu, edge'i
  çarpar - edge negatifse zararı da çarpar; küçük örneklemde kademeli
  başlanmalı (önce 1-2%).
- PORTFÖY ÇAPRAZ EVREN: EV2L'de 1%×10 = 1.15x (-%4.7) | 2%×10 = 1.30x (-%9.3) |
  5%×10 = 1.65x ama DD -%21.9 (bütçe aşıldı). SONUÇ: 1-2% risk × 5-10 pozisyon iki
  evrende de pozitif ve bütçe içinde; 5% risk drawdown'ı kontrolsüz büyütüyor.
  En sağlam kullanılabilir kurulum: %1-2 risk, 5-10 eşzamanlı pozisyon.
- PORTFÖY DÖNEM DİLİMLERİ (EV1, 1%×10 / 2%×10): 200-450 → 1.48x / DD -%28; 450-700 →
  1.02x / -%14; 700-1000 → 1.39x / -%2.3. SONUÇ: getiri pozitif ama KÖTÜ
  DÖNEMLERDE drawdown %28-48 - portföy ölçeklemesi DD'yi bütçe içinde tutmayı
  garanti etmez. Tek sakin döneme güvenilmemeli.
- MALİYET DUYARLILIĞI (holdout ızgara medyanı): 0.2%/tur → 1.05x; 0.6% (gerçek
  ölçüm) → 1.04x; 1.2%/tur (kötü) → 1.03x. Sonuç: bu yapıda maliyet etkisi sınırlı
  çünkü işlem başına hareket büyük; yine de maker emir maliyeti düşürmenin en
  emin yolu olmayı sürdürüyor.
- DÖNEM DİLİMLERİ (3 x ~250 gün, ATR+REJİM vs taban): 200-450 → 1.00x / 0.96x (DD -%8.9 / -%7.7);
  450-700 → 1.07x / 1.07x (-%5.9 / -%10.9); 700-1000 → 1.12x / 0.99x (-%4.5 / -%7.9).
  SONUÇ: rejim filtresi hiçbir dilimde geride kalmıyor, drawdown her dilimde daha düşük.
  Getiri mütevazı (~yıl başına %0-15); büyük alfa yok, tutarlılık var.
- MİKRO-MAKAS (scalping) deneyi (research/deney_mikro_makas.py, BTCUSDT 1m, 5000 bar):
  TP < %0.6 maliyet iken kazanma %0 (matematiksel olarak imkânsız kâr).
  TP maliyetin üstündeyken bile çoğu varyant negatif; yalnız dip %1 / TP %2 / SL %1
  pozitif (+%0.18/işlem, 31 işlem, +%5.5 toplam) - bu artık scalping değil swing.
  SONUÇ: küçük makas hareketleri maliyet nedeniyle kâr edemez; maker olmak gerekir.
- GERÇEK MAKAS ÖLÇÜMÜ (canlı Binance TR defteri, 21-23.12): BTCTRY %0.017, ETHTRY
  %0.001, SOLTRY %0.050, XRPTRY %0.026, DOGETRY %0.039, AVAXTRY %0.034, LINKTRY
  %0.102. Gerçek tur maliyeti ≈ %0.25-0.3 (komisyon %0.2 + makas) - varsayılan
  %0.6'nın yarısı. Mikro-makas %0.3 maliyetle TEKRAR test edildi: hâlâ negatif
  (en iyi -%0.26/işlem). SONUÇ: maliyet düşük olsa da 1m sinyalin edge'i yok.
- MAKER vs TAKER (research/deney_maker.py, BTCUSDT 1m, 5000 bar): maker giriş
  (limit %0.05 altı, 5 bar, %76 dolum, 0.3% maliyet) her varyantta takercan daha
  iyi (-0.39 vs -0.67/işlem) AMA yine negatif. Maker maliyeti yarıya indirir,
  küçük harekette kârı tek başına yaratmaz; hedef maliyetin katı olmalı.
- KIRILIM deneyi (research/deney_kirilim.py, 30 coin): 20/10 → 0.64x; 50/20 → 0.62x;
  20/10 + REJİM → 2.30x (maksDD -%43.9, kazanma %39.6, ort işlem +%7.04).
  SONUÇ: kırılım+rejim en yüksek getirili bulgu; drawdown hâlâ bütçe dışı,
  stop/pozisyon yönetimi ile sıkıştırılmalı.
- Kırılım çıkış varyantları: 20/10 60bar+REJİM 2.30x (-%43.9) en iyi; kısa tutma
  (20 bar) 0.89x, sıkı çıkış (20/5) 0.58x, 50/20 30bar 0.89x → uzun tutma daha iyi,
  kısa çıkışlar zarar ettiriyor.
- Kırılım ATR stop: 20/10 ATR2+REJİM 1.37x maksDD yalnız -%7.6 (tam dönem) - en iyi
  risk-dengeli görünüm. ANCAK HOLDOUT (son 300 gün): 0.98-1.04x → OOS edge YOK.
  Sonuç: tam dönemdeki yüksek getiri geçmiş döneme ait; holdout doğrulamadı, deploy edilmez.

- Saat dilimi: kanıt damgaları artık UTC yazılır (`ui/edge_senkron.py`).
- EXE güncel kaynaktan derlenmeli (`dist_windows/HSC_Borsa_Analiz.exe`).
- Tüneller geçicidir (`users/public_tunnel.json` her açılışta değişir).

## Ölçülen durum (2026-12-23) — gerçek para hâlâ KAPALI

- **Kapı (`/gate/status`):** `config_flag=false`, `env_flag=false`, `edge_go=false` →
  `live_allowed=false`, `verdict=NO-GO`. `allow_real_orders: false` (değişmedi).
- **Açık hesap (`/go-gap`):** 6 eksik · DSR 0,001 / PBO 0,167 / OOS -0,036 /
  13 işlem / DD %40,9 / 1 regresyon alarmı. Yalnız "veri taze" geçiyor.
- **Emir provası (`/order/rehearsal`, gönderimsiz):** BTC_TRY 100 TL → 97,11 TL
  emir hesaplandı; `sent=false`, `paper_only=true`. Emir altyapısı çalışıyor,
  yalnız gönderim kapalı.
- **Paper defteri (`scripts/strateji_teshis.py`, salt okuma):** 254 kapanış,
  net **-350,65**, maliyet 152,40, kazanan 54 / kaybeden 200. Zararın neredeyse
  tamamı izleyen stoptan: 95 işlem **-362,77** (5 kazanan / 90 kaybeden); fiyat
  ortalama +%3,92 zirve yapıp kâr geri veriliyor. Kalan: zaman aşımı -12,0,
  DCA hedefi +31,1, rsi2 -6,1.
- **İzleyen stop sandbox ölçümü (6 sembol, gerçek kline, 4h+1d, 3 dilim):**
  tüm izleyen stop varyantları "ATR stop + zaman" çıkışından kötü; canlı ayar
  (%3 / ATR1) en kötü grupta. 1d tam dönem: izlemesiz +17,2%/işlem (PF 3,26) vs
  %3 izleme -1,5 (PF 0,03). Son %30 dilimde tüm varyantlar negatif → bu bir edge
  kanıtı DEĞİL, yalnız mevcut ayarın zararı büyüttüğü bulgusu.
- **Yapılan ayar değişikliği (paper):** `config.yaml` `trailing_stop_pct: 0.0`
  (kapalı) ve `trailing_stop_atr_mult: 4.0` (1.0'dan). YAML geçerli, ilgili 11
  test geçti, `allow_real_orders` değişmedi. Motor sonraki değerlendirmede okur.
- **Mobil/masaüstü:** Windows debug derlemesi ve telefonda APK (1.0.1+2, PC
  adresi gömülü) çalıştı; bağlantı testi OK; yan menü telefonda kaydırılıyor.
- **Gerçek parayı açmak için gereken (değişmedi):** yukarıdaki 6 kriterin
  kanıtla kapanması + kullanıcı onayı + kill-switch testi + kilitleri tek tek
  açma prosedürü. Sohbet onayı bu kilitleri açmaz.

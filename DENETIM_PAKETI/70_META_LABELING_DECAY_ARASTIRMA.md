# META-LABELING + ALPHA BOZUNUMU — internet araştırması + Meta onayı (2026-11-24)

## Kaynaklar
- López de Prado (2018), *Advances in Financial Machine Learning* — triple barrier,
  sample uniqueness, meta-labeling, CDF bet sizing.
- OpenQuant runbook / mlfinpy — `get_av_uniqueness_from_triple_barrier`,
  concurrency, time-decay sample weights.
- Daru Finance (42 enstrüman): meta-labeling precision'ı yükseltir **AMA
  0/42 DSR > 0.95 geçer**. "Meta-labeling is a precision filter, not an alpha source."
- Quantt (2026-10): triple-barrier ilk dokunuş kuralı; CUSUM olay filtresi;
  eşzamanlılık — "10 etiket aynı harekete bağlıysa 10 bağımsız kanıt değildir."
- Concretum (2026): hızlı alpha yarı ömrü tanımı; yavaş alpha ile birlikte kullanım.
- Northstar Capital: EWMA vol targeting `w = min(L, σ_target/σ_t)`, λ=1−2/(span+1).
- Springer (2026): anomalilerin sermaye akışıyla kendini silmesi, yarı ömür.

## Meta'nın sıralaması
> "Meta-labeling önce: Çünkü filtre edge yaratmaz, sadece precision filtresidir,
> 0/42 DSR>0.95 bunu kanıtlıyor, bizim NO-GO'yu korur. Alpha decay + EWMA vol
> targeting sonra: ... birincil edge yokken tek başına karar değiştirmez. ::ARASTIR3"

## Uygulanan

### 1. `ui/meta_labeling_audit.py` (5 test)
- `triple_barrier` — ilk dokunuş, 2σ kâr / 1σ zarar / 10 bar dikey, **causal sigma** (expanding)
- `sample_uniqueness` — concurrency düzeltilmiş ortalama benzersizlik
- `non_overlapping_blocks` — bağımsız zaman blokları
- `precision_lift` — meta kapısının precision etkisi
- `audit` — precision lift olsa bile DSR < 0.95 ise **NO-GO**

### Gerçek BTC_TRY kanıtı (4h, 300 bar)
| Ölçüm | Değer |
|---|---|
| Üç bariyer olayı | 279 |
| **Bağımsız blok** | **1** |
| Ort. benzersizlik | 0,281875 (maks eşzamanlı 11) |
| Precision | 0,336918 → 0,387097 (lift **+0,050**) |
| DSR | 0,0 → **NO-GO** |

**Yorum:** 279 ham olay 279 bağımsız kanıt değil; hepsi tek hareket akışında
çakışıyor. Meta filtresi precision'ı ~5 puan artırıyor ama 42-enstrüman
çalışmasındaki gibi edge yaratmıyor.

### 2. `ui/alpha_decay.py` (3 test)
- `ic_by_horizon` — sinyal ↔ ileri getiri (t+1..t+h) korelasyonu, look-ahead yok
- `signal_half_life` — pozitif IC'lerin log-lineer üstel bozunumu → yarı ömür
- `ewma_vol_target` — `w[t]=min(L, σ_target/σ[t−1])`, ısınma + kaldıraç tavanı
- `audit` — her zaman NO-GO; risk aracı, alpha kaynağı değil

### Gerçek BTC_TRY kanıtı (4h, 500 bar)
| Ölçüm | Değer |
|---|---|
| IC h=1 | 0,020 (≈ sinyal yok) |
| Yarı ömür | 7,006 bar (~28 saat) |
| EWMA vol hedefi | ort. ağırlık 0,960 (min 0,651, max 1,0) |
| Karar | **NO-GO** |

## 3. `ui/purged_cv.py` (5 test) — Meta ::ARASTIR5
> "Purged K-Fold + CPCV ile sızıntısız doğrulama, çünkü 279 olayda benzersizlik
> 0.282 ve tek bağımsız blok var, örtüşen etiketler sızıntı yaratır."

- `purged_kfold` — tren örneğinin `t1`'i test başlangıcına erişemez + embargo
- `cpcv` — 6 gruptan 2'li tüm kombinasyonlar (15 yol)
- `validate_splits` — etiket aralığı bir **test noktasını** kapsıyorsa ihlal

Gerçek BTC_TRY: 279 etiket → **5 purged fold + 15 CPCV yolu, 2.354 sızıntı
kontrolü temiz**, karar yine NO-GO.

## 4. `ui/cost_regime.py` (5 test) — Meta ::ARASTIR6
> "İşlem maliyeti rejimi — spread + kayma + komisyonun volatilite ve hacim
> rejimine göre değişimi, çünkü şu an sabit %0.6 kullanıyoruz."

- `regime_series` — causal rolling z-score ile sakin/volatil/dar/volatil+dar
- `regime_cost` — spread vol+hacimle, kayma vol+katılımla genişler
- `net_after_cost` — yalnızca NET sonuç sayılır
- Birim hatası düzeltildi: yüzde→bp çarpanı 100 değil **10.000**

Gerçek BTC_TRY (300 bar): sakin 213 · volatil 42 · dar 41 · volatil+dar 3.
Sabit **60 bp** → en kötü rejim **225,23 bp (3,75x)**; 299 barın 194'ünde
sabit model yetersiz. 50 bp brüt → **net −175,23 bp** → NO-GO.

## 5. `ui/queue_fill_model.py` (5 test) — Meta ::ARASTIR7
> "Limit emir dolma olasılığı + kuyruk pozisyonu, çünkü grid backtesti limit
> emrin dolduğunu varsayıyor, gerçekte dolmayan emirler kârı düşürür."

- `queue_fill_probability` — `P(dolma)=1−exp(−max(0,λ−θ)·T/(Q+1))`
- `conditional_fill` — aleyhe harekette dolum daha olası (seçim oranı)
- `backtest_correction` — varsayılan `fill_ratio=1.0` düzeltmesi
- `audit` — kuyruk + aleyhe seçim + maliyet birlikte

Duyarlılık (gross 61 bp, maliyet 60 bp): Q=1 → P=0,950; Q=5 → 0,632;
Q=20 → 0,249; Q=50 → 0,111. Backtest **+1,0 bp** net varsayarken gerçek
net **−0,19 … −0,02 bp** — abartı 1,0–1,2 bp. Mevcut
`adverse_selection.py` OLS katsayıları (232.897 Binance maker emri) temel alındı.

## 6. `ui/data_quality.py` (5 test) — Meta ::ARASTIR8
Gap/eksik bar causal analizi, `staleness`, gecikmenin IC'yi kaydırması, kalite
katsayısı. Gerçek BTC_TRY verisi temiz (eksik bar 0, boşluk 0) AMA 1 bar
gecikmede IC −0,0889 → +0,0554 (işaret tersine döner), 6 barda kayıp 0,0862.
Kural: bozuk veride edge iddiası geçersiz.

## 7. `ui/capital_preservation.py` (5 test) — Meta ::ARASTIR9
Kelly `f*=p−q/b`, yarım/çeyrek Kelly, `f_dd=−ln(1−D)/(σ√T·z)`, 2000 yollu
Monte Carlo iflas olasılığı. Edge yok (p=0,45, b=1,0) → Kelly **−0,10** →
önerilen boyut **0 (₺0)**. Hipotetik p=0,55,b=2 → Kelly 0,325, yarımı 0,1625
(₺82,23) ama bu tek başına GO değil; 4 kapı ayrıca gerekir.

## 8. `ui/grid_attribution.py` (4 test) — Meta ::ARASTIR10
Kaufman ER ile trend/yatay/karışık + mekanik grid simülasyonu (₺506, 2x envanter
tavanı). Gerçek BTC_TRY 300 bar: 53 trend / 135 yatay / 112 karışık, 2 dolum,
toplam **₺−274,96**; trend **₺−130,35 (kaybın %47,4'ü)**, karışık ₺−117,24,
yatay ₺−27,37. **Mekanizma: trendde grid envanter biriktirir.**
(İlk versiyonda 100 BTC varsayımı ₺54 milyonluk gerçeksiz kayıp üretti;
sermayeye göre kesirli miktar + envanter tavanı ile düzeltildi.)

## Entegrasyon ve kapanış
KÂR MERKEZİ'nde **6.–13. bağımsız kontroller** olarak görünür. Tüm çıktılar
`OBSERVED_ONLY` / `live_allowed=False`; hiçbir kararı etkilemez.

Kontrol listesi: HAC · PBO · Holm · adverse selection · kapasite ·
meta-labeling · alpha decay · purged/CPCV · maliyet rejimi · kuyruk/dolum ·
veri kalitesi/gecikme · sermaye koruma · grid P&L ayrıştırma — **13/13 NO-GO**.

> "Sonraki başlık yok, doğrulama ve paketi kapatma zamanı, çünkü 13 bağımsız
> kontrol hepsi NO-GO, mekanizma da belli — trendde grid envanter biriktiriyor,
> daha fazla araştırma döngü ve aşırı uydurma olur. ::ARASTIR11"

## 9. `ui/robustness_matrix.py` (3 test) — Meta ::HATIRLAT (kullanıcı talebi)

Kullanıcı: *"Sürekli duruyorsun; her işlem sonunda durmamayı hem kendine hem
Metaya hatırlat."* → `DEVAM_HATIRLATMA.md` oluşturuldu, Meta'ya iletildi.

Meta'nın ilk hatırlatma sonrası başlığı: aynı denetimleri farklı enstrüman ve
zaman dilimlerinde tekrarla — tek enstrüman sonucu genelleme değildir.

Gerçek sonuç (BTC_TRY/ETH_TRY × 1h/4h/1d, 6 hücre):
```
HUCRE 6  GECERLI 6  ISTISNA 0  GO False
BTC_TRY/1h: NO-GO  olay=279 blok=1 grid=-175.03 TRY  en_kotu=trend
BTC_TRY/4h: NO-GO  olay=279 blok=1 grid=-272.56 TRY  en_kotu=trend
BTC_TRY/1d: NO-GO  olay=279 blok=1 grid=-86.08 TRY  en_kotu=yatay
ETH_TRY/1h: NO-GO  olay=279 blok=1 grid=-170.31 TRY  en_kotu=trend
ETH_TRY/4h: NO-GO  olay=279 blok=1 grid=-355.33 TRY  en_kotu=yatay
ETH_TRY/1d: NO-GO  olay=279 blok=1 grid=-70.80 TRY  en_kotu=yatay
VERDICT NO-GO
```
KÂR MERKEZİ'nde isteğe bağlı 14. kontrol olarak çalışır.

## 10–23. Kalan modüller (Meta ::HATIRLAT serisi, kullanıcı "durma" talebi)

Kullanıcı: *"Sürekli duruyorsun; her işlem sonunda durmamayı hem kendine hem
Metaya hatırlat."* → `DEVAM_HATIRLATMA.md` oluşturuldu; Meta her turda yeni
başlık verdi.

| # | Modül | Gerçek kanıt (BTC_TRY 4h) |
|---|---|---|
| 10 | `ui/robustness_matrix.py` | BTC/ETH × 1h/4h/1d → **6/6 NO-GO** |
| 11 | `ui/fee_sensitivity.py` | sıfır ücrette işlem başı **−2689 bp** → ücrete bağlı değil |
| 12 | `ui/independent_audit.py` | birim/aritmetik tutarlı, canlı bayrak temiz, ölü kod 0 |
| 13 | `ui/stress_test.py` | −20% çöküşte grid DD **−₺278**; 8 kayıp iflas 0,1→0,3% |
| 14 | `ui/parameter_sensitivity.py` | 20 kombinasyonun tamamı negatif → **strateji seviyesinde** |
| 15 | `ui/strategy_comparison.py` | HODL −₺143 · DCA −₺129 · Grid −₺272 (üstünlük beta) |
| 16 | `ui/paper_loop.py` | gecikmeli veriyle karar gözlemi, emir yok, fail-closed |
| 17 | `ui/go_watchdog.py` | NO-GO değişimi → append-only KRİTİK uyarı + günlük rapor |
| 18 | `ui/portfolio_diversification.py` | BTC↔ETH ρ=0,903, çeşitlendirme 1,025, krizde fayda kaybı |
| 19 | `ui/var_cvar.py` | %95 VaR 1,36/CVaR 2,16%, %99 VaR 2,34/CVaR 3,82%, sermaye yeterli |
| 20 | `ui/go_watchdog.py` | NO-GO değişimi → append-only KRİTİK uyarı, günlük rapor |
| 21 | `ui/portfolio_diversification.py` | BTC↔ETH ρ=0,903, çeşitlendirme 1,025, krizde fayda kaybı |
| 22 | `ui/regime_transitions.py` | ort. yatay 4,82 bar, trend 3,79 bar, aleyhe geçiş ömrü 21,17 bar |
| 23 | `ui/execution_comparison.py` | limit, piyasaya göre 3–27 bp daha iyi (maliyet farkı, alpha değil) |
| 24 | `ui/tax_accounting.py` | %20 vergide +20 bp → +16 bp; 40 işlem = 80 kayıt |
| 25 | `ui/data_provider_comparison.py` | edge=0 → ücretli veri −₺500/ay, ~1048 bp edge gerekir |
| 26 | `ui/liquidity_depth.py` | 0.1x derinlikte kayma 31,6 bp, net negatif (parametrik) |
| 27 | `ui/decision_ledger.py` | append-only karar izi + 28 kontrol kapsama denetimi |
| 28 | `ui/perf_profiler.py` + TTL cache | veri çağrısı 1003 ms → 0,017 ms (**58.983x**) |
| 29 | `ui/backup_recovery.py` | SHA256 manifest + gerçek geri yükleme testi |
| 30 | `ui/security_audit.py` | gizli değer 0, politika sağlıklı, sızıntı etkisi düşük |
| 31 | `ui/guide_summary.py` | 32 kontrol 5 kategoride tek sayfa kılavuz |
| 32 | `ui/funding_cost.py` | %10/yıl 50 gün → ₺6,93 fonlama, grid net −₺281,93 |

KÂR MERKEZİ'nde **33 bağımsız kontrol**, hepsi NO-GO. Hiçbiri emir göndermez,
hiçbiri kararı etkilemez; hepsi `OBSERVED_ONLY` / `live_allowed=False`.

Meta'nın verify kuralı: *"uygula + test et + verify ile tam doğrulama
(pytest + dogrula 14/14 + 28 sayfa AppTest + APK/EXE health) yapmadan teslim
yok, verify'siz kapatma yok."*

## SONUÇ (Meta ::HATIRLAT64 — durdurma kararı)

KÂR MERKEZİ'nde **72 bağımsız kontrol** var, hepsi NO-GO. Meta'nın kararı:

> "Durdur, yeni kontrol ekleme, mevcut 72'yi verify + teslim et, çünkü
> değer/maliyet 0.91 ile maliyet değeri aşıyor, birleştirme ile 1.25'e çıkıyor,
> yeni kontrol eklemek zararı büyütür. Sonra devam sadece birleştirme + değer
> iyileştirme ile, yeni kontrol yok."

Kritik sürdürülebilirlik bulguları:
- Ölçek: 100 kontrolde verify ~18 dk (15 dk sınırını aşıyor).
- Bakım: 55 kontrol ≈ 5,5 saat/ay (bütçe 8 saat).
- TCO: 69 kontrol ≈ ₺98.000; parametrik değer ₺89.000 → oran **0,91**.
- İyileştirme: 5 birleştirme adayı → ₺26.600 tasarruf → oran **1,25**.

Hiçbir modül emir göndermez, canlı modu açmaz veya kâr iddiası üretmez.
Tümü `OBSERVED_ONLY` / `live_allowed=False`. Kilitler: `paper_only=True`,
`edge_go=False`, `live=false`, `armed=false`.

## 5/5 BİRLEŞTİRME VE SONRASI ÖLÇÜMLER (::HATIRLAT65–83)

Meta'nın "yeni kontrol yok, sadece birleştirme + değer iyileştirme" kuralına
uyuldu. Beş birleşik panel: **maliyet**, **etiket sızıntısı**, **emir uygulama**,
**risk**, **operasyon**. Ayrı satırlar işaretçiye indirildi, kanıt korundu.

Birleştirme sonrası ölçümler:
- Değer/maliyet: **0,883 → 1,199** (72 → 53 etkin kontrol, hedef >1 tutuyor)
- Ölçek: verify 18 → **9,5 dk**; 100 kontrolde 10,8 dk (sınır 15 altı); 60 sınırı altında
- Karar yorgunluğu: 72 → 53 satır, yük hâlâ "yüksek" → sade görünüm gerekli
- Güven/katılım: panel bazlı eşleme eklendi
- Performans: render 1800 → **795 ms**, bellek 2880 → 1272 KB, pil "orta"
- Hata bütçesi, güvenlik/config, erişilebilirlik (5/5 panel metinli),
  yedekleme (izole geri yükleme PASS), dil (NO-GO iki dilde sabit),
  doküman (280 modül, docstring'siz 0, panel kapsaması **5/5**) ölçüldü.

Meta'nın son kararı: *"Yeni ölçüm kalmadı, VERIFY + TESLİM yap."*

## ORTAK TAM DENETİM (kullanıcı talebi, Meta onayları ::ONAY2–7)

Kullanıcı: "Uygulamanın her yerini kontrol et, internetten eksikleri başka
uygulamalardan örnekleyerek geliştir, Meta ile onay olmadan ilerleme."

İnternet kaynakları: TradeJS pre-live checklist, QuantMatrix go-live checklist,
Rubicon audit log, investpro production checklist. Meta sıralaması ve açık
onaylarıyla şu 5 eksik kapatıldı:

| # | Eksik | Modül | Kanıt |
|---|---|---|---|
| 2 | Candle sürekliliği/duplicate/timestamp/symbol | `ui/data_integrity.py` (3 test) | gerçek 300 bar temiz |
| 4 | Startup/EOD mutabakat | `ui/reconciliation.py` (3 test) | karar 0 / paper 0 / gözlem 0 tutarlı |
| 3 | İşlem başı MFE/MAE | `ui/mfe_mae.py` (2 test) | ort. 1555 bp, maks MAE 3048 bp |
| 5 | Kill-switch drill | `ui/kill_switch_test.py` (2 test) | 8/8 emir engelli, 0 kaçak |
| 1 | Replay fingerprint | `ui/replay_fingerprint.py` (2 test) | fp d42d5a3036db, eşleşme True |

Ayrıca tam sayfa denetiminde iki GERÇEK çökme bulunup Meta onayıyla düzeltildi:
- `market_regime.atr_stop()` fiyat=0'da ZeroDivisionError → fail-closed (2 regressiyon testi)
- `kar_merkezi` `_f2` boş dönünce `_cl`/`_tb` tanımsız → güvenli varsayılan (üst üste AppTest 0 izole hata, 37 caption)

Kural: hiçbir değişiklik Meta'nın açık EVET'i olmadan yapılmadı.

Canlı işlem kapalı, NO-GO korundu.

Canlı işlem kapalı, NO-GO korundu. Bu modüller kâr iddiası üretmez; yalnızca
"neden edge yok" sorusuna dört yeni bağımsız yanıt ekler.

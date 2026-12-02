# UZMAN LİTERATÜRÜYLE DENETİM + FİNANSAL ANALİZ DERİNLİĞİ — 24.11.2026

## 1. Meta'nın "Üzgünüm..." mesajının nedeni
Bir teknik arıza değil; Meta'nın içerik güvenliği filtresi. "Kendimizi kandırmak"
+ "canlı emir" + finansal kayıp ifadeleri bir araya gelince son metin üretilmedi.
Ancak düşünce özeti kritik bilgiyi vermişti (meta-overfit → önkayıt + kilitli
holdout) ve bu `ui/preregistration.py` olarak uygulanmıştı. Bilgi kaybı olmadı.

## 2. İnternet uzman kaynaklarıyla kendi kodumuzun denetimi
Kaynaklar:
- Bailey & López de Prado (2014), *The Deflated Sharpe Ratio*, JPM 40(5)
- ML4T Diagnostic — "Keep trial history across research sessions"
- Oxford Significance (2021) — False Strategy Theorem, 3 bağımsız denemede güven <%95
- Bailey vd. (2016) — Backtest overfitting / BODT

### Denetim sonuçları
| Kontrol | Uzman gereği | Bizim kod | Sonuç |
|---|---|---|---|
| Pearson kurtosis (Gaussian=3) | `fisher=False` | `_moments()` z⁴ ortalaması ≈ 3 | ✅ doğru |
| Yıllıklandırma YOK | ham frekansta SR | `_sharpe()` ham mean/std | ✅ doğru |
| Deneme sayısı tüm oturumları kapsamalı | hayatta kalanlar değil, TÜM denemeler | eksikti | ❌ → **düzeltildi** |
| Etkin N (ρ tahmini) | ρ tahmini bile overfit olabilir | mevcuttu ama cezayı gevşetiyordu | ❌ → **düzeltildi** |

### Düzeltme
`grid_research.research()` artık DSR'yi şu N ile hesaplıyor:
`max(yerel seri sayısı, korelasyon-etkin N, ham grid denemesi sayısı)`.

Ölçüm:
```
defterde toplam deneme        16.310 (BIST stratejileri dahil)
grid_research:BTC_TRY denemesi   39  <- ilgili seçim egzersizi
korelasyon-etkin N                2  <- ρ tahmini güvenilmez, cezayı gevşetmeye kullanılmaz
DSR n_trials                     39
DSR                            ~0   -> NO-GO (doğru)
```

## 3. Yeni finansal analiz derinliği — `ui/financial_analytics.py`
Eksik olan ve şimdi eklenen ölçümler:
- **Ulcer Index** — drawdown derinliği + süresi (RMS)
- **Underwater profili** — max DD, en uzun su altı süre, güncel DD
- **Net beklenti güven aralığı** — nokta tahmin değil, GA (±1.96σ/√n)
- **Varyans sürüklemesi** — μ - σ²/2 (aritmetik vs geometrik büyüme)
- **Maliyet başabaş eşiği** — brüt edge maliyeti ne kadar aşmalı
- Tümü maliyet-sonrası, küçük örneklemde `reliable=False`, `live_allowed=False`

Testler: `tests/test_financial_analytics.py` → **6 passed**
Yeni sayfa: **Finansal analiz** (26. sayfa) — gerçek BTC_TRY verisiyle düğme bazlı.

## 4. Dürüst sonuç
Bu denetim ve eklemeler uygulamayı **daha doğru ölçen** hale getirdi; **daha kârlı**
hale getirmedi. Gerçek veri hâlâ NO-GO diyor: DSR ~0, OOS net negatif, işlem sayısı
eşik altında. Sistem bunu gizlemiyor; tam tersine kendi hatalarını yakalayan
kontrollerle (ön kayıt, kilitli holdout, tüm oturumları kapsayan DSR, HODL
karşılaştırması) sahte kâr iddiasını imkânsız kılıyor.

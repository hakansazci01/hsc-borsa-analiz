# SİSTEM ANALİZ RAPORU — Güçlü Yönler, Eksikler, Yetenekler ve Sınırlar

> Bu dosya **tanıtım değil, değerlendirmedir.**
> Tanıtım/envanter: `SISTEM_TANITIMI.md` · Doğrulama kanıtları:
> `reports/DOGRULAMA_RAPORU.md` · İstatistikler: `reports/FINAL_STATISTICS.md`
> · Başka AI'a verilecek denetim: `docs/BAGIMSIZ_TEST_PROMPTI.md`
>
> Tüm iddialar kaynak kod, komut çıktısı veya bağımsız denetim raporlarıyla
> desteklenmiştir. Tarih: 24.11.2026.

---

## 0. YÖNETİCİ ÖZETİ

| Soru | Dürüst cevap |
|---|---|
| Sistem çalışıyor mu? | **Evet** — 4 arka plan süreci + arayüz ayakta, 95 test + 68 bağımsız test + 14 doğrulama geçiyor |
| Gerçek para işlemi yapıyor mu? | **Hayır** — 6 katmanlı, default-deny, fail-closed kapı; ağ monkeypatch ile doğrulandı |
| Kâr odaklı mı? | **Hayır** — maliyet sonrası kanıt negatif; DSR 0,000, PBO 0,333, net expectancy −%4,18 |
| Mühendislik kalitesi nasıl? | **Güçlü** — tek execution motoru, net metrikler, kapsamlı test, şeffaf dokümantasyon |
| Alpha / strateji kalitesi nasıl? | **Zayıf** — 228 + 83 + 306 + 390 kombinasyonda doğrulanmış edge yok |
| En büyük risk nedir? | Yanlış bir GO üretmek — o da kapılarla büyük ölçüde engellendi |
| En büyük eksik nedir? | Lisanslı gerçek zamanlı veri + kanıtlanmış edge + ileri paper test sonucu |

**Tek cümlelik hüküm:** Bu proje **mükemmel bir ölçüm ve güvenlik makinesi**,
henüz **kârlı bir strateji değil**. Değeri, yanlış kararı engellemesinde.

---

## 1. YETENEK MATRİSİ (ne yapabiliyor / ne yapamıyor)

| Alan | Yapabiliyor | Yapamıyor / kapalı |
|---|---|---|
| Veri | BIST + kripto gerçek fiyat, kaynak etiketi, fallback, OHLC doğrulama, cache | Gerçek zamanlı BIST (lisanssız), point-in-time kurumsal düzeltme, short verisi |
| Sinyal | EMA/SMA/BB/RSI/MACD/OBV/VWAP skorlama, AL/BEKLE/SAT, rejim filtresi | Kesin fiyat tahmini, yatırım tavsiyesi, "eminim" iddiası |
| Backtest | next_close dolum, gap fill, komisyon+kayma+spread, max_positions, net metrikler | Kısmi dolum, emir yaşam döngüsü, BSMV/MKK, finansman, pazar etkisi |
| Araştırma | 390 kombinasyon, tüm denemeler defterde, DSR/PBO/Wilson/t-stat, 60 dk döngü | CPCV, nested CV holdout, adaptif deney tasarımı, ML model araması |
| Güvenlik | 6 katman, default-deny, STOP, phrase, env, edge, 20-CHECK, testli | Gerçek emir göndermek (kasıtlı), para çekme/transfer (kodda yok) |
| Operasyon | Watchdog (4 süreç), 00:00 yedek, sağlık, haftalık rapor, Startup otostart | Süreçlerin oturumlar arası kendiliğinden yaşaması (bazen manuel restart) |
| Arayüz | 26 sayfa, Türkçe, grafikler, sade dil sözlüğü, denetim kaydı | Mobil uygulama, çok kullanıcılı sunucu, canlı ortak oturum |
| Kâr | Ölçer, reddeder, raporlar | Kârlı sinyal üretmek (kanıt yok), getiri garantisi |

---

## 2. ARTILAR (güçlü yönler — kanıtlı)

### A1. Gerçek emir güvenliği seviyesi yüksek ★★★★★
- `ui/order_gate.py`: iki anahtar (`security.allow_real_orders=false` +
  `HSC_ALLOW_REAL_ORDERS` ayarlı değil) **VE** edge kanıtı; üçü birden olmadan RED.
- **Default-deny**: bilinmeyen POST/PUT/DELETE, `/withdraw`, `/transfer` reddedilir;
  yalnızca `GET` okumalar ve `/open/v1/user-listen-token` (salt abonelik) geçer.
- `tests/test_live_guard.py` + `tests/dogrula.py` ile `urllib.urlopen` patch'lenip
  emir çağrısı yapıldığında **ağa çıkılmadığı doğrulandı**.
- `write_edge_verdict()` korumalı alanların override'ını ValueError ile engeller;
  NaN/Inf, bayat (>7 gün), `code_version`'sız verdict NO-GO sayılır.

### A2. Tek ve tutarlı execution modeli ★★★★☆
- `ui/quant_lab.py::backtest` artık kendi motorunu değil `borsa_bot.backtest`'i
  kullanıyor; iki motorun farklı işlemler üretme hatası kalktı.
- Stop/TP çıkış tarihi artık **tetiklenen bar**, gap dolumu `min(stop, open)`,
  spread giriş/çıkışta yarım+yarım, komisyon iki yön, `max_positions` uygulanıyor.
- `net_win_rate_pct`, `net_pnl`, `total_net_pnl` gibi net metrikler üretiliyor;
  brüt kazanma oranı karar girdisi değil.

### A3. Dürüst istatistik altyapısı ★★★★☆
- DSR formülü Bailey–López de Prado ile uyumlu (periyodik SR, Pearson kurtosis,
  Euler-gamma eşik, T−1); aykırı Sharpe'lar winsorize ediliyor (eşik 1,12×10¹⁵ → 2,7657).
- PBO/CSCV logit tanımı doğru; 4 dilimli kaba hesapta PBO 0,333 ölçüldü ve
  "8 dilim için veri yetersiz" açıkça not edildi.
- Permütasyon null'u sıfır-merkezli; her permütasyon aynı Sharpe'ı üretmiyor
  (`null_std_sr > 0` zorunlu), +1 p düzeltmesi var.
- Maliyet formülü `2c + 2s + spread` — backtest ile birebir.

### A4. Sürekli araştırma ve tam deneme kaydı ★★★★☆
- `quant_lab.research()` 60 dakikada bir gerçek veriyi tarar; **başarılı ve başarısız**
  tüm denemeleri `users/trial_ledger.jsonl`'e yazar (selective reporting engeli).
- Deterministic ID ile dedupe; defter her tur 3000 satır büyümüyor.
- `users/research_snapshot.json` ve `users/edge_verdict.json` atomik yazılır.
- Kanıt tabanlı güven: net işlem getirilerinden Wilson alt sınırı + t-stat +
  örneklem küçültme; veri yoksa güven %50 / "yok" (uydurma güven yok).

### A5. Fail-closed kültür ★★★★★
- 20-CHECK kapıda 5 kontrol exception durumunda da RED veriyor.
- Test izolasyonu: 805 yol yönlendirmesi / 43 modül pozitif olarak doğrulanıyor.
- Arayüzde "kâr odaklı çalışıyor" gibi yanlış slogansal metinler kaldırıldı;
  `canli.py` artık paper-only + kanıt yok mesajı gösteriyor.

### A6. Operasyonel dayanıklılık ★★★★☆
- Watchdog 4 süreci izler (yönetici dahil), öleni geri getirir; STOP varken başlatmaz.
- 00:00 yedek (30 gün), saatlik sağlık, Pazar strateji değerlendirmesi, haftalık rapor.
- Tek başlatma mekanizması: Startup betiği; görev/Startup çelişkisi giderildi.

### A7. Test ve dokümantasyon ★★★★☆
- 95 pytest + 68 run_all + 14 bağımsız doğrulama; hepsi geçiyor.
- `SISTEM_TANITIMI.md` (194 modül envanteri), `BAGIMSIZ_TEST_PROMPTI.md`
  (31 maddelik dış denetim), `SUNU_OZETI.md`, `FINAL_STATISTICS.md`.
- Dürüst sınırlamalar açıkça yazılı (bkz. bölüm 5).

---

## 3. EKSİKLER (öncelikli)

### P0 — Kâr iddiasını engelleyen kök eksikler

| # | Eksik | Kanıt | Etki |
|---|---|---|---|
| E1 | **Doğrulanmış edge yok** | Son tur: DSR 0,000 (eşik 2,7657), PBO 0,333 (eşik 0,10), net −%4,18, güven %39 | Sistem kâr odaklı olamaz; GO verilmez |
| E2 | **Lisanslı gerçek zamanlı veri yok** | Ücretsiz BIST ~15 dk gecikmeli (İş Bankası/Matriks/FOREKS tarifeleri) | Kısa vadeli stratejiler yapısal olarak dezavantajlı |
| E3 | **Sermaye/kapasite** | ₺506 → %10 pozisyon ₺50,60; BIST asgari ₺5 komisyon = %9,9 | Küçük sermayede edge olsa bile yer |
| E4 | **İleri paper test sonucu yok** | Altyapı hazır, ≥30 işlem / aylık süreç henüz yok | Kanıt "backtest" seviyesinde kalıyor |
| E5 | **Açıklanamayan bakiye sıçraması** | `performance_summary.csv`: ₺506,33 → ₺5.525,35; `reports/capital_ledger.csv` içinde `ACIKLANAMADI` | P&L güvenilirliği zedeleniyor |

### P1 — Yöntemsel eksikler

| # | Eksik | Açıklama | Öneri |
|---|---|---|---|
| E6 | PBO 4 dilimli kaba CSCV | 8 dilim için veri yetersiz | Daha uzun veri / CPCV |
| E7 | Nested CV / dokunulmamış holdout yok | Şampiyon aynı veride seçiliyor; seçim yanlılığı korunuyor | Dış holdout'u kilitle, bir kez test et |
| E8 | Kısmi dolum / emir yaşam döngüsü backtest'te yok | Gerçek dolum farklı olabilir | Partial fill + reject + cancel simülasyonu |
| E9 | BSMV/MKK/finansman/pazar etkisi yok | Maliyet modeli eksik kalemler | Gerçek tarife + impact modeli |
| E10 | Rejim backtest'e bağlı değil | `risk_engine` rejimi UI'da kullanıyor | Rejim-koşullu backtest |
| E11 | Etkin deneme sayısı DSR'e bağlı değil | Full N kullanılıyor (muhafazakâr ama tartışmalı) | Tutarlı N/σ kaynağı veya belgelenmiş politika |
| E12 | Finansman/swaps modellenmiyor | Özellikle kısa vadeli kripto için önemli | Maliyet defterine ekle |

### P2 — Operasyon / güvenlik / UX

| # | Eksik | Kanıt / not |
|---|---|---|
| E13 | Süreçler oturumlar arası bazen ölüyor, manuel restart gerekiyor | `launch_all.py` ile yeniden başlatma yapıldı; kalıcı çözüm için Windows servisi veya görev zamanlayıcı etkinleştirilmeli (yönetici izni gerekir) |
| E14 | OneDrive altında `.streamlit/secrets.toml` | Proje kendi politikasıyla çelişiyor; taşıma kullanıcı kararı |
| E15 | API "para çekme izni kapalı" beyanı kullanıcı doğrulamasına dayalı | Kodda endpoint okuma yok; Binance TR'de izin okuyan API yok |
| E16 | Spot long-only; ayı rejiminde short yok | VIOP/enstrüman çeşitlendirmesi gerekir |
| E17 | Strateji aileleri karmaşık (EMA50 pullback + QUICK_PROFIT/grid + AMM + net-kâr) | Hangi ailenin kanıtlı olduğu belirsiz; sadeleştirme gerekir |
| E18 | PBO/DSR hesapları uygulama açılışında otomatik tetiklenmiyor | Yalnızca araştırma turunda (60 dk) güncelleniyor |
| E19 | `users/edge_verdict.json` 7 gün tazelik; GO olsa bile eskiyebilir | Yeniden doğrulama otomasyonu eklenebilir |
| E20 | Git commit yok | 100+ değişiklik çalışma ağacında; sürüm izi zayıf |

---

## 4. KÖK NEDEN ANALİZİ — NEDEN KÂR ODAKLI OLANAMIYORUZ?

```
Maliyet (%0,6 tur) > sinyal gürültüsü
        ↓
Kısa vadeli mod başa baş için %84,6 kazanma istiyor → imkânsız
        ↓
Günlük EMA50 için eşik %37,3; gözlenen %14–40 → marjinal
        ↓
Çoklu test düzeltmesi (DSR/PBO) adayları eliyor → 0 kanıtlı edge
        ↓
Lisanslı veri + yeterli sermaye yok → uygulanabilirlik zayıf
        ↓
DOĞRU SONUÇ: NO-GO (paper-only kal)
```

Matematiksel kanıt (`config.yaml` maliyetleriyle):

| Strateji | TP/SL | Başa baş kazanma | Gözlenen | Sonuç |
|---|---|---|---|---|
| SÜREKLİ KÜÇÜK KAR (1s) | %0,8 / %0,5 | **%84,6** | — | İmkânsız |
| Günlük EMA50 | %10 / %5 | **%37,3** | %14–40 | Kanıtlanmadı |

Kaynak: `docs/STRATEJI_ARASTIRMA_SONUCU.md:24-33,60-65,90-114`,
`reports/FINAL_STATISTICS.md` bölüm 3 ve 8.

**Önemli çıkarım:** Bu bir kod hatası değil; **istatistiksel ve ekonomik bir
gerçek**. Kod düzeltmesi edge yaratmaz. Edge ya veri/üstünlükle bulunur ya da
bulunamaz; sistem ikincisini dürüstçe raporluyor.

---

## 5. OLGUNLUK DEĞERLENDİRMESİ (1–5)

| Boyut | Skor | Gerekçe |
|---|---|---|
| Emir güvenliği | **5** | 6 katman, default-deny, testli, override engelli |
| Kod kalitesi / test | **4** | Tek motor, 95+68+14 test, izolasyon; bazı mock-ağır testler |
| Veri katmanı | **3** | Gerçek veri + kaynak etiketi; 15 dk gecikme, lisans yok |
| Execution simülasyonu | **4** | next_close, gap, spread, maliyet; kısmi dolum yok |
| Maliyet modeli | **4** | 2c+2s+spread doğru; BSMV/MKK/impact yok |
| İstatistik / doğrulama | **4** | DSR/PBO/Wilson/purged WF; CPCV ve nested holdout yok |
| Araştırma otomasyonu | **4** | Sürekli, defterli, snapshotlı; adaptif tasarım yok |
| Operasyon / izleme | **4** | Watchdog, yedek, sağlık; süreç ömrü sorunu |
| Arayüz / açıklanabilirlik | **4** | 26 sayfa, Türkçe, kanıt göstergeleri; ağır yapı |
| **Alpha / strateji kanıtı** | **1** | Doğrulanmış edge yok, net expectancy negatif |
| **Genel (muhafazakâr)** | **3,7 / 5** | Mühendislik güçlü, ürünün asıl amacı (kâr) kanıtlanmamış |

---

## 6. RİSK KAYDI

| Risk | Olasılık | Etki | Azaltma |
|---|---|---|---|
| Yanlış GO üretmek | Düşük | Yüksek | Edge kapısı + override engeli + bayat verdict kontrolü |
| Bozuk veri ile sinyal | Orta | Orta | Fail-closed veri kapısı, OHLC invariansları, kaynak etiketi |
| Süreçlerin durması | Orta | Düşük | Watchdog + Startup; yönetici izniyle görev etkinleştirilebilir |
| Gizli anahtar sızıntısı | Düşük | Yüksek | OneDrive dışına taşıma (kullanıcı kararı), ntfy kapalı |
| Çift emir / yetim emir | Düşük (kapalıyken) | Yüksek | Kapı kapalıyken imkânsız; açılırsa idempotency eksikliği riski |
| Aşırı optimizasyon (overfitting) | Yüksek | Orta | DSR/PBO, tüm denemelerin defteri, holdout uyarısı |
| Sermaye yetersizliği | Yüksek | Orta | Daha büyük sermaye veya farklı enstrüman (kullanıcı kararı) |

---

## 7. İDEAL SİSTEMLE KARŞILAŞTIRMA

| Yetenek | İdeal | Burada |
|---|---|---|
| Gerçek zamanlı, lisanslı veri | ✅ | ❌ (15 dk gecikmeli) |
| Point-in-time kurumsal düzeltme | ✅ | ❌ |
| CPCV / deflated Sharpe / SPA | ✅ | ⚠️ DSR + kaba PBO var, CPCV/SPA yok |
| Dokunulmamış holdout | ✅ | ❌ (seçim yanlılığı not edildi) |
| Kısmi dolum + order lifecycle | ✅ | ❌ |
| Tüm maliyet kalemleri | ✅ | ⚠️ komisyon/kayma/spread var, vergi/impact yok |
| Canlı paper-forward kanıtı | ✅ | ⚠️ altyapı var, sonuç yok |
| Fail-closed emir güvenliği | ✅ | ✅ (güçlü) |
| Deneme defteri / şeffaflık | ✅ | ✅ (güçlü) |
| Otomatik decay / yeniden doğrulama | ✅ | ⚠️ haftalık özet var, model versioning yok |

---

## 8. YOL HARİTASI (önerilen sıra)

| Adım | İş | Başarı kriteri | Tahmini efor |
|---|---|---|---|
| 1 | Lisanslı veri kararı + bütçe | Gerçek zamanlı BIST veya günlük stratejiye odak | Kullanıcı kararı |
| 2 | Nested CV + kilitli holdout | Seçim yanlılığı ölçülmüş rapor | 2–3 gün |
| 3 | CPCV / SPA ekleme | PBO 8 dilim veya CPCV ile hesaplanabilsin | 2 gün |
| 4 | Maliyet defterini tamamla (BSMV/MKK/impact) | Gerçek tur maliyeti ±%0,1 doğruluk | 1 gün |
| 5 | Paper-forward testi başlat | ≥30 işlem, net > 0, DSR eşiği korunuyor | 1–3 ay (gerçek zaman) |
| 6 | Sermaye/enstrüman kararı | BIST için ≥₺25.000 veya alternatif | Kullanıcı kararı |
| 7 | Commit + sürüm izi | Git temiz, HEAD raporlara işlenmiş | 5 dk |
| 8 | OneDrive dışı secret konumu | `.streamlit/secrets.toml` senkron dizin dışında | Kullanıcı kararı |

---

## 9. SONUÇ

**Artılar:** güvenlik, ölçüm dürüstlüğü, tek execution modeli, sürekli araştırma,
tam deneme kaydı, operasyonel izleme, kapsamlı test ve şeffaf dokümantasyon.

**Eksikler:** kanıtlanmış edge yok, lisanslı veri yok, paper-forward sonucu yok,
bazı yöntemsel kısıtlar (CPCV/holdout/kısmi dolum/vergi), sermaye yetersizliği,
OneDrive secret konumu, commit yok.

**Hüküm:** Sistem **"çalışan, hatasız, güvenli ve dürüst"** bir analiz/araştırma
platformudur; **"kâr odaklı"** değildir ve olması için gereken şey daha fazla
emir kodu değil, **maliyet sonrası kanıtlanmış bir edge** ve uygun veri/sermayedir.
Kanıt gelene kadar paper-only + NO-GO doğru ve güvenli durumdur.

---

## 10. NASIL TEST EDİLİR / DOĞRULANIR

```powershell
cd 'C:\Users\hakan\OneDrive\Desktop\al sat boto'
.\.venv\Scripts\python.exe tests\dogrula.py
.\.venv\Scripts\python.exe -m pytest tests -q
.\.venv\Scripts\python.exe tests\run_all.py
```

Detaylı 31 maddelik dış denetim için: `docs/BAGIMSIZ_TEST_PROMPTI.md`.
Bu dosyayı `SISTEM_TANITIMI.md` ile birlikte okuyun: biri **ne var**, diğeri
**ne kadar iyi / ne eksik** sorularını cevaplar.

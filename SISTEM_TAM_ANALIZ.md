# SİSTEMİN TAM ANALİZİ — Ne Yapıyor, Ne Yapmıyor, Neden?

> Bu dosya, başka bir yapay zekâya (Meta) veya denetçiye verilebilecek
> **uçtan uca, kanıtlı** bir açıklamadır. Meta'nın `08_TEKL_MANTIK_DUNYA_GENELI_ANLIK_ALSAT.md`
> dosyasındaki ilkelerle karşılaştırma Bölüm 6'dadır. Tarih: 24.11.2026.

---

## 1. Tek cümlelik öz

**Bu sistem, Binance TR `BTC_TRY` için tek kurallı bir spot grid stratejisini gerçek fiyatla izleyen, her emri tek kapıdan geçiren, kanıt yoksa emri reddeden, tüm hatalarını görünür kaydeden bir "ölçen + koruyan" altyapıdır. Kâr üretmez; kâr iddiasını sınar.**

Bugünkü karar: **NO-GO** (paper işlem kanıtı yok, DSR 0,000, PBO 0,333, net expectancy −%4,18).

---

## 2. Uçtan uca akış (gerçek çalışma)

```mermaid
flowchart TD
  A[Binance TR fiyat/mum/bakiye] --> B[Veri kapısı\nkaynak+tazelik+OHLC]
  A2[Makro takvim / dünya bağlamı\nSALT OKUNUR, emir kaynağı DEĞİL] --> C[Bağlam paneli]
  B --> D[ Tek mantık: BTC_TRY dar spot grid\ngrid sermaye+min emir+komisyondan türetilir]
  D --> E[Tek emir kapısı order_gateway\nLIVE+ARMED+insan onayı+limit+kill-switch\n+mutabakat+tazelik]
  E -->|RED| F[Hata Panosu + append-only audit\nne oldu / neden / ne yapıldı]
  E -->|GEÇerse| G[Binance TR emir\nBUGÜN KAPALI]
  D --> H[Paper-forward defteri\n30 işlem + net>0 + 2 rejim şart]
  H --> I[Edge verdict GO/NO-GO\nweekly insan denetimi de şart]
  I --> E
  D --> J[Günlük öz sermaye\nhaftalık denetim + runbook]
```

---

## 3. Katman katman "tam olarak ne oluyor?"

### 3.1 Başlatma (Faz 0)
- `HSC_Bot_Start.bat` → `launch_all.py` → 4 süreç: `watchdog_runner`, `tr_runner`,
  `autonomous_scheduler`, `autonomous` + Streamlit (artık **19 sayfa**).
- Startup'ta `LIVE=false`, `BOT_LIVE_CONFIRM=0`, `trading.armed=false` doğrulanır.
- Çalışma ağacının yedeği alındı: `reports/FAZ0_YEDEK_*.zip` (1110 dosya, secret/venv hariç).
- Kill-switch/HALT aktifse hiçbir süreç başlatılmaz.

### 3.2 Veri (yalnızca Binance TR)
- Tüm fiyat/mum/derinlik/bakiye/emir verisi **www.binance.tr** üzerinden; `api.binance.me`
  üretim kodundan kaldırıldı (kaynak taraması: 174 dosya, 0 yasaklı desen).
- Fiyat 10 sn'den eskiyse **bayat**, emir RED. Veri yoksa "çöküş yok" denmez; alım engellenir.
- -1021 (saat sapması) → saat senkronu doğrulanmadan emir yok. 429 → HALT, retry/spam yok.
- Dünya/makro verisi **salt okunur bağlam** olarak ayrı tutulur; emir kaynağı olamaz.

### 3.3 Tek mantık (Faz 3)
- Parite sabit: **BTC_TRY**. Strateji: dar spot grid.
- Grid aralığı = `max(4×komisyon, 2×spread, config çarpanı × gidiş-dönüş maliyet)`;
  katman sayısı sermaye ve minimum emir tutarından türetilir; videodan kopya yok.
- Fiyat aralıktan çıkarsa **yeni kademe açılmaz**, mevcut kademeler kurallı kapanır;
  aralık otomatik genişlemez, katman otomatik çoğalmaz.
- Martingale yok (zararda ek alım engelli), kaldıraç/vadeli/short yok,
  RSI/EMA sinyali tek başına emir nedeni değil.

### 3.4 Tek emir kapısı (Faz 1)
- `ui/order_gateway.py` içinde tek `/open/v1/orders` literal; diğer modüller gateway'i çağırır.
- Sıralı kontroller: LIVE+ARMED+env → 2 adımlı insan onayı → kill-switch/HALT →
  TR sembol formatı → whitelist (BTC_TRY) → tutar/adet/minNotional/step/tick →
  referans fiyat + collar + tazelik → fat-finger → merkezi pozisyon sayacı →
  hız limiti → seans → **mutabakat**.
- Her ret, bir **neden kodu**yla (`not_armed`, `filters_missing`, `stale_data`,
  `reconciliation_missing`, `notional_limit`, …) append-only kayda yazılır.

### 3.5 Emir bütünlüğü
- Deterministik `intent_id` (strateji+symbol+bar+taraf+hesap) ve `newClientOrderId`;
  retry aynı ID ile, yeni ID üretilmez.
- Timeout/5xx = **UNKNOWN**, "başarısız" değil; önce açık emirler/dolumlar sorgulanır;
  çözülmeden aynı sembolde yeni emir yok.
- Pozisyon **gerçekleşen adetle** (`executedQty`) hesaplanır; kısmi dolum ayrı izlenir.
- Başlangıçta + UNKNOWN sonrası mutabakat zorunlu; borsa doğru kabul edilir, sapma → HALT.

### 3.6 Risk ve frenler
- `day_open_balance` gün başında bir kez sabitlenir, gün içinde yükselmez;
  `day_peak_balance` her gün sıfırlanır; limit okunamazsa/sıfırsa **fail-closed**.
- Günlük zarar %2, toplam düşüş %5, 3 ardışık stop → 24s HALT, 5dk'da 5 ret/429/5xx → HALT,
  veri kesintisi ve pozisyon sapması → HALT.
- Kill-switch tek dosya: `users/KILL_SWITCH`; silen kod yok, watchdog başlatmaz, ≤5 sn etki.

### 3.7 Ölçüm, denetim, insan
- Günlük öz sermaye = **nakit + açık pozisyon güncel değeri**; açık zarar gizlenmez;
  komisyon/net K/Z/döngü/ret/HALT/maxDD + önceki günle karşılaştırma.
- Haftalık **imzalı** insan denetimi (6 maddelik checklist) yoksa sistem "her şey yolunda" demez;
  edge GO'su bile verilmez.
- Hata Panosu: RET, HALT, UNKNOWN, mutabakat uyuşmazlığı, 429, 5xx için 24s/7g sayıları,
  **0 değerleri dahil**; her hata "ne oldu / neden oldu / ne yapıldı" üçlüsüyle maskeli kayda yazılır.
- Bildirimler yalnızca durum metni: bakiye/K/Z/emir ID/miktar **asla** gönderilmez.

---

## 4. Sistemin KESİN yapmadıkları (güvenlik garantisi)

Gerçek emir gönderemez (kapılar kapalı) · para çekemez/transfer edemez · global Binance'e emir
yapamaz · kaldıraç/vadeli/short kullanamaz · otomatik onay üretemez · kill-switch'i silemez ·
gateway dışından emir gönderemez · `intent_id`'siz emir gönderemez · UNKNOWN sonrası reconciliation
olmadan devam edemez · bayat/eksik veriyle işlem yapamaz · limit okunamazken fail-open olamaz ·
bilinmeyen yazma endpoint'ine izin veremez · sırları logda/Git'te/bildirimde gösteremez.

---

## 5. Şu anki ölçümler (kanıt)

| Ölçü | Değer | Eşik | Sonuç |
|---|---|---|---|
| Edge kapısı | NO-GO | GO | ❌ |
| DSR | 0,000 | ≥0,95 | ❌ |
| PBO | 0,333 (son snapshot) | <0,10 | ❌ |
| Net expectancy | −%4,18 | >0 | ❌ |
| Paper-forward işlem | **0** | ≥30 | ❌ |
| Haftalık imzalı denetim | yok | var | ❌ |
| Canlı geçiş | `paper / allowed=False` | — | kilitli |
| Testler | 294 pytest + 14 doğrulama | hepsi geçmeli | ✅ |
| Süreçler | 4/4 canlı + 19 sayfa | — | ✅ |

---

## 6. Meta'nın "Tek mantık" dosyasıyla karşılaştırma

| Meta ilkesi | Buradaki karşılığı | Uyum / çözüm |
|---|---|---|
| Veri: dünya geneli, anlık | Binance TR **emir verisi** + dünya/makro **salt okunur bağlam** | ✅ "Dünyayı izle, TR'de tek yerden işlem yap." Global fiyat emir kaynağı olamaz (kesin yasak). Ücretsiz veri ~15 dk gecikmeli; anlık veri lisanslı. |
| Karar: tek | Tek strateji: BTC_TRY spot grid; karar tek kapıda | ✅ |
| Emir: tek | `order_gateway.py` tek modül | ✅ grep ile kanıtlı |
| Coin: tek | `BTC_TRY` sabit, diğerleri reddedilir | ✅ |
| Sermaye: küçük dilim | `initial_capital_try=506,33`, kademe başına min emirden türetilir | ✅ |
| Fren: 4 kilit | LIVE+ARMED · insan onayı · kill-switch · edge/weekly denetim (ayrıca mutabakat, tazelik, limitler) | ✅ daha da sıkı |
| "Bir günde kazanılmaz, bir günde eritilir" | Maliyet matematiği: kısa vadeli mod %84,6 kazanma ister; grid aralığı ≥4× komisyon | ✅ aynı gerçek |
| "14 günlük paper raporu" | 14 günlük **rolling** rapor eklendi; **AMA** internet kanıtıyla 14 gün tek başına yeterli değil → ≥30 işlem + ≥2 rejim + aykırı değer/kural uyumu kontrolleri de şart | ⚠️ Meta'nın süre fikri korundu, standart düşürülmedi |

**Internet kaynakları (2026):** paper geçişi takvim değil **örneklem** ile ölçülür; taban 30 tamamlanmış işlem,
daha iyisi 50+ ve en az iki piyasa rejimi; tek işlem toplam kârın %30'unu aşarsa sonuç aykırı
değerlere bağımlıdır; kural uyumu %90+ olmadan "kanıt" sayılmaz. Bu yüzden 14 günlük rapor
**bilgi**, GO kapısı **30 işlem + rejim + denetim** olarak kaldı.

---

## 7. Meta ile çalışma önerisi (pratik)

1. Meta'ya bu dosyayı ve `DENETIM_PAKETI.zip` içindeki kanıtları verin; o fikir/eleştiri üretsin.
2. Meta'nın önerdiği kural değişikliklerini **doğrudan uygulamayın**; önce bu sistemdeki
   `compliance.source_scan()` + `grid_contract()` + edge kapılarıyla çatışıp çatmadığını sorun.
3. Meta "global/anlık veri" ısrar ederse: **emir verisi TR, bağlam verisi dünya** ayrımını koruyun.
4. Benim tarafımdan çıkan her yeni kod, test + log kanıtıyla aynı pakete eklenir; canlı yine kapalı kalır.

---

## 8. Dürüst sonuç

Sistem **mühendislik olarak güçlü, kâr kanıtı olarak boş**. Meta'nın da yazdığı gibi ilk iş para
kazandırmak değil, **para erittirmemek**. O yüzden paper defteri, haftalık imza ve 30 işlem
kanıtı gelene kadar sistem sizi koruyor: **paper-only + NO-GO**. Bu bir başarısızlık değil,
pahalı bir hatanın önlenmesidir.

Doğrulama için: `python tests\dogrula.py` → 14/14 PASS ve `reports/DOGRULAMA_RAPORU.md`.

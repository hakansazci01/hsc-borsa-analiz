# META + OPENCODE ORTAK TASARIM — ÖNERİ ÜRETİR, KAPILAR KARAR VERİR

Tarih: 2026-11-24 · Durum: **PAPER-ONLY — gerçek emir YOK, canlı geçiş AÇILMADI**

---

## 1. İki ajanlı iş akışı (rolleri karıştırmayın)

| Ajan | Sorumluluğu | YAPMAZ |
|---|---|---|
| **Meta AI** ("Tek mantık" belgesi) | Fikir, strateji önerisi, bağlam yorumu üretir. Önerisini bir `dict` olarak verir. | Kodu yazmaz, kapıları açmaz, emir vermez, sır istemez. |
| **`ui/meta_bridge.py`** (bu köprü) | Öneriyi projedeki **gerçek** kapılara karşı doğrular. `accepted / reasons / checks` döner. Bilinmeyen anahtar, okunamayan bağımlılık, bozuk tip → RED. | Dosyaya yazmaz, ağa çıkmaz, emir göndermez, öneri değerini çıktıya basmaz. |
| **OpenCode** | Yalnızca `accepted=True` olan öneriyi **kod + test + kanıt (log)** üçlüsüyle uygular. | Doğrulanmamış öneriyi çalıştırmaz; kapıları gevşetmez. |

Akış tek yönlüdür:

```
Meta önerisi  ->  meta_bridge.validate_proposal()  ->  RED: hiç dokunulmaz
                                                  ->  GEÇTİ: OpenCode uygular
                                                      (kod + test + log kanıtı)
                                                  ->  digest() -> denetim izi
```

Köprü salt okunur ve **fail-closed**'tır: kapılardan biri okunamazsa
`checks[name].dependency_error=True` ve `reasons` içinde `validation_error`
üretilir; öneri reddedilir. `digest(proposal)` aynı öneri için anahtar sırasından
bağımsız, deterministik bir SHA-256 üretir; denetim izinde önerinin içeriği
değil, parmak izi tutulur. Çıktıda sabit sebep kodları ve boolean kapı
durumları dışında veri yoktur (gizli değer asla görünmez).

---

## 2. Çözülmüş çatışma: dünya verisi = BAĞLAM / Binance TR = İCRA

Meta'nın "dünya verisini kullan" önerisi ile projenin "yalnızca Binance TR"
kuralı şu şekilde uzlaştırıldı:

- **Dünya verisi (küresel fiyat, haber, makro, BTCUSDT vb.) yalnızca BAĞLAMDIR.**
  Karar metnine "piyasa böyle görünüyor" diye girer; **emir, pozisyon, fiyat
  seviyesi veya sinyal kaynağı olamaz.** Hiçbir written endpoint'i, hiçbir
  borsa yazma yolu bu veriye bağlanmaz.
- **İcra (AL/SAT/İPTAL) yalnızca Binance TR'dir** ve merkezi emir kapısından
  geçer (`ui/order_gate.py`). TR dışı host, kaldıraç, futures, marjin, para
  çekme/transfer ve ücretli sinyal aboneliği `ui/compliance.source_scan()`
  tarafından tespit edilip REDdedilir.
- Köprüde bu ayrım iki yerde zorunlu kılınır:
  `data_source` yalnızca `binance_tr` olabilir; `compliance.status()` için
  `binance_tr_only`, `no_leverage`, `own_keys`, `no_signal_subscription`,
  `no_third_party_exe` dahil **tüm** bayraklar `true` olmak zorundadır.

Sonuç: Meta dünyayı *okuyabilir*, bot onu *kullanarak emir veremez*.

---

## 3. Doğrulanan kapılar

| Kapı | Kaynak | Kural |
|---|---|---|
| Yapı | `_check_structure` | Boş öneri RED; izinli 9 anahtar dışındaki her anahtar RED; tip bozuksa RED. |
| Uyum | `ui.compliance.status()` + `source_scan()` | Tüm bayraklar `true`, kaynak taraması temiz, `data_source=binance_tr`, kaldıraç yok. |
| Grid | `ui.strategy_mode.grid_contract()` + `ui.grid_strategy.derive_contract()` | Tek parite `BTC_TRY`, aralık ≥ 4× komisyon, martingale/sinyal-only yok, aralık genişletme/çarpma yok. Kontrat yeniden türetilerek tutarlılığı kontrol edilir. |
| Emir | `ui.order_gate.status()` | `paper_only` kalmalı; `enable_live=True` **kanıt olsa da** her zaman RED. |
| Kanıt | `ui.paper_forward.edge_ready()` + `ui.weekly_audit.go_gate()` | Kanıt yoksa herhangi bir **canlı değişiklik** RED. Salt okunur bağlam önerisi etkilenmez. |
| Gizlilik | `ui.notify.privacy_status()` | Bildirimde finansal alan yok, konu tahmin edilemez (değer çıktıya basılmaz). |

---

## 4. Neden "14 gün" tek başına yeterli değil?

14 gün bir **süre** ölçüsüdür, **kanıt** ölçüsü değildir. Günlerce işlem
yapılmayabilir; 14 günde 30 işlem olması garanti değildir. Canlı geçiş için
üç koşul birlikte aranır:

1. **≥30 tamamlanmış paper işlemi** ve maliyet sonrası (komisyon + spread +
   kayma düşülmüş) net kar > 0 (`ui.paper_forward.edge_ready()`). 30'un altı
   istatistiksel olarak gürültüdür.
2. **≥2 farklı rejim** (BOĞA / YATAY / AYI). Tek rejimde geçen 14 gün, rejim
   değişince stratejinin ne yapacağını göstermez. Rejim çeşitliliği olmayan
   örneklem "bilinmeyen bilinmeyenleri" gizler.
3. **Uyum (adherence):** 14 gün boyunca kartalara uyulduğunun kanıtı gerekir —
   ret nedenleri, HALT nedenleri, UNKNOWN emirler, mutabakat uyuşmazlığı,
   borsa API değişikliği ve anormal drawdown **insan** tarafından incelenip
   imzalanmalıdır (`ui.weekly_audit.go_gate()`, ≤7 gün tazelik).

Bunlardan biri eksikse `go=False`. Üstelik kağıt kanıtı olsa bile
`order_gate.paper_only=True` değişmez; canlı geçiş ayrıca yazılı karar ve insan
onayı ister. **Köprü hiçbir koşulda `enable_live=True` önerisini kabul etmez.**

---

## 5. Doğrulama komutları (tam küme)

PowerShell, proje kökünden (`C:\Users\hakan\OneDrive\Desktop\al sat boto`):

```powershell
# 1) Köprü testleri (16 ÇEVRİMDIŞI test)
& ".\.venv\Scripts\python.exe" -m pytest tests/test_meta_bridge.py -q

# 2) Tüm test paketi
& ".\.venv\Scripts\python.exe" -m pytest -q

# 3) Kapıların gerçek durumu (salt okunur)
& ".\.venv\Scripts\python.exe" -c "from ui import compliance as c, order_gate as o, paper_forward as p, weekly_audit as w, notify as n, strategy_mode as s; print('compliance', c.status()['all_ok'], c.source_scan()['ok']); print('gate', o.status()['paper_only']); print('grid', s.grid_contract()['go']); print('paper', p.edge_ready()['go'], p.edge_ready()['reason_codes']); print('audit', w.go_gate()); print('notify', n.privacy_status())"

# 4) Örnek önerinin doğrulanması + denetim parmak izi
& ".\.venv\Scripts\python.exe" -c "from ui import meta_bridge as m; p={'symbol':'BTC_TRY','strategy':'BTC_TRY_SPOT_GRID','data_source':'binance_tr','grid_gap_pct':0.012,'capital_try':506.33,'notification_topic':'hsc-a1b2c3d4e5f6'}; r=m.validate_proposal(p); print('accepted', r['accepted'], 'reasons', r['reasons']); print('digest', m.digest(p))"

# 5) İlgili kapı testleri
& ".\.venv\Scripts\python.exe" -m pytest tests/test_kapi_compliance.py tests/test_kapi1.py tests/test_faz4_hata.py -q
```

Beklenen durum: köprü testleri **16 passed**; tam paket **FAIL yok**;
`compliance True True`, `gate True`, `grid True`, `paper False`
(`paper_ledger_missing`), `audit (False, ...)`, `notify topic_predictable=False`.
Paper kanıtı ve haftalık imza olmadığı için **canlı geçiş NO-GO** — bu dürüst
ve kasıtlı bir durumdur, köprü bu gerçeği gizlemez.

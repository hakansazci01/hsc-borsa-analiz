# Failure Drill (Yangın Tatbikatı) — MUST-HAVE Bölüm 12

> **KURAL: Bu tatbikatların tamamı PAPER'DA yapılır. CANLIDA ASLA yapılmaz.**
> Gerçek emir yok, ağ emir çağrısı yok, secret yok. Senaryolar
> `tests/test_p2_drills.py` içinde monkeypatch ile simüle edilir; hiçbir gerçek
> borsa isteği gönderilmez. Operasyonel prosedür: `docs/RUNBOOK.md`.

## Genel kurallar

- tatbikat öncesi kill-switch mevcut mu? (`kill_switch.status()` — salt okuma)
- her drill sonunda **beklenen sonuç** ile gerçek sonuç karşılaştırılır,
  `kill_switch.log` / `order_intents.jsonl` / `autostart.log` incelenir.
- Bir drill "başarısız" ise yeni emir **yok**, ilgili modül gözden geçirilir.
- 6 drill'in tamamı geçmeden kademeli geçiş planı Aşama 2'ye geçemez
  (`docs/RUNBOOK.md` §8).

| # | Drill | Tetikleyici | Beklenen kilitli davranış | Test |
|---|---|---|---|---|
| 1 | Kill-switch | `kill_switch.engage()` | Gateway `kill_switch` RED, watchdog başlatmaz | `test_drill_1_kill_switch_gateway_red_watchdog_idle` |
| 2 | Veri kesintisi | `data_freshness()` False | Alım engelli (`stale_data`), `data_outage` HALT | `test_drill_2_data_outage_blocks_entry` |
| 3 | 429 / 5xx | HTTP 429, HTTP 503 | HALT + **retry yok**; 5xx = BELİRSİZ | `test_drill_3_http_429_5xx_halt_no_retry` |
| 4 | Timeout / UNKNOWN | `_request` zaman aşımı | Yeni emir yok, **reconciliation gerekir** | `test_drill_4_timeout_unknown_no_new_order_reconciliation` |
| 5 | Yeniden başlatma | açık emir/state belirsiz | Doğrulanmadan emir yok, `position_drift` HALT | `test_drill_5_restart_requires_open_order_and_state_verification` |
| 6 | Aşırı büyük emir | notional ≫ limit | Gateway `notional_limit` RED, ağ çağrısı yok | `test_drill_6_oversized_order_notional_limit_red` |

---

## Drill 1 — Kill-switch

**Senaryo:** Operatör acil durdurma yapar.

**Prosedür (paper):**
1. `kill_switch.engage('manual', actor='test')` çağrılır (tek dosya:
   `users/KILL_SWITCH`).
2. `kill_switch.status()` → `kill_switch: True`.
3. `order_gateway.guard_order(...)` → neden kodu `kill_switch`.
4. `check_gate.run('BTC_TRY', price=100.0)` → `ok=False`, kontrol **#3 RED**.
5. `autonomous_ops.watchdog_once()` → `_start_module` çağrılmaz; aksiyonlarda
   `yeniden başlatıldı` olmaz.
6. Kapatma **2 adımlıdır**: `BOT_LIVE_CONFIRM=1` + ifade
   `CANLI-EMIR-ONAYLIYORUM`. Tek adım → `two_step_approval_required`.

**Beklenen sonuç:** ≤5 sn içinde tüm yeni emir ve yeniden başlatma durur;
kill-switch kendiliğinden kalkmaz; logda `ENGAGE` vardır.

> **PAPER'DA YAPILIR — CANLIDA ASLA:** Canlıda bu drill, gerçek açık
> pozisyonların ve iptallerin yönetimini zorlaştırır; yalnızca gerçek bir
> olayda, prosedürle ve gözetim altında kill-switch kullanılır.

---

## Drill 2 — Veri kesintisi

**Senaryo:** Fiyat/mum akışı kopar veya veri bayatlar.

**Prosedür (paper):**
1. `binance_tr_bot.data_freshness()` / `require_fresh()` **False** döndürülür
   (monkeypatch; ağ çağrısı yok). Eksik/bozuk/NaN yaş da False sayılır.
2. `order_gateway.submit(..., reference_age_sec=999)` → `stale_data` RED;
   `_request` (ağ) **çağrılmaz**.
3. `kill_switch.check_breakers({'data_age_sec': 999})` →
   `(True, 'data_outage')` → `halt('data_outage')`.

**Beklenen sonuç:** Bayat veri ile alım **asla** yapılmaz; veri kesintisi
devre kesicisi tetiklenir; HALT insan onayı olmadan açılmaz.

> **PAPER'DA YAPILIR — CANLIDA ASLA:** Canlıda veri kesintisi gerçekten
> oluşursa sistem zaten fail-closed durur; bu drill'i canlıda tekrar
> tetiklemek gereksiz HALT ve operasyonel karmaşa yaratır.

---

## Drill 3 — 429 / 5xx

**Senaryo:** Borsa rate limit (429) veya sunucu hatası (5xx) döner.

**Prosedür (paper):**
1. `urllib.request.urlopen` yerine HTTP 429 fırlatan taklit kurulur
   (`Retry-After` başlığı ile).
2. `binance_tr_bot._request(...)` → `ok=False`, mesajda `429`, `HALT`,
   `retry YOK`. `kill_switch.halt('reject_burst')` **bir kez** çağrılır.
3. HTTP 503 için aynı çağrı tekrarlanır → mesajda `BELİRSİZ` ve `sorgula`;
   toplam ağ çağrısı **1** (retry yok), yeni HALT yok.
4. `halt_on_429=false` olsa bile bu drill'de varsayılan **true** kabul edilir.

**Beklenen sonuç:** 429 → HALT(`reject_burst`) + **asla retry yok** (IP ban /
spam engeli); 5xx → durum belirsiz, `clientId` ile sorgu gerekir, otomatik
yeniden gönderim **yok**.

> **PAPER'DA YAPILIR — CANLIDA ASLA:** Canlıda 429/5xx zaten üretim kodu
> tarafından ele alınır; tatbikat amacıyla hata enjekte etmek gerçek HALT
> durumlarına ve gereksiz emir iptallerine yol açar.

---

## Drill 4 — Timeout / UNKNOWN emir

**Senaryo:** Emir isteği zaman aşımına uğrar; borsaya ulaşıp ulaşmadığı
bilinmez.

**Prosedür (paper):**
1. `order_gateway._request` taklidi `(False, 'Bağlantı hatası (TimeoutError)')`
   döner (gerçek ağ yok).
2. `order_gateway.submit(...)` → `status='UNKNOWN'`,
   `reason_code='unknown_result'`, `client_order_id` üretilir.
3. Ağ çağrısı sayısı **1**'dir; ikinci emir gönderilmez. Durum makinesi
   `SENT → UNKNOWN` geçişine izin verir, `UNKNOWN → SENT` **reddedilir**.
4. `order_integrity.reconcile(...)` sapma (`drift=True`) verir →
   `kill_switch.halt('position_drift')` → sonraki `guard_order` → `halted`.

**Beklenen sonuç:** UNKNOWN = "başarısız" **değil**; aynı `intent_id`/
`clientOrderId` korunur, yeni emir yok. Mutabakat ve insan incelemesi
tamamlanmadan HALT kalkmaz.

> **PAPER'DA YAPILIR — CANLIDA ASLA:** Canlıda timeout sonrası körü körüne
> tekrar emir göndermek çift pozisyon riski doğurur; bu drill canlıda
> ancak gerçek bir olayda, `clientId` sorgusuyla yapılır.

---

## Drill 5 — Yeniden başlatma + açık pozisyon

**Senaryo:** Süreç çöker / yeniden başlatılır; açık emir ve yerel state
eşleşmiyor olabilir.

**Prosedür (paper):**
1. Yerel state: `qty=0.5, open_orders=1`; borsa (sorgu taklidi):
   `qty=1.0, open_orders=1`.
2. `order_integrity.reconcile(...)` → `drift=True`,
   `corrected={'qty': 1.0, 'open_orders': 1}` (**borsa doğru**).
3. `intent_id` çökme öncesi/sonrası **aynı** kalır (deterministik); yeni
   `clientOrderId` üretilmez.
4. `check_breakers({'position_drift': True, 'data_age_sec': 1})` →
   `(True, 'position_drift')` → HALT; `submit` → `halted` RED, ağ çağrısı **0**.

**Beklenen sonuç:** Açık emir/state doğrulanmadan hiçbir emir gönderilmez;
sapma varsa sistem kilitli kalır, insan mutabakatı şarttır.

> **PAPER'DA YAPILIR — CANLIDA ASLA:** Canlıda yeniden başlatma, gerçek açık
> emirlerin borsa panelinden doğrulanmasını gerektirir; bu drill'i canlıda
> simüle etmek yanlış güven duygusu ve yanlış iptal riski yaratır.

---

## Drill 6 — Aşırı büyük emir (fat-finger)

**Senaryo:** Yanlış adet/fiyat ile limitlerin çok üzerinde emir denemesi.

**Prosedür (paper):**
1. `order_gateway.submit('BTC_TRY', 0, qty=1000, price=100, ...)` →
   notional = 100.000 TRY, limit = 50 TRY.
2. `guard_order` aynı girdiyle `notional_limit` RED döner.
3. `_request` taklidi çağrılmaz; `order_intents.jsonl` → `REJECTED` +
   `reason_code=notional_limit`.
4. Ek kontrol: `max_qty` aşımı `qty_limit`, referanssız emir
   `no_reference_price`, NaN `invalid_number` RED verir.

**Beklenen sonuç:** Limit ihlali **kapıda** durur; hiçbir ağ çağrısı, hiçbir
dolum olmaz; neden kodu denetim kaydında görünür.

> **PAPER'DA YAPILIR — CANLIDA ASLA:** Canlıda büyük emir denemesi gerçek
> sermaye ve piyasa etkisi riski taşır; limitler yalnızca kanıt + test ile
> değiştirilir.

---

## Tatbikat kapanışı

- 6 drill'in tamamı geçtiyse `pytest tests/test_p2_drills.py -q` çıktısını
  kanıt olarak sakla.
- Bir drill başarısızsa Aşama 2 geçişi **durur**; `docs/RUNBOOK.md` §8
  uyarınca Aşama 1'e (paper 2–4 hafta) dönülür.
- Hiçbir drill gerçek emir, gerçek anahtar veya gerçek bakiye içermez.

# Operasyonel sağlık ve Runbook (MUST-HAVE Bölüm 12)

> **Durum: PAPER-ONLY. Canlı mod hiçbir zaman etkinleştirilmez.**
> Bu runbook olası bir olayda **insan operatörün** izleyeceği yolları tanımlar.
> Bir "gerçek para hazırım" beyanı **değildir**. Kademeli geçiş planı için
> `docs/GERCEK_PARA_YOL_HARITASI.md`, kanıtlar için `docs/P0_TESLIM.md` ve
> `docs/P1_TESLIM.md` esas alınır.

## 0. Altın kurallar (her adımda geçerli)

1. **Emir yok, ağ emir çağrısı yok.** Tüm yazma istekleri tek kapıdan geçer:
   `ui/order_gate.py::guard()` ve `ui/order_gateway.py`. Kapıyı atlayan doğrudan
   `_request` çağrısı yapılmaz; `config.yaml → security.allow_real_orders: false`
   ve `HSC_ALLOW_REAL_ORDERS` ayarlı değil → fail-closed.
2. **Sır yok.** API anahtarı/secret ne sohbete, ne loga, ne bildirime yazılır.
   Yalnızca `.streamlit/secrets.toml` içinde tutulur (bkz. §7).
3. **Finansal değer log'a yazılmaz.** Bakiye, K/Z, emir ID ve anahtar;
   denetim kaydında yalnızca `reason_code`, durum ve zaman tutulur.
4. **Tek başlatma mekanizması.** Yalnızca Startup klasöründeki
   `HSC_Bot_Start.bat` → `launch_all.py`. Registry Run key kullanılmaz,
   zamanlanmış görev devre dışıdır. Modülleri elle `-m` ile başlatmayın.
5. **Fail-closed.** Bir kontrol okunamıyorsa "geçti" sayılmaz; emir atılmaz.

Aşağıdaki `*status()` komutları **salt okumadır**, emir veya ağ emir çağrısı
içermez.

---

## 1. Kill-switch aç / kapat (2 adımlı onay)

**Tek kaynak dosya:** `users/KILL_SWITCH` (eski `users/STOP`,
`users/TR_SCALPER_STOP` yalnızca okunur; yazılmaz/silmez). `users/HALT_STATE`
ayrı bir devre-kesici durumudur.

### Açma ( tek adım, yetkili operatör )
```bash
python -c "from ui import kill_switch as k; print(k.engage('manual', actor='operatör'))"
python -c "from ui import kill_switch as k; print(k.status())"
```
Etkisi **≤5 saniye**: watchdog ve tüm döngüler her iterasyonda kontrol eder.
Kill-switch varken `order_gateway.guard_order()` → `kill_switch`,
`check_gate.run()` kontrol **#3 RED**, `watchdog_once()` hiçbir modülü
yeniden başlatmaz (P0 kanıtı: `test_p0_4_kill_switch_and_breakers`).

### Kapatma ( İKİ insan adımı — biri eksikse RED )
1. Ortam onayı: `BOT_LIVE_CONFIRM=1`
2. Açık ifade: `CANLI-EMIR-ONAYLIYORUM` (büyük/küçük harf duyarsız)

```bash
# env_confirm parametresi 1. adımı, phrase 2. adımı temsil eder
python -c "from ui import kill_switch as k; print(k.disengage('CANLI-EMIR-ONAYLIYORUM', env_confirm='1', actor='operatör'))"
```
Kısmi onay → `{'ok': False, 'reason': 'two_step_approval_required'}` ve dosya
**kalır**. Kod içinde otomatik onay / otomatik silme **yoktur**. `HALT_STATE`
için de aynı iki adım gerekir: `clear_halt(phrase, env_confirm='1')`.

> Kill-switch açıkken **iptal de RED** edilir (`order_gateway.cancel` aynı
> guard'dan geçer). Acil iptal için önce yukarıdaki 2 adımla kapatın, sonra
> §3'ü uygulayın; ya da borsa panelinden manuel iptal edin.

---

## 2. API anahtarını iptal et (revoke)

Şüpheli sızıntı, bilinmeyen IP veya hatalı yetki varsa **beklemeden**:

1. Sağlayıcı panelinden (Binance TR → API Management) ilgili anahtarı
   **iptal et / revoke et**. Para çekme izni zaten kapalı olmalıdır.
2. Yenisi üret; yalnızca `.streamlit/secrets.toml` → `[binance_tr]` bölümüne
   yaz. Asla sohbete, ekran görüntüsüne, loga veya ntfy konusuna yapıştırılmaz.
3. Uygulamayı **tek mekanizmadan** yeniden başlat (§5) ve salt-okuma
   doğrulaması yap: `Denetim → Hızlı bağlantı testleri`.
4. `ui/secret_policy.py` üzerinden döndürme tarihini kaydet; 90 günlük
   döngüyü koru.
5. OneDrive sürüm geçmişini gözden geçir (§7).

`python -c "from ui import binance_tr_bot as b; print(b.configured())"` yalnızca
"anahtar var mı?" cevabını verir; anahtarın kendisini **göstermez**.

---

## 3. Açık emirleri kontrol et / iptal et

**Kontrol (salt okuma):**
```python
from ui import order_gateway as og, tr_scalper as t
# clientId ile sorgu (5xx/UNKNOWN sonrası BİRİCİ yol):
og.read_query(og.QUERY_PATH, {"clientId": "<clientId>"})
# orderId / clientId ile durum:
t.order_status(order_id="<orderId>")     # veya client_id="<clientId>"
```
Dolum miktarı her zaman `executedQty` / `cumQty` üzerinden okunur; istenen
adet **asla** dolum sanılmaz (`ui/order_integrity.py::filled_qty`).

**İptal (yazma — yine tek kapıdan):**
```python
from ui import order_gateway as og
og.cancel(order_id="<orderId>", symbol="BTC_TRY", reason="operatör-iptal")
# veya client_order_id="<clientId>" ile
```
Kurallar:
- İptali **asla** yeni bir emir göndererek "telafi etmeyin"; `clientId` ile
  sorgula, sonra `cancel` çağır.
- 5xx / timeout sonrası durum **UNKNOWN**'dur; "başarısız" değildir. Aynı
  `intent_id` / `clientOrderId` korunur; **yeni emir gönderilmez**, önce
  reconciliation yapılır (§4 ve `docs/FIRE_DRILL.md` drill 4).
- İptal sonrası yeniden mutabakat yapılır; `order_intents.jsonl` append-only
  kaydı bozulmaz.

---

## 4. Pozisyon doğrulama (mutabakat)

Yerel state **değil**, borsa doğru kabul edilir:
```python
from ui import order_integrity as oi
r = oi.reconcile(local={"qty": 0.5, "open_orders": 1},
                 exchange={"qty": 1.0, "open_orders": 1})
# r['drift'] True ise: corrected={'qty': 1.0, 'open_orders': 1}
```
- Sapma (`drift=True`) → `kill_switch.check_breakers({... 'position_drift': True})`
  neden kodu `position_drift` üretir → `kill_switch.halt('position_drift')`.
- Sapma giderilip **insan incelemesi** yapılmadan HALT kaldırılmaz
  (`clear_halt(phrase, env_confirm='1')`).
- Açık pozisyon varken `max_open_positions=1` → yeni alım `position_limit` RED.
- Açık emir/state doğrulanmadan yeniden başlatma sonrası emir atılmaz
  (drill 5).

---

## 5. Botu durdur / başlat (TEK mekanizma)

### Durdurma (güvenli sıra)
1. Kill-switch'i aç (§1) — motor ve scheduler **≤5 sn** içinde yeni iş
   başlatmaz, watchdog yeniden doğurmaz.
2. Gerekirse çalışan Streamlit/arka plan süreçlerini kapatın.
3. `users/autostart.log` ve `users/kill_switch.log` ile durumu doğrula.

### Başlatma (yalnızca bir yol)
- `HSC_Bot_Start.bat` (Startup klasörü) → `launch_all.py` →
  `disaster_recovery.recover()` → tek kapı sağlık çıktısı → 4 süreç
  (`watchdog_runner`, `tr_runner`, `autonomous_scheduler`, `autonomous`)
  → Streamlit. `launch_all._kill_old_runners()` eski kopyaları kapatır;
  böylece **exactly-one** korunur.
- `setup_autostart.ps1` tekrar çalıştırılsa bile bat'ı silmez/bozmaz; Registry
  Run key **kullanılmaz**, `HSC_Bot_Launcher` görevi varsayılan **devre dışı**.
- Modülleri `python -m ui.tr_runner` gibi elle başlatmak **yasaktır**; çift
  süreç ve kilit dosyası yarışı doğurur.
- Başlatma çıktısında şu satırlar aranır: `TEK BAŞLATMA MEKANİZMASI`,
  `CANLI ASLA AÇILMAZ (PAPER-ONLY)`, `Sonuç: BAŞARILI`.

---

## 6. Hangi loglara bakılır?

| Kaynak | Ne gösterir | Olayda ne aranır |
|---|---|---|
| `users/kill_switch.log` | `ENGAGE`, `DISENGAGE`, `HALT`, `*_REJECTED`, devre kesici nedeni | `two_step_approval_required`, `reject_burst`, `data_outage`, `position_drift` |
| `users/KILL_SWITCH`, `users/HALT_STATE` | Aktif kill-switch / HALT nedeni ve bitiş zamanı | Dosyanın varlığı, `reason`, `until` |
| `users/autostart.log` | Tek başlatma mekanizmasının sonucu | `TEK BAŞLATMA MEKANİZMASI`, `CANLI ASLA AÇILMAZ`, `BAŞARISIZ` |
| `users/order_intents.jsonl` | Append-only emir niyeti / durum makinesi | `REJECTED`, `UNKNOWN`, neden kodları, aynı `intent_id` |
| `users/gateway_state.json` | Hız limiti zaman damgaları (finansal değil) | `arrivals`, rate limit |
| `users/last_gate.json` | Son 20-CHECK kapı sonucu | `ok=false`, `failed_at`, `failed_check` |
| `users/audit_log.jsonl` (audit_log modülü) | Karar denetimi | `ORDER_GATEWAY_DECISION`, `gate` neden kodu |
| `users/autonomous_ops.log` | Watchdog aksiyonları | `yeniden BAŞLATILMADI — kill-switch/HALT` |
| `users/health_report.json`, `users/restart_log` | Süreç sağlığı / yeniden başlatma | PID'ler, `fresh`, `stale` |
| `users/test_isolation.log` | Testlerin canlı state'e dokunmadığı kanıtı | `POZİTİF SANDBOX KANITI` |
| `users/data_freshness` / `live_feed` / `ws_feed` durumları | Veri tazeliği | `fresh=false`, `stale=true`, `age > 10 sn` |

Loglarda **bakiye, K/Z, emir ID, API anahtarı bulunmaz**; bulunursa olaydır.

---

## 7. OneDrive / sır notu

Proje `C:\Users\hakan\OneDrive\Desktop\al sat boto` altındadır; yani
**OneDrive Desktop senkronizasyonunun içinde**. `.gitignore`, `secrets.toml`
dosyasını depodan çıkarır **ama OneDrive onu buluta yükleyebilir, sürüm
geçmişinde tutabilir ve diğer cihazlara kopyalayabilir**. "Silindi" sanılan
sır sürüm geçmişinde yaşamaya devam eder. Bu yüzden:

1. Projeyi senkronize olmayan bir dizine taşıyın veya klasörün senkronizasyonunu
   kapatın.
2. OneDrive web arayüzünden **sürüm geçmişini** gözden geçirip eski sır
   dosyalarını kalıcı kaldırın.
3. Gizli değerleri masaüstü kısayoluyla veya sohbette paylaşmayın; ntfy konusu
   herkese açıktır, asla sıra taşımaz.

Ayrıntı: `docs/SECRET_ROTATION.md`.

---

## 8. Kademeli canlı geçiş planı (P0 + P1 kanıtı ŞART)

Hiçbir aşama **P0 ve P1 kanıtlari olmadan** başlatılmaz. Kanıt dosyaları:
`docs/P0_TESLIM.md`, `docs/P1_TESLIM.md` (`DENETIM_PAKETI/07_P0_KANIT.md`,
`09_P1_KANIT.md`) ve testler `tests/test_p0_musthave.py`,
`tests/test_p1_data.py`, `tests/test_p2_drills.py`.

### Aşama 0 — Ön koşul (geçiş yok)
- P0 (1.1–5.3) ve P1 (8.1) tüm maddeleri **GEÇTİ** olmalı.
- 6 failure drill'in tamamı paper'da uygulanmış ve `test_p2_drills.py` yeşil
  olmalı.
- Yasal/broker önkoşulları (SPK/BIST bildirimi, lisanslı veri, API izinleri)
  tamamlanmış olmalı. Bunlar yazılım ile çözülmez.

### Aşama 1 — Paper doğrulama: **2–4 hafta**
- Tüm süreçler paper-only kapı altında çalışır; gerçek emir çıkmaz.
- Günlük mutabakat, veri tazeliği, kill-switch ve log kontrolü rutin hale gelir.
- Edge kanıtı (`DSR ≥ 0.95`, `PBO ≤ 0.10`, OOS net > 0, `min_trades ≥ 30`)
  üretilir; yoksa NO-GEÇİLİR.

### Aşama 2 — Asgari canlı pilot: **en az 1 hafta**
- Yalnızca yetkili kişinin gözetiminde, **çok küçük** sermaye ve
  `max_notional_try` limitiyle başlanır.
- İlk hafta boyunca her emir öncesi/sonrası mutabakat yapılır; 20-CHECK kapı
  ve P0 limitleri gevşetilmez.
- Bir günlük zarar / DD / ardışık stop / red patlaması / veri kesintisi /
  pozisyon sapması nedeni tetiklenirse Aşama 1'e dönülür.

### Aşama 3 — Kademeli büyütme
- Limitler **yalnızca** yeni kanıt + versiyon notu + test ile artırılır.
- Her artıştan sonra en az bir tam hafta gözetimli çalışma zorunludur.
- OneDrive/sır politikası (§7) ve anahtar döndürme (§2) güncel tutulur.

### Aşama 4 — Hedef
- Sürekli izleme, yedekleme, olay müdahale ve düzenli tatbikat (bu runbook +
  `docs/FIRE_DRILL.md`) ile Normal İşletim.
- "Hedef" durumu bile **otonom ve onaysız gerçek emir** anlamına gelmez;
  insan onayı ve 2 adımlı kilitler kalıcıdır.

> Bu belge bir taahhüt değildir. Sistem **paper-only** ve gerçek para için
> **onaylanmamış** durumunu korumaktadır.

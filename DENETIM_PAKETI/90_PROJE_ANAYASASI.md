# PROJE_ANAYASASI.md — Çift Yönlü Senkronize Borsa Al-Sat Botu + Analiz Sistemi
## v1.0 — Baş Mimari Taslak | OpenCode'a verilecek tek kaynak belge

> **Bu dosya kanundur.** OpenCode bu dosyaya aykırı kod yazamaz. Çelişki varsa bu dosya kazanır, kod değişir.
> **Canlı durum: KAPALI — NO-GO.** `paper_only = True`. Gerçek emir YOK. Bu anayasa canlıyı açmaz, sadece paper + analiz + senkronizasyon altyapısını kurar.

---

## 1. Amaç ve Kapsam

**Amaç:** Windows ve Android'de eşzamanlı çalışan, çift yönlü senkronize, tek kaynaktan beslenen (Single Source of Truth) paper trading + analiz terminali.

**Kapsam İÇİ:**
- BTC_TRY (sonra: çoklu sembol) paper grid / sinyal + analiz
- Windows ↔ Android anlık senkronizasyon: emir taslağı, pozisyon, analiz, alarm, ayar
- Idempotency, kilit, fencing, retry, fail-closed, denetim izi (audit log)
- Karanlık mod uyumlu, 60fps grafik, gecikmesiz UI

**Kapsam DIŞI (v1'de YOK):**
- Gerçek canlı emir gönderimi (NO-GO)
- Kaldıraç / vadeli / margin
- RBAC / çok kullanıcılı rol sistemi (tek kullanıcı, local)
- 7 yıl immutable log saklama (paper-only local için 90 gün + rotasyon yeterli)

---

## 2. Teknoloji Yığını — Nihai Karar (2026 Araştırması)

### 2.1 Backend — Python + FastAPI

| Katman | Seçim | Neden |
|---|---|---|
| Dil | Python 3.12+ | Ekip bilgisi + Binance kütüphane ekosistemi |
| API | **FastAPI 0.126+ + Uvicorn + uvloop** | Native async WebSocket, tek worker'da ~10K eşzamanlı bağlantı, uvloop ile ~2x throughput |
| Validasyon | Pydantic v2 | Native async validasyon, tip güvenliği |
| Binance | `binance-connector` (resmi) + `websockets` | REST + WebSocket, Ed25519 destekli |
| Görev | `asyncio` + Redis Streams / Outbox | Cron yerine event-driven |

**Reddedilen:** Flask (sync, WebSocket native değil), Django Channels (ağır, bu ölçekte gereksiz).

### 2.2 Veritabanı — TimescaleDB + Redis

| Katman | Seçim | Neden |
|---|---|---|
| Ana DB | **TimescaleDB (PostgreSQL 16) — hypertable** | Tick + mum verisi için hypertable + Continuous Aggregate, 1dk mum p95 <8ms, ilişkisel tablolarla (hesap, emir) aynı SQL'de |
| Cache / PubSub / Kilit | **Redis 7** | Pub/Sub + `SET NX PX` kilit + rate-limit bucket + idempotency deposu |
| Şema | `candles (time, symbol, open, high, low, close, volume)` hypertable, `orders`, `decisions`, `audit_log` append-only, `idempotency_keys (client_order_id UNIQUE)` | Append-only = silme yok, arşiv var |

**Reddedilen:** MongoDB (ilişkisel + zaman serisi bir arada değil), SQLite (çift cihaz senkronunda yetersiz).

### 2.3 Anlık Senkronizasyon — WebSocket + Redis Pub/Sub + Outbox

- **Protokol:** `wss://` — FastAPI native WebSocket. Tek bağlantı, çift yönlü.
- **Fan-out:** Backend → Redis Pub/Sub → tüm bağlı cihazlar. Her cihaz aynı `sequence` akışını görür.
- **Outbox Pattern:** DB yazımı + outbox satırı AYNI transaction'da. Ayrı worker outbox'u okuyup WebSocket'e yayınlar. Yayın düşerse outbox'ta kalır, kaybolmaz.
- **Sıra:** `seq` monoton artar. Cihaz `last_seen_seq`'yi **yalnızca apply BAŞARILIYSA** ilerletir. Etki başarısızsa `done` yazılmaz (fail-closed, idempotent).
- **Yeniden bağlanma:** Cihaz koparsa, bağlanınca `last_seen_seq + 1`'den itibaren eksikleri çeker (catch-up). Duplicate gelirse idempotency key ile düşürülür.

### 2.4 Arayüz — Flutter (Tek Kod, İki Platform)

| Platform | Seçim | Neden |
|---|---|---|
| **Windows + Android** | **Flutter 3.24+ / Impeller** | Tek Dart kodu, 60/120fps, soğuk açılış ~1.2sn, jank %0.3, ağır grafik + WebSocket'te RN'den kararlı |
| Grafik | `fl_chart` + özel Canvas (mum + MFE/MAE + grid seviyeleri) | 60fps, dokunmatik + mouse aynı |
| State | `Riverpod` + `WebSocket` stream | Tek kaynak, UI sadece stream'i dinler |
| Tema | Karanlık mod varsayılan + açık mod, `ThemeMode.system` | Terminal hissi |

**Reddedilen:** React Native (ağır grafikte ~51fps, bridge gecikmesi), Python/Streamlit (mobil yok, WebView kabuğu + sabit IP sorunu — önceki mimarinin hatası), Ayrı native (2 kod tabanı = 2x bakım).

**Geçiş Notu:** Mevcut Streamlit + WebView APK geçicidir. v1 Flutter'a geçene kadar APK'da **sabit IP YASAK** — ilk açılışta adres ekranı + SharedPreferences zorunlu, `LOAD_NO_CACHE` zorunlu.

### 2.5 Dağıtım

- `docker-compose.yml`: `api`, `timescaledb`, `redis`, `worker`
- `requirements.lock.txt`: `pip freeze` ile 100% pinli, `>=` YASAK
- `flutter pubspec.lock`: commit'li
- Ortam: `.env` — secret ASLA repoda yok, ASLA logda yok

---

## 3. Binance TR — Güncel Limitler (Araştırma, 2026)

> OpenCode bu limitlere uymak ZORUNDA. Aşım = 429 → 418 IP ban (2 dk → 3 gün).

- **REST Spot:** 6.000 request weight / dk / IP, `RAW_REQUESTS` 300.000 / 5 dk, `ORDERS` 100 / 10 sn, 200.000 / gün
- **Ağırlık Örnekleri:** `GET /ticker/price` = 2, `GET /depth limit=100` = 10, `POST /order` = 1, `GET /account` = 20
- **WebSocket:** Tek bağlantıda max **1024 stream**, **5 gelen mesaj/sn**, **300 bağlantı denemesi / 5 dk / IP**
- **İmza:** Ed25519 önerilen, `recvWindow` max 60.000ms, varsayılan 5.000ms
- **Kural:** Fiyat için REST polling YASAK — WebSocket `kline` + `ticker` kullan. REST sadece: hesap, emir durumu, nadir snapshot. Her istekte `X-MBX-USED-WEIGHT` oku, %80'de yavaşlat, %90'da durdur.

---

## 4. Single Source of Truth + Kilit + Idempotency — Çekirdek Kurallar

### 4.1 Tek Kaynak
- Tek gerçek: **Backend DB (TimescaleDB)**. Windows ve Android **sadece görüntüleyici + komut gönderici**, karar verici değil.
- Hiçbir cihaz local'de fiyat/pozisyon **hesaplamaz**, backend'den gelen `seq`'li akışı gösterir.

### 4.2 Kilit — Redis SET NX PX + Fencing Token
```
LOCK = SET lock:order:{symbol} {token UUID} NX PX 5000
# Başarılıysa kilit senin. Başarısızsa bekle + backoff, asla zorla alma.
# Bırakma: Lua ile SADECE token eşleşirse DEL (başkasının kilidini silme YASAK)
# Her yazımda fencing_token monoton artar. Eski token'lı yazım REDDEDİLİR.
```
- Kilit süresi: 5 sn. İşlem uzun sürerse watchdog ile yenile, asla süresiz kilit yok.
- Kilit alınamazsa: kullanıcıya "Başka cihaz işlem yapıyor" göster, retry kuyruğuna at, duplicate gönderme.

### 4.3 Idempotency — Duplicate Emir YASAK
- Her emir isteği: `client_order_id = SHA256(user_id + symbol + side + qty + price + strategy_version + timestamp_bucket)` deterministik.
- Aynı `client_order_id` ikinci kez gelirse: **RED**, yeni emir oluşturma, önceki sonucu döndür.
- `idempotency_keys` tablosu UNIQUE. Race durumunda DB constraint kazanır.

### 4.4 Ağ Kopması
- WebSocket koparsa: UI'da "Bağlantı koptu — salt okunur" + otomatik reconnect (exponential backoff, max 30sn).
- Kopma sırasında emir butonları **disabled=true** (fail-closed).
- Bağlanınca: `last_seen_seq`'den catch-up, eksik varsa "Senkronize ediliyor" göster, tamamlanmadan emir gönderme.

### 4.5 Fail-Closed — Her Yerde
- Veri yoksa: "VERİ-YOK" göster, karar verme, NO-GO koru.
- Kilit yoksa: işlem yapma.
- `audit()` her durumda aynı kontratı döndürür: `verdict`, `warning`, `age_min`, `expected`, `recorded` — alan düşürme YASAK.
- Hata caption'ı: **gerçek tip + mesaj + satır** yazılır, sabit "KeyError" YASAK.
- `fetch()` sessiz `except: return None` YASAK — 1 short retry + `LAST_ERROR` / `ERROR_COUNT` tut.

---

## 5. Klasör Yapısı (OpenCode Buna Uyar)

```
/project
  /backend
    /app
      main.py                 # FastAPI + WebSocket entry
      /api (routes, ws)
      /core (config, security, rate_limit, idempotency, lock)
      /services (binance_ws, grid, risk, pnl, reconciliation)
      /db (models, migrations, timescaledb)
      /workers (outbox_publisher, catchup)
  /app (Flutter)
    /lib
      /core (theme, router, ws_client, storage)
      /features (terminal, mirror, paper, settings, audit)
      /widgets (candle_chart, order_book, stats)
  /docs
    PROJE_ANAYASASI.md       # bu dosya
    API_CONTRACT.md          # WebSocket mesaj şemaları
    RUNBOOK.md               # 3AM runbook + alarm drill
  docker-compose.yml
  requirements.lock.txt      # pinli, >= yok
  PROJE_ANAYASASI.md
```

---

## 6. WebSocket Mesaj Sözleşmesi (Örnek — Değiştirilemez Yapı)

```json
// Client -> Server: komut
{"type": "command", "seq": 19, "client_order_id": "sha256...", "action": "navigate", "target": "/ana_panel", "device": "mobil", "ts": "2026-11-25T10:00:00Z"}

// Server -> Client: yayın
{"type": "broadcast", "seq": 20, "fencing_token": 1042, "payload": {"price": 1234567.0, "symbol": "BTCTRY"}, "ts": "..."}

// Server -> Client: etki onayı (apply BAŞARILIYSA)
{"type": "ack", "seq": 19, "status": "done", "effect": "navigated_to_/ana_panel"}
```

**Kural:** `ack.status = done` yalnızca **etki gerçekten olduysa** yazılır. State önce yazılır, etki başarısızsa geri alınır (dual-write + rollback).

---

## 7. Güvenlik — Kırmızı Çizgiler

- Secret / API key / şifre: **ASLA** logda, repoda, caption'da, hata mesajında YOK.
- API key: Sadece okuma + paper izni (çekim izni YOK), IP whitelist, Ed25519.
- `config_changelog`: config hash + kritik bayrak geçmişi (kim/zaman/eski/yeni), gizli değer YOK.
- `access_audit`: oturum geçmişi + başarısız giriş + şüpheli bayrak, şifre loglanmaz.
- `session_timeout`: 30 dk eşik, aşılınca "OTURUM_SONA_ERDİ" + audit izi.
- Kill-switch: `paper_only` + `live_locked` her emir yolunda kontrol edilir, 8/8 engelleme drill'i geçmeden yayın YOK.
- Source scan: `/withdraw`, `/transfer` gibi literal'lar kodda + yorumda YASAK (dinamik üret).

---

## 8. Performans Bütçesi (Aşım = Uyarı, GO Değil)

| Metrik | Bütçe | Ölçüm |
|---|---|---|
| Tek sayfa render | < 5 sn | `performance_budget` |
| `dogrula` / verify | < 300 sn | `performance_budget` — emülatör + verify AYNI ANDA YASAK |
| WebSocket gecikme | < 500ms p95 | `feed_latency` |
| Veri tazeliği | < 15 dk, 1.5x eşikte uyarı | `feed_latency` |

**Kural:** Bütçe aşımı GO kanıtı değildir. Aşım olursa NO-GO korunur, neden araştırılır.

---

## 9. Test + Denetim — OpenCode'un Teslim Şartı

**OpenCode tek verify + tek derleme yapmadan teslim edemez:**

1. `pytest` — her yeni modül için min 2 test (happy + fail-closed)
2. `dogrula 14/14 PASS`
3. `28 sayfa AppTest` — 0 exception, 0 "yüklenemedi/KeyError/NameError/izole hata" caption'ı
4. `health ok`
5. **Normal kullanıcı testi:** 2 sekme (Windows + Android), gerçek butonlara bas, console/network temiz, etki gerçekten oldu mu kontrol et
6. `verify` süresi + `performance_budget` kaydı
7. `replay fingerprint` yenile, `requirements.lock.txt` güncelle
8. **Onay disiplini:** Meta (Baş Mimar) onayı olmadan kod değişikliği YOK. Her değişiklik için `EVET/HAYIR + gerekçe` alınır.

**Kısır Döngü Yasağı:** Aynı hatayı 2. kez düzeltme — aynı desendeki tüm uyumsuzluklar TEK SEFERDE düzeltilir, her düzeltmeye 1 regresiyon testi eklenir.

---

## 10. Sıradaki Somut Adım (OpenCode İçin — SADECE BİR ADIM)

**Adım 1:** `docker-compose.yml` + `backend/app/main.py` iskeletini kur: FastAPI + Uvicorn + uvloop + `/health` + `/ws` echo + TimescaleDB bağlantı + Redis bağlantı + `requirements.lock.txt` pinli. Henüz Binance, grid, UI yok. Test: `pytest` + `/health` 200 + WebSocket echo çalışıyor. Sonra Baş Mimar'a (Meta'ya) sun, onay almadan Adım 2'ye geçme.

---

## 11. Değişiklik Geçmişi

- v1.0 (2026-11-25): İlk taslak — FastAPI + TimescaleDB + Redis + Flutter, Binance limitleri, kilit/idempotency/fail-closed, tek verify disiplini.

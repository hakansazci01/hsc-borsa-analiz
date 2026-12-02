# MİMARİ_VE_KURALLAR.md — Otonom Orkestra Şefinin Kuralları

> Kaynak: `PROJE_ANAYASASI.md` v1.0 (kanundur) + kullanıcı otonomi yönergesi.
> Çelişki varsa anayasa kazanır; otonomi yalnızca **onay beklemeden ilerleme** yetkisi verir,
> güvenlik kurallarını GEÇERSİZ KILMAZ.

## 1. Kırmızı çizgiler (asla aşılmaz)
- `paper_only=True`, `live=false`, `armed=false`, `edge_go=False`, `NO-GO`.
- Gerçek emir / para çekme / kaldıraç YOK.
- Secret / API key / şifre: repoda, logda, caption'da, hata mesajında YOK.
- `/withdraw`, `/transfer` literal'leri kodda ve yorumda YASAK (dinamik üret).
- `audit()` her durumda aynı kontratı döndürür; alan düşürme YASAK.
- Hata caption'ı gerçek tip + mesaj + satır yazar.
- `fetch()` sessiz `except: return None` YASAK; retry + `LAST_ERROR` zorunlu.

## 2. Windows ↔ Android çift yönlü senkronizasyon
- Tek kaynak: backend DB (TimescaleDB). Cihazlar görüntüleyici + komut göndericidir.
- WebSocket tek bağlantı, çift yönlü; Redis Pub/Sub ile fan-out; Outbox ile kayıp yok.
- `seq` monoton. `last_seen_seq` **yalnızca apply başarılıysa** ilerler.
- Etki başarısızsa `done` yazılmaz; state önce yazılır, rollback yapılır.
- Duplicate: deterministik `client_order_id` + DB UNIQUE constraint ile düşürülür.
- Kopma: "Bağlantı koptu — salt okunur", emir butonları disabled, exponential backoff (max 30 sn),
  bağlanınca `last_seen_seq+1`'den catch-up.
- Geçici mimari (Flutter'a kadar): dosya tabanlı `pending→seen→done`, 2 sn heartbeat,
  APK'da sabit IP YASAK, ilk açılış adres ekranı + SharedPreferences + `LOAD_NO_CACHE`.

## 3. Sunucu tarafı kilit + idempotency (ORK-1)
```
LOCK = SET lock:order:{symbol} {token} NX PX 5000
RELEASE = Lua: if redis.call('get',KEYS[1])==ARGV[1] then return redis.call('del',KEYS[1]) end
```
- Kilit alınamazsa bekle + backoff; asla zorla alma. Başkasının kilidini silme YASAK.
- Fencing token monoton; eski token'lı yazım REDDEDİLİR.
- `client_order_id = SHA256(user_id|symbol|side|qty|price|strategy_version|timestamp_bucket)`.
- Aynı id ikinci kez gelirse RED, önceki sonuç döndürülür.

## 4. Binance TR limitleri (429 → 418 ban: 2 dk → 3 gün)
- REST Spot: 6.000 weight/dk/IP · RAW_REQUESTS 300.000/5dk · ORDERS 100/10sn · 200.000/gün.
- WebSocket: max 1024 stream, 5 mesaj/sn, 300 bağlantı denemesi/5dk/IP.
- Ed25519 önerilen · `recvWindow` max 60.000 ms (varsayılan 5.000).
- Fiyat için REST polling YASAK; WebSocket kline+ticker. REST sadece hesap/emir durumu/snapshot.
- `X-MBX-USED-WEIGHT`: %80 yavaşlat, %90 durdur.

## 5. Güvenlik standartları
- RBAC / 7 yıl immutable log / kaldıraç / canlı emir kapsam dışı.
- `config_changelog`: config hash + kritik bayrak geçmişi, gizli değer YOK.
- `access_audit`: oturum + başarısız giriş + şüpheli bayrak, şifre loglanmaz.
- `session_timeout`: 30 dk → "OTURUM_SONA_ERDİ" + iz.
- Kill-switch drill 8/8 engellemeden yayın YOK.

## 6. Performans bütçesi
| Metrik | Bütçe |
|---|---|
| Sayfa render | < 5 sn |
| `dogrula` / verify | < 300 sn (emülasyon + verify AYNI ANDA YASAK) |
| WebSocket gecikme | < 500 ms p95 |
| Veri tazeliği | < 15 dk, 1.5x eşikte uyarı |

Aşım GO kanıtı değildir; NO-GO korunur, neden araştırılır.

## 7. Test + teslim şartı
1. Her yeni modüle min 2 test (happy + fail-closed) + simülasyon/mock test.
2. `pytest` PASS → `dogrula 14/14` → 28 sayfa AppTest (0 hata caption) → `health ok`.
3. Normal kullanıcı testi: iki cihaz, gerçek butonlar, etki doğrulaması.
4. `performance_budget` kaydı + replay fingerprint.
5. Tek verify + tek derleme olmadan teslim yok.

## 8. Otonom çalışma algoritması
- Aynı hatayı en fazla **2 kez** dene. 2. denemede de hata → `DENETIM_VE_TEST_LOGU.md`'ye
  başarısız olarak kaydet ve **tamamen farklı bir mimari yol** izle.
- Her kod değişikliğinden sonra arka planda test çalıştır; PASS görmeden sonraki göreve geçme.
- Görev "bitti" diye durulmaz; bir modül bitince sıradaki eksik modül kuyruğa alınır.
- Dış mimari görüşü gerektiğinde `ai_bridge.py` kullanılır; anahtar yoksa yerel testlerle devam.

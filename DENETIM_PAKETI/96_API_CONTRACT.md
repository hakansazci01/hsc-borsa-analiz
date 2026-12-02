# API_CONTRACT.md — WebSocket Mesaj Sözleşmesi (Anayasa v1.0 Bölüm 6)

Temel URL: `ws://<host>:8010/ws/seq?device=mobil|masaustu`
Sağlık: `GET /health` · hazırlık: `GET /health/ready` · durum: `GET /state`

> Canlı işlem KAPALI. `live_allowed` her mesajda `false`. Gerçek emir YOK.

## 1. Client → Server (komut)
```json
{"type":"command","seq":19,"client_order_id":"HSC-...","action":"navigate",
 "target":"/ana_panel","device":"mobil","ts":"2026-11-25T10:00:00Z"}
```
İzinli action'lar: `navigate`, `status_request`, `focus_page`, `pause_monitor`.
Diğer action'lar → ack `status: pending` (fail-closed).

## 2. Server → Client (yayın)
```json
{"type":"broadcast","seq":20,"fencing_token":1,
 "payload":{"action":"navigate","target":"/ana_panel","from":"mobil"},
 "ts":"2026-11-25T10:00:00Z","live_allowed":false}
```

## 3. Server → Client (etki onayı)
```json
{"type":"ack","seq":20,"status":"done","effect":"navigate:/ana_panel",
 "live_allowed":false}
```
- `status = done` **yalnızca etki gerçekten gerçekleştiyse**.
- Etki başarısızsa `status = pending`; state geri alınır, seq ilerlemez.
- `last_seen_seq` yalnızca başarılı apply sonrası artar; atlama ve duplicate reddedilir.

## 4. Bağlantı kuralları
- Kopma: "Bağlantı koptu — salt okunur", komut gönderimi devre dışı.
- Reconnect: exponential backoff, max 30 sn; `last_seen_seq+1`'den catch-up.
- Catch-up mesajları bağlantı anında sırayla gönderilir.
- Duplicate `client_order_id` → RED, önceki sonuç döndürülür.

## 5. Kilit
`SET lock:order:{SYMBOL} {token} NX PX 5000`; bırakma yalnızca token eşleşirse (Lua).
Fencing token monoton; eski token'lı yazım reddedilir.

## 6. Health kontratı
```json
{"ok":true,"status":"ok","live_allowed":false,
 "timescale_configured":false,"redis_configured":false,"paper_only":true}
```
DSN/şifre ASLA döndürülmez. Yabancı bir servis 8000 portunda olduğu için
**8000 kullanılmaz**; backend 8010 üzerinde doğrulanır.

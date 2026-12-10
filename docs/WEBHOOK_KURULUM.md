# Webhook Kurulumu (TradingView → HSC)

Alıcı: `ui.webhook_receiver` — `ui.tr_runner` içinde thread olarak çalışır.
**Sinyal kaydıdır; emir göndermez.** Canlı emir kararı her zaman merkezi
kapıya (`ui.order_gate` / `ui.otonom_yetki`, NO-GO) aittir.

## 1) Sır

- Sır dosyası: `users/webhook_secret` (otomatik oluşturuldu; içindekini
  kimseyle paylaşmayın).
- Alternatif: ortam değişkeni `HSC_WEBHOOK_SECRET`.
- Sır yoksa tüm istekler `403` reddedilir (fail-closed).

## 2) TradingView alert'i

Alert "Webhook URL" alanına (yerel/tünel adresinize göre):

```
http://127.0.0.1:8787/webhook
```

Mesaj gövdesi (JSON):

```json
{"secret": "<webhook_secret içeriği>", "symbol": "{{ticker}}", "side": "buy", "price": {{close}}}
```

- `side`: `buy`/`long` → LONG, `sell`/`short` → SHORT (metin gövde de kabul edilir).
- `BINANCE:BTCUSDT` gibi TradingView sembolleri `BTC_TRY`'ye çevrilir.
- Kayıtlar: `users/webhook_signals.jsonl` + `users/webhook_state.json`;
  durum sayfası: **Sistem Durumu → 6) Webhook ve gece taraması**.

## 3) Dış erişim (TradingView internetten gönderir)

Yerel adres TradingView'dan ulaşılamaz. İki yol:

### a) Cloudflare Tunnel (önerilen, port açmaz)

```powershell
cloudflared tunnel --url http://127.0.0.1:8787
```

Verilen `https://…trycloudflare.com` adresine `/webhook` ekleyip alert
URL'sine yapıştırın. Kalıcı adres için named tunnel gerekir (Cloudflare
hesabı + domain).

### b) Doğrudan dinleme (yalnızca güvenilir ağda)

`tr_runner`'ı başlatan ortamda `HSC_WEBHOOK_HOST=0.0.0.0` tanımlayın.
Sır yine zorunludur; yine de HTTPS olmadan sır+gövde düz gider — yalnızca
güvenilir LAN'da kullanın, internete bu şekilde açmayın.

## 4) Kapatma / port

- Kapat: `HSC_WEBHOOK_PORT=0`
- Port: `HSC_WEBHOOK_PORT=<sayı>` (varsayılan 8787)
- Dinleme adresi: `HSC_WEBHOOK_HOST=<adres>` (varsayılan 127.0.0.1)

Değişiklikler `launch_all.py` yeniden çalıştığında (işçiler) etkinleşir.

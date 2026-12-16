# Otonom kuyruk durumu

Başlangıç: 2026-12-16 · Repo: al sat boto · Dal: p0-edge-gate · Sunucu: AWS 13.60.38.51 (p0-edge-gate)

| # | Görev | Durum | Son commit | Test | Kısa sonuç |
|---|---|---|---|---|---|
| 1 | P0-66 mobil onay + acil durdurma | bitti | 3c5c8b3 | 8 Python + 3 Dart | Kilit, doğrulama, kill-switch sonucu; varsayılan kapalı |
| 2 | P0-72 kısmi dolum miktarı | bitti | 16751ed | 5 + 117 geniş | filled_qty/executedQty; 0 dolumda pozisyon yok |
| 3 | P0-73 açık küçük hatalar (i18n, api_keys, launch_all) | bitti | e742d58 | 70 + i18n 64 | i18n 64/64, ölü kod yok, modül başına tek süreç |
| 4 | P0-61 app_alive eşleşmesi | bitti | e7aa689 | 7 | Kabuk/filtre metni panel sanılmaz; panel PID 17188, 8501=200 |
| 5 | P0-74 2FA/TOTP | bitti | b81e85b | 7 + i18n 64 | RFC vektörleri geçti; varsayılan kapalı, sır şifreli |
| 6 | P0-70 trend bağımsız doğrulama | bitti | 043655d | 5 | Binance TR 4h 6000 bar, 8 fold · DSR 0.004, PBO 0.5 → doğrulanmadı |

Oturum kesilirse: bu dosyayı oku, "yapılıyor" veya "bekliyor" olan ilk görevden devam et.

Kuyruk sonu: 6/6 görev bitti. Canlı durum: `allow_real_orders: false`, gerçek emir yok,
KILL_SWITCH yok (`users/KILL_SWITCH=False`). AWS sunucusu `p0-edge-gate` dalında
(cf2f2e1 + bu oturumun commit'leri sunucuya çekilmedi).

## Hakan'ın kararı gerekenler
- **Azure'ye dokunulmadı** (onay yok; git de yok).
- `p0-edge-gate` dalı origin'e **push edilmedi** (kural gereği). Sunucuya taşımak için
  bundle/pull adımı ayrıca onay ister.
- **Kasa ana anahtarı OneDrive dışına taşınsın mı?** `keys/` ve `users/` OneDrive
  senkronizasyonu içinde; şifreli kasa anahtarı bulut senkronuna giriyorsa ayrı disk daha güvenli.
- **Gerçek para stratejisi**: Binance TR OCO mu, Bybit bekçi mi? İkisi de gerçek emir
  yetkisi ister; `allow_real_orders` bilinçli olarak kapalı bırakıldı.

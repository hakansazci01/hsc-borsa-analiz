# GÜVENLİK DURUMU VE EYLEM PLANI

Tarih: 11.12.2026 · Denetim: canlı saldırı yüzeyi + güvenlik testleri

## Özet
Gerçek para yolu korumalı; ancak yerel ağda API kimlik doğrulaması eksik.

## Ölçülen bulgular
- Emir kapısı fail-closed: kanıt + HMAC onay + insan arm anahtarı (kanıtsız emir yok).
- Panel girişi: kullanıcı/şifre + kilitlenme.
- Mobil WebView: imzalı token çerezi (URL'de değil).
- Webhook: 127.0.0.1 + paylaşılan sır (yanlış sırda 403 ölçüldü).
- Telegram: yalnız izinli sohbet; emir/HALT kaldırma yok.
- **API (8010) veri uçları kimlik doğrulaması istemiyor** (ölçüldü: `/portfolio`,
  `/varliklar`, `/export?format=json`, `/params/versions` → 200).
- Hücresel tüneller kapalı → internete açık yol yok.

## Risk
- Aynı Wi-Fi'daki (veya tünel açıksa internetteki) biri hesap verisini okuyabilir.
- Gerçek para riski: şu an yok (kapı NO-GO, tünel yok).

## Düzeltmeler (öncelik sırası)
1. Windows güvenlik duvarı: 8010/8501 yalnız yerel ağ, genel ağda blok.
   Betik: `scripts/guvenlik_duvari.ps1` (yönetici/UAC onayı gerekir).
2. **UZAK ERİŞİM KİMLİĞİ (UYGULANDI 11.12.2026)**: tünel/internet üzerinden
   gelen istekler (`X-Forwarded-For` / `CF-Connecting-IP`) geçerli oturum
   token'ı (`X-HSC-Token` başlığı veya `hsc_token` çerezi) olmadan veri uçlarına
   erişemez; `/health`, `/auth/login`, `/auth/verify`, `/apk` açıktır. Yerel ağ
   davranışı değişmez. Canlı doğrulandı: yerel 200 · uzak 401.
   Kalan: Flutter istemcilerinin token başlığını göndermesi (hücresel API için).
3. LAN'da HTTP yerine TLS.
4. Hücresel tünel yalnız 1 ve 2 tamamlandıktan sonra açılır.

## HTTPS (11.12.2026, uygulandı)
LAN'da kendinden imzalı sertifika + telefona CA kurulumu yerine, uçta GEÇERLİ
sertifika sağlayan Cloudflare tünelleri kullanıldı (istemci güveni gerekmez):
- API `https://…trycloudflare.com/health` → 200
- Panel `https://…trycloudflare.com/_stcore/health` → 200 ok
- Uzaktan veri uçları tokensız → **401** (ör. `/portfolio`, `/export`)
- Adresler `users/public_tunnel.json`; tüneller bilgisayar kapanınca yenilenir
  (`scripts/tunnel_baslat.py`).
Not: tünel internete açar; API token korumalı, panel giriş korumalı, emir
kapısı NO-GO.

## Not
Bu belge durum tespitidir; emir kapısına veya eşiklere dokunmaz.

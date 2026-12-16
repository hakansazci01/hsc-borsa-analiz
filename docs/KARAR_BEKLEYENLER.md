# Karar bekleyenler (Hakan)

Tek sayfa: her madde için kısa açıklama, mevcut durum ve seçeneğin neyi değiştireceği.
Uygulama YAPILMADI. Kanıtlar dosya:satır.

## 1. `p0-edge-gate` dalını origin'e push
- **Durum:** Dal yerelde; origin'e gönderilmedi (kural). Yerel HEAD `d0e0c04` sonrası bu oturumun commit'leri.
- **Seçenek:** push → başka makineler/sunucu `git pull` ile alır; geri almak için revert gerekir.

## 2. Azure sunucusuna dokunmak
- **Durum:** Dokunulmadı. Azure ortamında git yok (önceki rapor).
- **Seçenek:** onay verilirse ayrı bir dağıtım adımı gerekir.

## 3. AWS sunucusuna kod senkronu + servis yeniden başlatma
- **Durum:** AWS `13.60.38.51` `/home/ubuntu/hsc-borsa-analiz`, dal `p0-edge-gate`, HEAD `a9918b9` (yalnız doküman commit'i alındı). Yerel HEAD çok ileride; **kod commit'leri sunucuda yok**.
- **Neden durdu:** kural "kod farkı varsa merge etme". Ayrıca SSH bu oturumda zaman aşımına düştü.
- **Seçenek:** bundle + `git merge --ff-only` + `launch_all.py` → sunucu yerelle eşitlenir; kısa kesinti olur.

## 4. `keys/admin_master.key` dosyasını OneDrive dışına taşımak
- **Durum:** Taşınmadı. OneDrive klasörü uyarısı panelde gösterilir (`ui/dosya_izni.py:24`, `:60`).
- **Seçenek:** anahtarı ayrı disk/OS kasasına taşı → OneDrive senkronu anahtarı kopyalayamaz; taşınırsa mevcut şifreli kasayı açan yol güncellenmeli.

## 5. Gerçek para stratejisi + `allow_real_orders`
- **Durum:** `allow_real_orders: false` (`config.yaml:191`; satır no 186'dan kaydı çünkü risk bölümüne P0-58 eşikleri eklendi, DEĞER değişmedi). Merkezi kapı `ui/order_gate.py:413-484`.
- **Seçenek:** Binance TR OCO mu, Bybit bekçi mi? Açılırsa iki kilit (config + `HSC_ALLOW_REAL_ORDERS=YES`) veya otonom yetki kanıtı gerekir; kill/HALT her zaman üstün.

## 6. Taker komisyon: %0,15 mi %0,20 mi
- **Durum:** `config.yaml:68` `commission_pct: 0.0015`; maker `:69` %0,10. Binance TR bildirimi %0,20 (`docs/KOMISYON_FARKI.md`).
- **Etki:** %0,20 ile taker tur 0,60 → 0,70 puan; her 10.000 TL nominalde tur başına +10 TL maliyet. P0-70d ölçümü PF'i düşürdüğünü gösterdi.

## 7. Yerel backend DB: `:memory:` mi kalıcı mı
- **Durum:** yerel `backend/config.yaml:19` `:memory:`; sunucu `users/hsc_backend.db` (kalıcı). `docs/SUNUCU_YEREL_CONFIG_FARKI.md`.
- **Seçenek:** kalıcı yapmak mobil oturum/kayıtları yeniden başlatmada korur; testlerde izolasyon için ayrı yol gerekir.

## 8. 2FA'nın Hakan hesabında açılması
- **Durum:** Varsayılan KAPALI. Yönetim `app_pages/kimlik_ve_erisim.py:62`; sır şifreli `users/totp_2fa.json`, anahtar `users/totp_master.key` (`ui/totp_2fa.py:30-31`).
- **Kapanan açık:** aynı TOTP kodu 30 sn içinde tekrar kullanılamaz; kullanıcı bazlı `son_adim` kalıcı kaydedilir (`ui/totp_2fa.py` `dogrula`). Test: `tests/test_p0_74_2fa.py` 16 passed.
- **Seçenek:** açılırsa her girişte 6 haneli kod veya kurtarma kodu gerekir; kurtarma kodları bir kez gösterilir.

## 9. Strateji kapıyı geçerse canlı parametre yayını
- **Durum:** Hiçbir ölçüm eşiği geçmedi (DSR ≥ 0,95 ve PBO ≤ 0,10). P0-70, P0-70b, P0-70c, P0-70d hepsi "doğrulanmadı".
- **Seçenek:** geçerse bile `users/aktif_parametreler.json` oluşturmak ayrı onay ister.

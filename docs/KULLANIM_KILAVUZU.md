# HSC Borsa Analiz — günlük kullanım kılavuzu

Bu kılavuz Hakan'ın günlük akışı içindir. Gerçek emir yetkisi varsayılan olarak **kapalıdır**
(`allow_real_orders: false`, `config.yaml`).

## 1. Uygulamayı açma

**PC paneli (tüm süreçler + arayüz):**
```powershell
cd "C:\Users\hakan\OneDrive\Desktop\al sat boto"
.venv\Scripts\python.exe launch_all.py
```
Açılan adres: **http://127.0.0.1:8501** · API sağlık: **http://127.0.0.1:8010/health**

**Masaüstü EXE (tek dosya):** `dist_windows\HSC_Borsa_Analiz.exe`
(ilk açılışta paket çıkarımı için ~10-20 sn sürebilir; tarayıcı `?device=masaustu` ile açılır).

**Kapatma / yeniden başlatma:** `launch_all.py` tekrar çalıştırılabilir; her açılışta eski
süreçleri kapatıp yenilerini açar (`users/autostart.log` kanıt bırakır).

## 2. Panelde ne görünür (Ana Panel)

- **Sağlık şeridi:** `API /health` (sürüm + OK/HATA), `Panel :8501`, `Koruma turu`,
  `Açık pozisyon`, `Son hata` kartları. Her kart yükleniyor → gerçek durum geçişi gösterir.
- **Takılma uyarısı:** Koruma turu 120 sn ilerlemezse (ayarlanabilir:
  `config.yaml guards.koruma_takilma_esik_sn`) kırmızı/sarı uyarı çıkar; kalp atışı
  `users/takilma_kalp.jsonl` dosyasına yazılır.
- **Limit giriş takibi:** bekleyen limit girişler; istenen/dolan/kalan miktar, yaş (sn), durum.
- **Maker iptal izi:** son iptallerin sayısı ve neden dağılımı (TTL, borsa iptali, hata).
- **Otomatik yedek:** son yedek doğrulandı/doğrulanamadı ve kasa uyarısı
  ("Kasa yedeğe girmiyor" = `HSC_BACKUP_PAROLA` verilmedi).
- **İşlem geçmişi:** özet kartları + **CSV indir** (Tarih, Sembol, Giriş, Çıkış, Net Puan, Neden).
- **Diğer sayfalar:** Emir Provası (emir göndermez), Kimlik ve Erişim (şifre/2FA yönetimi),
  Karar Ekranı, Acil Denetim, Bot Durumu, Kar Merkezi.

## 3. Mobil bağlantı

1. Telefonda uygulamayı açın; ilk açılış sihirbazında PC'nin LAN IP'sini girin
   (ör. `192.168.1.42:8010`) veya `HSC1-...` kurulum kodunu yapıştırın.
2. Ev dışı erişim için `https://...` tünel adresi girin. **Şifresiz HTTP** girilirse
   uygulama "aynı Wi-Fi dışında kullanmayın" uyarısı gösterir.
3. Girişten sonra **Mobil onay ve acil durdurma** ekranından bekleyen önerileri
   onaylayabilir/reddedebilir, **Acil Durdur** düğmesiyle (iki adımlı onay) KILL_SWITCH
   yazdırabilirsiniz. Bu ekranlar varsayılan olarak kapalıdır: `config.yaml mobile_actions`.

**2FA (varsayılan kapalı):** Kimlik ve Erişim sayfasından açılır; kurtarma kodları
**bir kez** gösterilir, güvenli yere yazın. Aynı 6 haneli kod 30 sn içinde ikinci kez kabul edilmez.

## 4. Yedekler nerede, nasıl geri yüklenir

- Otomatik yedekler: `users\backups\otomatik\backup_*` (son **7** tutulur).
- Kasa/API anahtarları yedeğe **yalnız** `HSC_BACKUP_PAROLA` ortam değişkeni verilmişse
  şifreli zarf olarak girer. Parola diske yazılmaz.
- Elle yedek/doğrulama: `python -m ui.backup_recovery yedek` · `python -m ui.backup_recovery dogrula`
- Geri yükleme tatbikatı (canlı klasöre değil, geçici hedefe):
  ```powershell
  .venv\Scripts\python.exe -m ui.yedek_otomasyonu --tatbikat "$env:TEMP\hsc_geri"
  ```

## 5. Sorun anında ilk bakılacak 5 şey

1. **API sağlığı:** `curl.exe -s http://127.0.0.1:8010/health` → `ok:true`, `version`, `paper_only:true`.
2. **Panel:** `curl.exe -s -o NUL -w "%{http_code}" http://127.0.0.1:8501/` → `200`.
3. **Son başlatma:** `Get-Content users\autostart.log -Tail 5` → `Sonuç: BAŞARILI` mı?
4. **Koruma turu:** `Get-Content users\koruma_surucusu.json` → `tur` artıyor mu, `at` taze mi?
5. **Loglar:** `users\backend.log`, `users\launch_app.log` son 30 satır.

Ek: `users\KILL_SWITCH` varsa yeni gerçek emir açılmaz. **Kaldırmak yalnız insan onayıyla**
olur (`CANLI-EMIR-ONAYLIYORUM` ifadesi + ortam onayı); uygulama bu dosyayı silmez.

## 6. Sık hatalar

| Belirti | İlk bakılacak |
|---|---|
| Panel açılmıyor | 8501 portu dolu mu; `users\launch_app.log` |
| `/health` 200 değil | `users\backend.log`; 8010 portu; `.venv` var mı |
| Mobil bağlanmıyor | PC IP/port, Windows güvenlik duvarı (8010), telefon aynı Wi-Fi'de mi |
| "Kasa yedeğe girmiyor" | `HSC_BACKUP_PAROLA` ortam değişkeni yok (bilinçli) |
| Koruma turu durdu | Takılma uyarısı; `users\koruma_surucusu.json`; `launch_all.py` ile yeniden başlat |

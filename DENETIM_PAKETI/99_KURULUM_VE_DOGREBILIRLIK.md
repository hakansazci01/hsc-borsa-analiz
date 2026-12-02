# KURULUM VE GERÇEK CİHAZ DOĞRULAMA REHBERİ (::DEV15)

Amaç: emülatör/unit kanıtını **gerçek cihaz kanıtına** çevirmek. Canlı emir
YOK, `paper_only=True`, `NO-GO`. Bu rehber yalnızca doğrulama yapar; hiçbir
adım gerçek emre izin vermez.

## 1. Paket

`C:\Users\hakan\Desktop\HSC_APP_PAKETI`

| Dosya | Amaç |
|---|---|
| `Windows\HSC_Borsa_Analiz_Kurulum.exe` | Inno Setup kurulum (önerilen) |
| `Windows\HSC_Borsa_Analiz.exe` | Tek dosya EXE (portatif) |
| `Windows\Flutter\hsc_borsa_analiz.exe` | Flutter Windows sürümü |
| `Android\Flutter\HSC_Borsa_Analiz_Flutter.apk` | Flutter Android sürümü |
| `DENETIM_PAKETI.zip` | Kanıt/test kayıtları |

## 2. Windows — kurulum ve doğrulama

1. `HSC_Borsa_Analiz_Kurulum.exe` → **/VERYSILENT /NORESTART** ile sessiz kurulum
   (veya çift tıkla, SmartScreen uyarısında "Daha fazla bilgi → Yine de çalıştır").
2. Uygulamayı aç; başlıkta `CANLI İŞLEM KAPALI` ve kilit simgesi görünmeli.
3. Backend'in ayakta olduğunu doğrula:
   ```
   curl http://127.0.0.1:8010/health
   ```
   Beklenen: `"paper_only": true`, `"live_allowed": false`, `"status": "ok"`.
4. Ek kanıt uçları: `/state`, `/metrics`, `/decisions`, `/history`, `/suggestions`.
   Tümü `ok:true` ve `live_allowed:false` döndürmeli.
5. Flutter Windows: `Windows\Flutter\hsc_borsa_analiz.exe` açılmalı; cihaz rozeti
   `masaüstü → mobil`, bağlantı rozeti `BAĞLI` veya `KOPTU` (salt okunur) olmalı.
6. Kaldırma: Inno Setup "Programlar ve Özellikler" üzerinden; EXE portatifse silmek yeterli.

## 3. Android — adb ile kurulum ve doğrulama

```powershell
adb devices                               # cihaz "device" durumunda olmalı
adb install -r Android\Flutter\HSC_Borsa_Analiz_Flutter.apk
adb shell monkey -p com.example.hsc_borsa_analiz -c android.intent.category.LAUNCHER 1
adb logcat -d | Select-String -Pattern "flutter|error"
```

- Uygulama **İnternet izni** ile kurulur; `10.0.2.2:8010` host makineyi işaret eder.
- Cihaz rozeti `mobil → masaüstü` görünmeli; koparsa `KOPTU` + "Yeniden dene" butonu.
- NO-GO başlığı ve kilit simgesi görünmezse **KURULUM BAŞARISIZ** sayılır.

## 4. Otomatik smoke

```powershell
python tests\smoke_release.py --package C:\Users\hakan\Desktop\HSC_APP_PAKETI --url http://127.0.0.1:8010
# gerçek Android cihaz bağlıysa:
python tests\smoke_release.py --package C:\Users\hakan\Desktop\HSC_APP_PAKETI --adb
```

Çıktı JSON: `verdict: PASS` veya `FAIL`; `adb.status: SKIP` cihaz yoksa normaldir
(fail-closed). `live_allowed` her zaman `false`.

## 5. Bilinen tuzaklar ve kök nedenleri

| Belirti | Kök neden | Çözüm |
|---|---|---|
| Windows build "Developer Mode" hatası | Flutter native plugin symlink izni | Eklenti kaldırıldı, `dart:io FileQueueStorage` kullanılıyor |
| Android bağlantı yok | Host adresi `127.0.0.1` (emülatör kendisi) | `--dart-define=HSC_WS_HOST=10.0.2.2` ile derle |
| `/health` 200 ama veri yok | Backend 8000 portunu başka servis kullanıyor | Backend `0.0.0.0:8010` üzerinde, Redis 6380 / DB 5433 |
| SmartScreen engeli | İmzasız EXE | "Daha fazla bilgi → Yine de çalıştır"; kurulum EXE'si önerilir |

Bu rehber GO kanıtı **DEĞİLDİR**; yalnızca dağıtımın doğru kurulduğunu kanıtlar. NO-GO korunur.

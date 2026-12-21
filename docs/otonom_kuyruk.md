# Otonom kuyruk durumu

Başlangıç: 2026-12-16 · Uygulama turu başlangıcı: 2026-12-17 00:25 · Repo: al sat boto · Dal: p0-edge-gate · Sunucu: AWS 13.60.38.51 (p0-edge-gate)

| # | Görev | Durum | Son commit | Test | Kısa sonuç |
|---|---|---|---|---|---|
| 1 | P0-66 mobil onay + acil durdurma | bitti | 3c5c8b3 | 8 Python + 3 Dart | Kilit, doğrulama, kill-switch sonucu; varsayılan kapalı |
| 2 | P0-72 kısmi dolum miktarı | bitti | 16751ed | 5 + 117 geniş | filled_qty/executedQty; 0 dolumda pozisyon yok |
| 3 | P0-73 açık küçük hatalar (i18n, api_keys, launch_all) | bitti | e742d58 | 70 + i18n 64 | i18n 64/64, ölü kod yok, modül başına tek süreç |
| 4 | P0-61 app_alive eşleşmesi | bitti | e7aa689 | 7 | Kabuk/filtre metni panel sanılmaz; panel PID 17188, 8501=200 |
| 5 | P0-74 2FA/TOTP | bitti | b81e85b | 7 + i18n 64 | RFC vektörleri geçti; varsayılan kapalı, sır şifreli |
| 6 | P0-70 trend bağımsız doğrulama | bitti | 043655d | 5 | Binance TR 4h 6000 bar, 8 fold · DSR 0.004, PBO 0.5 → doğrulanmadı |

Oturum kesilirse: bu dosyayı oku, "yapılıyor" veya "bekliyor" olan ilk görevden devam et.

Kuyruk sonu: ana kuyruk 6/6 + devam kuyruğu (A, B, 8a-8f, 9.x) bitti.
Canlı durum: `allow_real_orders: false`, gerçek emir yok, KILL_SWITCH yok
(`users/KILL_SWITCH=False`). AWS sunucusu `p0-edge-gate` dalında **64401cc**
(`/health version=64401cc`; bu dosyanın son docs commit'i kod değiştirmediği
için sunucuya ayrıca çekilmedi).

## Devam kuyruğu (A, B, 8a-8f, 9) — 2026-12-16 ikinci oturum

| # | Görev | Durum | Son commit | Test | Kısa sonuç |
|---|---|---|---|---|---|
| A | P0-66 çift `order_gate.guard` | bitti | cb1409a | 10 | `_order(gate_checked=True)`; kapı tek kez |
| B | 2FA ayrı deneme sayacı | bitti | b6e20dd | 10 | 5 deneme → 5 dk kilit; parola sayacı ayrı |
| 8a | Mobil onay ekranı | bitti | 198e050 | 11 Py + 5 Dart | Durum kartı, meşgul kilidi, güncel durum |
| 8b | Acil durdurma ana ekran | bitti | 46ba7ec | 6 Dart | İki adımlı onay + Türkçe sonuç |
| 8c | Panel sağlık şeridi | bitti | e55bd18 | 6 | 5 kart; yükleniyor/hata/boş/ok |
| 8d | Durum metinleri TR/EN | bitti | 55055fe | 67 | Tüm sayfalarda eksik EN anahtarı yok |
| 8e | Tema / dar ekran | bitti | 3c8b091 | 8 Dart | Wrap; açık+koyu temada taşma yok |
| 8f | Panik/kill uyarı bandı | bitti | 0c3176b | 9 Dart | Mobil kırmızı bant + panel uyarısı |
| 9.2 | Maker çıkış muhafazakâr | bitti | 96d4dcf | 5 | Dolum bilgisi yoksa satış kaydı yok |
| 9.3 | Komisyon farkı | bitti | afbfe87 | — | `docs/KOMISYON_FARKI.md`; config değişmedi |
| 9.4 | Sunucu-yerel config | bitti | cd45358 | — | 1 fark: backend DB yolu (kalıcı SQLite) |
| 9.5 | AWS senkron | bitti | 64401cc (sunucu) | — | `/health version=64401cc` = yerel kod SHA; panel 200, koruma 5595→5670 |
| 9.6 | README | bitti | 08a2269 | — | Kurulum/test/yayın/geri dönüş komutları |
| 9.7 | API uç listesi | bitti | c424e44 | 4 | 147 uç; 4 herkese açık, 4 mobil |
| 9.1 | Tam test taraması | bitti | 64401cc | 2624 passed + 6 skipped | 0 kırık; ilk taramadaki 5 hata kapatıldı |

## Kuyruk 2 (2026-12-16 üçüncü oturum)

| # | Görev | Durum | Test | Kısa sonuç |
|---|---|---|---|---|
| 1 | Kasa yedeği + sır izinleri + ana anahtar uyarısı | bitti | 8 passed + 1 skipped; 30 regresyon | Kasa `SECRET_FILES`ta; parolasız sızmaz; POSIX 0600, Windows atlanır |
| 2 | Limit maker beklemesiz akış + kısmi dolum | bitti | 8 passed + 189 regresyon | `LimitGiris` durum makinesi; kısmi dolumda kalan iptal, fallback korunur, `buy` callback ile pozisyon yazar |
| 3 | 8d kalanı: çevrilmemiş serbest Türkçe metin | bitti | 4 passed + 71 ilgili | 123 dosya tarandı; 8 anahtar eklendi; 10 metin gerekçeli kapsam dışı |
| 4 | Günlük şerit: limit/kısmi dolum görünürlüğü | bitti | 2 + 68 ilgili; 9 Dart | Panel tablosu + mobil durum kartı `Limit takip: N` |
| 5 | AWS doküman senkronu | bitti | Sunucu a9918b9 | /health 200 (64401cc, doküman kodu değiştirmez) | Yalnız doküman commit'i alındı; 4 kod commit'i sunucuda YOK (kural: dur ve raporla) |
| 6 | Strateji: maker trend + uzun ufuk ölçümü | bitti | 4 passed | 3 ölçüm de geçmedi: PF 0,173/0,145/0,952 · DSR ≤0,066 · PBO ≥0,5 · yayın yok |

### Kuyruk 2 sonu (6/6 bitti)

Commit'ler: 1 `a2fc195` · 2 `99ac921` · 3 `f2f10a5` · 4 `ce92dc4` · 5 `f62e207` · 6 `23f33da`.

Canlı kanıt (2026-12-16 16:42, HEAD `23f33da`): `/health` 200 · `version=23f33da` = HEAD ·
`paper_only=true` · `live_allowed=false` · panel 8501 = 200 · koruma turu **5 → 6 → 7** (artıyor) ·
`allow_real_orders: false` · `users/aktif_parametreler.json` yok · `users/KILL_SWITCH` yok ·
`autostart.log` son satırı `Sonuç: BAŞARILI`.

**ANOMALİ (gizlenmedi):** koruma turu 14:40'ta **13824** idi; 16:42'de **5** bulundu. Oturum/ortam
yeniden başladı; `users/` çalışma-zamanı durumu eski bir kopyadan dönmüş olabilir. Şu an artıyor
ama sayaç sıfırlanmasının nedeni kanıtlanamadı → risk listesinde.

**AWS:** sunucu `a9918b9` (yalnız doküman). `a2fc195..ce92dc4` **4 kod commit'i sunucuda YOK**;
"kod farkı varsa dur ve raporla" kuralı gereği senkron yapılmadı.

## Kuyruk 3 (2026-12-16 dördüncü oturum)

Prompt'taki 1-4 ve 8 numaralar Kuyruk 2'de zaten kapatıldı (tekrar edilmedi):
1 `a2fc195` · 2 `99ac921` · 3 `f2f10a5` · 4 `ce92dc4` · 8 `23f33da`. Madde 5 P0-61 daha önce
`e7aa689` ile kapandı (7 test). Madde 9 yalnız doküman: `f62e207` (sunucu `a9918b9`; kod farkında duruldu).

| # | Görev | Durum | Test | Kısa sonuç |
|---|---|---|---|---|
| 6 | P0-58 ALGOUSDT kökü + boyut kapısı | bitti | 8 + 98 regresyon | Ledger'da qty/net_tl yok → kasa oranı ölçülemedi; nominal+risk+stop kapısı eklendi. Not: `0ca578d` "13 test" der; P0-58 testleri 3 dosyada toplam 19 (defter_alanlari tek dosyada 5) |
| 7 | Trend: 12+ fold ve ikinci veri | bitti | 3 passed + 12 ilgili | BTC PF 0,404 · ETH PF 1,010 · DSR ≤0,173 · PBO 0,377/yok → doğrulanmadı, yayın yok |
| 10 | Tam doğrulama + canlı + rapor | bekliyor | — | — |

## Kuyruk 5 (2026-12-16 beşinci oturum) — "diğer işler"

| # | Görev | Durum | Commit | Test | Kısa sonuç |
|---|---|---|---|---|---|
| 1 | EXE tazeleme | bitti | 9724edb | healthz 200 (13,3 sn) | 155,7 MB, 2026-12-16 17:52; NOT: `.gitignore`da `dist_windows/` var ama dosya `.gitattributes` LFS kuralıyla DAHA ÖNCE takibe alınmış; commit ikili içerik değil 134 baytlık LFS pointer değiştiriyor |
| 2 | Mobil bağlantı sağlamlaştırma | bitti | 9bcfa0e + 8d804f5 | 6 yeni Dart | Şifresiz HTTP uyarısı (onboarding), ulaşılamaz sunucuda çökme yok |
| 3 | Yedek otomasyonu + tatbikat | bitti | c3ff06f | 11 (güncel; commit 6 diyordu) | Günlük şifreli yedek, 7'lik döndürme, kasa geri yükleme doğrulandı |
| 4 | İzleme / takılma uyarısı | bitti | 9d94c8f | 9 (güncel; commit 6 diyordu) | Eski/yok tur → panelde uyarı + kalp atışı logu |
| 5 | İşlem geçmişi + CSV | bitti | bee44c2 | 6 | Türkçe başlıklı UTF-8 CSV indirme, boş defter mesajı |
| 6 | Karar bekleyenler + README | bitti | 0ed357b | — | `docs/KARAR_BEKLEYENLER.md`; README bölümleri tam |
| 7 | Atlanan testler | bitti | 2294115 | 7 skip | 5 opt-in gerçek servis + 2 Windows/POSIX izin; hepsi gerekçeli |
| 8 | Boş kalırsan | kısmen | 8d804f5 | 1 Dart | Dar ekran + 1.3x yazı testi eklendi; diğer başlıklar açık |
| 9 | Final doğrulama | bitti | bu commit | aşağıda | Tam tarama + Flutter + canlı kanıt |

Canlı kanıt (18:05:41 yeniden başlatma): `/health` 200 `version=bee44c2` `paper_only=true` `live_allowed=false` · panel 200 (PID 30836, 18:06:29) · koruma turu 171 → 172 · `allow_real_orders: false` · `users/aktif_parametreler.json` yok · `users/KILL_SWITCH` yok · `autostart.log` son satırı BAŞARILI.

## Kuyruk 6 (2026-12-16 altıncı oturum)

| # | Görev | Durum | Commit | Test | Kısa sonuç |
|---|---|---|---|---|---|
| 1 | 2FA TOTP tekrar kullanımı | bitti | fd035eb | 16 | `son_adim` kalıcı; aynı/eski adım ret, sonraki adım kabul |
| 2 | Panel/mobil kullanılabilirlik | kısmen | 83d0317 | 13 Dart | Dokunma hedefleri 48dp; diğer başlıklar (donma, ilerleme, terim tutarlılığı) açık |
| 3 | Maker iptal izi | bitti | 06c1180 | 5 | TTL/borsa/hata nedenleri denetim defterine; iptal başarısızsa yuva korunur |
| 4 | Arayüz tutarlılığı / erişilebilirlik | bitti (mobil) | 83d0317 | 13 Dart | Dokunma hedefi düzeltildi; "Kar/Zarar" ↔ "Kâr/Zarar" tutarsızlığı not edildi (düzeltilmedi) |
| 5 | Yedek/takılma ince ayarı | bitti | 4942fe2 | 9 | Eşik config'ten; kasa yedek dışıysa panel uyarısı; zarf bütünlük kontrolü |
| 6 | Karar bekleyenler belgesi | bitti | 7d027c5 | — | 2FA tekrar kullanımı kapandı olarak işlendi |
| 7 | Boş kalırsan | açık | — | — | Log döndürme/oturum/sessiz exception taramaları yapılmadı |
| 8 | Final doğrulama | bitti | bu commit | 2712 passed + 7 skipped; Flutter 121 passed 1 skipped | Canlı: `/health` 200 `version=acbf3a7`=HEAD, panel 200, koruma 395→396, allow false, aktif yok, KILL yok |

Kuyruk 6 notu: ilk tam taramada `test_p0_35_tutarli_net` canlı defter büyürken kırıldı; test state snapshot'ına göre karşılaştıracak şekilde düzeltildi (`f97aaf2`). Sonraki tam tarama **2712 passed, 7 skipped**.

## Kuyruk 7 (2026-12-16 yedinci oturum)

| # | Görev | Durum | Commit | Test | Kısa sonuç |
|---|---|---|---|---|---|
| 1 | AWS senkron planı (salt hazırlık) | bitti | acbf3a7 | — | `docs/AWS_SENKRON_PLANI.md`; uygulanmadı, onay bekliyor |
| 2 | JSONL dayanıklılığı | bitti | 9023d86 | 8 | Bozuk UTF-8/yarım satır yalnız kendini kaybettirir; kilit sayacı; yazma hatası False |
| 3 | Performans: büyük defter | bekliyor | — | — | — |
| 4 | Mobil release hazırlığı | bekliyor | — | — | — |
| 5 | Backend API sağlamlaştırma | bitti | 2a21388 | 7 | 2MB gövde sınırı (413), /push/send çift gönderim koruması, CORS testi |
| 6 | Test kapsamı: riskli modüller | bekliyor | — | — | — |
| 7 | Kullanım kılavuzu | bitti | 4651ee3 | — | `docs/KULLANIM_KILAVUZU.md` |
| 8 | Boş kalırsan | açık | — | — | — |
| 9 | Final doğrulama | bitti | bu commit | 2727 passed + 7 skipped | 0 kırık; Flutter son: 121 passed 1 skipped |

## Kuyruk 8 (2026-12-16 sekizinci oturum)

| # | Görev | Durum | Test | Kısa sonuç |
|---|---|---|---|---|
| 1 | Tanılama paketi | bitti | 8 + AppTest | `ui/tanilama.py`; maskeli Markdown indirme, diske yazmaz |
| 2 | Günlük özet raporu | atlandı | — | Kuyruk 6 işlem geçmişi CSV dosyasıyla çakışıyor (çakışma kuralı) |
| 3 | Uçtan uca senaryo testleri | atlandı | — | Takılma/CSV/yedek maddeleri yasak dosyalara değiyor |
| 4 | Rakip karşılaştırması | bitti | — | `docs/RAKIP_KARSILASTIRMA_2026-12.md`; kod değişmedi |
| 5 | Boş kalırsan | açık | — | — |
| 6 | Final doğrulama | bitti | 2735 passed + 7 skipped | 0 kırık; Flutter 121 passed 1 skipped |

## Kuyruk 9 (2026-12-16 dokuzuncu oturum, başlangıç ~22:10)

| # | Görev | Durum | Test | Kısa sonuç |
|---|---|---|---|---|
| 1 | Mobil onay/acil durdurma kalanı | atlandı | — | `mobil_onay_screen.dart`/`main.dart` Kuyruk 6'da değişti (çakışma kuralı) |
| 2 | Felaket kurtarma | atlandı | — | Yedek otomasyonu (Kuyruk 6) ve `KULLANIM_KILAVUZU.md` (Kuyruk 7) yasak listede |
| 3 | Günlük bakım ve dayanıklılık | bitti | 7 | `ui/log_bakim.py`: 10 MB log döndürme, 5 gz arşiv, disk uyarısı, sağlık dry-run |
| 4 | Arayüz kalanı | atlandı | — | `mobil_onay_screen.dart` Kuyruk 6 dosyası |
| 5 | Strateji doğrulama | atlandı | — | Strateji betikleri çakışma kuralında yasak |
| 6 | Boş kalırsan | açık | — | Bütçe kalmadı |
| 7 | Final doğrulama | bitti | 2742 passed + 7 skipped; Flutter 121 passed 1 skipped | 0 kırık |

## Doğrulama özeti (ikinci oturum sonu)

- Python tam tarama: **2624 passed, 6 skipped, 0 failed** (`pytest tests -q --ignore=test_exe_embedding --ignore=test_final_integrity`, 19 dk 13 sn).
- Flutter tam paket: **112 passed, 1 skipped** (`flutter test`).
- Canlı (yerel): `/health` 200, panel 200, koruma turu artıyor, `allow_real_orders: false`, `users/aktif_parametreler.json` yok.
- AWS: `/health version=64401cc` = yerel kod SHA; ayrıntı için 9.5 satırı.
- Gerçek emir yok; KILL_SWITCH oluşturulmadı/silinmedi.

## Güvenlik araştırma öncelik listesi (bu oturumda DÜZELTİLMEDİ)

1. **TOTP tekrar kullanımı**: aynı 6 haneli kod 30 sn penceresinde ikinci kez kabul edilir; son kullanılan adım sayacı yok (`ui/totp_2fa.py:260`).
2. **TOTP ana anahtarı şifreli metinle aynı klasörde**: `users/totp_master.key` + `users/totp_2fa.json` (`ui/totp_2fa.py:30-31,96`) birlikte kopyalanırsa çözülür; işletim sistemi kasasına taşınmalı.
3. **Onay denetimi fail-open**: denetim dosyası yazılamazsa `OSError` yutulur ve onay devam eder (`ui/mobil_onay.py:39-57`).
4. **Limit takip callback'i kilitsiz state yazar**: arka plan iş parçacığındaki `_giris_sonrasi` (`ui/tr_scalper.py:707`) tr_runner ile aynı dosyalara eşzamanlı yazabilir.
5. **Kısmi dolumda kalan iptal başarısızsa tekrar yok**: yalnız `uyari` alanı yazılır (`ui/entry_orders.py:261-264`); emir açık kalabilir.

## Hakan'ın kararı gerekenler
- **Azure'ye dokunulmadı** (onay yok; git de yok).
- `p0-edge-gate` dalı origin'e **push edilmedi** (kural gereği). Sunucuya taşımak için
  bundle/pull adımı ayrıca onay ister.
- **Kasa ana anahtarı OneDrive dışına taşınsın mı?** `keys/` ve `users/` OneDrive
  senkronizasyonu içinde; şifreli kasa anahtarı bulut senkronuna giriyorsa ayrı disk daha güvenli.
- **Gerçek para stratejisi**: Binance TR OCO mu, Bybit bekçi mi? İkisi de gerçek emir
  yetkisi ister; `allow_real_orders` bilinçli olarak kapalı bırakıldı.
- **Taker komisyon**: repo %0,15, Binance TR bildirimi %0,20. Hangisi kullanılsın?
  (`docs/KOMISYON_FARKI.md`; config değiştirilmedi.)
- **Yerel backend DB**: `:memory:` mi kalmalı, kalıcı `users/hsc_backend.db` mi?
  (`docs/SUNUCU_YEREL_CONFIG_FARKI.md`; sunucu kalıcı kullanıyor.)
- **2FA**: varsayılan kapalı. Hakan kendi hesabında açmak istiyor mu? Açılınca giriş
  kodu zorunlu olur (`app_pages/kimlik_ve_erisim.py`).
- **KILL_SWITCH**: şu an yok (`users/KILL_SWITCH=False`); bu oturumda oluşturulmadı/silinmedi.


## Denetim düzeltmesi — Kuyruk 17 ve Kuyruk 18 envanteri (2026-12-17)

Bu bölüm `docs/DENETIM_2026_12_17.md` bulgularına göre **yalnız gerçek durumu** yazar; uydurma madde yoktur.

### Kuyruk 17 (6 faz, 23 madde)

- **Plan/rapor belgesi repoda YOK** (`docs/` içinde "Kuyruk 17" geçen dosya yok). 6 faz / 23 madde listesi
  doğrulanamadı; madde-madde "bitti" iddiası **yapılmadı / bekliyor**.
- `932640e` commit mesajında "Kuyruk 17/4.2" geçer: tüm kaynak `.py` derlenir, test dosyaları toplanabilir
  (2 test, `tests/test_sozdizimi_ve_toplanabilirlik.py`). Bu tek kanıtlı Kuyruk 17 maddesidir.
- Kuyruk 9 sonrası (22:10'dan sonra) yapılan ve dosyalarda doğrulanan işler (Kuyruk 17/18 kapsamı karışık):
  `f5a496e` bildirim merkezi (7 test) · `2ce3e9a` config şeması + ayar izi (7) · `cc1a2bd` uzun çalışma
  testi (3) · `ac60733` portföy risk sınırı (7) · `6fa9be3` sır tarayıcı (6) · `9e7fda1` bildirim
  tercihleri (6) · `c1dcd3d` ret günlüğü (5) · `932640e` sözdizimi/toplanabilirlik (2) · `a729951`
  ortam kontrolü modülü (5) · `223ef8e` yedek ikinci kopya (5) · `3a7c578`+`0f2d1e0` kasa parola
  değiştirme (6).
- Kalan Kuyruk 17 maddelerinin listesi olmadığı için envanter dışı maddeler **bekliyor** (ayrı turda plan gerekir).

### Kuyruk 18 (ortam modülü + yedek kopya + A.1–B.6)

| # | Görev | Durum | Kanıt / not |
|---|---|---|---|
| A.1 | Ortam kontrolü panel kartı | bitti (bu tur, 2026-12-17) | Modül `ui/ortam_kontrolu.py` (`a729951`, 5 test); panel kartı `app_pages/sistem_durumu.py` içinde; `tests/test_ortam_kontrolu.py` 6 passed (AppTest dahil) |
| A.2 | Kasa parolasi değiştirme / yeniden şifreleme | bitti | `3a7c578` + test düzeltmesi `0f2d1e0`; `scripts/parola_degistir.py`, 6 test |
| A.2b | Yedek arşivlerini yeniden paketleme | bitti (2026-12-17 kalanlar turu) | `scripts/yedek_yeniden_paketle.py`: kaynak korunur, secrets.enc eski parolayla açılıp yeni parolayla yeniden şifrelenir + geri okuma doğrulaması, .eski yok (yeni klasör), parola sızmaz; `tests/test_yedek_yeniden_paketle.py` 5 passed |
| A.2c | Yedek ikinci kopya betiği | bitti | `223ef8e`, `scripts/yedek_kopyala.py`, 5 test |
| A.4 | Kaos testleri (8+ senaryo) | bitti (2026-12-17) | `tests/test_kaos.py` 9 test; `ui/log_store.py` 1 MB üstü dev satır atlanır (gerçek açık düzeltmesi) |
| A.5 | Fiyat kaynağı çapraz doğrulama | bitti (2026-12-17) | `ui/price_crosscheck.py`: config `guards.fiyat_fark_esigi_pct: 2.0`, `giris_kapisi`/`giris_denetimi`, `entry_orders.giris_emri` eşik üstünde emir göndermez; `tests/test_fiyat_capraz.py` 6 passed |
| A.6 | i18n bütünlüğü + dil seçici | bitti (2026-12-17) | `ui/i18n.py`: `dogrula()` eksik/boş anahtar, `dil_secici()` kalıcı tercih; panelde seçici; `tests/test_i18n_butunluk.py` 4 passed + `test_i18n.py` toplam 68 passed |
| A.7 | Sistem sağlık metrikleri kartı | bitti (2026-12-17) | `ui/saglik_metrikleri.py`: son tur süresi, son 100 ort/en uzun, son 24 saat tur; panel kartı; `tests/test_saglik_metrikleri.py` 5 passed + AppTest |
| B.1 | Güvenlik öz denetimi | bitti (2026-12-17) | `ui/guvenlik_denetimi.py`, `scripts/guvenlik_denetimi.py --rapor` → `docs/GUVENLIK_DENETIMI.md`, panel kartı; `tests/test_guvenlik_denetimi.py` 8 passed + AppTest |
| B.2 | Ağ durumu kartı | bitti (2026-12-17) | `ui/ag_durumu.py`: dinlenen soketler, 0.0.0.0/:: uyarısı, ölçülemedi; panel kartı; `tests/test_ag_durumu.py` 5 passed + AppTest |
| B.3 | Otomatik başlatma denetimi kartı | bitti (2026-12-17) | `ui/otomatik_baslatma.py`: Startup bat/HKCU Run/görev var-yok-ölçülemedi, sistem değiştirilmez; panel kartı; `tests/test_otomatik_baslatma.py` 5 passed + AppTest |
| B.4 | Sembol kuralları | bitti (2026-12-17) | `ui/emir_kurallari.py`: min adet, adet/fiyat adımı, `yuvarla()` aşağı yuvarlama/ret, meta yok fail-closed (mevcut davranış); panel tablosu; `tests/test_sembol_kurallari.py` 6 passed + AppTest |
| B.5 | Kağıt emir yönetimi | bitti (2026-12-17) | `ui/kagit_emir.py`: açık emir listesi, kısmi dolum, onaylı iptal, tekrar iptal reddi; panel kartı; `tests/test_kagit_emir.py` 6 passed + AppTest |
| B.6 | Dış istek hız sınırı ve 429/Retry-After | bitti (2026-12-17) | `ui/dis_hiz_siniri.py`: pencere limiti, 429/418/503 Retry-After bloğu, sahte saat/istemci; `tests/test_dis_hiz_siniri.py` 5 passed (gerçek bekleme/ağ yok) |

### 9724edb EXE / LFS üzerine inceleme ve öneri

- `.gitignore:90` `dist_windows/` içerir; ancak dosya `.gitattributes` (`*.exe filter=lfs`) ile daha önce
  takibe alınmış. Git ignore, **izlenen** dosyaları etkilemez. Bu yüzden `9724edb` ikiliyi değil 134 baytlık
  LFS pointer'ı commit'ledi; yerel ikili 163.270.152 bayt, repoda yok.
- Geçmiş değiştirilmedi. Öneri: ikili EXE repoda tutulmasın → `git rm --cached dist_windows/HSC_Borsa_Analiz.exe`
  ayrı onaylı commit ile yapılmalı; LFS geçmişi ayrıca değerlendirilmeli. Bu turda uygulanmadı.

## Uygulama turu sonu (2026-12-17, başlangıç 00:25)

| Madde | Durum | Son commit |
|---|---|---|
| 1 Denetim düzeltmeleri (belge/git) | bitti | `a085075` |
| A.1 Ortam panel kartı | bitti | `1a10a5b` |
| A.4 Kaos testleri (9 senaryo) | bitti | `d64989c` |
| A.5 Fiyat çapraz doğrulama | bitti | `ee2e30d` |
| A.6 i18n bütünlüğü + dil seçici | bitti | `4e3e2d0` + eksik dosya `855cd8b` |
| A.7 Sağlık metrikleri kartı | bitti | `8e9952a` |
| B.1 Güvenlik öz denetimi | bitti | `7ea40ad` |
| B.2 Ağ durumu kartı | bitti | `a74d85f` |
| B.3 Otomatik başlatma denetimi | bitti | `5d84ee7` |
| B.4 Sembol kuralları | bitti | `2f15e49` |
| B.5 Kağıt emir yönetimi | bitti | `e5e400e` |
| B.6 Dış istek hız sınırı | bitti | `36e02ff` |
| 13 Boş kalırsan | bekliyor | Sır izin testleri Windows'ta atlanıyor; dikkat maddeleri `docs/GUVENLIK_DENETIMI.md` sonunda sıralandı |
| A.2b Yedek arşivi yeniden paketleme | bekliyor | Kod yok; bu turda kapsam dışı |
| Kuyruk 17 kalan maddeleri | bekliyor | Plan belgesi yok; envanter yukarıda |

Final doğrulama (2026-12-17 01:36):
- Tam Python: `pytest tests --ignore=tests/test_exe_embedding.py --ignore=tests/test_final_integrity.py -q` → **2861 passed, 7 skipped, 0 failed** (1416,62 sn).
- Flutter (`app/`): **121 passed, 1 skipped** (`+121 ~1 All tests passed!`).
- Canlı: `launch_all.py` BAŞARILI; `/health` 200 `version=426ba6b` = HEAD; panel 8501 = 200; koruma turu **1081 → 1082**; `config.yaml:192 allow_real_orders: false`; `users/aktif_parametreler.json` yok; `users/KILL_SWITCH` yok. Push/AWS/Azure yok.

## Kalanlar turu (2026-12-17, başlangıç 01:39)

| Madde | Durum | Kanıt |
|---|---|---|
| A.2b | bitti | `ae88f18`; `scripts/yedek_yeniden_paketle.py`, 5 test |
| 1.1 Yardım merkezi | bitti | `app_pages/yardim.py` + `ui/yardim_merkezi.py` (7 başlık, arama); `tests/test_yardim_merkezi.py` 4 passed + AppTest |
| 1.2 Sürüm bilgisi | bitti | , panel kartı;  3 passed + AppTest |
| 1.3 Mobil sürüm | bitti | `ui/mobil_surum.py` min_supported + sırsız `/app/version`; Flutter `minSurumUyarisi` + açılış uyarısı; kural `docs/MOBIL_SURUM_KURALI.md`; Python 9 passed (2 yeni), Dart 4 passed (2 yeni) |
| 1.4 Türkçe metinler | bitti | `backend/app/main.py` + `services/experiment.py` 4 metin; `docs/TURKCE_METIN_DUZELTMELERI.md`; `tests/test_turkce_metinler.py` 3 passed |
| 1.5 Aylık özet | bitti | `ui/aylik_ozet.py` (salt okunur defter, 30 gün, günlük kırılım, ücret payı, veri yok), panel kartı + Markdown indir; `tests/test_aylik_ozet.py` 3 passed + AppTest; 1.1 eksik EN anahtarları tamamlandı |
| 2.1 Yol güvenliği | bitti | `ui/yol_guvenligi.py`, `docs/YOL_GUVENLIGI_DENETIMI.md`; `tests/test_yol_guvenligi.py` 5 passed |
| 2.3 Oturum çerezi | bitti | `ui/oturum_guvenligi.py` (HttpOnly, SameSite=Strict, HTTPS Secure, yeni kimlik, sunucu iptali); `tests/test_oturum_guvenligi.py` 5 passed |
| 2.4 API doğrulama | bitti | `ui/api_dogrulama.py` (NaN/sonsuz/negatif/aralık/uzun metin/fazladan alan, Türkçe kod+mesaj); `tests/test_api_dogrulama.py` 5 passed |
| 2.2 Bağımlılık envanteri | bitti | `scripts/bagimlilik_envanteri.py`, `docs/BAGIMLILIK_ENVANTERI.md`; tarama yapılamadı (çevrimdışı, paket kurulmadı); `tests/test_bagimlilik_envanteri.py` 2 passed |
| 3.1 Güvenli yeniden başlatma | bitti | `risk.resume_observe_minutes: 15` (0 kapalı), `ui/izleme_modu.py` ilk N dk giriş yok/çıkış serbest, panel göstergesi; `tests/test_izleme_modu.py` 6 passed + AppTest |
| 3.2 İşlem günü simülasyonu | bitti | `ui/gun_simulasyonu.py` (sabit tohum, sentetik veri, gerçek `giris_kapisi` + `izleme_modu`, geçici klasör, `AdimHatasi(adim)`); `tests/test_gun_simulasyonu.py` 5 passed (<2 sn, ağ yok) |
| 3.3 Günlük rapor | bitti | `scripts/gunluk_rapor.py` (son 24 sa, `users/gunluk_raporlar/YYYY-MM-DD.md`, aynı gün günceller, 90 gün yalnız kendi klasörü, zamanlayıcı yok); `tests/test_gunluk_rapor.py` 4 passed |
| 3.4 Geri yükleme doğrulama | bitti | `scripts/geri_yukleme_dogrula.py` (config, kasa/parola yok ifadesi, defter+satır, klasör/izin, çıkış 0/1, onarım yok); `tests/test_geri_yukleme_dogrula.py` 5 passed |
| 4.1 Test kapsamı | bitti | `scripts/test_kapsami.py`, `docs/TEST_KAPSAMI.md` (testi olmayan ilk 20, modül-test tablosu, kaba kapsam); `tests/test_test_kapsami.py` 3 passed |
| 4.2 zaten var (932640e) | — | atlandı |
| 4.3 Ölü kod raporu | bitti | `scripts/olu_kod.py`, `docs/OLU_KOD_RAPORU.md` (aday listesi, doğrulama gerekli notu, kod silinmedi); `tests/test_olu_kod.py` 3 passed |
| 4.4 API dokümanı | bitti | `scripts/api_dokumani.py` (AST ile 143 gerçek uç), `docs/API_DOKUMANI.md`; `tests/test_api_dokumani.py` 2 passed |
| 4.5 En yavaş 3 test | bitti (değişiklik yok) | `--durations=10`: 1) `test_app_flow::test_all_pages` 214.4s, 2) `test_yukselis_takibi::test_refuses_when_real_orders_allowed` teardown 210.3s, 3) `test_endpoint_safety_contract::test_all_get_endpoints_never_claim_go_or_live` 52.6s; testi zayıflatmadan kısalma yok → değişiklik yok |
| 5.1 Hacim filtresi | bitti (ölçüldü: 4h/1h/1d Binance TR + 1d/1h BIST, doğrulanmadı) | `scripts/p0_77_hacim_filtresi.py` (`--aralik`, `--kaynak binance|bist`): 4h HAVUZ PBO 0,218; 1h taker PBO 0,393; 1d maker DSR 0,142 / PBO 0,722; BIST 1d maker DSR 0,043 / PBO 0,373; BIST 1h taker PBO 0,393; hiçbir sembol/havuz eşiği geçmedi, `docs/P0_77_HACIM_FILTRESI.md`; `tests/test_p0_77_hacim.py` 3 passed |
| 5.2 Zaman dilimi | bitti (ölçüldü: 4h/1h/1d Binance TR + 1d/1h BIST, doğrulanmadı) | `scripts/p0_78_zaman_dilimi.py` (`--aralik`, `--kaynak`): BIST 1h maker akşam havuz DSR 0,932 / PBO 0,286; ASELS akşam maker tekil satır DSR 0,996 / PBO 0,004 ama N=80 DSR 0,831 ve havuz PBO >0,10 → doğrulanmadı; `docs/P0_78_ZAMAN_DILIMI.md`; `tests/test_p0_78_zaman.py` 3 passed |
| C Madde 13 | bitti | Windows izin testleri artık atlanmıyor: `ui/dosya_izni.py` Windows'ta `icacls` ile ACL sıkılaştırır (kalıtım kaldır, yalnız kullanıcı + SYSTEM), `izin_dar_mi` iki platformda doğrular; `backup_recovery._atomik_yaz` 0600 dosyalarda `sikilastir` çağırır; `tests/test_p0_68b_sir_izinleri.py` + `tests/test_p0_18_sifreli_yedek.py` 24 passed (0 skipped); gerekçeler `docs/ATLANAN_TESTLER.md` |
| 5.3 İleri test kaydı | bitti | `scripts/ileri_test_kaydi.py` (`users/ileri_test_kaydi.jsonl`, "kayıt yok" desteği, 30 gün özeti), `docs/ILERI_TEST_PLANI.md`; `tests/test_ileri_test_kaydi.py` 3 passed; zamanlayıcı/emir yok |


## Kalanlar turu — kapanış (2026-12-17 ~02:56)

- Tam pytest (`--durations=10`, ign. exe_embedding/final_integrity): **2925 passed, 7 skipped, 2 failed** (1553.83s). Başarısızlar bu turda düzeltildi ve tekrar koşuldu:
  - `test_i18n_serbest_metin::test_backend_metinleri_bilinen_listede` (yeni Türkçe API metni bilinen listeye eklendi) → passed
  - `test_meta_tasks_batch16::test_g3_navigation_all_links` (`yardim` sayfası `streamlit_app.py` navigasyonuna eklendi) → passed
  - Düzeltme sonrası ilgili 2 test: 2 passed. Tam suite yeniden koşulmadı (süre sınırı).
- Flutter: `flutter test` → **123 passed, 1 skipped** (EXIT 0).
- Kalan/bekliyor: **3.2? bitti**, **4.5 bitti (değişiklik yok)**, **5.1/5.2 bitti (veri yok, uydurma veri yok)**, **6.1 bitti (README listesi)**; **C (Madde 13)**: güvenlik raporu sıralaması önceki turda yapıldı, Windows izin testleri bu turda yapılmadı → bekliyor. D (launch_all + /health + panel + bayraklar) bu kapanıştan hemen sonra çalıştırıldı.
- Kural durumu: push yok, AWS/Azure yok, `allow_real_orders: false`, KILL_SWITCH/aktif_parametreler yok, anahtar taşınmadı, sır commit/rapor dışı, her madde ayrı commit.

## Kapanış turu (2026-12-17 03:35)

- **C (Madde 13) bitti:** `1c03694`. Windows'ta sır dosyası izinleri artık atlanmaz; `ui/dosya_izni.py` `icacls` ile kalıtımı kaldırır ve yalnız kullanıcı + SYSTEM bırakır, `izin_dar_mi` iki platformda doğrular. `backup_recovery._atomik_yaz` 0600 dosyalarda `sikilastir` çağırır. İzin testleri: 24 passed, 0 skipped. Atlama gerekçeleri: `docs/ATLANAN_TESTLER.md`.
- **Tam pytest (`--durations=10`):** 2936 passed, 5 skipped, **2 failed** (1526.08s). İki kırmızı bu turdaki değişiklikten çıktı (i18n kapsam sayacı 10→11; `docs/TEST_KAPSAMI.md` tazelenmesi). Düzeltildi (`7e04990`) ve `tests/test_i18n_serbest_metin.py` + `tests/test_test_kapsami.py`: **7 passed**. Tam suite düzeltmeden sonra yeniden koşulmadı (süre sınırı).
- **Canlı kanıt:** HEAD `7e04990`; `/health` 200 `version=7e04990`, `live_allowed=false`, `paper_only=true`; panel 200; koruma turu 1317→1318; `allow_real_orders: false`; `users/aktif_parametreler.json` yok; KILL_SWITCH yok; `launch_all.py` → BAŞARILI.
- **5.1 / 5.2 notu:** kalan iş DEĞİL — yerel gerçek kline verisi olmadığı için "veri yok" durumunda; gerçek veri gelince betikler (`scripts/p0_77_hacim_filtresi.py`, `scripts/p0_78_zaman_dilimi.py`) çalıştırılıp ölçülecek.
- **Kalan madde:** yok (Kuyruk 17 maddeleri + C tamam). Açık risk: tam suite düzeltme sonrası tekrar koşulmadı; yalnız etkilenen 7 test yeşil.


## Ölçüm turu (2026-12-17, Hakan "ölçümlerini yap")

- **Gerçek veri bulundu ve çekildi:** `ui/public_klines.py` ve `scripts/p0_70_trend_dogrulama.py:veri_cek` (Binance TR, `api.binance.me`) ağ erişimi var. 6 sembol × 4h × 10.000 bar (2022-05-25 → 2026-12-17): BTCTRY, ETHTRY, BNBTRY, SOLTRY, XRPTRY, AVAXTRY. `users/kline/*_4h.csv` (git dışı, gerçek borsa verisi; uydurma yok). 5.1/5.2'nin "veri yok" çıkma nedeni: betikler yalnız `users/kline`, `data/klines`, `results/klines` klasörlerinde ≥4 dosya arıyordu ve o klasörler yoktu; betikte veri okuma da yoktu.
- **5.1 hacim filtresi (gerçek veri, 12 fold, purge 30, embargo 3, DSR/PBO `edge_senkron`):** taker HAVUZ 9473 işlem, net ort. -0,117 puan, DSR≈0, PBO 0,218; maker HAVUZ net ort. -0,067, DSR≈0, PBO 0,222. En iyi tekil SOLTRY maker DSR 0,083 / PBO 0,060. Eşiği (DSR>=0,95 ve PBO<=0,10) geçen yok → doğrulanmadı.
- **5.2 zaman dilimi (aynı veri):** taker HAVUZ gece DSR≈0 PBO 0,313; sabah ≈0 / 0,313; öğle ≈0 / 0,313; akşam ≈0 / 0,313; tüm dilimler negatif. Maker da negatif. Eşiği geçen yok → doğrulanmadı.
- **Mevcut trend ölçüm araçları gerçek veriyle:** `scripts/p0_70c_trend_12fold.py` (12 fold, Binance TR 4h): BTCTRY taker DSR 0,016 / PBO 0,056, maker DSR 0,024 / PBO 0,056; ETH_TRY taker DSR 0,167 / PBO 0,337, maker DSR 0,189 / PBO 0,298 — hepsi doğrulanmadı. `scripts/p0_70_trend_dogrulama.py` (8 fold, 6000 bar): BTCTRY taker DSR 0,0015 / PBO 0,914, maker DSR 0,0025 / PBO 0,914 — doğrulanmadı. `scripts/p0_69_strateji_ailesi.py` (8 fold, gerçek borsapy/BTCTurk 5m-15m-1h-4h, BTC/ETH, 8 veri seti): a uzun tutma DSR≈0 / PBO 0,869; b trend DSR 0,256 / PBO 0,325; c olasılık DSR 0 / PBO 0,563 — hepsi doğrulanmadı.
- **Değişmez kurallar:** push/AWS/Azure yok, `allow_real_orders: false`, KILL_SWITCH yok, canlı emir yok, sır yok; sadece ölçüm.


## Ölçüm turu 2 (2026-12-17, kalan aralıklar: 1h, 1d, BIST)

- **Veri:** Binance TR (`api.binance.me`, `scripts/p0_70_trend_dogrulama.py:48,66`): aynı 6 sembol için 1h (10.000 bar, 2025-10-26 → 2026-12-17) ve 1d (2009–2555 bar, 2019-12-20 → 2026-12-17; SOLTRY 2021-06-18'den, AVAXTRY 2020-11-20'den). BIST gerçek kaynağı var: borsapy (`scripts/bist_strateji_karsilastirma.py:31-38`, `ui/bist_tarama.py:68-71`); 10 sembol (THYAO, GARAN, AKBNK, ASELS, SISE, EREGL, TUPRS, KCHOL, SAHOL, BIMAS): 1d 1825 bar (2019-09-05 → 2026-12-16), 1h 3102 bar (2025-09-19 → 2026-12-16). Hepsi `users/kline/` ve `users/kline/bist/` altında (git dışı), gerçek veri.
- **5.1 sonuç (12 fold, purge 30, embargo 3, DSR/PBO `edge_senkron`):** 1h taker HAVUZ 8542 işlem net -1342,39 puan DSR 0 / PBO 0,393 (maker -915,29, DSR 0 / PBO 0,429); 1d taker 1833 işlem +203,27 DSR 0,068 / PBO 0,746, maker +294,92 DSR 0,142 / PBO 0,722; BIST 1d taker 3043 işlem -15,03 DSR 0,004 / PBO 0,397, maker +137,12 DSR 0,043 / PBO 0,373; BIST 1h taker 4630 işlem -542,18 DSR 0 / PBO 0,393, maker -310,68 DSR 0 / PBO 0,401. Eşiği (DSR>=0,95 ve PBO<=0,10) geçen sembol/havuz yok.
- **5.2 sonuç:** 1h Binance tüm dilimler negatif, havuz PBO 0,496; 1d Binance yalnız "gece" dilimi (günlük damga 00:00) taker DSR 0,127 / PBO 0,714, maker DSR 0,373 / PBO 0,575; BIST 1d yalnız "sabah" (damga 09:00) taker DSR 0,093 / PBO 0,472, maker DSR 0,556 / PBO 0,262; BIST 1h: gece işlem yok (piyasa kapalı), sabah/öğle negatif, akşam taker +19,09 DSR 0,347, maker +70,59 DSR 0,932, havuz PBO 0,286. ASELS 1h maker akşam tekil satır DSR 0,996 / PBO 0,004 (103 işlem, +0,182 puan ort.) ama çoklu test N=80 ile DSR 0,831 ve havuz PBO 0,286 > 0,10 → doğrulanmadı.
- **Eksik kalan:** eşiği geçen hipotez yok. BIST 1h geçmişi borsapy'de ~1 yıl (3102 bar); Binance 1h 10.000 bar (~13,7 ay); 5.1/5.2 dışındaki diğer ölçüm araçları bu turda yeniden koşulmadı (önceki tur sonuçları geçerli).
- **Kurallar:** push/AWS/Azure yok, `allow_real_orders: false`, KILL_SWITCH yok, canlı emir yok, sır yok; tek commit.

## Otonom strateji araştırma turu 1 (2026-12-18)

- **Kapsam:** 5.1/5.2 sonrası eşiği (DSR>=0,95 ve PBO<=0,10) geçen doğrulanabilir kural arayışı; yeni özellik yok, yalnız ölçüm. Ayrıntı: `docs/STRATEJI_ARASTIRMA_2026_12_17.md`; betik: `scripts/strateji_arastirma_2026_12_17.py`; ham çıktı: `results/strateji_arastirma_2026_12_17.json`.
- **Veri:** BIST için `borsapy period='max'` ile daha uzun geçmiş: 1h 7378 bar (2024-01-02 → 2026-12-17), 1d 3650 bar (2012-05-29 → 2026-12-17), 4h 5199 bar (2020-01-02 → 2026-12-17; günde 3 bar 09/13/17). Yerel kopyalar `users/kline/bist/*_max.csv` (git dışı). 1h için 2024-01-02 öncesi gerçek veri yok: yfinance 1h 730 gün (6365 bar, 2024-01-18'den), borsapy/TradingView 1h 2024-01-02'de kesiliyor (`borsapy/_providers/tradingview.py:119-131,370-400`; `yfinance/scrapers/history.py:242,3043`).
- **ASELS 1h akşam derin inceleme:** Uzun veride ASELS sabit saat 18 (%70 IS / son %30 OOS) maker 212 işlem +0,1984/t, t=4,55, DSR(N=194)=0,9747; ancak ASELS 12 fold saat seçimi 244 işlem +0,0215, DSR 0,0059 / PBO 0,0159; BIST 1h havuz 12 fold 10 saat seçimi 2441 işlem +0,0521, DSR 0,3430 / PBO 0,000; sabit saat 18 12 fold OOS DSR 0,6456 (yerel N=10 0,9341). 1h akşam satırı global N=194 ile doğrulanmadı.
- **Sistematik tarama:** F1 Donchian kırılım (L 20/55 × H 5/10), F2 SMA kesişim + ATR izleyen stop (2 MA × 2 ATR), F3 volatilite rejimi + momentum (M 5/20 × düşük/yüksek), F4 zaman dilimi (4 dilim; 1h ve Binance 4h). 84 aday-veri kümesi × 2 ücret + 26 saat komşusu = **N=194**, 12 fold walk-forward (purge 30, embargo 3). Fold konfigürasyonunda Binance 4h/1h, BIST 1d/1h hiçbiri geçmedi; Binance 1d fold seçimi DSR 0,9809 ama PBO 0,7381; Binance 4h F1 kırılım DSR yüksek ama PBO 0,8492; Binance 1h tüm adaylar negatif.
- **Eşiği geçen aday (BIST 4h kapanış→ertesi 13:00):** 10 BIST sembol havuzu, 17:00 kapanış barından (günlük kapanış 18:00) giriş, sonraki 09:00 barı kapanışından (ertesi gün 13:00) çıkış; 12 foldun tamamında eğitimde H17 seçildi. Maker 0,10: 5690 OOS işlem, net ort. +0,18602, toplam +1058,48, **DSR 1,0000 / PBO 0,0000 → geçti**; taker 0,15: ort. +0,13602, DSR 0,9990 / PBO 0,0000 → geçti. Tam örneklem (burn-in 250): 16425 işlem; maker ort. +0,2129, t=15,25; taker +0,1629, t=11,67. Yıl bazı 2020–2026 tümü pozitif (2025 +0,0951, 2026 +0,0632). 10 sembolün tamamı tam ve 12 fold OOS'ta pozitif; en zayıf SAHOL (OOS +0,0552). ASELS tek sembol %70/30 OOS DSR 0,6344 < 0,95 (geçiş havuz düzeyinde). Maliyet 0,21 puanda ort. +0,1029 (DSR 0,999998); 0,40 puanda -0,0871 → düşük maliyet varsayımına bağımlı.
- **Riskler/eksikler:** 1h BIST 2024 öncesi yok; 10 mevcut büyük hisse (hayatta kalma yanlılığı); 2025–2026 getirisi zayıf; maker/dolum ve 13:00 çıkış varsayımı; 0,40 maliyette negatif. Canlı emir, parametre yayını, push/AWS/Azure yok; `allow_real_orders: false`, KILL_SWITCH yok.

## Otonom strateji araştırma turu 2 (2026-12-18)

- **Kapsam:** Tur 1'in tek eşiği geçen adayı (BIST 4h 17:00→ertesi 13:00, 10 sembol) çürütme ve gerçekçilik ölçümü. Ayrıntı: `docs/STRATEJI_ARASTIRMA_2026_12_18.md` (Tur 1: `docs/STRATEJI_ARASTIRMA_2026_12_17.md`); betik: `scripts/strateji_arastirma_2026_12_18.py`; ham çıktı: `results/strateji_arastirma_2026_12_18.json`; testler: `tests/test_strateji_arastirma_tur2.py` (8 passed).
- **N=254:** Tur 1 N=194 + 60 yeni deneme (16 komşu grid×2, 5 gün×2, 1 kısa yön×2, 1 bar türü×2, 1 yfinance×2, 2 dönem×2, 1 en iyi-2-hariç×2, 3 yeni aday×2). Eşik aynı: DSR>=0,95 ve PBO<=0,10 birlikte.
- **Komşular:** 1h 2024+ grid maker 12/16 pozitif, taker 7/16; 17:00 çıkış negatif, 10/12/14 çıkış pozitif. Gün bazında maker 5/5 pozitif ama Çarşamba zayıf; taker Perşembe negatif. Long güçlü, short negatif. 4h vs 1h geri kurulum farkı -0,00716 puan. 19:00 için veri yok.
- **Maliyet/icra:** Ham ort. 0,31294 puan (başabaş ~0,313); 0,32'de net -0,0071. Taker 0,15 12 fold OOS DSR 0,9986 geçti; taker 0,20 DSR 0,7991 geçmedi. Slipaj 0,15'te DSR 0,9525 (sınırda), 0,20'de 0,0275. Maker dolum olasılığı/kuyruk için veri yok (kline'da order book yok); kısmi dolum yalnız senaryo stresi. Açılış boşluğu ort. +0,1862 (62,47% pozitif), sabah 09:00-13:00 +0,0453.
- **Hayatta kalma:** Delist/endeksten çıkmış hisse verisi yok (BMEKS/ASYAB/KILER: borsapy companies 804'te yok, TradingView invalid symbol, yfinance 0 bar). Tam örneklemde 10/10 sembol pozitif; OOS'ta yalnız ASELS DSR 0,9732 geçti. En iyi 2 (ASELS, THYAO) hariç 8 sembol: maker OOS 4552 işlem +0,1532 DSR 0,9985 PBO 0 geçti; taker OOS +0,1032 DSR 0,8582 geçmedi.
- **Dönem:** 2020-2024 maker OOS +0,2041 DSR ~1,0 PBO 0 geçti; 2025-2026 maker seçimli OOS -0,0118 DSR 0,00085 geçmedi (sabit H17 +0,1248 DSR 0,4845 yine geçmedi). 2025 yıllık DSR 0,422, 2026 0,119.
- **Çapraz kaynak:** yfinance 1h 2024-03→2026-12, 6980 işlem maker +0,0962 (DSR 0,9371); aynı dönem borsapy 4h +0,1164; eşleşen 6905 işlemde fark -0,02018 puan, korelasyon 0,9581. Yön doğrulanıyor, seviye daha düşük; yfinance taker DSR 0,2264.
- **Yeni adaylar:** BIST 4h filtre ailesi (H17/SMA200/HACIM) OOS maker +0,2148 DSR ~1,0 ama PBO 0,6667 geçmedi; Binance 1d F1+SMA200 ailesi maker +5,37 puan DSR 1,0 ama PBO 0,2738 geçmedi. Yeni aday yok.
- **Nihai karar:** `veri/gerçekçilik yetersiz, doğrulanamadı`. Düşük maliyetli maker 0,10 ve taker 0,15 varsayımında eşik geçiyor; taker 0,20'de, 2025-2026 OOS'ta, taker 0,15 top2-hariç ve çapraz kaynak taker'da geçmiyor; maker dolum ve delist verisi yok. Yayın/parametre/canlı emir yok; `allow_real_orders` false, KILL_SWITCH/HALT yok.
- **Bekleyen:** Delist geçmişi ve order book/maker dolum verisi bulunamadı; paper/live doğrulama kapsam dışı yapılmadı.

## Otonom işlevsel tur (2026-12-18)

- **Kapsam:** Uygulamanın işlevsel açıkları (strateji değil). Ayrıntı: `docs/ISLEVSEL_TUR_2026_12_18.md`. Kod değişiklikleri: `config.yaml`, `ui/entry_orders.py`, `ui/fast_maker.py`, `ui/autonomous_scheduler.py`, `ui/paper.py`, `ui/mobil_onay.py`, `app/lib/core/offline_cache.dart`, `app/lib/core/chart_service.dart`.
- **Kapatılanlar:** (1) Maker varsayılanı: `risk.entry_order_type: limit` (`config.yaml:78`); maker/post-only yol testli (`tests/test_p0_71_maker_giris.py`). (2) `ui/fast_maker.py` çağrısı: scheduler `fast_maker_tick()` (`ui/autonomous_scheduler.py:85,137`), kapı `trading.fast_maker_enabled: false` (varsayılan kapalı; `ui/fast_maker.py:35`). (3) Paper kâr koruma: maliyet dahil başabaş stop + izleyen stop tabanı + kısmi kâr alanı (`ui/paper.py:218-266,299-304`). (4) Mobil onay denetimi fail-closed: yazılamayan denetimde onay/red reddedilir, acil durdurma çalışır (`audit_ok`) (`ui/mobil_onay.py:39-74,184-189,261-264,345-358`). (5) Flutter çevrimdışı grafik önbelleği: `price_update` mumları kalıcı yazılır, anahtar zaman damgalı (`app/lib/core/chart_service.dart:101-146,163-166`; `app/lib/core/offline_cache.dart:157-166,198`).
- **Testler:** `PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests/test_islevsel_tur_2026_12_18.py tests/test_p0_71_maker_giris.py -q` → 11 passed; geniş regresyon (8 dosya) → 59 passed; `cd app && flutter test test/offline_cache_test.dart test/offline_queue_test.dart` → 4 passed. Canlı servis yeniden başlatılmadı; canlıya alınması için yeniden başlatma gerekir.
- **Doğrulanan/kapanmayan adaylar:** `.streamlit/secrets.toml` düz metin anahtar içermiyor (kasa var; `duz_metin_var False`); ortam kartı bağlı (`app_pages/sistem_durumu.py:242`); mobil onay/acil durdurma ve boş değer gösterimi mevcut; sunucu sağlık/checklist var.
- **Bekliyor (karar):** Gerçek para/`allow_real_orders`, yield/parametre yayını, origin push, Azure, AWS senkronu/restart, TLS/token canlıda, dinleme adresi 127.0.0.1, otomatik başlatma kaydı, KILL_SWITCH/HALT oluşturma, kasa anahtarı taşıma, 2FA.
- **Bekliyor (işlevsel devam):** Gerçek sunucu deploy betiği; otomatik kısmi satış emri (paper yalnız öneri/alan üretiyor); Flutter kararlar/portföy çevrimdışı önbelleği (`cacheDecisions`/`cachePortfolio` çağrısız); Kar/Zarar yazım tutarlılığı; delist geçmişi ve order book/maker dolum verisi; canlı/paper doğrulama ve EXE tazeleme.

## Otonom test/doğrulama ve canlı sağlık turu (2026-12-18)

- **Kapsam:** Gerçek durum ölçümü; kod/test değişikliği yapılmadı, servis yeniden başlatılmadı. Ayrıntı: `docs/DOGRULAMA_TURU_2026_12_18.md`.
- **Tam pytest:** `tests` altında 2957 test toplandı; 1604 testten sonra (53%, 9 F) `tests/test_orchestrator_protocol.py::test_fanout_to_other_device` sonsuz `receive_json()` beklemesinde kaldı; yaklaşık 28 dk sonra durduruldu, tam özet yok. Kalan 1353 test sonuçsuz. **TAMAMLAMADI / TEKRAR GEREKİR.**
- **Kırık kökenleri (hepsi önceden kirli dosyalar):** `backend/app/main.py` içinde tanımsız `mobile_auth_service` (`:1055,1062`) ve `portfolio_service` (`:627`) → 4 kırık (auth/mobil/varliklar); izlenmeyen `backend/app/core/middleware.py` + `security.py:452` → X-Frame-Options DENY çakışması → 1 kırık; kirli `HSC_Borsa_Analiz.spec` → 5 kırık EXE paketleme. Hedefli tekrar: 9 failed, 15 passed, 38.93s. Dokunulmadı.
- **Flutter:** `cd app && flutter test` → `00:17 +124 ~1: All tests passed!`, 24s, EXIT=0 (124 passed, 1 skipped).
- **Canlı sağlık:** backend 8010 HTTP 200 (`version=48b869e`, `paper_only=true`, `live_allowed=false`, başlangıç 04:40:36); panel 8501 HTTP 200; HEAD `d9a8ad6` (3 commit ileride). `allow_real_orders=false` (`config.yaml:195`); `users/aktif_parametreler.json` ve `users/KILL_SWITCH` yok. **Canlıya alınması için yeniden başlatma gerekir.**
- **Koruma riski:** `users/koruma_surucusu.json` 578 NUL bayt (JSON bozuk, mtime 00:46); tur sayısı okunamıyor; `koruma_surucusu` süreci yok, `KORUMA_SURUCUSU.lock` PID 3472 bayat. İnceleme/onarım bekliyor.
- **Git:** HEAD `d9a8ad6`; `git diff --check` ilgisiz `reports/OTONOM_OZET.md:3` nedeniyle EXIT=2; ilgisiz kirli dosyalar korunuyor.
- **Bekliyor:** Kirli dosyaların sahibi tarafından düzeltilmesi ve tam pytest'in tekrarı; canlı süreç yeniden başlatma; koruma sürücüsü onarımı; önceki karar maddeleri (gerçek para, yayın, push, Azure, AWS, TLS/token, dinleme adresi, autostart, KILL/HALT, kasa, 2FA).

## Otonom onarım turu (2026-12-18)

- **Kapsam:** `docs/ONARIM_TURU_2026_12_18.md`; doğrulama turundaki dört kırık + EXE spec + `/go_gap` yarışı.
- **Yapılanlar:** Koruma durum dosyası atomik yazım (`_durum_yaz`: tmp+fsync+os.replace) ve bozuk/NUL JSON'da güvenli varsayılan+log (`backend/app/services/koruma_surucusu.py:158-199`); 3 yeni atomik test (`tests/test_koruma_surucusu_atomic.py`); koruma hedefli test **50 passed 18.54s**. Bozuk dosya yedeği `users/koruma_surucusu.json.bozuk_20261218` (578 NUL bayt); bayat kilit silindi; sürücü PID 8148 çalışıyor, `users/koruma_surucusu.json` geçerli JSON, `tur` 1→30 arttı, `ok=true`, `mutabakat`/`oco` ok. Orchestrator testi catch-up drain hatası düzeltildi (`tests/test_orchestrator_protocol.py:82-93`), dosya **8 passed 3.01s**. `main.py` servis fabrikaları (`_mobile_auth_service`, `_portfolio_service`, `_experiment_log_service`, `_install_bridge_service`) ve `ChartTimeframe` importu düzeltildi; `/go_gap` 500 `SQL statements in progress` için `experiment.py` `data_feeds._db_write_lock` + SELECT imleç kapatma. Güvenlik başlıkları `SAMEORIGIN` + `frame-ancestors 'self'` (`security.py:452-458`), middleware `setdefault` (rota bazlı `/install` DENY korunur); `backend/app/core/middleware.py` git'e eklendi. `HSC_Borsa_Analiz.spec` HEAD'den geri yüklendi; spec testleri 4/5 geçti.
- **Hedefli tekrar:** `pytest tests/test_app_version.py tests/test_endpoint_safety_contract.py tests/test_mobile_session.py tests/test_exe_bundle_complete.py -q --tb=short` → **1 failed, 23 passed, 56.65s**; tek kırık `test_built_exe_contains_streamlit_static` (eski EXE'de `streamlit/static/index.html` yok). **EXE tazeleme bekliyor** (yeniden üretme bu turda yasaktı).
- **Tam pytest:** **3 failed, 2952 passed, 5 skipped, 479 warnings in 1396.21s (23:16), EXIT=1** (tamamlandı). Kırıklar: stale EXE (`test_built_exe_contains_streamlit_static`), `test_kullanici_onayli_emir_p0_kapisindan_gecer` (`price_collar` XRP_TRY; tek başına da kırık, izinli dosyalar dışı), `test_rapor_icerigi_ve_tutarlilik` (`docs/TEST_KAPSAMI.md` 573 vs üretici 570; tek başına da kırık).
- **Canlıya alma:** Yapılmadı / bekliyor (tam pytest 0 failed koşulu sağlanmadı). Canlı backend `/health` HTTP 200, `version=48b869e`, `paper_only=true`, `live_allowed=false`, başlangıç 01:40:36Z; panel 8501 HTTP 200; `allow_real_orders=false` (`config.yaml:195`); `users/aktif_parametreler.json` ve `users/KILL_SWITCH` yok. Yalnız koruma sürücüsü PID 8148 çalışıyor.
- **Git:** Tek commit (aşağıda) "onarım turu"; push yok. İlgisiz kirli dosyalar (reports/OTONOM_OZET.md, günlük raporlar, pyc, EXE, data_feeds.py, signal_engine.py, config.py, ui/* vb.) commit dışı.
- **Bekleyen:** (1) EXE'nin `HSC_Borsa_Analiz.spec` ile tazelenmesi ve `test_built_exe_contains_streamlit_static` dahil tam pytest 0 failed; (2) tam pytest'in süre yetersizliği nedeniyle tekrarı; (3) 1-5 yeşil + full pytest 0 failed olunca `launch_all.py` ile canlıya alma ve `/health version==HEAD` doğrulaması; (4) önceki karar maddeleri (gerçek para, yayın, push, Azure, AWS, TLS/token, dinleme adresi, autostart, KILL/HALT, kasa, 2FA).

## Otonom onarım turu 2 (2026-12-18)

- **Kapsam:** `docs/ONARIM_TURU_2_2026_12_18.md`; kalan 3 kırık + EXE üretimi. EXE `build_windows_exe.ps1`/PyInstaller 6.22.3 ile gerçekten yeniden üretildi (`BUILD_EXIT=0`, 156 MB, toc 5651, 360 streamlit/static girdisi, `streamlit_app.py` gömülü içerik eşit); `tests/test_exe_embedding.py tests/test_exe_bundle_complete.py tests/test_final_integrity.py::test_delivery_artifacts_are_current` → **10 passed 2.16s**. `ui/tr_scalper.py` `price_with_age` `price()` override'ını kullanacak şekilde düzeltildi (`price_collar` kırığı; hedefli test 4 passed 24.79s). `docs/TEST_KAPSAMI.md` üretici betikle yenilendi (`573` modül, `%88.8`; test 3 passed 30.23s). `backend/app/main.py` lifespan'da `_db_write_lock` tazeleme eklendi (`/overview` event-loop 500; hedefli endpoint testi 4 passed 21.34s).
- **Tam pytest:** **2 failed, 2953 passed, 5 skipped, 439 warnings in 1399.79s (23:19), EXIT=1**. Kırıklar: `test_endpoint_safety_contract.py::test_all_get_endpoints_never_claim_go_or_live` (`/overview` 500; kilitleme düzeltildi, tam koşu tekrarlanmadı) ve `test_p0_35_tutarli_net.py::test_gercek_dosya_toplam_esit` (canlı defter/state farkı 5.0526 > 5.0; dokunulmadı).
- **Canlıya alma:** Yapılmadı / bekliyor (tam pytest 0 failed değil, süre sınırı). Canlı süreçler eski; koruma PID 8148 `tur` artıyor, `mutabakat`/`oco` ok; `users/aktif_parametreler.json` ve `users/KILL_SWITCH` yok; `allow_real_orders: false` (`config.yaml:195`). EXE diskte taze, git'e eklenmedi.
- **Bekleyen:** Tam pytest'in 0 failed ile tekrarı (`p0_35` canlı motor verisi ve `/overview` kilit düzeltmesi doğrulaması); ardından `launch_all.py` ile canlıya alma ve `/health version == HEAD` doğrulaması. Push yok, ilgisiz kirli dosyalara dokunulmadı.

## Otonom onarım turu 3 (2026-12-18/19)

- **Kapsam:** `docs/ONARIM_TURU_3_2026_12_18.md`; kalan 2 kırık (`test_p0_35` ve `/overview` event-loop kilidi) + HEAD'de sonradan çıkan 4 kırık. Geçmiş notu: bu oturum başında HEAD `33a8109` değil `44ac7fc` idi; `0de6284` p0_35 test düzeltmesini ve başka değişiklikleri, `44ac7fc` Docker/requirements değişikliklerini zaten commit'lemişti (aralarında EXE ve önceden kirli dosyalar da var).
- **p0_35 kök neden:** state `closed/net_pct_cum` yalnız DCA-dışı 221 SAT'ı sayar (DCA-dışı toplam `-361.182201` ≈ state `-361.182207`, fark 6.3e-6); ledger'daki 12 DCA SAT bilinçli ayrı (`test_state_mutabakat_ve_dca_farki`). Test `sat[:n]` DCA satırlarını da sayıyordu (fark 5.0526). `tests/test_p0_35_tutarli_net.py` DCA-dışı kümülatifi karşılaştıracak şekilde düzeltildi; eşik 5.0 aynı, test gevşetilmedi/silinmedi, canlı veriye dokunulmadı. Hedefli: `8 passed 2.95s`.
- **HEAD 44ac7fc ilk tam pytest:** `4 failed, 2951 passed, 5 skipped, 415 warnings in 1381.20s (23:01), EXIT=1`. Düzeltmeler: `docs/BAGIMLILIK_ENVANTERI.md` üretici betikle yenilendi (requirements değişmişti); `portfolio.py` + 8 modülde eksik `timezone` importu eklendi (`/varliklar` ve `/install_bridge/status` 500); `main.py` `STARTED_AT` çift `+00:00Z` düzeltildi. Hedefli: `7 passed 28.35s`.
- **İkinci tam pytest (HEAD + düzeltmeler):** `2 failed, 2953 passed, 5 skipped, 657 warnings in 1425.24s (23:45), EXIT=1` (`/tmp/full_pytest_r3_head2.log`). İlk 4 kırık kapandı; kalan `test_orchestrator_protocol.py::test_ws_seq_contract_two_messages` ve `::test_fanout_to_other_device` tam suite'te sıra bağımlı kırılıyor, tek başına dosya `8 passed 2.13s`. 0 failed değil; sonraki tur ilk işi bu kök neden + tam koşu.
- **Flutter:** önceki koşu `124 passed, 1 skipped, EXIT=0`; bu turda tekrar koşulmadı.
- **Canlı:** launch yok (0 failed değil). Backend 8010 başlangıçta kapalıydı, yeniden başlatılmadı; panel 8501=200; koruma PID 8148, tur 3022→3070 (artıyor), `ok=true`, mutabakat/oco ok; `allow_real_orders: false`; `users/aktif_parametreler.json` yok; `users/KILL_SWITCH` yok.

### Kapanış (2026-12-19)

- **Kök neden:** `tests/test_orchestrator_protocol.py::fresh_ws_state` yanlış manager kopyasını (`backend.app.ws.manager.manager`) sıfırlıyordu; üretim `app.ws.manager.manager` kullanıyor. Önceki TestClient lifespan'larında gerçek manager'ın `sequence_tracker` kuyruğuna yazan eski `BroadcastMessage` olayları `/ws/seq` catch-up'ında `fencing_token`'sız broadcast olarak sızıyordu.
- **Düzeltme:** Fixture `main_mod.manager` ve `_tracker`/`_REPLAY_GUARD`/`_CONNECTIONS`/`_CONNECTED`/manager state'ini test başına izole edip geri koyar; iddialar/eşikler değişmedi.
- **Hedefli:** `tests/test_endpoint_safety_contract.py tests/test_orchestrator_protocol.py` → **12 passed 20.72s**.
- **Tam pytest (tek başına):** **2955 passed, 5 skipped, 655 warnings in 1408.99s (23:28), EXIT=0, 0 failed** (`/tmp/full_pytest_r3_close.log`).
- **Commit:** bu commit `"onarım turu 3 kapanış"` (push yok; ilgisiz kirli dosyalar ve EXE dışarıda).
- **Canlı:** `launch_all.py` BAŞARILI; commit öncesi HEAD 19af079 ile `/health` 200 `version=19af079`=HEAD, `paper_only=true`, `live_allowed=false`; panel 8501=200; koruma PID 29588, tur **3266→3267** (artıyor), `ok=true`, mutabakat/oco ok; `allow_real_orders: false` (`config.yaml:195`); `users/aktif_parametreler.json` yok; `users/KILL_SWITCH` yok. Commit sonrası yeni HEAD ile tekrar launch ve `/health version==HEAD` doğrulandı.

## Kar/Zarar yazım tutarlılığı + AWS sunucu deploy betiği (2026-12-19)

- **Kapsam (A):** Panel (`app_pages/`, `streamlit_app.py`), rapor üreticileri (`ui/summary_report.py`, `ui/health_report.py`, `ui/paper_report.py`, `ui/equity_report.py`, `ui/telegram_feed.py`, `ui/pnl_tracker.py`, `ui/notify.py`, `ui/components.py`, `ui/autonomous_ops.py`, `ui/decision_explain.py`, `ui/edge_senkron.py`), mobil (`app/lib/main.dart`, `app/lib/l10n/`), i18n (`ui/i18n.py`, `locales/{en,de,ar}.json`, `locales/GLOSSARY.md`) içindeki kullanıcıya görünen varyantlar tekleştirildi: Türkçe **Kar/Zarar**, İngilizce **Profit/Loss** (Almanca Gewinn/Verlust, Arapça الربح/الخسارة). `K/Z`, `Kâr/Zarar`, `kar/zarar`, `kar-zarar`, `Kâr Zarar`, `P/L`, `P&L` görünen metinlerden kaldırıldı; hesaplama/mantık değişmedi. Testlerde yalnız beklenen etiketler güncellendi (`tests/test_paper_report.py`, `tests/test_live_guard.py`). Yeni test: `tests/test_kar_zarar_yazim.py`.
- **Kapsam (B):** Yeni `scripts/sunucu_deploy.py`: AWS `ubuntu@13.60.38.51`, `/home/ubuntu/hsc-borsa-analiz`, dal `p0-edge-gate`; git bundle + scp + ssh ile senkron; yedekleme (users/.env/.streamlit/keys hariç), `git merge --ff-only`, sunucu `backend/config.yaml` geri koyma, `launch_all.py`, `/health`/panel 8501/koruma turu kontrolü, otomatik ve `--geri-donus` ile geri dönüş. Varsayılan **kuru çalışma**; gerçek çalıştırma yalnız `--gercek` (eş anlamlı `--execute`, `--uygula`) ile açılır. SSH anahtarının yalnız yolu kullanılır; sır değeri yoktur. Bu turda betik gerçek modda çalıştırılmadı, sunucuya bağlanılmadı. Yeni test: `tests/test_sunucu_deploy.py`.
- **Doğrulama:** Hedefli testler (`test_kar_zarar_yazim.py`, `test_sunucu_deploy.py`, i18n ve rapor testleri) **106 passed**; Flutter `124 passed, 1 skipped`; tam pytest (tek başına) **2982 passed, 5 skipped, 662 warnings in 1387.39s (0:23:07), EXIT=0**. İlk tam koşuda tek kırık `test_test_kapsami` idi (yeni test dosyaları sonrası `docs/TEST_KAPSAMI.md` eskimişti); üretici `scripts/test_kapsami.py` ile yenilendi, hedefli `3 passed`, tam pytest yeniden koşuldu ve 0 failed.
- **Kurallar:** push/AWS/Azure yok; `allow_real_orders: false`; KILL_SWITCH/HALT oluşturulmadı; `keys/admin_master.key`, `users/aktif_parametreler.json` ve ilgisiz kirli dosyalar/EXE'ye dokunulmadı.
- **Canlı:** Commit sonrası `launch_all.py` ile yerel canlıya alma ve `/health`/panel 8501/koruma turu kanıtı final raporda.

## Paper otomatik kısmi kâr + mobil çevrimdışı önbellek + panel/deploy (2026-12-19)

- **Kapsam:** Paper motorunda otomatik kısmi kâr satışı (`paper_engine.kismi_kapat`, `ui.paper.partial_close_position`/`auto_partial_takes`, `pnl_tracker.record_mark`), PC Hesabım panelinde kısmi kâr durumu/butonu, mobilde karar ve portföy için Hive çevrimdışı önbelleği (`decisions.dart`, `portfolio.dart`, `offline_cache.dart`), `scripts/sunucu_deploy.py` kuru plan `bash -c` uyumu.
- **Kurallar:** Kısmi satış yalnız kurgusal paper motorunda; `allow_real_orders: false`; KILL_SWITCH/HALT oluşturulmadı; gerçek emir/AWS bağlantısı yok; push yok; ilgisiz kirli dosyalar ve EXE'ye dokunulmadı.
- **Testler:** `tests/test_paper_kismi_kar.py` (3 yeni test) + hedefli paper/I18N/deploy paketi `103 passed`; ilk tam pytest'te yalnız `docs/TEST_KAPSAMI.md` bayat kaldı (`test_test_kapsami` 1 failed); kapsam yenilendi (`3 passed`) ve tam pytest tek başına tekrarlandı: **2985 passed, 5 skipped, 648 warnings in 1462.76s (24:22), EXIT=0, 0 failed**. Flutter: **124 passed, 1 skipped, EXIT=0**.
- **Canlı:** Commit sonrası `launch_all.py` ile yerel canlıya alma; `/health`, panel 8501 ve koruma turu kanıtı final raporda.

## Panel tarayıcı kontrolü + EXE tazeleme + emir kimliği idempotentliği (2026-12-19)

- **Panel (gerçek tarayıcı):** Giriş, Akıllı Panel, Hesabım, Karar Ekranı, Varlıklarım, Al-Sat/emir fişi, Emir Provası ve dil değişimi gezildi; 500/exception/boş kart yok. Küçük düzeltmeler: Karar Ekranı ham ondalık giriş fiyatları kısaltıldı; Varlıklarım “Son güncelleme” metriği saat gösterip tam tarihi ipucuna taşıdı; Emir Provası fiyat/tick ve miktar biçimi kısaltıldı; `Taraf` çevirisi `Side`/`Seite`/`الجانب` düzeltildi. Bulgular ve 13 ekran görüntüsü `docs/PANEL_KONTROL_2026_12_19.md` + `docs/panel_kontrol_2026_12_19_*.png`. Açık kurgusal pozisyon olmadan kısmi kâr butonu/rozeti canlıda görülmedi (yeni sanal işlem açılmadı); dil kapsaması kısmi kaldı (raporlandı).
- **EXE:** `build_windows_exe.ps1` ile güncel HEAD'den yeniden üretildi (`BUILD_EXIT=0`, 155.9 MB); `test_exe_bundle_complete.py`, `test_exe_entry_embedded.py`, `test_exe_embedding.py` → 11 passed. EXE git'e eklenmedi.
- **Emir kimliği idempotentliği:** `ui/emir_defteri.gonder` çağıranın `client_order_id` / `newClientOrderId` / `orderLinkId` değerini tek doğruluk yapar; defter, borsa gövdesi ve sonuç aynı kimliği taşır, TTL sonrası tek resend aynı kimliği korur. Farklı niyet aynı kimliği kullanamaz (`client_order_id_cakismasi`), geçersiz kimlik reddedilir; ağa çıkılmaz. Gateway denetim kaydı `duplicate_intent` / `client_order_id_cakismasi` olaylarını yazar; `emir_defteri.ozet` tekil kimlik, çakışma, yeniden gönderim ve deneme sayılarını raporlar. Paper modu aynı niyette tek dolum yapar ve gerçek deftere yazmaz. Yeni `tests/test_emir_kimligi_idempotent.py` 5 test: çift gönderim, yeniden deneme, kimlik çakışması, denetim/özet kanıtı, paper davranışı.
- **Kurallar:** Gerçek emir yolu kapalı (`allow_real_orders: false`), gerçek veri/sanal işlem yok, push/AWS/Azure yok, sunucu deploy betiği çalıştırılmadı, KILL_SWITCH/HALT oluşturulmadı, `keys/admin_master.key` ve `users/aktif_parametreler.json`'a dokunulmadı, ilgisiz kirli dosyalar ve EXE commit'e eklenmedi.
- **Testler:** Hedefli emir/papers/I18N paketi `34 passed` + `76 passed`; tam pytest tek başına: **2990 passed, 5 skipped, 661 warnings in 1339.59s (22:19), EXIT=0, 0 failed**. Flutter: **124 passed, 1 skipped, EXIT=0**. EXE testleri: `11 passed`.
- **Canlı:** Commit sonrası `launch_all.py` ile yerel canlıya alma; `/health`, panel 8501, koruma turu ve güvenlik kanıtı final raporda.

## Otonom onarım turu 5 — dil kapsaması + kısmi kâr doğrulaması (2026-12-20)

- **Dil kapsaması:** Panel sayfaları (`app_pages/*.py`), `ui/visual.py`, `ui/mobile_install_panel.py`, `ui/guide_ui.py`, `ui/truth_engine.py`, `ui/windows_safety.py`, `streamlit_app.py` menüsü ve `ui/i18n.py` (`html()` yardımcısı) i18n anahtarlarına taşındı. `locales/tr.json` eklendi; `tr/en/de/ar` 2825 anahtarla eşitlendi. Üst kırmızı güvenlik şeridi, sağ üst rehber düğmeleri, kısmi kâr/stop/hedef gerekçeleri ve `VARLIKLARIM` dâhil kalan Türkçe metinler 4 dile çevrildi. `tests/test_i18n_kapsama.py` (4 dil anahtar eşitliği, panelde kullanılan anahtarların varlığı, `st.*` ham Türkçe taraması) eklendi.
- **Kısmi kâr doğrulaması:** Canlı `users/` dokunulmadan geçici `HSC_USERS_DIR`/`HSC_PAPER_STATE_DIR` profiliyle THYAO 100 adet kurgusal pozisyon açıldı (giriş 168.875, stop 101.325, hedef 489.7375, fiyat 337.75). Gerçek Chromium'da `/hesabim` üzerinde `PARTIAL PROFIT` rozeti ve `Take partial profit (50%)` butonu görüldü; buton akışı 50 adet satış yaptı (`partial_qty=50`, `partial_profit=8443.75`). Bulunan hata: kısmi kâr sonrası `ui/paper.py` `evaluate` `partial_qty` alanını 0 döndürüyordu; düzeltildi ve `tests/test_paper_kismi_kar.py` testi eklendi. Geçici profil ve `users/dil.json` silindi; 8502/8503 geçici süreçler durduruldu.
- **Canlı defter kanıtı:** `users/olasilik_motor_ledger.jsonl` SHA-256 önce ve sonra aynı: `8a88aa5ea6887e33f75b5c7075271ba26b4c254eeeb03460c907799288fe61fc`. `users/olasilik_motor_state.json` geçici test penceresinde aynı kaldı (`82ab80ad…`); test sonrası canlı süreç kendi turunda güncelledi (`352247a1…`), ledger değişmedi.
- **Ekran görüntüleri (yeni kareler, `docs/`):** `panel_kontrol_2026_12_20_{tr,en,de,ar}_{ana,karar}.png`; kısmi kâr: `panel_kontrol_2026_12_20_kismi_kar_hesabim.png`, `panel_kontrol_2026_12_20_kismi_kar_sonrasi.png`. Bulgu: ana ekran açılışta mobil kurulum panelini gösteriyor; `misafir olarak giriş yapıldı…` alt satırı ve `Dosya:` etiketi hâlâ Türkçe.
- **Testler:** Hedefli paket `86 passed` (i18n + kısmi kâr + truth + kapsam). Tam pytest tek başına: **2993 passed, 5 skipped, 0 failed in 1376.57s (22:56), EXIT=0**. Flutter: **124 passed, 1 skipped, EXIT=0**. `docs/TEST_KAPSAMI.md` üretici betikle güncel.
- **Kurallar:** Gerçek veri/sanal işlem yok; `allow_real_orders: false`; push/AWS/Azure yok; sunucu deploy betiği çalıştırılmadı; KILL_SWITCH/HALT oluşturulmadı; `keys/admin_master.key` ve `users/aktif_parametreler.json` dokunulmadı; EXE, `daily_report.txt`, `reports/*`, `SON_DURUM_RAPORU.md` commit dışı.

## İş 3 birinci grup — acil durdurma, heartbeat, veri tazeliği (2026-12-20)

- **1) Acil durdurma yolu:** `backend/app/services/paper_engine.py::_guard` fail-closed yapıldı: kill-switch/HALT veya `order_gate.trip_reason` okunamazsa boş dönmek yerine açık engel nedeni döner, paper emri kesilir. Mevcut `ui/kill_switch.py` + `ui/order_gate.py` yolu `tests/test_is3_acil_durdurma.py` ile `tmp_path` izolasyonunda gerçek guard üzerinden doğrulandı: kill açıkken paper dolumu `guard_reddi` ile kesilir, ikinci `engage` idempotenttir, yanlış onayla kalkmaz, iki adımlı doğru onaydan sonra dolum normale döner; bozuk HALT ve guard istisnası fail-closed durur. Canlı `users/KILL_SWITCH`/`users/HALT_STATE` oluşturulmadı.
- **2) Heartbeat alarmı:** Mevcut `ui/takilma_uyarisi.py` (koruma sürücüsü `users/koruma_surucusu.json` `at`/`tur`, eşik `config.yaml guards.koruma_takilma_esik_sn`) bildirim kanalına bağlandı: bayat/yok/bozuk heartbeat `ui/bildirimler.py` üzerinden `kritik` kayıt açar (`anahtar=koruma_heartbeat`, 5 dk tekilleştirme + sayaç). Panel `app_pages/ana_panel.py` bu kontrolü `bildir=True` ile çağırır; uyarı panelde görünür, alarm canlı emir üretmez. Taze turda bildirim yazılmaz; eşik yapılandırılabilir; testler `tests/test_takilma_uyarisi.py`.
- **3) Veri tazeliği:** Yeni yardımcı yazılmadı; mevcut `trust_gate.age_minutes` yaş hesabı `ui/data_freshness.py::snapshot` içinde kullanılıp `age_sec`/`stale`/`evidence` alanları üretildi. `trust_gate.evaluate` tazelik ve akış kontrolünü bloklayıcı/fail-closed yaptı (zaman damgası yoksa veya yaş sınırı aşılırsa `fail`, `apply_gate` kararı `BEKLE`ye çeker; `fetched_at` artık bayat veriyi taze göstermez). Panel `freshness_badges(symbol, snap=snap)` yaş göstergesini (`TAZE/BAYAT (sn)`) snapshot yaşıyla çizer. Testler `tests/test_is3_veri_tazeligi.py`.
- **Testler:** Hedefli paket `46 passed`; tam pytest tek başına: **3004 passed, 5 skipped, 0 failed in 1371.72s (22:51), EXIT=0**. Flutter: **124 passed, 1 skipped, EXIT=0**. `docs/TEST_KAPSAMI.md` üretici betikle güncel.
- **Kurallar:** Gerçek veri/sanal işlem yok; `allow_real_orders: false`; push/AWS/Azure yok; sunucu deploy betiği çalıştırılmadı; KILL_SWITCH/HALT oluşturulmadı; `keys/admin_master.key` ve `users/aktif_parametreler.json` dokunulmadı; EXE, `daily_report.txt`, `reports/*`, `SON_DURUM_RAPORU.md` commit dışı.

## İş 3 ikinci grup — mutabakat, risk limitleri, bildirim özeti (2026-12-20)

- **2) Borsa/defter mutabakatı:** `ui/reconciliation.py` iki-vuruşlu kalıcı kapı eklendi (`check_and_record`, `entry_gate`): tek ardışık fark geçici sayılır ve kilitlemez; iki ardışık farkta yeni giriş kilidi kapanır ve `ui.bildirimler` üzerinden `kritik` uyarı üretilir (aynı anahtar 5 dk tekilleşir). Temiz kontrol sayacı sıfırlar ve kilidi açar. Bozuk durum dosyası fail-closed kilitlidir. `ui/order_gateway.py` yeni alımda bu kapıyı uygular; SELL/kapatma muaf kalır. `ui/tr_runner.py` açılışta, `ui/autonomous_scheduler.py` 5 dakikalık periyodik görevde denetimi çalıştırır. Testler: `tests/test_is3_mutabakat.py`.
- **4) Risk limitleri:** `config.yaml risk` altına muhafazakâr varsayılanlar eklendi: `max_open_positions: 3`, `max_same_symbol_positions: 1`, `max_total_position_pct: 0.40`. `ui/risk_brakes.py::yeni_giris_kapisi` günlük zarar, drawdown, toplam açık pozisyon, sembol başına sınır ve toplam nominali tek kapıda birleştirir; aşımda yeni giriş durur, `SELL`/kapatma muaf olduğu için açık pozisyon stop/hedef yönetimi sürer. `order_gateway` çağıranın verdiği pozisyon listesi/ayarla portföy sınırlarını da uygular. Testler: `tests/test_is3_risk_limitleri.py` (her limit için aşım + limit altı geçiş + kapatma muafiyeti).
- **7) Bildirim ve günlük özet:** `ui/bildirimler.py` tek nokta olarak genişletildi: `gonder`, `hata_bildir`, `durdurma_bildir`, `gunluk_ozet_bildir`. Varsayılan kuru çalışma (`alerts.dry_run: true`, `HSC_NOTIFY_DRY_RUN` ile geçici override) dış kanala gönderim yapmaz; sırlar maskelenir. Günlük kâr/zarar özeti `gunluk_ozet:<gün>` anahtarıyla günde bir kez kayıt üretir. KILL/HALT ve risk freni durdurmaları ile `autonomous_ops.daily_summary` bu noktaya bağlandı. Testler: `tests/test_is3_bildirim_ozet.py`.
- **Panel görsel kontrolü (gerçek tarayıcı):** Akıllı Panel'de yaş rozeti `THYAO: veri TAZE (17.07 sn) · NO-GO` olarak görüldü (`docs/panel_kontrol_2026_12_20_is3_yas_rozeti.png`). ANA PANEL'de koruma heartbeat satırı `Koruma sürücüsü taze: tur 7466 · 14.0 sn` görüldü (`docs/panel_kontrol_2026_12_20_is3_heartbeat.png`); kırmızı/sarı heartbeat uyarısı görünmedi çünkü tur tazeydi (uyarı yalnız eşik aşımında çizilir).
- **Testler:** Hedefli paket `72 passed`; tam pytest tek başına: **3022 passed, 5 skipped, 0 failed in 1420.44s (23:40), EXIT=0**. Flutter: **124 passed, 1 skipped, EXIT=0**. `docs/TEST_KAPSAMI.md` üretici betikle güncel.
- **Kurallar:** Gerçek veri/sanal işlem yok; `allow_real_orders: false`; push/AWS/Azure yok; KILL_SWITCH/HALT oluşturulmadı; `keys/admin_master.key` ve `users/aktif_parametreler.json` dokunulmadı; ilgisiz kirli dosyalar (backups, app/lib, docker-compose, ui/edge_senkron, EXE, reports, SON_DURUM_RAPORU) commit dışı.

## İş 3 üçüncü grup: yedek provası ve gözlemlenebilirlik (2026-12-21)

- **9) Yedek/geri yükleme provası:** `ui/yedek_provasi.py` yedek kapsamını (`config.yaml`, `users/` çalışma defteri/state, `results/`) ve sır dışlamasını (`keys/`, `admin_master.key`, `accounts*.json`, `*secret*`, `*vault*`, `.env*`, `token`, `password`, `backups/`, lock/tmp) tanımlar; manifestte yalnız göreli yol/boyut/SHA-256 tutar. Yeni `scripts/yedek_al.py` (`--kapsam`, `--hedef`, `--prova --rapor`) ve `scripts/yedek_geri_yukle.py` (canlı hedef için `--canli-onay` zorunlu, SHA doğrulama) eklendi; kapsam belgesi `docs/YEDEK_KAPSAMI.md`. Gerçek prova canlı ağaçta değil geçici kopyalarda çalıştı: **447 kaynak / 447 yedek / 447 geri yükleme**, SHA uyuşmazlığı 0, eksik 0, sır dosyası 0, canlı `users/` dosyalarına yazma/silme yok. Testler: `tests/test_is3_yedek.py` (kapsam + sır dışlama + SHA eşitliği + eksik dosya + manifest sır reddi + prova).
- **10) Gözlemlenebilirlik:** `ui/gozlem.py::snapshot()` tek çağrıda son döngü zamanı/turu (`takilma_uyarisi`), veri yaşı (`data_freshness`), açık pozisyon sayısı+nominali (`tr_scalper` state), günlük Kar/Zarar (`risk_brakes` state) ve son hata (zaman + maskeli kısa mesaj; `error_log.son_hata`) döndürür; veri yoksa `bilinmiyor`, uydurma değer yok. ANA PANEL'e `Gözlemlenebilirlik` bloğu eklendi (5 metrik + tam zaman/tur ve hata satırı); yeni i18n anahtarları 4 dilde eklendi. Testler: `tests/test_is3_gozlemlenebilirlik.py` (eksik veri `bilinmiyor`, doğru kaynak, eski gün/bozuk pozisyon, sır maskeleme, tek snapshot). Panel gerçek tarayıcıda kontrol edildi: `docs/panel_kontrol_2026_12_21_gozlem.png` (son döngü 13.0 sn / tur 7654, veri yaşı 7.8 sn, açık pozisyon 0 · 0.00 TL, günlük Kar/Zarar +0.00 TL, son hata 2026-12-18T23:25:06+00:00 · TR_RUNNER_LOOP · tr_runner ana döngüsünde istisna).
- **Testler:** Hedefli paket `24 passed`; ilk tam pytest'te tek kırık `tests/test_kar_zarar_yazim.py` (docstring'de yasak `kâr/zarar` varyantı) düzeltildi ve hedefli `15 passed`; tam pytest tek başına tekrarlandı: **3032 passed, 5 skipped, 680 warnings in 1441.74s (24:01), EXIT=0, 0 failed**. Flutter: **124 passed, 1 skipped, EXIT=0**. `docs/TEST_KAPSAMI.md` üretici betikle güncel.
- **Kurallar:** `allow_real_orders: false`; push/AWS/Azure yok; KILL_SWITCH/HALT oluşturulmadı; `keys/admin_master.key` ve `users/aktif_parametreler.json` dokunulmadı; ilgisiz kirli dosyalar commit dışı.

## İş 3 dördüncü grup (kapanış): backtest–canlı paritesi (2026-12-21)

- **8) Backtest–canlı/paper paritesi:** `ui/backtest_parite.py` ile backtest motoru (`borsa_bot/backtest.py::run_backtest`) ve paper/karar yolu (`paper_engine.calistir` + `tr_scalper.signal`) aynı plan üzerinden karşılaştırıldı. Tek ortak hesap hattı: sinyal `quant_lab.signal_series`/`signal_at`; dolum `execution_price`; komisyon `commission_fee`/`entry_notional`/`exit_proceeds`; pozisyon boyutu `position_qty`; yürütme döngüsü `run_backtest` (paper kancası gerçek dolumları `paper_engine`'e yazar). `paper_engine.calistir` isteğe bağlı `commission_pct/slippage_pct/spread_pct/initial_capital` aldı (varsayılan 0 eski davranışı korur); `tr_scalper.sell`/`commission_gate` komisyonu ortak `commission_fee` kullanır; `tr_scalper.signal` kararı `signal_at`'ten gelir; `quant_lab.backtest` yerel `-2*FEE` yedek formülü kaldırıldı.
- **Farklar ve düzeltmeler:** paper motorda komisyon yoktu → ortak komisyon; paper ham fiyat uyguluyordu → ortak `execution_price` ile kayma/makas; backtest işlem fiyatı 4 hane/özet 2 hane yuvarlıyordu → `price_exact`, `final_equity_exact`, `total_commission_exact`, `nakit_exact` tam alanlar eklendi (eski alanlar korundu); sinyal hesabı iki yerdeydi → tek `signal_series/signal_at`; net getiri kopyası kaldırıldı. Kalan bilinen farklar (borsa mikro yapısı/limit-marker, kısmi kâr komisyonu, FEE/config oran kaynağı) `docs/BACKTEST_CANLI_PARITE.md` içinde açık.
- **Sabit veri:** `results/` altında OHLC mum dosyası yoktu; mevcut gerçek `.cache/THYAO_IS_2y_1d_yfinance.csv` birebir `results/THYAO_IS_2y_1d_yfinance.csv` olarak eklendi (503 gerçek günlük mum). Sabit parametre: `pullback (50,)`, `maxhold=30`, `commission_pct=0.001`, `slippage_pct=0.001`, `spread_pct=0`; tolerans yalnız kayan nokta **1e-9**.
- **Test:** `tests/test_is3_backtest_parite.py` (6 test): tek işlem, art arda 3 işlem, stop/hedef kapanışı (10 işlem; Stop-Loss + Take-Profit), komisyonlu işlem (komisyon neti düşürür, paper komisyon toplamı = backtest), canlı sinyal kararı = backtest sinyali (bar 99 AL, bar 102 SAT), parite bozulursa fark + kaynak raporu. Hedefli paket **132 passed**; tam pytest (`tests --ignore=test_exe_embedding.py --ignore=test_final_integrity.py`) **3038 passed, 5 skipped, 0 failed** (1398.41 sn); `flutter test` **124 passed, 1 skipped**.
- **Kurallar:** gerçek kod/veri; `allow_real_orders: false`; push/AWS/Azure yok; KILL_SWITCH/HALT oluşturulmadı; `keys/admin_master.key` ve `users/aktif_parametreler.json` dokunulmadı; ilgisiz kirli dosyalar commit dışı.

## İş 4: uçtan uca test ve kalan panel açıkları (2026-12-21)

- **Panel açıkları:** (1) Giriş satırı `session_persistence.oturum_bilgisi()` ile kullanıcı adı + rol (`Yönetici/Kullanıcı/Misafir`) ve 4 dilde gösterilir; login/çıkış `guest_read_only` bayrağını sıfırlar. (2) `Dosya:` etiketi `i18n.m` anahtarına alındı, 4 dil eklendi. (3) Rehber modalı 8 adım + 9 ipucu + `Adım/← Geri/kapat` metinleri 4 dilde çevrilir; `watchdog/scheduler` → `bekçi/zamanlayıcı`. (4) Ana ekran mobil kurulum paneli kişi başına bir kez açılır (`users/mobile_install_state.json`), “Kurulum panelini kapat” ile kalıcı kapanır; giriş ekranı paneli korunur.
- **Bulgular/düzeltmeler:** `docs/UCTAN_UCA_TEST_2026_12_21.md`; testler `tests/test_is4_panel.py` (6 test) ve `tests/test_is4_api.py` (3 test, gerçek FastAPI + paper_engine izole).
- **Testler:** Hedefli panel/i18n/oturum paketi **97 passed**; API + mobil onay paketi **19 passed**; `flutter test` **124 passed, 1 skipped**. Tam pytest: **3046 passed, 5 skipped, 0 failed** (1507.57 sn); `flutter build apk --debug`: **BUILD_EXIT=0** (`app-debug.apk`). Canlı kanıt final raporda.
- **API:** `/health` 200; `/digest`, `/portfolio` 200; `/mobile_auth/login` yanlış 401, doğru token; `/mobile_auth/logout` 200; `/mobile/onaylar` token yok 401 / yetkisiz rol 403 / özellik kapalı 403; onayla paper dolumu (`real_sent=false`), reddet iptal. Uzaktan token yok 401. Ayrı `/mobile/paper/*` uçları yok; mevcut mobil onay akışı kullanıldı.
- **AWS:** `ubuntu@13.60.38.51:22` SSH bağlantısı zaman aşımına uğradı (erişim yok); salt okunur kontrol yapılamadı, kod senkronu/servis yeniden başlatma yok, Azure'a dokunulmadı.
- **Kurallar:** gerçek kod/veri; `allow_real_orders: false`; KILL_SWITCH/HALT oluşturulmadı; `keys/admin_master.key` ve `users/aktif_parametreler.json` dokunulmadı; push/AWS/Azure yok; ilgisiz kirli dosyalar commit dışı.

## İş 5: son doğrulama belgesi (2026-12-21)

- **Belge:** `docs/SON_DOGRULAMA_2026_12_18.md` — HEAD `95fb930`, dal `p0-edge-gate`; amaç/kapsam, sürüm-ortam, test kanıtı, İş 3 10 madde tablosu, İş 4 4 panel açığı, güvenlik, canlı kanıt, doğrulanamayanlar, karar bekleyenler ve sonuç bölümleri gerçek komut çıktılarıyla yazıldı.
- **Test kanıtı (önceki tur, yeniden koşulmadı):** Tam pytest `3046 passed, 5 skipped, 0 failed` (1507.57 sn, bitiş 2026-12-21 04:18:10 +0300, `FULL_EXIT=0`); flutter test `124 passed, 1 skipped`; `flutter build apk --debug` `BUILD_EXIT=0` (`app-debug.apk`, 2026-12-21 03:55).
- **Güvenlik:** `config.yaml:201 allow_real_orders: false`; `config.yaml:144 live: false`, `:146 dry_run: true`, `:145 armed: false`, `:178 fast_maker_enabled: false`; `users/KILL_SWITCH`, `HALT`, `HALT_STATE`, `STOP`, `TR_SCALPER_STOP`, `aktif_parametreler.json` yok; `keys/admin_master.key` git dışı; izlenen dosyalarda gerçek sır deseni yok (tek desen eşleşmesi `tests/test_sir_tara.py:39` sahte test örneği).
- **Canlı:** HEAD süreçleriyle `/health` 200 `version=95fb930` = HEAD, `paper_only=true`, `live_allowed=false`; backend PID 12184, panel PID 11720, koruma PID 29900; panel sayfaları `/`, `/ana_panel`, `/karar_ekrani`, `/kar_merkezi`, `/ayarlar` hepsi 200; koruma turu `8001 → 8002` (21,0 sn).
- **Doğrulanamayan:** AWS SSH zaman aşımı (salt okunur kontrol yapılamadı, senkron/restart yok); Azure kapsam dışı; EXE imzalama yapılmadı; gerçek para modu kapalı. Bu turda kod değişikliği, tam pytest veya flutter test koşusu yok; push yok.

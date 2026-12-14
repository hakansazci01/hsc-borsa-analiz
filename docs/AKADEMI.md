# HSC AKADEMİ — kısa ders serisi

> English summary: a six-lesson guide covering setup, paper trading, the
> evidence gate, risk controls, backtesting/optimization and tax/legal notes.
> This is education, not investment advice.

Her ders 10–15 dakikadır ve uygulamadaki gerçek sayfalarla eşleşir.
**Yatırım tavsiyesi değildir.** Gerçek emir kapısı varsayılan olarak **NO-GO**'dur.

## Ders 1 — Kurulum ve ilk giriş
1. Windows'ta EXE'yi çalıştır (`dist_windows/HSC_Borsa_Analiz.exe`) veya
   `launch_all.py`.
2. Tarayıcıda panel açılır; hesap oluştur (en az 10 karakter şifre).
3. Mobil için: `/apk` adresinden APK indir veya GitHub Releases.
4. Dil: kenar çubuğu → Dil (tr/en/de/ar).

İlgili sayfalar: **Ana Panel**, **Ayarlar**, **Hesabım**.
Kaynak: `docs/README_EN.md`, `KULLANIM_KILAVUZU.md`.

## Ders 2 — Kâğıt işlem ve emir kapısı
- Sistem varsayılan olarak **yalnızca kâğıt** işlem yapar; gerçek emir gönderilmez.
- Gerçek emir yetkisi ancak kanıt eşikleri + insan onayı ile açılabilir.
- Her ekranda `NO-GO` ve `live_allowed: false` görürsün; bu bir arıza değil, tasarımdır.

Oku: `PROJE_ANAYASASI.md` · `ui/order_gate.py` · `ui/otonom_yetki.py`.

## Ders 3 — Risk yönetimi
- Stop mesafesi = 1.5 × ATR(14) (sabit %3 stop değil).
- Günlük zarar limiti, drawdown freni, korelasyon sınırı ve **portföy ısısı** aynı anda çalışır.
- Maruziyet tavanı aşılırsa yeni pozisyon açılmaz.

İlgili sayfalar: **Risk**, **Otonom Durum**, **Acil Denetim**.
Modüller: `ui/risk_brakes.py`, `ui/maruziyet.py`, `ui/kill_switch.py`.

## Ders 4 — Kanıt nasıl okunur? (en önemli ders)
Bir stratejinin "iyi" olması için:
1. **DSR ≥ 0,95** (şans düzeltmesi),
2. **PBO < 0,10** (aşırı-uydurma olasılığı),
3. **OOS net beklenti > 0** (görülmemiş veride),
4. **en az 30 işlem**,
5. **max drawdown ≤ %20**.

Karne seviyeleri: `DEVAM` · `IZLE` · `DUR`. `DUR` olan stratejiye yeni giriş açılmaz.
Her sayı maliyet sonrası NET'tir.

İlgili sayfalar: **Kâr Merkezi**, **Sinyal Kalitesi**, **Laboratuvar**.
Modüller: `ui/edge_decision.py`, `ui/strateji_karnesi.py`, `ui/kar_atifi.py`.

## Ders 5 — Backtest ve optimizasyon
- Walk-forward: eğitimde seç, görülmemiş dilimde ölç.
- Hyperopt: **aşırı-uydurma koruması** vardır; `overfit: True` ise parametreyi kullanma.
- Monte Carlo: tek tahmin değil, dağılım.
- HODL karşılaştırması: strateji endeksi (HODL) yenemiyorsa alpha yoktur.

İlgili sayfa: **Laboratuvar** · Modüller: `ui/hyperopt.py`, `ui/purged_cv.py`,
`ui/monte_carlo.py`, `ui/strategy_comparison.py`.

## Ders 6 — Vergi, yasal ve gizlilik
- Lot raporu: FIFO/LIFO/HIFO, ülke profili, yerel saat (`/tax/lots?ulke=TR`).
- Gizlilik: veriler cihazda kalır; API anahtarları yerel şifreli kasada.
- Yasal metinler: `docs/YASAL_METINLER.md` · panelde onay kaydı tutulur.
- Vergi tavsiyesi değildir; beyan için uzman gerekir.

## Ders 7 — Mobil kurulum ve bakım
- APK: `/apk` veya GitHub Releases; yeni sürümde uygulama içi güncelleme uyarısı.
- Tünel: `scripts/tunel_baslat.ps1` (ücretsiz Cloudflare) → `users/tunel_urls.txt`.
- 7/24 çalışma: bir sunucuda `scripts/oracle_kurulum.sh` (Ubuntu).

## Ders 8 — Yedekleme ve güvenlik
- Keystore yedeği: `C:\Users\hakan\HSC_YEDEK` (başka cihaza da kopyala).
- Veri yedeği: Ayarlar → Yedek al veya `ui/backup_recovery.py`.
- Şifre/API anahtarı kimseyle paylaşılmaz.

---

### Sık sorulanlar
**Sistem kâr garantisi veriyor mu?** Hayır. Kanıtlanmış edge yoksa işlem açmaz (NO-GO).
**Ne kadar sermaye gerekli?** Kâğıt modda 0 TL; gerçek işlem kapı açılınca belirlenir.
**Neden bu kadar çok NO-GO yazıyor?** Güvenlik tasarımı: kanıt yoksa gerçek emir yok.

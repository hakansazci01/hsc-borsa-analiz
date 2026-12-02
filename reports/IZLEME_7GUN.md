# 7 Gün İzleme Raporu (Meta ::IZLEME1)

> **KURAL KALDIRILDI (2026-11-25, kullanıcı talimatı):** 7 gün bekleme kuralı geçersiz; geliştirme kesintisiz devam eder. Bu dosya gün 1–2 kanıtları için arşivdir.
Kod değişikliği yapılmaz; her gün 8 metrik kaydedilir. Canlı işlem kapalı, NO-GO.

## Gün 1 — 2026-11-25 (başlangıç / baseline)

| # | Metrik | Ölçüm | Durum |
|---|---|---|---|
| 1 | BTC_TRY veri tazeliği / gecikme | `TAZE`, yaş 0.0 dk, uyarı yok | ✅ |
| 2 | Ayna komutları | MASAÜSTÜ: 7 tamamlanan, 0 aktif · MOBİL: 5 tamamlanan / 20 toplam, 0 aktif · duplicate 0, kayıp 0 | ✅ |
| 3 | Doğrulama süresi / bütçe | 8 kayıt, **0 aşım** · son verify 216.99 sn / 300 sn bütçe | ✅ |
| 4 | Paper gözlem / işlem / net | 1 gözlem, 0 tamamlanmış işlem, net ₺0.00 | ✅ (edge yok) |
| 5 | Yedek varlığı / geri yükleme | `backup_exists=True`, 4 dosya, `restore_ok=True`, SHA256 geçerli | ✅ |
| 6 | Hata / istisna | 19 çökme kaydı (geçmiş), tekrar eden 3, en sık `kar_merkezi_blok1` — **tümü düzeltildi**, son verify 14/14 | ⚠️ geçmiş iz |
| 7 | Oturum zaman aşımı / şüpheli erişim | 4 oturum, 3 sona eren, uyarı 0 · erişim 102 olay, 2 cihaz, şüpheli **False** | ✅ |
| 8 | Kullanıcı bildirimi / manuel not | _(kullanıcı tarafından doldurulacak)_ | ⏳ |

### Doğrulama kanıtı
`pytest 965 passed` · `run_all 70/70` · `dogrula.py 14/14 PASS` · 28 sayfa AppTest · `health ok` · replay `cae56ff454e8`.

### Notlar
- **Performans kuralı (kanıtlı):** Android emülatörü (qemu) verify ile aynı anda açıkken
  pytest 222 sn / doğrulama 273 sn sürdü; emülatör kapatılınca 155 sn / **203.89 sn**'ye düştü.
  Emülasyon/test süreçleri verify ile eşzamanlı çalıştırılmasın.
- Çökme sayısı (19) geçmiş oturumlardan kalma denetim izidir; aktif hata yok, son 28 sayfa taramasında exception 0.
- Paper tarafında edge yok; bu NO-GO'nun gerekçesidir, hata değildir.
- 8. metrik kullanıcı girişi olmadan boş kalır; kullanıcı bir sorun bildirirse buraya yazılır.

## Gün 2 — 2026-11-25 (kısa aralıklı stabilite ölçümü)

> Not: Gerçek 24 saatlik gün değildir; emülatör kapatıldıktan sonraki ilk stabilite
> kontrolüdür. Meta ::MOBIL3 ile istenmiştir.

| # | Metrik | Ölçüm | Durum |
|---|---|---|---|
| 1 | BTC_TRY veri tazeliği | `VERİ-YOK` (geçici veri çekilemedi, fail-closed; önceki ölçüm TAZE) | ⚠️ geçici |
| 2 | Ayna komutları | 0 aktif · MASAÜSTÜ 8 / MOBİL 5 tamamlanan · duplicate/kayıp 0 | ✅ |
| 3 | Verify / bütçe | 10 kayıt, 0 aşım, son 203.89 sn (%68) — emülatör kapalı | ✅ |
| 4 | Paper | 0 işlem, ₺0 net, 1 gözlem | ✅ |
| 5 | Yedek | 4 dosya, `restore_ok=True` | ✅ |
| 6 | Hata izi | 19 kayıt / 3 tekrar (geçmiş), aktif exception yok | ✅ |
| 7 | Oturum / erişim | 2 sona eren, şüpheli erişim False, 111 olay | ✅ |
| 8 | Kullanıcı notu | _(boş)_ | ⏳ |

**Yorum:** 1. metrikte geçici `VERİ-YOK` gözlendi; sistem fail-closed davrandı, karar
etkilenmedi (NO-GO zaten korunuyor). Diğer 7 metrik stabil. Uzun vadeli karar için
24 saatlik gözlemler beklenmeli.

## Gün 3–7
_Boş — her gün aynı 8 metrik ile doldurulacak._

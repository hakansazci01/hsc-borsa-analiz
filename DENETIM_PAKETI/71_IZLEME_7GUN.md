# 7 Gün İzleme Raporu (Meta ::IZLEME1)

Kural: **7 gün gerçek kullanım verisi toplanmadan yeni değişiklik/karar yok.**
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
- Çökme sayısı (19) geçmiş oturumlardan kalma denetim izidir; aktif hata yok, son 28 sayfa taramasında exception 0.
- Paper tarafında edge yok; bu NO-GO'nun gerekçesidir, hata değildir.
- 8. metrik kullanıcı girişi olmadan boş kalır; kullanıcı bir sorun bildirirse buraya yazılır.

## Gün 2–7
_Boş — her gün aynı 8 metrik ile doldurulacak._

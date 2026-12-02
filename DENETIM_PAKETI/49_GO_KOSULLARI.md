# SİSTEM NE ZAMAN GO OLUR? — Meta 14. parti GÖREV1

**Şu an: NO-GO.** Aşağıdaki 7 koşulun HEPSİ birlikte sağlanmadan canlı mod açılamaz.

| # | Koşul | Eşik | Şu anki durum |
|---|---|---|---|
| 1 | Masraf sonrası NET | > 0 | **-%0,216** ❌ |
| 2 | İşlem sayısı | ≥ 30 | 12–59 ⚠️ |
| 3 | DSR | ≥ 0,95 | 0,326 ❌ |
| 4 | PBO | < 0,10 | 0,333 ❌ |
| 5 | HODL'u yenme | evet | mutlak net negatif ❌ |
| 6 | Walk-forward | var | var ✅ |
| 7 | Ön kayıt | var | var ✅ |

**7 koşuldan 5'i başarısız.** Hiçbiri tek başına yeterli değil; hepsi zorunlu.
Fee veya spread düşerse sistem otomatik uyarı verir (`condition_monitor`),
ama bu GO anlamına gelmez — sadece yeniden test tetikler.

Kod: `ui/meta_tasks_batch14.py` (5 test geçti). Canlı işlem kapalı, brüt kâr yok.

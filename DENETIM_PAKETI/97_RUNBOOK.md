# RUNBOOK.md — 3AM Olay Müdahalesi ve Alarm Tatbikatı

Kaynak: 3AM Runbook (Modulus) + Anayasa v1.0. **Canlı işlem KAPALI; bu runbook
paper + altyapı olayları içindir.**

## 1. Altın kurallar (herhangi bir müdahaleden önce)
1. **Önce durumu yakala:** log, hata izi, DB/state anlık görüntüsü, belirtiler.
2. **Kör重启 yok:** restart kanıtı siler, in-flight state'i kaybeder.
3. **Tek seferde tek değişiklik:** iki değişiklik nedeni belirsizleştirir.
4. **Her eylemi zaman damgalı kaydet:** `access_audit` / `config_changelog`.
5. **Before executing, announce.**
6. **Geri alma adımını bilmeden değiştirme.**
7. **Money sistemlerinde durmak, yanlıştan iyidir** — halt > wrong.

## 2. Alarm seviyeleri ve eşikler
| Sinyal | Eşik | Aksiyon |
|---|---|---|
| Verify süresi | 300 sn | Uyarı, neden ara (emülasyon + verify aynı anda YASAK) |
| Veri tazeliği | 15 dk, 1.5x = 22.5 dk | "VERİ-YOK" fail-closed, karar yok |
| Ayna heartbeat | 6 sn sessizlik | Çevrimdışı; komut pending'de bekler |
| Bütçe aşımı | render 5 sn / verify 300 sn | Uyarı; NO-GO korunur |
| Kill-switch drill | 8/8 engellenmeli | Aşım varsa yayın YOK |
| Başarısız giriş | 3x baseline | Şüpheli erişim bayrağı |

## 3. Test alarm drill'i
`ui/notify.py::alarm_drill()` — AĞA ÇIKMAZ, gerçek bildirim göndermez.
Kanal hazırlığı + mesaj gizliliği doğrulanır, append-only iz yazılır.
Kanallar kapalıysa `0/3` beklenendir; boş gizli değer loglanmaz.

## 4. Downtime senaryoları
- **PC kapalı:** mobil "Sunucuya ulaşılamadı" → PC'yi aç, aynı Wi-Fi, Geri → Sunucuyu değiştir.
- **WebSocket koptu:** salt okunur, otomatik reconnect; catch-up tamamlanmadan komut gönderilmez.
- **Veri yok:** `VERİ-YOK`, fail-closed, NO-GO; uydurma veri YOK.
- **Yedek bozuk:** önceki yedeğe dön; ikisi de bozuksa işlem yok + bildirim.

## 5. Failover notu
Tek kullanıcılı local paper sistemde otomatik failover YOK. Russian-doll senaryoları
(çift writer, eski fencing token) `backend/app/core/lock.py` ile engellenir.
Gerçek çok bölgeli failover kapsam dışıdır (Anayasa Bölüm 1).

## 6. Denetim kanıtları
`DENETIM_PAKETI/` · `reports/DOGRULAMA_RAPORU.md` · `reports/IZLEME_7GUN.md` ·
`.ai_orchestrator/DENETIM_VE_TEST_LOGU.md` · `HATA_VE_DENETIM_LOGU.md`.

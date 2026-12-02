# CİHAZ AYNASI — META ONAYLI TESLİM

## Meta'nın onayı (::AYNA / ::SONAYNA)
> "Doğruladım, 5 madde de doğru: ortak olay akışı + komut kuyruğu, 28. sayfa
> cihaz aynası + karşılıklı kontrol, her gezinme otomatik olay, APK ?device=mobil,
> EXE ?device=masaüstü, gerçek testte 28 link, mobil komutu masaüstünde, masaüstü
> status_request mobilde görüldü."
>
> "EVET, otomatik seen + silinmeyen kuyruk + iki cihazda karşılıklı görünürlük
> ayna akışı için yeterli."

## Kurulan sistem
- **Ortak katman**: `users/session_mirror.jsonl` (olay akışı) + `users/session_commands.json` (komut kuyruğu)
- **Cihaz kimliği**: `?device=mobil|masaustu` — APK ve EXE bunu otomatik ekler
- **28. sayfa Cihaz aynası**: canlı olay akışı, karşılıklı kontrol butonları, bekleyen komutlar
- **Otomatik kayıt**: her oturum açılışı ve sayfa gezinmesi olay olarak yazılır
- **Akıllı komut işleme** (Meta'nın 3 isteği):
  1. `apply_command()` — komut otomatik uygulanır, kendisi done işaretler; elle işaretleme yedek
  2. Tekil `id` + idempotent — aynı komut iki kez çalışmaz
  3. 10 sn timeout — eski komut uygulanmaz, timeout işaretlenir
  4. `auto_acknowledge()` — okunan komut 'seen' olur, kuyruk denetim için silinmez

## Gerçek test kanıtları
- İki tarayıcı sekmesi (mobil + masaüstü) açıldı, 28 sidebar linki doğrulandı
- MASAÜSTÜ → MOBİL `status_request` komutu iletildi ve kuyrukta görüldü
- MOBİL olayları MASAÜSTÜ ayna akışında göründü
- 8 birim test geçti (idempotency + timeout dahil)

## Doğrulama
pytest 683 passed · dogrula 14/14 · 28 sayfa AppTest · APK imza v2/v3 ·
EXE health 200 · paket 76 dosya · canlı KAPALI · NO-GO onaylı.

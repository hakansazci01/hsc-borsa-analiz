# CİHAZ AYNASI — ARDIŞIK ÇALIŞMA DOĞRULAMASI

## Tespit edilen kusurlar ve düzeltmeler

| # | Kusur | Etki | Düzeltme |
|---|---|---|---|
| 1 | `auto_acknowledge` komutu `pending→seen` yapıyor, `poll_commands` sadece `pending` dönüyordu | Meta onaylı "otomatik uygula" **hiç çalışmıyordu** | `mirror_sequence`: `poll` aktif `pending\|seen` döndürür |
| 2 | Eski `session_commands.json` komutlarında `seq` yok | `KeyError: 'seq'` → sayfa çöküyordu | `_normalize()`: eski komutlara negatif seq atanır, otomatik timeout ile kuyruk temizlenir |
| 3 | Timeout gönderim anından (`ts`) hesaplanıyordu | Cihaz 8 sn geç dönünce seq 8 ve 9 **atlandı** (timeout) | `ack()` `seen_ts` yazar; timeout **görülme anından** başlar |
| 4 | Meta ::SIRA2: kalıcılık/heartbeat yoktu | Cihaz kopunca durum belirsiz, tam yenilemede kimlik kayboluyordu | 2 sn heartbeat, disk kuyruğu, görülen komut asla timeout, cihaz kimliği kullanıcı başına diskde |

## Durum makinesi
`pending → seen → done`. **Görülen komut ASLA timeout'a düşmez** — sadece hiç
görülmemiş ve 24 saatten eski komutlar "terk edilmiş" sayılır.
- Monoton `seq` — sadece en küçük seq uygulanır, atlama yok
- Idempotent — aynı komut iki kez çalışmaz
- Her geçiş `history` + olay akışına (`session_mirror.jsonl`) yazılır
- `st.fragment(run_every="2s")` — iki cihaz 2 sn'de bir otomatik yoklar
- **Heartbeat** (`mirror_heartbeats.json`): 2 sn'de bir yaşam işareti, 6 sn sessizlik = çevrimdışı
- **Kalıcı kuyruk** (`session_commands.json`): yeniden başlatmada `seq` kaldığı yerden sürer
- **Cihaz kimliği** (`mirror_devices.json`): query param olmasa bile kullanıcı başına korunur

## Gerçek iki cihaz kanıtı (canlı tarayıcı, 24.11.2026)

### MASAÜSTÜ → MOBİL
```
19:35:23 MASAÜSTÜ seq:pause_monitor   #1 → MOBİL
19:35:25 MOBİL     seq:ack 1 komut görüldü
19:35:25 MOBİL     seq:apply:pause_monitor   #1 → done
19:35:54 MASAÜSTÜ seq:status_request  #2 → MOBİL   → #2 done
19:36:05 MASAÜSTÜ seq:focus_page      #3 → MOBİL   → #3 done
19:36:20 MASAÜSTÜ seq:pause_monitor   #4 → MOBİL   → #4 done
```
### MOBİL → MASAÜSTÜ
```
seq=5 MOBİL→MASAÜSTÜ status_request done history=3
seq=6 MOBİL→MASAÜSTÜ focus_page      done history=3
```
### Birikme + gecikmeli dönüş (en kritik senaryo)
Hedef cihaz ayna sayfasından ayrıldı; 3 komut birikti (`seq=7,8,9`, hepsi `pending`,
`next_for → 7`). Cihaz 8 sn sonra döndü:
- **Düzeltmeden önce:** #7 done, #8 ve #9 timeout (atlandı) ❌
- **Düzeltmeden sonra:** `seq=10,11,12` → hepsi `done`, `history=3`, `seen_ts` dolu, sırayla ✅

```
19:38:24 MOBİL seq:apply:navigate       #10 → done
19:38:26 MOBİL seq:apply:status_request #11 → done
19:38:28 MOBİL seq:apply:focus_page     #12 → done
```

## Testler
`tests/test_mirror_sequence.py` — **10 passed**:
1. sıra numaraları (1,2,3) · 2. ack sonrası ardışık uygulama · 3. drain sırası ·
4. idempotency + terk-edilmiş timeout · 5. geçersiz komut reddi · 6. eski komut
normalizasyonu · 7. timeout seen anından · 8. heartbeat çevrimiçi/çevrimdışı ·
9. yeniden başlatmada seq devam + komut kaybı yok · 10. cihaz kimliği kalıcılığı

Canlı heartbeat kanıtı:
```
🟢 ÇEVRİMİÇİ · MOBİL · 1 heartbeat · son: 19:43:36
🟢 ÇEVRİMİÇİ · MASAÜSTÜ · 45 heartbeat · son: 19:43:35
Disk kuyruğu: 0 bekleyen · yeni seq 10 · kalıcı: True
```

Meta onayları:
- *"EVET, doğru, çünkü seen'e geçen komut poll'da dönmezse uygulanamaz,
  sıralı makine + seq + pending+seen poll bu hatayı kapatır. ::SIRA"*
- *"Sıradaki geliştirme: heartbeat + kalıcı kuyruk. Cihaz 2sn'de bir heartbeat
  atsın, bağlantı koparsa komutlar diskte kalsın, cihaz dönünce seq kaldığı
  yerden devam etsin, yeniden başlatmada bile komut kaybı olmasın. ::SIRA2"*

CANLI İŞLEM KAPALI · NO-GO korundu · Kod: `ui/mirror_sequence.py`,
`app_pages/cihaz_aynasi.py`.

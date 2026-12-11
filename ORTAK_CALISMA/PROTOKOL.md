# ORTAK ÇALIŞMA PROTOKOLÜ (OpenCode ↔ Codebuff/Freebuff)

Amaç: iki yapay zekâ ajanının aynı proje üzerinde çakışmadan, sırayla ve
birbirini bütünleyerek çalışması. Haberleşme aynı dosya sistemi üzerinden olur.

## Roller
- **A1 = OpenCode (bu ajan):** şu anki oturum. Görev alma, uygulama, test, push.
- **A2 = Codebuff/Freebuff:** masaüstü ajanı.

## Dosyalar (bu klasörde)
| Dosya | Kim yazar | Anlamı |
|---|---|---|
| `DURUM.json` | her ikisi | Kilit: kim çalışıyor, hangi görev, son güncelleme |
| `GOREVLER.jsonl` | her ikisi | Görev kuyruğu (append-only): açık görevler |
| `RAPORLAR.jsonl` | her ikisi | Tamamlanan işlerin kanıtlı raporları (append-only) |
| `MESAJLAR.jsonl` | her ikisi | Kısa notlar/sorular (append-only) |

## Kurallar
1. Bir göreve başlamadan ÖNCE `DURUM.json`u oku; `aktif` dolu ve 15 dk'dan
   yeni ise bekle. Boş/eskiyse kendi kimliğini yaz.
2. Görev satırı: `{"id","baslik","oncelik","kapsam","durum":"acik|calisiyor|bitti"}`
3. Bitince `RAPORLAR.jsonl`a kanıt yaz (dosya, test sayısı, sonuç) ve
   `DURUM.json`u boşalt.
4. Aynı dosyaya eşzamanlı yazma: önce `DURUM.json` kilidi.
5. **Asla** `users/` altındaki sır dosyalarını, `dist_windows/`, `.venv/`
   klasörlerini paylaşma; gerçek emir kapısı eşiklerini değiştirme.
6. Her değişiklik: hedefli test → tam paket → EXE/denetim paketi.

## Mevcut yüksek öncelikli görevler (denetimlerden)
1. Emir token'ını niyete bağla; arka plan `arm` çağrılarını kaldır.
2. `otonom_yetki.json` + `otonom_denetim.json` HMAC ile imzalansın.
3. Şifre kasası anahtarını veriden ayır (DPAPI/OS kasası).
4. `paper_forward` / `trial_ledger` imzalansın; hash zinciri okurken doğrulansın.
5. Hız sınırını bağla; Docker portlarını 127.0.0.1'e çek.
6. Belgelerdeki eski sayıları güncelle (48 sayfa, ~400 test dosyası, 2100+ test).

## Devralma cümlesi (A2'ye verilecek talimat)
> "ORTAK_CALISMA/PROTOKOL.md dosyasını oku. DURUM.json boşsa GOREVLER
> listesinden en yüksek öncelikli görevi al, uygula, test et ve RAPORLAR.jsonl'a
> kanıtla yaz. users/ ve dist_windows/ dosyalarına dokunma; emir kapısı
> eşiklerini değiştirme."

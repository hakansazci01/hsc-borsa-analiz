# DURUM DOSYASI — anlık köprü durumu

**Güncelleme:** 24.11.2026 ~11:45 — **5/5 görev bitti, SONUC.md'ye toplu özet yazıldı.**

## Köprü
- Klasör: `C:\Users\hakan\Desktop\META_KOPRU`
- `GOREV.md`: Meta'nın 5 görevlik listesi **5/5 tamamlandı**; sıradaki 5 görev bekleniyor
- `SONUC.md`: 5 görevin sonucu + Döngü 2 test tablosu yazılı (5/5 RED, NO-GO)
- `DURUM.md`: bu dosya

## Sistem
- Proje: `C:\Users\hakan\OneDrive\Desktop\al sat boto`
- Uygulama: 26 sayfa, `http://127.0.0.1:8501/`, health 200 ok
- Süreçler: 4/4 canlı (watchdog, tr_runner, autonomous_scheduler, autonomous)
- Keepalive: `HSC_KeepAlive` Ready (5 dk)
- Gateway: `paper_only=True`, `edge_go=False`, `live=false`, `armed=false`
- Meta protokolleri:
  - Döngü 1: 5/5 RED → durdu (`users/meta_loop_state.json`)
  - Döngü 2: 5/5 RED → durdu (`users/meta_loop_cycle2.json`)
- **Canlı işlem hiç açılmadı, açılmayacak.**

## Beklenen
Kullanıcı `SONUC.md`'yi Meta'ya yapıştıracak; Meta sıradaki 5 görevi verecek.
Liste gelince `GOREV.md`'ye yazılıp 1. görev otomatik başlatılacak.
Kullanıcıdan onay beklenmiyor, köprü çalışır durumda.

## Takip
- Eski AMM hata kodu 3212 (trigger price) — mevcut kodda trigger alanı yok,
  tekrar etmiyor ama gözlem altında.
- Son not: 431 test geçiyor, 14/14 bağımsız doğrulama PASS.

# GÖREV LİSTESİ — META ↔ OPENCODE KÖPRÜSÜ

**Meta'dan gelen 5 görevlik liste (24.11.2026, ::LISTE5):**

GOREV1: Tüm işlem loglarında maliyet, dolum fiyatı ve hata kodu zorunlu olsun,
eksik loglu işlem teste dahil edilmesin.

GOREV2: Kilitli holdout dosyasını oluştur ve tarama verisi ile test verisini ayır,
test verisine taramadan önce bakılamasın.

GOREV3: Gerçekleşen maliyet beklenen %0,6'dan %0,2 fazla saparsa sistemi otomatik
DURAKLAT'a alan canlı maliyet denetimini ekle.

GOREV4: Her testin net sonucunu aynı dönem HODL getirisi ile yan yana gösteren
reel getiri ve HODL karşılaştırma panosunu ekle.

GOREV5: DURAKLAT durumunda gölge paper döngülerini çalıştır ve 3 ardışık gölge
pozitif olmadan DEVAM'a geçişi engelle.

## İlerleme — 5/5 TAMAM (24.11.2026 ~11:35)
- [x] GOREV1 — `ui/trade_log_integrity.py` + 5 test
- [x] GOREV2 — `ui/locked_holdout.py` + 5 test
- [x] GOREV3 — `ui/cost_deviation_guard.py` + 5 test, durum makinesine bağlandı
- [x] GOREV4 — mevcut doğrulandı: `ui/opportunity_cost.py` + Fırsat maliyeti sayfası + snapshot'ta hodl_check
- [x] GOREV5 — mevcut doğrulandı: `ui/grid_state_machine.py` gölge döngü + 3 ardışık kuralı

**Sonraki 5 görev bekleniyor.** SONUC.md Meta'ya yapıştırılabilir.

Kurallar: tek tek yap · gerçek veriyle test · SONUC.md'ye yaz (net, işlem, hata kodu) ·
DURUM.md'yi güncelle · takılırsa logla ve sıradakine geç · **canlı ASLA**.

# Panel tarayıcı kontrolü — 2026-12-19

Gerçek tarayıcı (Chromium) ile `http://127.0.0.1:8501` üzerinde misafir oturumu açıldı.
Sayfalar tıklanarak gezildi; ekran görüntüleri `docs/panel_kontrol_2026_12_19_*.png`
altında saklanır. Sır, anahtar veya gerçek emir yoktur.

## Kontrol edilen sayfalar

| Sayfa | Durum | Kanıt |
|---|---|---|
| Giriş / karşılama | Açıldı, hata yok | `panel_kontrol_2026_12_19_giris.png` |
| Akıllı Panel | Misafir girişi sonrası açıldı, hata yok | `panel_kontrol_2026_12_19_panel2.png` |
| Hesabım | Açıldı; “Açık Kar/Zarar” ve “15 dakikalık net Kar/Zarar tablosu” etiketleri tutarlı; boş pozisyon uyarısı doğru | `panel_kontrol_2026_12_19_hesabim.png` |
| Karar Ekranı | Açıldı; ham ondalık giriş fiyatları düzeltildi | `panel_kontrol_2026_12_19_karar.png`, `panel_kontrol_2026_12_19_karar2.png` |
| Varlıklarım | Açıldı; güncelleme saati taşması düzeltildi | `panel_kontrol_2026_12_19_varliklarim.png`, `panel_kontrol_2026_12_19_varliklarim_fix.png` |
| Al-Sat | Açıldı; kâğıt işlem uyarısı ve gerçek emir fişi açılır bölümü çalışıyor | `panel_kontrol_2026_12_19_alsat.png`, `panel_kontrol_2026_12_19_emir_fisi.png` |
| Emir Provası | Açıldı; emir gövdesi doğrulaması çalışıyor, fiyat/tick ve miktar biçimi düzeltildi | `panel_kontrol_2026_12_19_emir_provasi.png`, `panel_kontrol_2026_12_19_emir_provasi_fix.png` |
| Dil değişimi | Türkçe → English geçişi çalıştı | `panel_kontrol_2026_12_19_english.png` |

Hiçbir sayfada 500, `stException` veya boş kart hatası görülmedi. Yatay taşma
(`scrollWidth > innerWidth`) görülmedi.

## Düzeltilen küçük hatalar

1. **Karar Ekranı:** Açık pozisyon giriş fiyatları `0.18108095999999999` gibi ham
   ondalıkla yazılıyordu; 6 anlamlı basamağa yuvarlanıp kısaltıldı (`0.181081`).
2. **Varlıklarım:** “Son güncelleme” metriğinde `19.12.2026 13:14:33` kesiliyordu
   (`13:14:...`); metrikte saat (`13:14:33`) gösterilir, tam tarih ipucunda kalır.
3. **Emir Provası:** “Emir fiyatı / tick” metriği `2393000.0 / 1.0` uzunluğuyla
   kesiliyordu; kısa sayı biçimi (`2393000 / 1`) ve miktar için `0.00004` kullanıldı.
4. **Dil:** `Taraf` anahtarı İngilizcede “party”, Almancada “Party”, Arapçada
   “حزب” (siyasi parti) olarak çevrilmişti; `Side` / `Seite` / `الجانب` yapıldı.

## Raporlanan büyük/kalan bulgular

- **Kısmi kâr butonu ve rozeti canlı tarayıcıda görülmedi:** Misafir oturumunda açık
  kurgusal pozisyon yok. Yeni kurgusal işlem açmak bu turun “sanal işlem yok”
  kuralına aykırı olduğu için deneme yapılmadı. Buton/rozet kodu
  `app_pages/hesabim.py` içinde; motor ve panel akışı `tests/test_paper_kismi_kar.py`
  ile test edildi. Açık pozisyonu olan bir kullanıcıyla gözle kontrol gerekir.
- **Dil kapsaması kısmi:** English seçiminde başlıklar ve birçok metin çevriliyor;
  ancak Karar Ekranı, Varlıklarım, Emir Provası ve Hesabım’da bazı etiketler
  Türkçe kalıyor (ör. “Maliyet eşiği geçti mi”, “Nakit TRY”, “Canlı fiyat”,
  “Bugün için 15 dakikalık kayıt yok”). Çeviri kapsamı ayrı bir iş olarak ele
  alınmalı.
- **Karar Ekranı verisi:** Ekrandaki kümülatif net (`-357.16`) ve açık pozisyon
  sayısı mevcut durum dosyasından okunuyor; bu turda veriye dokunulmadı.

## Kural notu

Tarayıcıda dil değişimi denemesi `users/dil.json` dosyasını `en` olarak yazdı;
test sonrası bu dosya silinip varsayılan Türkçe duruma dönüldü.

# DURMAMA HATIRLATMASI — her işlem sonunda oku

Kullanıcı talebi (2026-11-24): "sürekli duruyorsun; her işlem sonunda durmamayı
hem kendine hem Metaya hatırlat."

## BEN (OpenCode) için
- Bir iş bitince **bekleme**. Bir sonraki anlamlı işi hemen başlat.
- "Tamamlandı" bir bitiş noktası değil, **bir sonraki adımın başlangıcıdır**.
- Doğrulama bitince → paketi güncelle → Meta'ya rapor → **yeniden araştır**.
- Meta "dur" dese bile kullanıcı üstün talimat verdiyse **kullanıcıyı dinle**.
- Boşta oturmak yerine: test sayısını artır, yeni modül ekle, gerçek veride ölç,
  rapor yaz, paketi tazele, uygulamayı doğrula.

## META için (her raporun sonunda sor)
- "Bir sonraki araştırma/denetim başlığı nedir? Durmuyoruz, devam ediyoruz."
- Meta'nın "yok, kapat" cevabı varsa bile kullanıcı talimatı gereği
  bir sonraki turu başlat; Meta'yı da hatırlat.

## Kontrol listesi (her tur sonu)
1. Testleri çalıştır (pytest + dogrula).
2. Gerçek BTC_TRY verisinde yeni modülü ölç.
3. KÂR MERKEZİ'ne/kullanıcı arayüzüne bağla, AppTest ile doğrula.
4. Raporu yaz, DENETIM_PAKETI.zip'i güncelle.
5. Meta'ya ilet + hatırlat: **durma, devam et**.
6. Yeni başlığı araştır → uygula → 1'den devam.

Kılıflar: CANLI İŞLEM KAPALI · NO-GO korunur · brüt kâr iddiası YOK.

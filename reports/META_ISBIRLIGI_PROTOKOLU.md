# META AI ↔ OPENCODE İŞBİRLİĞİ PROTOKOLÜ — 24.11.2026

Meta'ya sorulan: "İkimiz arasında onay beklemesi, sahte kâr iddiası ve kısır
döngü olmadan çalışan somut işbirliği algoritması tasarla (5 madde)."

## Meta'nın cevabı (aynen)

```
YANIT:

Sen verirsin: Grid config, bakiye ₺506, son 50 işlem logu, backtest CSV, API
hata kodu, veri kaynağı ve gecikmesi. Yorum yok, ham veri var.
Ben üretirim: Her turda 1 hipotez, 1 değişen parametre, beklenen net etki ve
çürütme koşulu. İlk hipotez: Aralık %1,5 yap, beklenti döngü başına net +%0,9.
Sen doğrularsın: Aynı kodu paper/backtestte çalıştır, %0,6 fee artı %0,1 kayma
ekle, 15 dk gecikmeli veriyi canlı sanma, tüm emirleri logla.
Kabul/Red: Kabul ancak en az 30 döngüde fee sonrası net kâr büyük 0 ve min emir
üstündeyse. Red eğer net küçük eşit 0, log eksik veya kâr brüt ise. Brüt kâr
iddiası geçersizdir.
Döngü: Sen sonucu [ID, KABUL/RED, net, işlem sayısı, tıkanıklık] olarak
dönersin, ben onay beklemeden tıkanıklığa yeni hipotez üretirim. Aynı aileden
3 redde aile değişir, toplam 5 redde durulur ve canlıya geçilmez.
::BITTI
```

## Neden değerli

- **Brüt kâr iddiası geçersiz** — mevcut `profit_engine.py` felsefesiyle birebir.
- **≥30 döngü + fee sonrası net > 0** — `grid_research.py` eşikleriyle uyumlu.
- **Aynı aileden 3 red → aile değiştir** — kısır döngüyü kodla engeller.
- **Toplam 5 red → dur, canlıya geçme** — sonsuz denemeyi ve canlı baskısını engeller.
- **Onay bekleme** — kullanıcı isteğiyle birebir.

Bu protokol `ui/meta_loop.py` olarak uygulandı; hiçbir yol canlı emir açmaz.

# GERÇEK SİSTEM VE BAŞARI KANITI

Tarih: 09.12.2026 · Kaynak: Firecrawl aramaları + resmî çalışmalar (bağlantılar en altta)

## 1) Bu tür uygulamaların GERÇEK başarı oranı

| Çalışma | Ülke | Ölçülen | Kaybeden oranı |
|---|---|---|---|
| Chague, De-Losso, Giovannetti (2019) | Brezilya | 19.646 kişi, mini-endeks vadeli gün içi; 300+ gün devam eden ~1.600 | **%97 zarar**; minimum ücretten fazla kazananlar ~%1 |
| Barber, Lee, Liu, Odean | Tayvan | Tüm gün içi işlemciler | **%80+ zarar**; kalıcıların %1'inden azı kârlı |
| ABD çalışmaları | ABD | Gün içi işlemciler | **%64–70 zarar** |

Yani: **perakende gün içi işlemcilerin ezici çoğunluğu kaybediyor.** Bu rakam bizim sistemimiz için de bir uyarı; kâğıt defterimiz (−%316 kümülatif) bu tabloyla tutarlı.

Kripto bot pazarında ise bağımsız kanıt zayıf: satıcılar pazarlama ağırlıklı; 2026'da yapılan 90 günlük 8 bot karşılaştırmasında en iyi bot 500$ ile +%6,8 net (Sharpe 1,42) — bu küçük örneklem kanıt değildir. "AI" etiketli uygulamaların Hyperliquid vadeli hacmindeki payı yalnızca %0,095 ölçüldü; ajanlar işlem başına ~11,5 bilgi isteği satın alıyor.

## 2) O zaman kâr nereden gelir?

Kurumsal/akademik kanıt, gerçek edge'in birkaç yerde olduğunu gösteriyor:

1. **Piyasa yapıcılığı** (maker komisyonu, spread tutma) — altyapı ve hız gerekir.
2. **Arbitraj** (borsalar/pariteler arası fiyat farkı) — çoklu borsa ve hız gerekir.
3. **Getiri taşıma (funding carry)** vadeli işlemlerde.
4. **Mean-reversion** likit majörlerde, maliyetin çok altında kalındığında.
5. **Position sizing + risk yönetimi** — beklenti pozitif olsa bile battırmamak.

Ortak payda: **maliyet kontrolü + ölçüm + örneklem.**

## 3) Bizim sistemimizin bu tablodaki yeri

Doğru yaptıklarımız:
- Gerçek borsa hesabından canlı bakiye/dolum/komisyon okuma.
- Gerçek filtrelerle emir provası (gönderimsiz).
- DSR/PBO/OOS/benchmark kanıt kapısı; eşik geçmeden gerçek emir yok.
- Tüm denemelerin kaydı, pozisyon tezi, denetim izi.

Eksiklerimiz:
- Gerçek forward örneklem çok küçük (13 işlem).
- Maliyet hâlâ yüksek (maker-only tam uygulanmadı).
- Strateji sayısı az; DCA/icra algoritmaları yok.
- Mobil push eksik.
- Kâğıt defter eski bozuk kayıtlarla kirli.

## 4) Bu yolda YAPABİLECEKLERİM (gerçek kalanlarla)

1. Her adayı **gerçek Binance verisi + %0,5 maliyet + 70/30 OOS + BTC tutma benchmarkı** ile ölçmeye devam etmek.
2. **Maker-only icra** oranını (%0,1) gerçekten uygulanabilir kılmak.
3. **4h RSI(2)** gibi dayanıklı sinyalleri kâğıt-forward'da biriktirmek (ETH en dayanıklı).
4. **Parametre yayın kaynağını** düzeltmek (şu an yok → ATR satırı uyarı veriyor).
5. **DCA ve TWAP/iceberg** taslaklarını aynı ölçüm çerçevesine almak.
6. **Risk: pozisyon boyu, günlük kayıp freni, drawdown** kurallarını kanıtla birlikte test etmek.
7. Yeterli örneklem + DSR ≥ 0,95 + PBO < 0,1 olduğunda **senin ön yetkinle** kademeli küçük gerçek işlem.

## 5) Yapamayacaklarım (dürüst sınır)

- Kâr garantisi veremem; kimse veremez.
- Kanıt olmadan gerçek emir kapısını açamam.
- "Sahte başarı" göstermem: simülasyon her yerde `paper_only` etiketlidir.

## 6) Kaynaklar

- https://www.tradicted.com/learn/do-97-percent-of-day-traders-lose-money/
- https://faculty.haas.berkeley.edu/odean/papers/Day%20Traders/Day%20Trade%20040330.pdf
- https://bananafarmer.app/research/day-trading-by-country
- https://huggingface.co/best-crypto-trading-bot-2026
- https://beincrypto.com/best-ai-trading-bots-2027/
- https://en.wikipedia.org/wiki/Algorithmic_trading

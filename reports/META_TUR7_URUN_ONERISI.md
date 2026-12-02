# META TUR 7 — ÜRÜN YETENEĞİ ÖNERİSİ — 24.11.2026

## Bağlam
Hipotez protokolü 5 redde durdu (H2-H6), canlı mod kapalı kaldı. Meta'ya
"yeni edge hipotezi DEĞİL, ürün yeteneği öner" dendi.

## Meta'nın cevabı (aynen)
```
YANIT:
Reel Getiri + Tut Karşılaştırması Panosu: Her testin fee dahil net getirisi
otomatik olarak aynı dönemde sadece BTC tutmak ve USD/TRY karşısında gösterilir.
Strateji tutmayı yenemiyorsa NO-GO kalır, yatırımcı sahte +%0,3 ile kandırılmaz,
kayıp önlenmiş olur.
::BITTI7
```

## Neden kritik
Örnek içi taramada gördüğümüz +%0,329 net (gate 40) gerçekte aynı dönemde
BTC'nin kendi getirisinin çok altında olabilir. Yani "kârlı görünen" strateji
aslında fırsat maliyeti yaratıyor. Bu karşılaştırma olmadan hiçbir "+%X kâr"
iddiası anlamlı değildir. Sistem bunu zaten yapmıyordu — gerçek bir eksikti.

Uygulama: `ui/opportunity_cost.py` + testler + `grid_research` çıktısına entegrasyon.

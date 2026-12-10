# GERÇEKLİK DENETİMİ — 09.12.2026 01:43

Amaç: "Boş veya hayal satan uygulama" olmadığını, her iddianın **gerçek veri,
gerek kod yolu ve gerçek test** ile desteklendiğini net göstermek.

## 1) Gerçek hesap verisi (canlı, okunur)

Kaynak: `ui.gercek_varliklar.snapshot()` → Binance TR `/open/v1/account/spot`,
komisyon `ui.fee_guard.live_fees()`. Son örnek (`users/telegram_feed.json`,
01:43:00):

| Alan | Gerçek değer |
|---|---:|
| Nakit TRY | ₺194,89 |
| Varlık değeri (anlık) | ₺51,70 |
| Açık K/Z | +₺41,53 |
| Gerçekleşen K/Z (kayıtlı dolumlar) | +₺918,65 |
| Ödenen komisyon | ₺26,07 |
| Risk freni bakiyesi | ₺266,88 |
| Feed hatası | yok |

Bu sayılar uydurulmuş gösterge değil; borsa hesabından okunur ve Telegram
`/islem` komutuyla aynı anda telefonuna da gider.

## 2) Gerçek emir yolu (gönderilmeden kanıtlandı)

`ui/order_rehearsal.py` canlı Binance TR kotasyonu + gerçek borsa filtreleri
(`LOT_SIZE`, `PRICE_FILTER`, `NOTIONAL`) ile emir gövdesi kurar:

| Sembol | Canlı fiyat | tick | step | Hesaplanan miktar (₺100) | Gerçek notional | Hazır |
|---|---:|---:|---:|---:|---:|---|
| BTC_TRY | ₺2.427.170 | 1,0 | 0,00001 | 0,00004 | ₺97,09 | ✅ |
| ETH_TRY | ₺73.241,5 | 1,0 | 0,0001 | 0,0013 | ₺95,21 | ✅ |

**Bu bir provadır; `sent=False`, `live_allowed=False`, `verdict=NO-GO`.**
Gerçek gönderim kodu `ui.order_gateway.submit` ayrıdır ve yalnızca merkezi
kapı GO olduğunda çağrılır. Bugün kapı NO-GO olduğu için çağrılmadı.

## 3) Gerçek kanıt / kapı durumu

| Ölçü | Şu an | Eşik |
|---|---:|---:|
| DSR | 0,009 | ≥ 0,95 |
| PBO | 0,500 | < 0,1 |
| OOS net beklenti | −0,036 | > 0 |
| Paper işlem sayısı | 14 | ≥ 30 |
| Maks drawdown | eksik/geçersiz | geçerli olmalı |
| İnsan arm kilidi | kapalı | açık olmalı |
| Kapı | **NO-GO** | GO |

Kapıyı açmak için gereken koşullar **sayısal ve kodda**. Duygu/ihtimal yok.

## 4) Gerçek strateji araştırması

`users/strategy_research.json`: Binance public 1h, 1000 bar BTC+ETH, %0,2 tur
maliyeti, %70/%30 zaman bölmesi, **31 deneme** (çoklu-test sayısı kayıtlı).

- EMA trend, 24s momentum, Bollinger dip → OOS negatif.
- RSI(2) dip dönüşü → BTC OOS +%18,57 (alfa +%40,39), ETH +%15,77 (alfa +%31,27).
- Kâğıt motor `ui/rsi2_rev.py` ile bu sinyali kullanır; her pozisyonun tezi ve
  geçersizleştirme koşulu `users/position_thesis.jsonl`'e yazılır.
- Tüm raporlar `verdict=ONERI`, `live_allowed=false`; config otomatik değişmez.

## 5) Gerçek çalışan sistem

- 5 süreç: `ui.olasilik_motor`, `ui.tr_runner`, `ui.watchdog_runner`,
  `ui.autonomous`, `ui.autonomous_scheduler` — `users/otonom_kontrol.json`'de PID ve başlangıç zamanıyla.
- 3 dinleyen port: 8501 Streamlit, 8010 mobil backend, 8787 webhook.
- Telegram canlı akış 15 sn'de bir tazelenir; bot yalnızca izinli sohbette (`/islem /ozet /kar /pozisyon /btc /eth`).
- WebSocket fiyat akışı + REST yedek + Bybit çapraz fiyat doğrulaması (sapma ~%0,07).
- 49 Streamlit sayfası (kayıtlı), 46+ gerçek veri kullanan modül, 113+ backend route.
- EXE 161,6 MB, APK 53,2 MB, denetim paketi 217 dosya / 0 bozuk SHA.

## 6) Açıkça "gerçek" olmayanlar (şeffaflık)

- **Kâğıt pozisyonlar:** gerçek fiyatla hesaplanır ama gerçek emir değildir;
  arayüzde ve defterde `paper_only=True` olarak işaretlidir.
- **Öneriler/hyperopt/strateji taraması:** karar değil, öneridir; otomatik uygulanmaz.
- **Asistan yorumları:** gözlem ve kanıt üretir, yatırım tavsiyesi değildir.
- Geçmiş kâğıt defterindeki −%313,18 kısmen bozuk fiyat kaydıdır; append-only
  olduğu için geriye dönük silinmedi, yeni turlarda veri sağlığı kontrolü var.

## 7) Test kanıtı

- Tam paket: **2008 passed, 6 skipped, 0 failed** (yeni emir provası + pozisyon tezi + paket düzeltmeleriyle).
- Sağlık: **35 OK · 2 UYARI · 0 HATA** (emir provası + otonom kontrol dahil).
- Yeni modüller: `ui/order_rehearsal.py`, `ui/position_thesis.py`,
  `app_pages/emir_provasi.py`, testler: `test_order_rehearsal.py`,
  `test_position_thesis.py`.

## 8) Sonuç cümlesi

Bu uygulama gerçek borsa hesabını okur, gerçek fiyat ve filtrelerle emir
gövdesi kurar, gerçek kanıt üretir, gerçek süreçlerle izlenir ve gerçek
testlerle doğrulanır. **Gerçek emir göndermemesi bir eksiklik değil; kanıt
eşiği geçilene kadar bilinçli bir güvenlik kararıdır.**

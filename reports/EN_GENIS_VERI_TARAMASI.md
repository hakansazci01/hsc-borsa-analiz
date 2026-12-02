# EN GENİŞ VERİYLE STRATEJİ TARAMASI

Dört sinyal ailesi (trend, geri dönüş, kırılım, momentum) × üç maliyet çarpanı × taker/maker; BTC/ETH/BNB hem borsapy 2000 barlık hem sayfalı public 4000 barlık 1h+4h serileri. Walk-forward + DSR/PBO uygulandı. Gerçek emir YOK.

- Toplam aday: 240
- Eşikleri geçen: 0
- Eşik: net > 0, işlem ≥ 30, DSR ≥ 0,95, PBO < 0,1

## En iyi 10 aday (komisyon sonrası net)

| Varlık | Aralık | Aile | Mod | λ | Net % | İşlem | DSR | PBO |
|---|---|---|---|---|---|---|---|---|
| BTCUSDT_TRY | 1h | trend | taker | 3.0 | 2.330 | 16 | 0.535 | 0.571 |
| BNBUSDT_TRY | 1h | trend | maker | 3.0 | 0.682 | 28 | 0.484 | 0.229 |
| BTCUSDT_TRY | 1h | trend | maker | 3.0 | -0.427 | 22 | 0.473 | 0.543 |
| BNBUSDT_TRY | 1h | trend | taker | 3.0 | -1.895 | 20 | 0.604 | 0.157 |
| BTC_TRY | 1h | trend | taker | 3.0 | -4.750 | 8 | 0.285 | 0.429 |
| BTC_TRY | 1h | trend | maker | 3.0 | -6.693 | 12 | 0.34 | 0.429 |
| ETH_TRY | 1h | trend | maker | 3.0 | -10.669 | 22 | 0.556 | 0.229 |
| ETHUSDT_TRY | 1h | trend | maker | 3.0 | -12.069 | 44 | 0.259 | 0.557 |
| BTCUSDT_TRY | 1h | trend | taker | 2.0 | -12.422 | 34 | 0.238 | 0.371 |
| ETH_TRY | 1h | trend | taker | 2.0 | -14.056 | 27 | 0.417 | 0.143 |

**Yorum:** 240 adayın ikisi pozitif net gösterdi (BTCUSDT_TRY 1h trend taker +%2,33; BNBUSDT_TRY 1h trend maker +%0,68), ancak DSR 0,48–0,54 ve PBO 0,23–0,57 ile istatistiksel eşiklerin altında kaldı. Yani bu pozitif net şans/aşırı uyum olabilir; gerçek bir kenar kanıtı değildir. Diğer 238 aday komisyon sonrası negatifti.

Karar: **NO-GO** — gerçek emir kapalı, `live_allowed=false`.


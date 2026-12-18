# Otonom Strateji Araştırma Turu 2 — BIST 4h Kapanış→13:00 Adayını Çürütme ve Gerçekçilik Ölçümü (2026-12-18)

- **Tur 1 referansı:** Aday `docs/STRATEJI_ARASTIRMA_2026_12_17.md` (§4); tur 1 tek eşiği geçen adaydı. Bu tur onu ilan etmek için değil, çürütmek ve gerçekçiliğini ölçmek için yapıldı.

- **Kural (aynı):** BIST 10 sembol (THYAO, GARAN, AKBNK, ASELS, SISE, EREGL, TUPRS, KCHOL, SAHOL, BIMAS); 17:00 kapanış barından (günlük kapanış 18:00) giriş, ertesi gün 09:00 barı kapanışından (13:00) çıkış.

- **Yöntem ve N:** 12 fold walk-forward (purge 30, embargo 3, burn-in 250); DSR/PBO eşiği değişmedi: DSR>=0.95 ve PBO<=0.10. Tur 1 N=194; bu turda 60 yeni deneme (16 komşu grid×2 ücret + 5 gün×2 + 1 kısa yön×2 + 1 bar türü×2 + 1 yfinance×2 + 2 dönem×2 + 1 en iyi-2-hariç×2 + 3 yeni aday×2) eklendi → **N=254**. Tüm DSR değerleri N=254 ile hesaplandı (`scripts/strateji_arastirma_2026_12_18.py:124`; `results/strateji_arastirma_2026_12_18.json:2`).

- **Veri:** BIST 4h borsapy/TradingView 10 sembol 5199 bar (2020-01-02→2026-12-17); BIST 1h 7378 bar (2024-01-02→2026-12-17); yfinance 1h 6365 bar (2024-01-18→2026-12-17); Binance 1d tur 1 dosyaları. Hepsi gerçek, yerel CSV; sanal/uydurma veri yok. Kaynak: `results/strateji_arastirma_2026_12_18.json` satır 14 ve `scripts/strateji_arastirma_2026_12_18.py:40-53`.

- **Kısıtlar:** push/AWS/Azure yok, canlı emir yok, parametre yayını yok, `allow_real_orders` false, KILL_SWITCH/HALT oluşturulmadı; sırlar rapor/commit dışı.


## 1. Komşu kurallar ve seçim etkisi

- **Giriş/çıkış saati gridi:** BIST 1h verisi (7378 bar, burn-in 250, 2024-02-06→2026-12-17; 10 sembol) ile giriş saatleri 15/16/17/18 (bar damgası) × çıkış saatleri 10/12/14/17 (ertesi işlem günü bar damgası) = 16 kombinasyon. 18:00 barı kapanış seansıdır ve 17:00 kapanışıyla aynı fiyattır (tekrar). **19:00 için veri yok** (BIST 18:00'de kapanır; 1h/4h dosyalarında 19:00 barı yok). Kaynak: `results/strateji_arastirma_2026_12_18.json` satır 597; betik `scripts/strateji_arastirma_2026_12_18.py:83-121,156-199`.


| Giriş→Çıkış | Maker işlem | Maker ort. | Maker t | Maker DSR (N=254) | Maker pozitif | Taker ort. | Taker pozitif | Kaynak |
|---|---|---|---|---|---|---|---|---|
| 15:00→10:00 | 7085 | 0,0088 | 0,42 | 0,0077 | evet | -0,0412 | hayır | `results/strateji_arastirma_2026_12_18.json`:38 |
| 15:00→12:00 | 7085 | 0,0303 | 1,26 | 0,0564 | evet | -0,0197 | hayır | `results/strateji_arastirma_2026_12_18.json`:48 |
| 15:00→14:00 | 7085 | 0,0115 | 0,44 | 0,0081 | evet | -0,0385 | hayır | `results/strateji_arastirma_2026_12_18.json`:58 |
| 15:00→17:00 | 7085 | -0,0941 | -3,11 | 0,0000 | hayır | -0,1441 | hayır | `results/strateji_arastirma_2026_12_18.json`:68 |
| 16:00→10:00 | 7085 | 0,0293 | 1,49 | 0,0875 | evet | -0,0207 | hayır | `results/strateji_arastirma_2026_12_18.json`:78 |
| 16:00→12:00 | 7085 | 0,0508 | 2,21 | 0,2639 | evet | 0,0008 | evet | `results/strateji_arastirma_2026_12_18.json`:88 |
| 16:00→14:00 | 7085 | 0,0319 | 1,27 | 0,0578 | evet | -0,0181 | hayır | `results/strateji_arastirma_2026_12_18.json`:98 |
| 16:00→17:00 | 7085 | -0,0735 | -2,49 | 0,0000 | hayır | -0,1235 | hayır | `results/strateji_arastirma_2026_12_18.json`:108 |
| 17:00→10:00 | 7085 | 0,0930 | 5,32 | 0,9930 | evet | 0,0430 | evet | `results/strateji_arastirma_2026_12_18.json`:118 |
| 17:00→12:00 | 7085 | 0,1144 | 5,45 | 0,9957 | evet | 0,0644 | evet | `results/strateji_arastirma_2026_12_18.json`:128 |
| 17:00→14:00 | 7085 | 0,0954 | 4,11 | 0,8987 | evet | 0,0454 | evet | `results/strateji_arastirma_2026_12_18.json`:138 |
| 17:00→17:00 | 7085 | -0,0099 | -0,35 | 0,0007 | hayır | -0,0599 | hayır | `results/strateji_arastirma_2026_12_18.json`:148 |
| 18:00→10:00 | 7085 | 0,0978 | 5,65 | 0,9974 | evet | 0,0478 | evet | `results/strateji_arastirma_2026_12_18.json`:158 |
| 18:00→12:00 | 7085 | 0,1192 | 5,71 | 0,9981 | evet | 0,0692 | evet | `results/strateji_arastirma_2026_12_18.json`:168 |
| 18:00→14:00 | 7085 | 0,1002 | 4,34 | 0,9339 | evet | 0,0502 | evet | `results/strateji_arastirma_2026_12_18.json`:178 |
| 18:00→17:00 | 7085 | -0,0053 | -0,19 | 0,0012 | hayır | -0,0553 | hayır | `results/strateji_arastirma_2026_12_18.json`:188 |

- **Pozitif sayısı:** maker 16 komşunun **12'si** pozitif, 4'ü negatif; taker **7'si** pozitif, 9'u negatif. Maker'daki 4 negatif satırın tamamı 17:00 çıkıştır (günlük kapanışa kadar tutma); taker'da ayrıca 15:00 girişli 10/12/14 çıkışları da negatiftir. En iyi komşu 18→12 (taban kural ile aynı) maker ort. 0,1192, t=5,71; bunun 1h örneklemindeki DSR'si 0,9981. Kaynak: `results/strateji_arastirma_2026_12_18.json` satır 362, 168.

- **Seçim etkisi:** 16 grid kombinasyonu + tüm diğer denemelerle N=254 çoklu test düzeltmesi uygulandı; gridde DSR>=0.95'i tek başına geçen maker satırı 4/16'dır (17→10/12, 18→10/12) ve hepsi taban 17/18→12 komşusudur. Yine de taker 0.15'te grid ortalamaları düşer ve 7/16 pozitif kalır. Kaynak: `results/strateji_arastirma_2026_12_18.json` satır {jl('grid', after='komsular')}.


| Gün (giriş günü) | Maker işlem | Maker ort. | Maker t | Maker DSR | Maker poz. | Taker ort. | Taker DSR | Kaynak |
|---|---|---|---|---|---|---|---|---|
| Pazartesi | 3309 | 0,1489 | 4,87 | 0,9784 | evet | 0,0989 | 0,6514 | `results/strateji_arastirma_2026_12_18.json`:403 |
| Salı | 3289 | 0,0989 | 3,19 | 0,6363 | evet | 0,0489 | 0,1012 | `results/strateji_arastirma_2026_12_18.json`:403 |
| Çarşamba | 3289 | 0,4161 | 15,10 | 1,0000 | evet | 0,3661 | 1,0000 | `results/strateji_arastirma_2026_12_18.json`:403 |
| Perşembe | 3280 | 0,0438 | 1,49 | 0,0876 | evet | -0,0062 | 0,0011 | `results/strateji_arastirma_2026_12_18.json`:403 |
| Cuma | 3258 | 0,3583 | 9,82 | 1,0000 | evet | 0,3083 | 1,0000 | `results/strateji_arastirma_2026_12_18.json`:403 |

- Gün bazında maker'da 5/5 pozitif; ancak Çarşamba +0,044 (t=1,49) zayıf, taker'da Perşembe -0,006 (negatif). En güçlü Çarşamba +0,416 ve Cuma +0,358. Kaynak: `results/strateji_arastirma_2026_12_18.json` satır 403.

- **Yön:** long maker ort. 0,2129 (t=15,25, DSR 1,0000); short (ters yön) maker ort. -0,4129 (t=-29,57). Etki tek yönlü (long) ve fiyat artışına bağlı; short çürütülüyor. Kaynak: `results/strateji_arastirma_2026_12_18.json` satır 509.

- **Bar türü (aynı kaynak):** 4h (2024-02-06 sonrası) maker ort. 0,1216; 1h geri kurulumu (17:00 kapanış→ertesi 12:00 bar kapanışı=13:00) maker ort. 0,1144; fark **-0,00716 puan**; işlem sayısı ikisinde de 7085. 4h verisi 1h ile tutarlı. Kaynak: `results/strateji_arastirma_2026_12_18.json` satır 551, 571.


## 2. Maliyet ve gerçekçi icra

- **Başabaş maliyet:** Ham (maliyet öncesi) ort. **0,31294 puan/işlem**; bu, tek işlem toplam maliyetinin başabaş noktasıdır (kabaca %0,31). 16.425 işlem (4h, burn-in 250 sonrası). Kaynak: `results/strateji_arastirma_2026_12_18.json` satır 603, 604.


| Tek işlem maliyeti (puan) | İşlem | Net ort. | Toplam | t | DSR (N=254) | Kaynak |
|---|---|---|---|---|---|---|
| 0,10 | 16425 | 0,2129 | 3.497,48 | 15,25 | 1,0000 | `results/strateji_arastirma_2026_12_18.json`:606 |
| 0,15 | 16425 | 0,1629 | 2.676,23 | 11,67 | 1,0000 | `results/strateji_arastirma_2026_12_18.json`:606 |
| 0,20 | 16425 | 0,1129 | 1.854,98 | 8,09 | 1,0000 | `results/strateji_arastirma_2026_12_18.json`:606 |
| 0,22 | 16425 | 0,0929 | 1.526,48 | 6,65 | 0,9999 | `results/strateji_arastirma_2026_12_18.json`:606 |
| 0,24 | 16425 | 0,0729 | 1.197,98 | 5,22 | 0,9915 | `results/strateji_arastirma_2026_12_18.json`:606 |
| 0,26 | 16425 | 0,0529 | 869,48 | 3,79 | 0,8290 | `results/strateji_arastirma_2026_12_18.json`:606 |
| 0,28 | 16425 | 0,0329 | 540,98 | 2,36 | 0,3136 | `results/strateji_arastirma_2026_12_18.json`:606 |
| 0,30 | 16425 | 0,0129 | 212,48 | 0,93 | 0,0275 | `results/strateji_arastirma_2026_12_18.json`:606 |
| 0,32 | 16425 | -0,0071 | -116,02 | -0,51 | 0,0004 | `results/strateji_arastirma_2026_12_18.json`:606 |
| 0,35 | 16425 | -0,0371 | -608,77 | -2,65 | 0,0000 | `results/strateji_arastirma_2026_12_18.json`:606 |
| 0,40 | 16425 | -0,0871 | -1.430,02 | -6,23 | 0,0000 | `results/strateji_arastirma_2026_12_18.json`:606 |
| 0,60 | 16425 | -0,2871 | -4.715,02 | -20,55 | 0,0000 | `results/strateji_arastirma_2026_12_18.json`:606 |

- Maliyet 0,20 puanda ort. +0,1129 (tam örneklem); 0,30'da +0,0129 (t=0,93); **0,32'de -0,0071** → başabaş ~0,313 puan. 0,20-0,40 aralığında sonuç hızla sıfıra/negatife geçiyor. Kaynak: `results/strateji_arastirma_2026_12_18.json` satır 606.

- **Taker 0,15 12 fold seçimli OOS:** 5690 işlem, ort. **0,1360**, toplam 773,98, DSR **0,9986**, PBO 0,0000 → geçti (tam örneklem ort. 0,1629, DSR 1,0000). Kaynak: `results/strateji_arastirma_2026_12_18.json` satır 716.

- **Taker 0,20 12 fold seçimli OOS:** 5690 işlem, ort. **0,0860**, toplam 489,48, DSR **0,7991**, PBO 0,0000 → geçmedi (tam örneklem ort. 0,1129, DSR 1,0000). Kaynak: `results/strateji_arastirma_2026_12_18.json` satır 784.

- **Kritik bulgu:** Taker 0,20'de 12 fold OOS DSR 0,7991 < 0,95; eşik geçmiyor. Tur 1'deki 'geçti' sonucu maker 0,10 / taker 0,15 düşük maliyet varsayımına bağlıdır.


| Slipaj (maker 0,10 + slipaj) | İşlem | Net ort. | t | DSR (N=254) |
|---|---|---|---|---|
| 0,00 | 16425 | 0,2129 | 15,25 | 1,0000 |
| 0,05 | 16425 | 0,1629 | 11,67 | 1,0000 |
| 0,10 | 16425 | 0,1129 | 8,09 | 1,0000 |
| 0,15 | 16425 | 0,0629 | 4,51 | 0,9525 |
| 0,20 | 16425 | 0,0129 | 0,93 | 0,0275 |

- 0,15 puan slipajda DSR 0,9525 (sınırda); 0,20 puanda DSR 0,0275. Kaynak: `results/strateji_arastirma_2026_12_18.json` satır 852.


| Kısmi/eksik dolum senaryosu | İşlem | Net ort. | Toplam | t | DSR |
|---|---|---|---|---|---|
| 1,00 (her k. sinyal) | 16425 | 0,2129 | 3.497,48 | 15,25 | 1,0000 |
| 0,75 (her k. sinyal) | 12325 | 0,1988 | 2.450,46 | 12,26 | 1,0000 |
| 0,50 (her k. sinyal) | 8216 | 0,2150 | 1.766,44 | 11,00 | 1,0000 |
| 0,25 (her k. sinyal) | 4109 | 0,1440 | 591,81 | 5,49 | 0,9962 |

- Bu tablo gerçek dolum olasılığı değildir; deterministik seyreltme stresidir. **Maker dolum olasılığı/kuyruk/parti dolumu için veri yok:** kline OHLCV'de emir defteri, kuyruk ve açılış seansı denge bilgisi yoktur (`results/strateji_arastirma_2026_12_18.json:605`). %25 dolumda bile ortalama benzer kalıyor; toplam puan dolum oranıyla düşer. Kaynak: `results/strateji_arastirma_2026_12_18.json` satır 899.

- **Açılış boşluğu / sabah ayrıştırması (gerçek 1h verisi, 2024+, 7335 eşleşen işlem):** kapanış→ertesi açılış (09:00) ort. **0,1862 puan** (std 0,9457, pozitif %62,47, p05 -0,9704, p95 1,3601); açılış→13:00 sabah ort. 0,0453 (pozitif %47,36); toplam 0,2315; maker 0,10 net 0,1315. Kaynak: `results/strateji_arastirma_2026_12_18.json` satır 937.

- Yani avantajın büyük kısmı **gecelik açılış boşluğundan** geliyor; gündüz 09:00-13:00 dilimi tek başına zayıf (ort. +0,045, işlemlerin %47'si pozitif). 13:00 çıkışı bir auction değil, normal seans kapanışıdır; 1h verisinde 12:00 barı kapanışıyla eşleşir. Giriş 18:00 kapanış seansı fiyatıdır. Kapanış/açılış seansı gerçekleşme ve kayma riski fiyat verisinden ölçülemez (veri yok); kapanış fiyatından işlem varsayımı gerçekçilik riskidir.


## 3. Hayatta kalma yanlılığı ve sembol kırılganlığı

- **Delist/endeksten çıkmış hisse verisi: veri yok.** Denenen semboller BMEKS, ASYAB, KILER. borsapy `companies()` yalnız güncel KAP listesini döndürüyor (804 kayıt; üçü listede yok); TradingView üçünde de `invalid symbol`; yfinance üçünde de 0 bar. Bu kaynaklarda delist geçmişi bulunmuyor; havuz genişletilemedi ve 10 mevcut büyük hisse hayatta kalma yanlılığını taşıyor. Kaynak: `results/strateji_arastirma_2026_12_18.json` satır 1544, 2291; `borsapy/market.py:8-27` (KAP güncel liste), `borsapy/_providers/tradingview.py:370-400` (sembol çözümü), `yfinance/scrapers/history.py:242` (geçmiş).


| Sembol | Tam işlem | Tam maker ort. | Tam t | Tam DSR | OOS12 işlem | OOS12 maker ort. | OOS12 DSR | Kaynak |
|---|---|---|---|---|---|---|---|---|
| THYAO | 1643 | 0,2828 | 6,79 | 1,0000 | 573 | 0,2665 | 0,8638 | `results/strateji_arastirma_2026_12_18.json`:974 |
| GARAN | 1643 | 0,2565 | 5,23 | 0,9922 | 573 | 0,1653 | 0,2104 | `results/strateji_arastirma_2026_12_18.json`:994 |
| AKBNK | 1642 | 0,1995 | 4,03 | 0,8817 | 572 | 0,1347 | 0,0991 | `results/strateji_arastirma_2026_12_18.json`:1014 |
| ASELS | 1643 | 0,3481 | 7,52 | 1,0000 | 573 | 0,3444 | 0,9732 | `results/strateji_arastirma_2026_12_18.json`:1034 |
| SISE | 1640 | 0,2237 | 5,41 | 0,9953 | 573 | 0,2236 | 0,6685 | `results/strateji_arastirma_2026_12_18.json`:1054 |
| EREGL | 1643 | 0,2111 | 4,86 | 0,9770 | 573 | 0,1976 | 0,4495 | `results/strateji_arastirma_2026_12_18.json`:1074 |
| TUPRS | 1643 | 0,2487 | 5,66 | 0,9974 | 573 | 0,2168 | 0,6024 | `results/strateji_arastirma_2026_12_18.json`:1094 |
| KCHOL | 1643 | 0,1591 | 3,85 | 0,8408 | 573 | 0,1239 | 0,1225 | `results/strateji_arastirma_2026_12_18.json`:1114 |
| SAHOL | 1642 | 0,0690 | 1,65 | 0,1150 | 572 | 0,0395 | 0,0101 | `results/strateji_arastirma_2026_12_18.json`:1134 |
| BIMAS | 1643 | 0,1308 | 3,13 | 0,6122 | 573 | 0,0766 | 0,0377 | `results/strateji_arastirma_2026_12_18.json`:1154 |

- Tam örneklemde 10/10 sembol pozitif; ama 12 fold OOS'ta yalnız **ASELS** DSR>=0,95 (0,9732); THYAO 0,8638, diğer 8 sembol <0,7. En zayıf SAHOL tam ort. 0,0690 (t=1,65, DSR 0,1150); ASELS tek başına çok güçlü (ort. 0,3481, t=7,524). Kaynak: `results/strateji_arastirma_2026_12_18.json` satır 972.

- **En iyi 2 sembol (ASELS, THYAO) çıkarılınca kalan 8 sembol:** sabit H17 maker 13.139 işlem ort. **0,1873** (t=11,99, DSR 1,0000); seçimli 12 fold OOS 4.552 işlem ort. **0,1532**, DSR **0,9985**, PBO 0,0000 → maker geçti. Aynı OOS'ta taker 0,15 ort. **0,1032**, DSR **0,8582**, PBO 0,0000 → taker geçmedi. Yani havuz tek/az sembole bağımlı değil (maker), ancak taker maliyetle eşiği kaybediyor. Kaynak: `results/strateji_arastirma_2026_12_18.json` satır 1378.

- Delist verisi olmadığı için gerçek hayatta kalma düzeltmesi yapılamadı; 10 sembolün tamamı bugün işlem gören büyük şirketlerdir. Bu, sonucun yukarı yönlü yanlı olabileceği anlamına gelir (ölçülemedi).


## 4. Zaman dilimi dayanıklılığı


| Dönem | Bar/sembol | Maker OOS işlem | Maker ort. | Maker DSR | Maker PBO | Maker sonuç | Taker ort. | Taker DSR | Taker sonuç | Kaynak |
|---|---|---|---|---|---|---|---|---|---|---|
| 2020_2024 | 3730 | 4060 | 0,2041 | 1,0000 | 0,0000 | geçti | 0,1541 | 0,9979 | geçti | `results/strateji_arastirma_2026_12_18.json`:1548 |
| 2025_2026 | 1466 | 1560 | -0,0118 | 0,0009 | 0,0000 | geçmedi | -0,0618 | 0,0000 | geçmedi | `results/strateji_arastirma_2026_12_18.json`:1678 |

- **2020-2024:** maker seçimli OOS 4060 işlem ort. +0,2041, DSR ~1,0, PBO 0 → geçti; taker 0,15 ort. +0,1541, DSR 0,9979 → geçti. Sabit H17 maker OOS ort. +0,2494 (t=9,09, DSR ~1,0). Kaynak: `results/strateji_arastirma_2026_12_18.json` satır 1548.

- **2025-2026:** maker seçimli OOS 1560 işlem ort. **-0,0118** (negatif), DSR **0,0009**, PBO 0 → **geçmedi**; taker ort. -0,0618, DSR 0,0000 → geçmedi. Sabit H17 maker OOS ort. +0,1248, t=2,81, DSR **0,4845** → yine geçmedi; taker sabit H17 DSR 0,1193. Yani 2025-2026'da etki zayıflamış, seçimli OOS'ta negatife dönmüştür. Kaynak: `results/strateji_arastirma_2026_12_18.json` satır 1678, 1591.


| Yıl | Maker işlem | Maker ort. | Maker t | Maker DSR | Taker ort. | Taker DSR | Kaynak |
|---|---|---|---|---|---|---|---|
| 2020 | 1670 | 0,2071 | 5,99 | 0,9994 | 0,1571 | 0,9593 | `results/strateji_arastirma_2026_12_18.json`:1811 |
| 2021 | 2460 | 0,1792 | 5,22 | 0,9884 | 0,1292 | 0,8137 | `results/strateji_arastirma_2026_12_18.json`:1811 |
| 2022 | 2500 | 0,4702 | 12,04 | 1,0000 | 0,4202 | 1,0000 | `results/strateji_arastirma_2026_12_18.json`:1811 |
| 2023 | 2460 | 0,2326 | 5,67 | 0,9978 | 0,1826 | 0,9476 | `results/strateji_arastirma_2026_12_18.json`:1811 |
| 2024 | 2480 | 0,2326 | 7,36 | 1,0000 | 0,1825 | 0,9987 | `results/strateji_arastirma_2026_12_18.json`:1811 |
| 2025 | 2485 | 0,0951 | 2,65 | 0,4220 | 0,0451 | 0,0559 | `results/strateji_arastirma_2026_12_18.json`:1811 |
| 2026 | 2370 | 0,0632 | 1,67 | 0,1187 | 0,0132 | 0,0063 | `results/strateji_arastirma_2026_12_18.json`:1811 |

- Yıllık maker ortalaması 2022'de 0,470 ile zirve, 2025'te 0,095 (t=2,65, DSR 0,422), 2026'da 0,063 (t=1,67, DSR 0,119) → son iki yılda tek başına DSR eşiğinin altında. Kaynak: `results/strateji_arastirma_2026_12_18.json` satır 1811.


## 5. Fiyat kaynağı ve bar türü çapraz doğrulama

- **Bar türü (borsapy 4h vs 1h geri kurulum, aynı 2024+ dönem):** maker 4h ort. 0,1216 (DSR 0,9989) vs 1h ort. 0,1144 (DSR 0,9957); fark **-0,00716 puan**; taker 4h DSR 0,7307 vs 1h 0,5892. 7085 işlem eşleşiyor; 4h sonucu 1h ile doğrulanıyor. Kaynak: `results/strateji_arastirma_2026_12_18.json` satır 1945.

- **İkinci gerçek kaynak (yfinance 1h, 2024-03-01→2026-12-16):** havuz 6980 işlem, ham ort. 0,1962, maker 0,10 net **+0,0962** (t=4,36, DSR 0,9371); taker 0,15 net +0,0462, DSR **0,2264**. Aynı dönem borsapy 4h havuzu 6905 işlem ham ort. 0,2164, maker net +0,1164, DSR 0,9965; taker net +0,0664, DSR 0,6203. Kaynak: `results/strateji_arastirma_2026_12_18.json` satır 1991.

- **Kaynaklar arası fark:** eşleşen 6905 işlemde ort. fark **-0,02018 puan** (yfinance daha düşük), işlem bazında korelasyon **0,9581**. Yani fark küçük ve yön aynı; yfinance verisi de pozitifliği doğruluyor, ancak seviye borsapy'den ~0,02 puan düşük ve taker DSR'si 0,226 (eşiğin çok altında). Kaynak: `results/strateji_arastirma_2026_12_18.json` satır 1966, 2069.


| Sembol | YF işlem | YF ham ort. | 4h ham ort. | Fark (YF-4h) | Kaynak |
|---|---|---|---|---|---|
| THYAO | 698 | 0,2152 | 0,2430 | -0,0278 | `results/strateji_arastirma_2026_12_18.json`:1996 |
| GARAN | 698 | 0,2518 | 0,2603 | -0,0085 | `results/strateji_arastirma_2026_12_18.json`:2001 |
| AKBNK | 698 | 0,1890 | 0,1974 | -0,0084 | `results/strateji_arastirma_2026_12_18.json`:2006 |
| ASELS | 698 | 0,3783 | 0,4005 | -0,0222 | `results/strateji_arastirma_2026_12_18.json`:2011 |
| SISE | 698 | 0,1742 | 0,1703 | 0,0039 | `results/strateji_arastirma_2026_12_18.json`:2016 |
| EREGL | 698 | 0,1942 | 0,2309 | -0,0367 | `results/strateji_arastirma_2026_12_18.json`:2021 |
| TUPRS | 698 | 0,1909 | 0,1818 | 0,0091 | `results/strateji_arastirma_2026_12_18.json`:2026 |
| KCHOL | 698 | 0,1421 | 0,1708 | -0,0287 | `results/strateji_arastirma_2026_12_18.json`:2031 |
| SAHOL | 698 | 0,0413 | 0,0627 | -0,0214 | `results/strateji_arastirma_2026_12_18.json`:2036 |
| BIMAS | 698 | 0,1849 | 0,2456 | -0,0606 | `results/strateji_arastirma_2026_12_18.json`:2041 |

- 10/10 sembolde yfinance ham ortalaması pozitif; en düşük SAHOL +0,0413, en yüksek ASELS +0,3783. Kaynak: `results/strateji_arastirma_2026_12_18.json` satır 1995.


## 6. Yeni adaylar ve toplam N

- Önceden tanımlı iki fikir ailesi aynı 12 fold disipliniyle denendi. Toplam deneme sayısına 3 yeni konfigürasyon × 2 ücret = 6 eklendi; N=254 zaten bunu içerir (`scripts/strateji_arastirma_2026_12_18.py:124`). Kaynak: `results/strateji_arastirma_2026_12_18.json` satır {jl('yeni_adaylar')}.


| Aday ailesi | Ücret | Seçimli OOS işlem | Net ort. | DSR | PBO | Seçilen konfigürasyonlar | Sonuç | Kaynak |
|---|---|---|---|---|---|---|---|---|
| BIST_4h_filtre (H17, H17_SMA200, H17_HACIM) | maker | 3725 | 0,21 | 1,0000 | 0,6667 | H17, H17_HACIM, H17_SMA200 | geçmedi (PBO>0,10) | `results/strateji_arastirma_2026_12_18.json`:2153 |
| BIST_4h_filtre (H17, H17_SMA200, H17_HACIM) | taker | 3725 | 0,16 | 0,9979 | 0,6667 | H17, H17_HACIM, H17_SMA200 | geçmedi (PBO>0,10) | `results/strateji_arastirma_2026_12_18.json`:2153 |
| Binance_1d_F1_filtre (F1_kirilim_L20_H5, F1_kirilim_L20_H10, F1_kirilim_L55_H5, F1_kirilim_L55_H10, F1_L20_H10_SMA200) | maker | 450 | 5,37 | 1,0000 | 0,2738 | F1_L20_H10_SMA200, F1_kirilim_L20_H10, F1_kirilim_L20_H5, F1_kirilim_L55_H10, F1_kirilim_L55_H5 | geçmedi (PBO>0,10) | `results/strateji_arastirma_2026_12_18.json`:2209 |
| Binance_1d_F1_filtre (F1_kirilim_L20_H5, F1_kirilim_L20_H10, F1_kirilim_L55_H5, F1_kirilim_L55_H10, F1_L20_H10_SMA200) | taker | 450 | 5,32 | 1,0000 | 0,2738 | F1_L20_H10_SMA200, F1_kirilim_L20_H10, F1_kirilim_L20_H5, F1_kirilim_L55_H10, F1_kirilim_L55_H5 | geçmedi (PBO>0,10) | `results/strateji_arastirma_2026_12_18.json`:2209 |
- **BIST 4h filtre ailesi:** taban H17, SMA200 üstü filtresi ve 17:00 hacmi önceki 20 gün ortalamasının üstü filtresi; 12 foldda seçim sürekli değişiyor (SMA200/HACIM/H17 karışık). OOS net ort. +0,2148 (maker) güçlü görünse de PBO **0,667 > 0,10** → geçmedi. Yeni aday değil, mevcut adayın sağlamlaştırma denemesi; PBO seçim kırılganlığını gösteriyor. Kaynak: `results/strateji_arastirma_2026_12_18.json` satır {jl('BIST_4h_filtre', after='yeni_adaylar')}.

- **Binance 1d F1 + SMA200 ailesi:** 5 konfigürasyon (L20/L55 × H5/H10 + SMA200); seçimli OOS 450 işlem, maker ort. +5,37 puan, DSR 1,0 ama PBO **0,274 > 0,10** → geçmedi; taker ort. +5,32, DSR 1,0, PBO 0,274. PBO eşiği geçilmediği için 'geçti' sayılmaz. Kaynak: `results/strateji_arastirma_2026_12_18.json` satır {jl('Binance_1d_F1_filtre', after='yeni_adaylar')}.

- Bu turda eşiği (DSR>=0.95 ve PBO<=0.10 birlikte) geçen yeni aday yoktur.


## 7. Nihai karar

| Kanıt | Sonuç | Kaynak |
|---|---|---|
| Taban maker 0,10, 12 fold seçimli OOS | 5690 işlem, +0,1860, DSR 1,0000, PBO 0,0000 → geçti | `results/strateji_arastirma_2026_12_18.json`:2320 |
| Taker 0,15, 12 fold seçimli OOS (tur 1) | +0,1360, DSR 0,9986, PBO 0,0000 → geçti | docs/STRATEJI_ARASTIRMA_2026_12_17.md; `results/strateji_arastirma_2026_12_18.json`:716 |
| Taker 0,20, 12 fold seçimli OOS | 5690 işlem, +0,0860, DSR **0,7991**, PBO 0,0000 → **geçmedi** | `results/strateji_arastirma_2026_12_18.json`:2377 |
| Başabaş maliyet | Ham ort. 0,31294 puan; 0,32'de net -0,0071 | `results/strateji_arastirma_2026_12_18.json`:604 |
| 2025-2026 OOS | Maker seçimli -0,0118, DSR 0,00085 → **geçmedi**; sabit H17 +0,1248, DSR 0,4845 → **geçmedi** | `results/strateji_arastirma_2026_12_18.json`:1678 |
| 2020-2024 OOS | Maker +0,2041, DSR ~1,0, PBO 0 → geçti | `results/strateji_arastirma_2026_12_18.json`:1548 |
| Sembol kırılganlığı | OOS'ta 10 sembolden yalnız ASELS DSR 0,9732; en iyi 2 hariç maker OOS DSR 0,9985 geçti, taker DSR 0,8582 geçmedi | `results/strateji_arastirma_2026_12_18.json`:972, 1378 |
| Komşu grid | Maker 12/16, taker 7/16 pozitif; 17:00 çıkış negatif; gün bazında Çarşamba zayıf, taker Perşembe negatif | `results/strateji_arastirma_2026_12_18.json`:35 |
| Çapraz kaynak | yfinance fark -0,0202 puan, korelasyon 0,9581; yfinance taker DSR 0,2264 | `results/strateji_arastirma_2026_12_18.json`:1944 |
| Dolum / delist verisi | Maker dolum olasılığı: veri yok (kline'da order book yok); delist: veri yok (3 sembolde 0 bar/invalid) | `results/strateji_arastirma_2026_12_18.json`:605, 1544 |

**Nihai karar: veri/gerçekçilik yetersiz, doğrulanamadı.**

- Gerekçe: Aday, yalnız maker 0,10 (ve taker 0,14-0,15) maliyet varsayımıyla 12 fold seçimli OOS'ta DSR>=0,95 ve PBO<=0,10 eşiğini geçiyor; taker 0,20'de DSR 0,7991'e düşüyor, başabaş maliyet 0,313 puan, 2025-2026 OOS negatif/zayıf, 10 sembolden OOS'ta yalnız ASELS eşiği geçiyor. Etki büyük ölçüde gecelik açılış boşluğundan geliyor; 13:00 çıkışı komşuları (10/12/14) da pozitif, 17:00 çıkış negatif. Maker dolum olasılığı ve delist geçmişi için gerçek veri yok; ikinci kaynak aynı yönü doğruluyor ama ~0,02 puan daha düşük. Bu nedenle 'geçti' ilan edilmez; 'geçmedi' de denmez çünkü düşük maliyetli maker varsayımında istatistiksel eşik geçiyor: sonuç **veri/gerçekçilik yetersiz, doğrulanamadı**.

- Yayın yok: parametre yayınlanmadı, `allow_real_orders` açılmadı, canlı emir yok, KILL_SWITCH/HALT oluşturulmadı.


### Bekleyen / veri yok işler

- Delist/endeksten çıkmış hisse geçmişi: mevcut kaynaklarda yok (BMEKS/ASYAB/KILER). Gerçek hayatta kalma düzeltmesi yapılamadı.

- Maker dolum olasılığı, kuyruk ve kısmi dolum: kline/OHLCV verisiyle ölçülemez (order book yok). Kısmi dolum tablosu yalnız senaryo stresidir.

- 13:00 çıkış ve 18:00 kapanış seansı gerçekleşme/slipajı: kapanış/açılış seansı emir defteri verisi yok; sonuç kesin doğrulanamadı.

- Canlı/kağıt (paper) doğrulama: kapsam dışı, yapılmadı.


### Testler

- `PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests/test_strateji_arastirma_tur2.py -q` → **8 passed**. Testler JSON tutarlılığı, eşik kararı, maliyet eğrisi, komşu sayımı, çapraz kaynak, dönem ve delist alanlarını doğrular (`tests/test_strateji_arastirma_tur2.py:1-101`).


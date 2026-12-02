# DÖNGÜ 2 — SONUÇ TABLOSU (sadece masraf sonrası NET)

Kurallar: brüt kâr yok · onay bekleme yok · aynı şey 3 deneme → yol değiştir ·
toplam 5 başarısızlık → dur · canlı işlem ASLA.

## Başlangıç referansı (Döngü 1 sonuçları — 5/5 red, döngü durmuştu)

| Denenen | İşlem | Masraf dahil NET | Neden durdu |
|---|---|---|---|
| Recenter açık (H2) | 59 (4h) | -0,046% | net ≤ 0 |
| Aralık %1,5→%3 (H3) | 19 (4h) | -1,262% | net ≤ 0 |
| Taker→maker dolum (H4) | 55 (4h) | -0,090% | net < 0 |
| ADX<20 rejim kapısı (H5) | 10 (4h) | +0,155% | işlem < 15 |
| ADX eşik 40 OOS (H6) | 3 (WF) | -1,696% | net ≤ 0, DSR 0,326 |

→ Döngü 1: **NO-GO**. Kullanıcı talimatıyla **Döngü 2** başlatıldı (sayaç sıfır).

## Döngü 2 turları

| Tur | Denenen (tek değişiklik) | İşlem | Masraf dahil NET | Neden durdu |
|---|---|---|---|---|
| 1 | ADX yerine ATR(14) 4h > %2 filtresi | 12 (4h) | **-0,071%** | net ≤ 0 ve işlem < 15 |
| 2 | Sabit %1,5 yerine dinamik `max(1,2, ATR×0,8)` = %1,66 | 43 (4h) | **-0,574%** | net ≤ 0 ve DSR 0,154 < 0,5 |
| 3 | Tur2 bazı + kademe başına %3 stop-loss (kademe tekrar açılmaz) | 40 (4h) | **-0,309%** | net ≤ 0 ve DSR 0,1 < 0,5 |
| 4 | Yeni aile: seans 10:00–22:00 İstanbul, Tur3 bazı | 31 (4h) | **-0,519%** | net ≤ 0 ve DSR 0,184 < 0,5 |
| 5 | Yeni aile: TP %1,5 → %3,0 (2:1), seans kapalı, Tur3 bazı | 30 (4h) | **-0,139%** | net ≤ 0 ve DSR 0,331 < 0,5 |

Referans (filtresiz, maker+recenter, %1,5): 54 işlem, net **-0,116%**.

## SONUÇ: 5/5 RED → PROTOKOL DURDU
`users/meta_loop_cycle2.json`: `stopped=True`, `live_allowed=False`, `next_action=STOP`.

Hiçbir turda **masraf sonrası net > 0** ve **DSR ≥ 0,5** birlikte sağlanmadı.
En iyi sonuç Tur 5 (-%0,139) bile negatifti. Dolayısıyla **NO-GO** kesinleşti;
canlı işlem açılmadı ve açılmayacak. Yeni bir döngü yalnızca açık kullanıcı
kararıyla sıfırlanabilir.

## Meta ile işbirliği notu
Her turda Meta **tek** değişiklik verdi; beklenen etki ve sayısal başarısızlık
koşulunu önceden tanımladı. OpenCode kodu yazdı, gerçek 500 bar 4h veride test
etti, tabloyu geri gönderdi. 3. turdan sonra Meta'nın kuralı gereği aile
değiştirildi (zaman → risk/ödül). 5. turda protokol kendi kendini durdurdu.

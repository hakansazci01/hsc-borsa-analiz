# META TUR 5-6 — REJİM FİLTRESİ VE PROTOKOL SONU — 24.11.2026

## Tur 5 — H5: ADX rejim kapısı
Meta önerisi: `regime_gate = ADX(14) < 20`; ADX ≥ 20 ise yeni grid emri yok,
geometri %1,5 + recenter + maker aynı. Beklenen: 4h net -0.0897 → >0.
Çürütme: 4h net ≤ 0 **veya işlem < 15** ise RED.

Ölçüm (gerçek BTC_TRY 500 bar, maker+fee):
```
15m gate20: 7 işlem  net -2.572%   (kötüleşti)
1h  gate20: 9 işlem  net -1.900%   (kötüleşti)
4h  gate20: 10 işlem net +0.155%   (POZİTİF ama <15 işlem -> RED)
```

## OpenCode'un Meta'ya geri bildirimi (Tur 6)
Aynı 4h veride eşik taraması yapıldı:
```
gate20: 10 / +0.155%   gate22: 15 / +0.305%
gate30: 25 / +0.092%   gate35: 29 / +0.261% (PF 1.33)
gate40: 31 / +0.329% (PF 1.45)   <- her iki eşik de geçiliyor
```
Meta bunu "in-sample şişme olabilir" diye değerlendirip H6'yı istedi.

## Tur 6 — H6: OOS doğrulama (SON TUR)
Meta: Gate 40, OOS 500 bar 4h'de net >0 ve PF >1.2 olmalı; WF OOS net ≤0
veya DSR <0.5 veya işlem <15 ise **RED ve protokol DURUR**.

### Doğrulama 1 — `research()` walk-forward (purged 30 / embargo 3, 4 fold)
```
OK True   EDGE False
FAILED: test NET beklenti > 0 değil, DSR >= 0.95 değil,
        PBO < 0.10 değil, işlem >= 30 değil
DSR 0.326 (hurdle 0.452, 9 deneme)  -> "Şansla uyumlu; strateji kanıtlanmadı"
TEST net -1.309%   TEST trades 4
```

### Doğrulama 2 — doğrudan %1,5 + gate40 kombinasyonu
```
fold1 train 0 / test 0
fold2 train 2 / test 0
fold3 train 2 / test 3  net -1.696%
fold4 train 0 / test 0
OOS_TRADES 3   OOS_NET -1.696%   PF 0.0
```

## KARAR: H6 RED → PROTOKOL DURDU (5/5 red)
`users/meta_loop_state.json`: `stopped=True`, `live_allowed=False`.

**Sonuç:** ADX rejim filtresi örnek içinde 4h neti pozitife çevirdi, ama
walk-forward'da 3 işleme düştü ve net -%1,70 oldu. Yani bu bir EDGE DEĞİL,
örnek içi gürültüdür. Sistem doğru şekilde **NO-GO** kaldı; canlı mod asla
açılmadı. Süreç: Meta önerdi → OpenCode ölçtü → yanlış iddia çürütüldü →
protokol kendi kendini durdurdu. Bu, sahte kâr iddiasına karşı kurulan
mekanizmanın çalıştığının kanıtıdır.

## Kalıcı yetenekler (edge onayı OLmadan, ölçüm aracı olarak)
- `simulate_grid(recenter=True)` — band dışında merkez yenileme, gap/kademe sabit
- `simulate_grid(execution="maker")` — post-only dolummodeli, kuyrukta dolmama,
  maker komisyonu, dolum oranı metriği
- `adx_series()` + `regime_gate` — rejim kapısı
- `research(...execution, regime_gate, recenter)` — hepsini WF/DSR/PBO'ya sokar
- `ui/meta_loop.py` — 5 maddelik protokolün durum makinesi (5 redde durur)
- `app_pages/meta_isbirligi.py` — tüm kaydı gösteren salt-okunur panel

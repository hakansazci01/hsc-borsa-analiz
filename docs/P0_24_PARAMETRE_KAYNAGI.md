# P0-24 — OPTİMİZASYON ÇIKTISI → CANLI KARAR (envanter + bağlantı)

Dal `p0-edge-gate`, commit YOK. Taban: 531 passed / 1 skipped (P0-23 sonrası).

## 1) Eski durum

| Ne | Nerede |
|----|--------|
| Optimizasyon çıktısı (yazım) | `ui/auto_optimize.py:100` `params.save(after)` → `ui/params.py:14` `users/trading_params.json`; geçmiş `params_history.csv` (`ui/params.py:15`) |
| Canlı kararın okuması | `ui/market_regime.py:41` `params.get("atr_mult")`, `:49` `params.get("grid_step_pct")`; tüketiciler `ui/market_regime.py:127` (ATR stop), `:149,158,175` (grid) |
| Karar parametreleri (başka yol) | `ui/trade_engine.py:173-182` (`news_weight`, `risk.*` config'ten), `borsa_bot/signals.py` (config ağırlıkları) |

**Eksik bağlar**
1. Dosyada sürüm, üretim zamanı ve koşum kimliği yok → hangi çıktının canlı olduğu bilinmiyor.
2. İmza/checksum yok → elle veya yarım yazılmış dosya canlıya geçebilir.
3. Kapı yok: `auto_optimize.optimize()` haftalık 7 günlük işlem sayısına bakıp yazıyor; DSR/PBO/OOS ve eğitim/doğrulama ayrımı aranmıyor (`ui/otonom_yetki.py:200-214` kapısı atlanıyor).
4. Hata durumunda `ui/params.py:34-37` sessizce `DEFAULTS`'a dönüyor (fail-open).
5. Geri alma yok; sürüm değişimi `ui.audit_log`a yazılmıyor.

## 2) Yeni tek kaynak — `ui/parametre_kaynagi.py`

| Öğe | Satır |
|-----|-------|
| Dosya | `:38` `DOSYA = users/aktif_parametreler.json` |
| Şema sürümü / geçmiş sınırı | `:39` `SURUM = 1`, `:40` `MAKS_SURUM = 20` |
| Canlı alan listesi | `:42` `ALANLAR = ("atr_mult", "grid_step_pct")` |
| İmza | `:68` `_imza` — `imza` alanı hariç kanonik JSON sha256 |
| Okuma (fail-closed) | `:76` `_oku_ham` (`kaynak_yok`/`kaynak_bozuk`/`imza_gecersiz`), `:216` `oku`, `:234` `deger` |
| Kapı | `:125` `kapi` — eşikler `ui/order_gate.EDGE_THRESHOLDS` (DSR 0.95, PBO 0.10, OOS > 0, işlem ≥ 30; `ui/order_gate.py:50-56`) + eğitim/doğrulama ayrımı |
| Yayın | `:162` `yayinla` — sayısal/sınır kontrolü (`ui/params.py` BOUNDS), kapı, sürüm no, atomik yazım (`:94` `_yaz`, `os.replace`) |
| Geri alma | `:253` `geri_al` — son sürümü atar, bir önceki aktif olur |
| Durum | `:273` `status` — aktif sürüm, üretim zamanı, koşum kimliği, semboller, kapı sonucu |
| Denetim | `:107` `_denetim` → `ui.audit_log.append("system", ...)`; olaylar `PARAMETRE_SURUMU`, `PARAMETRE_GERI_ALINDI` |

Dosya biçimi:

```json
{"surum": 1, "surumler": [{"no": 1, "uretildi": 1800000000.0,
  "kosum_id": "...", "kaynak": "optimizasyon",
  "degerler": {"genel": {"atr_mult": 1.8}, "semboller": {"BTC_TRY": {...}}},
  "dogrulama": {"islem_sayisi": 120, "dsr": 0.97, "pbo": 0.05,
                "oos_expectancy": 0.4, "egitim_dogrulama_ayri": true},
  "imza": "<sha256>"}]}
```

## 3) Canlı yol artık nereden okuyor

`ui/market_regime.py:38` `atr_mult()` ve `:49` `grid_step()` → `ui.parametre_kaynagi.deger(...)`.
Kaynak yok/bozuksa `ParametreKaynagiYok` atılır (fail-closed), `WARNING`
loglanır (`ui/parametre_kaynagi.py:236-239`); eski sabitlere (`ATR_MULT`, `GRID_STEP`) DÖNÜLMEZ.
`ATR_MULT`/`GRID_STEP` yalnız belge/varsayılan değeri olarak kalır.

`ui/auto_optimize.py:88` haftalık ayar artık `parametre_kaynagi.yayinla` çağırır;
DSR/PBO/OOS kanıtı olmadığı için **reddedilir** (`kapi_gecmedi`), mesaja
`CANLIYA ALINMADI (...)` eklenir (`:112`) ve dönüşte `yayin` alanı bulunur (`:120`).
Eski `params.save` yalnız kayıt/geçmiş için duruyor; canlı karar onu okumuyor.

## 4) Test
`tests/test_p0_24_parametre_kaynagi.py` (17 test): kaynak yok fail-closed,
canlı kararın durması, bozuk JSON, imza kurcalama, kapı reddi (5 kriter),
sınır dışı değer, başarılı yayın, sürüm artışı, canlı kararın yeni değeri
kullanması, sembol bazlı değer, geri alma, tek sürümde geri alma reddi,
denetim kaydı (yayın + geri alma), denetim hatasının yayını bozmaması, `status`.

`tests/test_live_guard.py:536` üç testi artık geçerli bir varsayılan sürüm
yayınlıyor (`_parametre_kaynagi_varsayilan`, `:536`), çünkü bu testler
VARSAYILAN davranışı doğrular; kaynak yoksa karar durur.

## 5) Açık maddeler
1. Mevcut kurulumda `users/aktif_parametreler.json` yok → canlı karar fail-closed.
   İlk sürümü kapıyı geçen bir doğrulama koşumuyla yayınlamak gerekir; bu turda
   otomatik göç YAPILMADI (göç, doğrulanmamış değeri canlıya sokardı).
2. `ui/trade_engine.py` `news_weight` ve `risk.*` hâlâ config'ten; parametre
   kaynağına taşınmadı (kapsam dışı bırakıldı).
3. Sembol bazlı değerler okunabiliyor ama yayınlayan otomatik bir koşum yok.
4. Panel bu turda değişmedi; `status()` hazır (`aktif_surum`, `uretildi`,
   `semboller`, `kapi_gecti`).

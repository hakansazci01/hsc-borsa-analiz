# Otonom Onarım Turu 3 — 2026-12-18

Amaç: tam pytest 0 failed ve canlıya alma. Kurallar: gerçek veri, sanal işlem yok, sırlar commit/rapor/log dışı, canlı emir yok, `allow_real_orders: false`, KILL_SWITCH/HALT oluşturulmadı, push/AWS/Azure yok, `keys/admin_master.key` ve `users/aktif_parametreler.json`'a dokunulmadı; canlı veri dosyalarına elle yazma/silme yapılmadı.

## 1. `test_p0_35_tutarli_net.py::test_gercek_dosya_toplam_esit` — kök neden ve düzeltme

- **Ölçüm (08:56):** `users/olasilik_motor_ledger.jsonl` 474 satır, **233 SAT**; `users/olasilik_motor_state.json` `closed=221`, `net_pct_cum=-361.18220730610545`. `sat[:221]` toplamı `-356.129589`; fark **`5.052618306105444 > 5.0`** (testin kırılma nedeni).
- **Gerçek kaynak:** Ledger'daki SAT satırlarının **12'si DCA kapanışı** (`reason` `dca:...`, `strategy="dca"`); 233 − 12 = **221 DCA-dışı SAT** = state `closed`. DCA-dışı SAT toplamı **`-361.182201`**, state `net_pct_cum=-361.18220730610545`; fark **`6.3e-6`** (ledger'da `net_pct` 6 ondalığa yuvarlanmış; yuvarlama). Yani **state doğru, ledger doğru**; sapma yok. Test `sat[:n]` dilimini alırken araya giren DCA satırlarını da sayıyordu (ilk 221 içinde 4 DCA satırı: sg. 200, 201, 213, 214; netleri `2.242, 1.3713, -1.5855, -0.7556`); state ise DCA'yı `closed`/`net_pct_cum`'a katmıyor.
- **Kod kanıtı:** `ui/olasilik_motor.py:1460-1461, 1537-1538, 1581-1582` ana/RSI2 kapanışlarında state `net_pct_cum`/`closed` artırır; DCA kapanış bloğu `ui/olasilik_motor.py:1746-1760` yalnız `_append_ledger(SAT,...)` yazar, state'i artırmaz (izole DCA durumu `state["dca_positions"]`). Bu ayrım bilinçli ve testlidir: `tests/test_strateji_teshis.py::test_state_mutabakat_ve_dca_farki` (`state_closed=1`, `ledger_SAT=2`, `dca_SAT_net_toplam=1.642`) DCA SAT'ın state'ten hariç tutulduğunu doğrular; `scripts/strateji_teshis.py:474` DCA SAT toplamını ayrı raporlar. Tarihsel olay: DCA entegrasyonu (`55da7e2`, `922ea22`) ve P0-35 testi snapshot düzeltmesi (`f97aaf2`); canlı süreç PID 10200 yazıyor, veri eski/tutarsız değil.
- **Karar:** Motor kodu ve canlı defter/state **doğru**; hata testin dilim varsayımında. Canlı veriye/state'e dokunulmadı, motor yazma yolunda değişiklik veya veri onarımı gerekmedi; eşik **5.0 aynen korundu**, test atlanmadı/silinmedi. `tests/test_p0_35_tutarli_net.py:55-71` yalnız state karşılaştırmasında `strategy != "dca"` ve `reason` `dca:` olmayan SAT satırlarını kullanır; tüm-SAT toplam/equity eşitliği ve diğer testler değişmedi.
- **Test komutu:** `PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests/test_p0_35_tutarli_net.py tests/test_strateji_teshis.py -q --tb=short` → **`8 passed in 2.49s`** (EXIT=0).

## 2. `test_endpoint_safety_contract.py::test_all_get_endpoints_never_claim_go_or_live`

- Tur 2'de `GET /overview` 500 nedeni `_db_write_lock`'ın TestClient event loop'ları arasında eski loop'a bağlı kalmasıydı; `backend/app/main.py:125-137` lifespan başında `data_feeds`/`portfolio`/`signal_engine` için taze `asyncio.Lock()` atanır. Düzeltme `33a8109` commit'inde korunuyor; hedefli koşu tur 2'de **`4 passed, 54 warnings in 21.34s`** vermişti; bu turda tam pytest ile doğrulanır.

## 3. Tam pytest

- **Komut:** `PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests --ignore=tests/test_exe_embedding.py --ignore=tests/test_final_integrity.py -q` (repo kökünden, `tests` dizininden toplama; log `/tmp/full_pytest_r3.log`).
- **Sonuç:** <!--FULL3-->

## 4. Flutter

- **Komut:** `cd app && flutter test` → **`00:10 +124 ~1: All tests passed!`**, `FLUTTER_EXIT=0` (log `/tmp/flutter_r3.log`).

## 5. Canlıya alma

<!--LIVE3-->

## Kalan riskler

<!--RISKS3-->

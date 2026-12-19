# Otonom Onarım Turu 3 — 2026-12-18/19

Amaç: tam pytest 0 failed ve yerel canlıya alma. Kurallar: gerçek veri, sanal işlem yok, sırlar commit/rapor/log dışı, canlı emir yok, `allow_real_orders: false`, KILL_SWITCH/HALT oluşturulmadı, push/AWS/Azure yok, `keys/admin_master.key` ve `users/aktif_parametreler.json`'a dokunulmadı; canlı veri dosyalarına elle yazma/silme yapılmadı.

## 0. Başlangıç durumu ve git notu (2026-12-19 08:31)

- Önceki oturum 09:25'te kesilmişti; çalışma ağacında `tests/test_p0_35_tutarli_net.py` düzeltmesi ve bu rapor taslağı vardı.
- Bu oturum başında HEAD `33a8109` değil **`44ac7fc`** idi: başka bir oturum `0de6284` (2026-12-18 21:32, "onarım turu 3: datetime.utcnow->timezone.utc, DB lock, forex sembol normalize, EXE tazeleme, test düzeltmeleri") ve `44ac7fc` (2026-12-19 01:48, "onarım turu 3 tamam: Docker build düzeltildi, dependencies eklendi, testler geçti") commit'lerini atmış. `0de6284` bizim p0_35 test düzeltmesini aynen içeriyor; ayrıca daha önce kirli olan birçok dosyayı ve EXE'yi commit'e katmış. Geçmiş değiştirilmedi; bu tur yalnız kalan düzeltmeleri ve rapor/kuyruğu tek commit'e ekler.
- Başlangıçta `GET http://127.0.0.1:8010/health` bağlantı reddi verdi (backend kapalı); panel 8501 = 200. Koruma PID 8148, `users/KORUMA_SURUCUSU.lock=8148`, tur 3022 → 3070 (artıyor), `ok=true`, `mutabakat`/`oco` ok; `allow_real_orders: false` (`config.yaml:195`); `users/aktif_parametreler.json` ve `users/KILL_SWITCH` yok.

## 1. `test_p0_35_tutarli_net.py::test_gercek_dosya_toplam_esit` — kök neden ve düzeltme

- **Ölçüm (08:56, 2026-12-18):** `users/olasilik_motor_ledger.jsonl` 474 satır, **233 SAT**; `users/olasilik_motor_state.json` `closed=221`, `net_pct_cum=-361.18220730610545`. `sat[:221]` toplamı `-356.129589`; fark **`5.052618306105444 > 5.0`** (testin kırılma nedeni).
- **Gerçek kaynak:** Ledger'daki SAT satırlarının **12'si DCA kapanışı** (`reason` `dca:...`, `strategy="dca"`); 233 − 12 = **221 DCA-dışı SAT** = state `closed`. DCA-dışı SAT toplamı **`-361.182201`**, state `net_pct_cum=-361.18220730610545`; fark **`6.3e-6`** (`net_pct` 6 ondalığa yuvarlanmış). Yani **state doğru, ledger doğru**; sapma yok. Test `sat[:n]` dilimini alırken araya giren DCA satırlarını da sayıyordu (ilk 221 içinde 4 DCA satırı: sg. 200, 201, 213, 214); state ise DCA'yı `closed`/`net_pct_cum`'a katmıyor.
- **Kod kanıtı:** `ui/olasilik_motor.py:1460-1461, 1537-1538, 1581-1582` ana/RSI2 kapanışlarında state `net_pct_cum`/`closed` artırır; DCA kapanış bloğu `ui/olasilik_motor.py:1746-1760` yalnız `_append_ledger(SAT,...)` yazar, state'i artırmaz (izole DCA durumu `state["dca_positions"]`). Bu ayrım bilinçli ve testlidir: `tests/test_strateji_teshis.py::test_state_mutabakat_ve_dca_farki` DCA SAT'ın state'ten hariç tutulduğunu doğrular; `scripts/strateji_teshis.py:474` DCA SAT toplamını ayrı raporlar. Canlı defter/state doğru; veri onarımı gerekmedi.
- **Karar:** Motor kodu ve canlı defter/state **doğru**; hata testin dilim varsayımında. Canlı veriye/state'e dokunulmadı, motor yazma yolunda değişiklik veya veri onarımı gerekmedi; eşik **5.0 aynen korundu**, test atlanmadı/silinmedi. `tests/test_p0_35_tutarli_net.py:55-71` yalnız state karşılaştırmasında `strategy != "dca"` ve `reason` `dca:` olmayan SAT satırlarını kullanır; tüm-SAT toplam/equity eşitliği ve diğer testler değişmedi. Düzeltme commit'i: `0de6284`.
- **Test komutu (2026-12-19 08:33):** `PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests/test_p0_35_tutarli_net.py tests/test_strateji_teshis.py -q --tb=short` → **`8 passed in 2.95s`** (EXIT=0).

## 2. HEAD `44ac7fc` tam pytest — 4 kırık ve kök neden düzeltmeleri (2026-12-19)

- **İlk tam koşu (08:34–08:57):** `PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests --ignore=tests/test_exe_embedding.py --ignore=tests/test_final_integrity.py -q > /tmp/full_pytest_r3_head.log 2>&1` → **`4 failed, 2951 passed, 5 skipped, 415 warnings in 1381.20s (0:23:01)`**, `EXIT=1`. Kırıklar `0de6284`/`44ac7fc` değişikliklerinden:
  1. `tests/test_bagimlilik_envanteri.py::test_dokuman_guncel_ve_paket_kurulmadi`: `requirements.txt` (44ac7fc) değişmiş, `docs/BAGIMLILIK_ENVANTERI.md` eski kalmış (`fastapi`, `uvicorn[standard]`, `sqlalchemy[asyncio]`, `alembic`, `pydantic-settings`, `greenlet`, `aiosqlite` eksik). Düzeltme: üretici betik `PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe scripts/bagimlilik_envanteri.py` → `docs/BAGIMLILIK_ENVANTERI.md` yenilendi (test değiştirilmedi).
  2. `tests/test_endpoint_safety_contract.py::test_all_get_endpoints_never_claim_go_or_live` ve 3. `tests/test_mobile_session.py::test_endpoints`: `GET /varliklar` HTTP 500 — `backend/app/services/portfolio.py:138` `datetime.now(timezone.utc)` fakat `timezone` import edilmemiş (`from datetime import datetime, timedelta`). Aynı eksik `0de6284`'te `timezone.utc` kullanan 9 dosyada daha vardı: `backend/app/core/chart_service.py`, `compliance.py`, `database.py`, `mobil_onay_api.py`, `security.py`, `backend/app/services/alarm_service.py`, `experiment.py`, `install_bridge.py`, `signal_engine.py`. Düzeltme: `timezone` importu eklendi; değişen dosyalarda eksik import taraması temiz. `0de6284`, `/install_bridge/status` gibi diğer uçlarda da aynı 500'ü doğuracaktı.
  4. `tests/test_p0_65_health_version.py::test_health_version_ve_baslangic_saati`: `ValueError: Invalid isoformat string: '2026-12-19T05:34:00.940207+00:00+00:00'` — `backend/app/main.py:500` `datetime.now(timezone.utc).isoformat() + "Z"` çifte ofset üretiyor. Düzeltme: `datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")`.
- **Hedefli doğrulama (09:02):** `PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests/test_endpoint_safety_contract.py::test_all_get_endpoints_never_claim_go_or_live tests/test_mobile_session.py::test_endpoints tests/test_bagimlilik_envanteri.py tests/test_p0_65_health_version.py -q --tb=short` → **`7 passed, 51 warnings in 28.35s`** (EXIT=0).
- **İkinci tam koşu (09:03 başladı):** `PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests --ignore=tests/test_exe_embedding.py --ignore=tests/test_final_integrity.py -q > /tmp/full_pytest_r3_head2.log 2>&1`
- **Sonuç:** **`2 failed, 2953 passed, 5 skipped, 657 warnings in 1425.24s (0:23:45)`**, `EXIT=1` (log `/tmp/full_pytest_r3_head2.log`). İlk koşudaki 4 kırık kapandı. Kalan 2 kırık: `tests/test_orchestrator_protocol.py::test_ws_seq_contract_two_messages` (`KeyError: 'fencing_token'`) ve `::test_fanout_to_other_device` (`ack status == done` yok). Aynı dosya tek başına `PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests/test_orchestrator_protocol.py -q --tb=short` → **`8 passed, 6 warnings in 2.13s`** (EXIT=0): kırıklar tam suite'te sıra bağımlı kirlilikten; kök neden bu turda kapatılamadı. **0 failed sağlanmadı.**

## 3. Flutter

- **Komut (2026-12-18 09:06):** `cd app && flutter test` → **`00:10 +124 ~1: All tests passed!`**, `FLUTTER_EXIT=0` (log `/tmp/flutter_r3.log`). Bu turda tekrar koşulmadı (talimat: Flutter zaten yeşil).

## 4. Canlıya alma

**Yapılmadı** (kural: 0 failed değilse launch yok). Başlangıçta backend 8010 kapalıydı; backend yeniden başlatılmadı. Panel 8501 = 200 (mevcut süreç); koruma PID 8148, `users/KORUMA_SURUCUSU.lock=8148`, tur 3022 → 3070 (artıyor), `ok=true`, `mutabakat`/`oco` ok; `allow_real_orders: false` (`config.yaml:195`); `users/aktif_parametreler.json` yok; `users/KILL_SWITCH` yok.

## Kalan riskler

- **Tam pytest 0 failed değil:** `test_orchestrator_protocol.py` iki WS testi tam suite'te sıra bağımlı kırılıyor (tek başına 8 passed). Sonraki turun ilk işi: kök neden + tam pytest; 0 failed olmadan launch yok.
- **Git geçmişi:** HEAD başka oturumun `0de6284` (EXE ve önceden kirli dosyalar dahil) ve `44ac7fc` commit'lerini içeriyor; geçmiş değiştirilmedi. Bu tur yalnız kalan düzeltmeleri + rapor/kuyruğu tek commit'e ekledi.
- İlgisiz kirli dosyalar (`reports/OTONOM_OZET.md`, `reports/DENETIM_KANIT_ARSIVI.zip`, `SON_DURUM_RAPORU.md`) commit dışı; push/AWS/Azure yok.
- Önceki karar maddeleri (gerçek para/`allow_real_orders`, yayın, push, Azure, AWS, TLS/token, dinleme adresi, autostart, KILL_SWITCH/HALT, kasa anahtarı, 2FA) değişmedi.

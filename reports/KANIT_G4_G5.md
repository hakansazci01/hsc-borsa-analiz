# KANIT — GÖREV4 ve GÖREV5 (Meta'nın "kanıtlı hale getir" isteği)

## GÖREV4 — HODL karşılaştırma panosu
Kod: `ui/opportunity_cost.py` (`compare`, `from_frame`)
Sayfa: `app_pages/firsat_maliyeti.py`
Snapshot kanıtı: `users/grid_research_snapshot.json` → `hodl_check` alanı:
```
strategy_net_pct=-1.390243, hodl_pct=-18.162201, cash_pct=0,
excess_vs_hodl_pct=+16.771958, verdict=NO-GO, live_allowed=false
```
Test kanıtı: `pytest tests/test_opportunity_cost.py -q` → **6 passed**

## GÖREV5 — Gölge döngü + 3 ardışık pozitif
Kod: `ui/grid_state_machine.py` (`record_shadow_cycle`, `shadow_resume_ready`)
- 1 gölge pozitif → hâlâ DURAKLAT
- 3 ardışık pozitif → DEVAM
- 10 gölge döngüde net > 0 → DEVAM (alternatif)
- KAPAT terminal, manuel reset, `live_allowed=False`
Test kanıtı: `pytest tests/test_grid_state_machine.py -q` → **10 passed**

## Tarihsel log işareti
`users/tr_scalper.log` içindeki 20 hata satırı **23.11.2026 22:29–22:39** tarihli,
eski AMM stop emirlerine ait `code 3212 — Incorrect trigger price` kayıtlarıdır.
Mevcut kodda `triggerPrice` alanı yok (LIMIT/post-only kullanılır); 24.11.2026
testlerinde hata kodu üretilmedi. Bu kayıtlar **TARİHSEL** olarak işaretlenmiştir:
`users/AMM_3212_HISTORICAL.md`.

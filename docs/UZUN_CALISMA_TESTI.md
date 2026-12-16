# Uzun çalışma testi (hızlandırılmış 24 saat)

Komut: `.venv\Scripts\python.exe scripts\uzun_calisma_testi.py --json` · 2026-12-16

```
{"ok": true, "sure_sn": 0.07, "tur": 10000, "kapanis": 1000, "bildirim": 1000,
 "defter_satir": 1000, "bildirim_satir": 1000,
 "boyutlar": {"koruma_surucusu.json": 39, "ledger.jsonl": 26319, "bildirimler.jsonl": 28890},
 "bellek_artis_bayt": 1267668, "bellek_zirve_bayt": 1307770,
 "fd_once": 167, "fd_sonra": 168, "uyarilar": []}
```

Yorum:
- 10.000 tur + 1.000 kapanış + 1.000 bildirim hatasız üretildi; satır sayıları istendiği gibi.
- Bellek zirvesi **1,31 MB** (eşik 50 MB) — sızıntı işareti yok.
- Dosya tanıtıcısı **167 → 168** (+1, eşik +5) — kabul edilebilir.
- Uyarı listesi boş.

Sınır: Bu bir dosya/log büyümesi simülasyonudur; gerçek 24 saatlik süreçlerin tüm
modüllerini (borsa bağlantısı, thread'ler) kapsamaz. Testler: `tests/test_uzun_calisma.py` (3 passed).

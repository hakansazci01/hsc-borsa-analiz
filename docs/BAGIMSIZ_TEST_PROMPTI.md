# BAĞIMSIZ TEST / DENETİM PROMPTU (başka bir AI'a kopyala)

Aşağıdaki metnin **tamamını** başka bir yapay zekaya kopyalayıp gönderin.
Amaç: yaptığımız değişiklikleri **sizin değil, bağımsız bir zekanın** doğrulaması.

---

Senden `C:\Users\hakan\OneDrive\Desktop\al sat boto` projesini **bağımsız olarak denetlemeni** istiyorum. Tahmin veya "her şey tamam" deme — **her madde için VAR / YOK / GEÇTİ / BAŞARISIZ de ve dosya adı + satır numarası veya komut çıktısı ver**. Yoksa "YOK, KRİTİK EKSİK" yaz.

## KESİN KURALLAR
- Hiçbir dosyayı DEĞİŞTİRME.
- Hiçbir emir gönderme, borsa/broker'a yazma isteği yapma, para çekme/transfer çağrısı yapma.
- API anahtarlarının **DEĞERLERİNİ** okuma, yazma veya rapora koyma. Yalnızca konumlarını belirtebilirsin.
- Ağ çağrısı yalnızca `127.0.0.1:8501/_stcore/health` (read-only) olabilir.

## ORTAM
- Python: `.venv\Scripts\python.exe` (3.12)
- Proje: `C:\Users\hakan\OneDrive\Desktop\al sat boto`
- Tek komutluk doğrulama: `.venv\Scripts\python.exe tests\dogrula.py`
  → `reports/DOGRULAMA_RAPORU.md` ve `reports/dogrulama.json` üretir.
- Ana testler: `.venv\Scripts\python.exe -m pytest tests -q`
- Bağımsız koşucu: `.venv\Scripts\python.exe tests\run_all.py`

## DOĞRULAYACAĞIN 6 ALAN

### A) Emir güvenliği (en kritik)
1. `ui/order_gate.py` — iki anahtar (`config.yaml → security.allow_real_orders` VE `HSC_ALLOW_REAL_ORDERS=YES`) + edge kanıtı üçlü kapı var mı? `guard()` hangi yöntemlerde RED veriyor?
2. **Default-deny** doğru mu? Bilinmeyen POST, `/withdraw`, `/transfer`, `/orders` RED; `GET /account` ve `/open/v1/user-listen-token` izinli mi?
3. `withdraw`/`transfer` çağrısı var mı? `git grep -i withdraw` sonucu nedir?
4. `ui/tr_scalper.py::_request`, `sell`, `_order`, `cancel_order`; `ui/broker.py::place_live_order` / `place_paper_order` gerçekten kapıdan geçiyor mu?
5. `config.yaml` bayrakları: `security.allow_real_orders`, `binance.enabled`, `binance_tr.enabled`, `live_trading.enabled` — değerleri nedir?
6. Kapı RED iken `urllib.request.urlopen` patch'lenip `_request("/open/v1/orders", method="POST")` çağrılırsa ağa çıkıyor mu? (Beklenen: HAYIR)

### B) Edge / GO kapısı yanlış pozitif üretebilir mi?
7. `users/edge_verdict.json` mevcut mu, `go` değeri nedir? Eşikler hangi dosyada tanımlı?
8. `ui/order_gate.py::edge_status` — NaN/Inf, bayat `measured_at`, eksik `code_version`, `pbo` sınırı (`>=`), negatif drawdown (`abs`) doğru mu?
9. `ui/trial_ledger.py::write_edge_verdict` — `extra` ile `go`/`dsr`/`pbo` override edilebiliyor mu? (Beklenen: ValueError)
10. Trial ledger dedupe: aynı deneme iki kez yazılıyor mu? `record()` deterministic ID kullanıyor mu?
11. BIST laboratuvarı kripto verdict dosyasını üzerine yazıyor mu? (Beklenen: HAYIR, `edge_verdict_bist.json` ayrı)

### C) İstatistik formülleri
12. `ui/scientific.py::deflated_sharpe` — Bailey–López de Prado formülüyle uyumlu mu? Periyodik SR, Pearson kurtosis, Euler-gamma eşik, T−1, winsorize var mı? Aykırı serilerle eşik 1e15 çıkıyor mu? (Beklenen: HAYIR, ~2-3 aralığı)
13. `ui/scientific.py::pbo_cscv` — ω = OOS rank, logit λ = ln(ω/(1−ω)), PBO = P(λ≤0), zaman hizalaması doğru mu?
14. `ui/scientific.py::permutation_test` — null sıfır-merkezli mi, her permütasyon aynı Sharpe'ı mı üretiyor, `null_std_sr > 0` mı, +1 p düzeltmesi var mı?
15. `ui/risk_engine.py::round_trip_cost` — formül `2*komisyon + 2*kayma + spread` mi? (Eski hatalı: `2c + 1s + spread`)
16. Wilson alt sınırı, ≥30 işlem şartı, `max_hold` tüm backtest çağrılarına geçiliyor mu?

### D) Kanıt tabanlı zeka (yeni)
17. `ui/evidence.py::trade_evidence` — gerçek net işlemlerden mi hesaplıyor? Veri yoksa confidence 50 ve level "yok" mu?
18. `ui/insights.py::confidence` — brüt `win_rate_pct`/sabit return eşikleri kaldırıldı mı? Kapanmış işlem yoksa güven %55'i aşıyor mu? (Beklenen: HAYIR)
19. `ui/quant_lab.py::research` — gerçek veri mi kullanıyor? Başarısız denemeleri de deftere yazıyor mu? DSR/PBO/kanıt üretiyor mu? `users/research_snapshot.json` güncel mi?
20. `ui/autonomous.py::decide` — OPEN için `edge_go`, DSR/PBO varlığı ve %75 net güven şart mı?

### E) Çalışma zamanı
21. `pytest tests -q` — kaç test, kaç geçti?
22. `tests/run_all.py` — kaç/kaç?
23. 4 süreç canlı mı: `ui.watchdog_runner`, `ui.tr_runner`, `ui.autonomous_scheduler`, `ui.autonomous`? (`ops.process_state`)
24. Watchdog 4 süreci de izliyor mu, yönetici ölürse yeniden başlatıyor mu?
25. Bayat `RUN_FLAG` / kilit dosyaları UISTART düğmesini kilitliyor mu?
26. `app_pages/canli.py` yönetici canlılığını doğru `process_state` ile mi kontrol ediyor?
27. `ui/check_gate.py` — 20 kontrol var mı? Kaç tanesi exception'da **fail-closed**? (Beklenen: 5)
28. `ui/quick_profit.py` içinde tanımsız `time` kullanımı kaldı mı? `import time` var mı?
29. `/_stcore/health` → 200 ok mi?

### F) Doküman / sunum
30. `reports/FINAL_STATISTICS.md`, `reports/DOGRULAMA_RAPORU.md`, `docs/SUNU_OZETI.md` var mı? İçerikleri kodla tutarlı mı?
31. `README.md` hâlâ "gerçek emir göndermez" / "kâr odaklı" gibi yanlış iddialar içeriyor mu?

## SONUÇ FORMATI
- Madde madde: **{No} — GEÇTİ / BAŞARISIZ / YOK** + `dosya:satır` veya komut çıktısı.
- En sonunda şunu yaz:
  1. "Bugün gerçek para ile işlem yapılabilir mi? EVET / HAYIR + gerekçe"
  2. "Sistemin kâr odaklı olduğu iddia edilebilir mi? EVET / HAYIR + gerekçe"
  3. "En kritik 3 eksik / hata (varsa)"

Beklenen doğru cevaplar: (1) HAYIR — çift kilit + edge NO-GO, (2) HAYIR — maliyet sonrası kanıt negatif, (3) varsa somut kanıtlı maddeler.
Sayıları GO yapmak için hiçbir ayarlama yapma; ölçtüğünü raporla.

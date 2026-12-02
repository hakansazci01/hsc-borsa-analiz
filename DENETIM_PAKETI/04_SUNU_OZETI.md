# SUNU ÖZETİ — HSC Borsa Analiz / Denetim ve Geliştirme

> Bu dosya sunum için hazırlanmıştır. Kaynak: `reports/FINAL_STATISTICS.md`,
> `reports/DOGRULAMA_RAPORU.md`, `docs/BAGIMSIZ_TEST_PROMPTI.md`.

## 1. Tek cümlelik mesaj

**Sistem artık kâr iddiası üretmiyor; kâr iddiasını sınayan, kanıt yoksa reddeden bir karar destek paneli.** Gerçek emir yolu çift kilit + edge kanıtı ile kapalı; araştırma durmadan gerçek veride kanıt üretmeye devam ediyor.

## 2. Öncesi → Sonrası

| Özellik | ÖNCE | SONRA |
|---|---|---|
| Emir kapısı | `/order` içeren POST'ları kontrol eder, diğer yazma yolları açık | **Default-deny**: bilinmeyen tüm yazma + withdraw/transfer RED |
| Phrase kilidi | Kod içinden otomatik onaylanıyordu | Otomatik onay kaldırıldı, elle onay şart |
| STOP dosyası | Motor/watchdog açılışta siliyordu | Asla otomatik silinmez, iki yol da geçerli |
| Güven skoru | Brüt kazanma oranı + keyfi return eşiği | Net işlem kanıtı (Wilson + t-stat + örneklem küçültme) |
| Araştırma | Tek train/test bölmesi, denemeler kaydedilmez | Tüm denemeler deftere, DSR + PBO + snapshot, her 60 dk |
| DSR eşiği | 1,12 × 10¹⁵ (aykırı değerler) | **2,7657** (winsorize + üst sınır) |
| PBO | "ölçülemedi" | **0,333** (4 dilimli kaba CSCV, açıkça notlu) |
| Backtest | İki ayrı motor, tarih kayması | Tek motor (`next_close`), gap dolumu, spread, max_positions |
| Maliyet | Kayma 1× sayılıyordu | `2c + 2s + spread` |
| İzolasyon testi | Canlı süreçler varsa hash kanıtı atlanıyordu | Pozitif sandbox-yol kanıtı (805 yönlendirme) |
| Süreçler | Bazen 0, panel yanlış "DURDU" | 4 süreç canlı, watchdog hepsini izliyor |

## 3. Mimari (akış)

```mermaid
flowchart LR
  A[Gerçek veri: borsapy / yfinance] --> B[Veri kapısı: OHLC + tazelik + kaynak]
  B --> C[Araştırma motoru: quant_lab.research]
  C --> D[Trial ledger: tüm denemeler + returns]
  D --> E[İstatistik: DSR / PBO / Wilson / t-stat]
  E --> F[Edge verdict: GO / NO-GO]
  F --> G[order_gate: paper-only + edge]
  G --> H[Streamlit: 18 sayfa + kanıt göstergeleri]
  C --> I[Otonom yönetici: 60 dk karar]
  I --> J[Karar kaydı + STOP saygısı]
```

## 4. Sunumda gösterilecek 3 kanıt

1. **Tek komut doğrulama:** `.venv\Scripts\python.exe tests\dogrula.py`
   → `reports/DOGRULAMA_RAPORU.md` (14 kontrol, PASS/FAIL tablosu)
2. **Son araştırma istatistikleri** (`users/research_snapshot.json`):

   | Ölçü | Değer | Eşik | Sonuç |
   |---|---|---|---|
   | DSR | 0,000 | ≥ 0,95 | ❌ |
   | PBO | 0,333 | < 0,10 | ❌ |
   | En iyi aday OOS güveni | %39 (9 işlem) | ≥ %75 | ❌ |
   | Net beklenti | −%4,18 | > 0 | ❌ |
   | **Edge kapısı** | **NO-GO** | GO | ✅ doğru |

3. **Bağımsız denetim:** `docs/BAGIMSIZ_TEST_PROMPTI.md` başka bir AI'a verilir,
   31 maddelik VAR/YOK raporu istenir. Beklenen sonuç: emir YOK, kâr iddiası YOK.

## 5. Demo komutları (sunum sırasında)

```powershell
cd 'C:\Users\hakan\OneDrive\Desktop\al sat boto'
.\.venv\Scripts\python.exe tests\dogrula.py
.\.venv\Scripts\python.exe -m pytest tests -q
.\.venv\Scripts\python.exe -c "from ui import order_gate; print(order_gate.status())"
Get-Content users\research_snapshot.json | Select-Object -First 40
```

## 6. Dürüst sınırlamalar (saklanmamalı)

- Maliyet sonrası **doğrulanmış edge yok** — bu yüzden NO-GO.
- Ücretsiz BIST verisi ~15 dk gecikmeli; gerçek zamanlı veri **lisanslı**.
- ₺506–₺5.175 sermaye BIST'te asgari komisyon nedeniyle dezavantajlı.
- PBO 4 dilimli kaba hesaplandı (8 dilim için veri yetersiz) — raporda açıkça yazılı.
- ₺506 → ₺5.525 bakiye sıçraması kayıtlarda açıklanamıyor; `reports/capital_ledger.csv` içinde `ACIKLANAMADI`.
- İleri paper testi (≥30 işlem) zaman gerektirir; altyapı hazır, sonuç henüz yok.
- OneDrive altında `.streamlit/secrets.toml` konumu kullanıcı kararına bağlı.

## 7. Kapanış mesajı

> "Hata istemiyorsak, sistemi daha agresif emir koduyla değil; daha dürüst ölçümle
> geliştirdik. Bugün dürüst cevap NO-GO — bu bir başarısızlık değil, yanlış bir
> GO'nun önlenmesidir."

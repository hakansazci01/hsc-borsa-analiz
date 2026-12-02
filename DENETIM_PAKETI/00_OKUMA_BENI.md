# DENETİM PAKETİ — OKUMA BENİ

Bu klasör, HSC Borsa Analiz projesinin **tamamının başka bir sistem/AI tarafından
anlaşılıp test edilebilmesi** için hazırlanmıştır. Sekiz dosya, dört ayrı amaca
hizmet eder.

## Dosyaların rolleri

| Dosya | Sorusu | İçerik |
|---|---|---|
| `01_SISTEM_TANITIMI.md` | **Ne var?** | 194 modülün envanteri, mimari, yetenekler, yapılandırma, state dosyaları, test aileleri |
| `02_SISTEM_ANALIZ_RAPORU.md` | **Ne kadar iyi / ne eksik?** | Artılar, eksikler (P0/P1/P2), kök neden, olgunluk skorları, risk kaydı, yol haritası |
| `03_BAGIMSIZ_TEST_PROMPTI.md` | **Başka AI nasıl denetler?** | Kopyala–yapıştır 31 maddelik VAR/YOK denetim promptu, kesin kurallar, beklenen cevaplar |
| `04_SUNU_OZETI.md` | **Sunumda ne gösterilir?** | Önce/sonra tablosu, Mermaid diyagram, 3 kanıt, demo komutları, dürüst sınırlamalar |
| `05_FINAL_STATISTICS.md` | **İstatistikler ne diyor?** | DSR/PBO/Wilson/maliyet ölçümleri ve uzman denetimleri sonrası düzeltmeler |
| `06_DOGULAMA_RAPORU.md` | **Testler geçti mi?** | 14 bağımsız kontrolün PASS/FAIL tablosu (sonuç: **14/14 PASS**) |
| `dogrulama.json` | Aynı sonucun makine okunur hali | Başka bir sistem bunu parse edebilir |
| `test_araclari/dogrula.py` | **Tek komutluk doğrulama betiği** | 14 kontrolü çalıştırır, iki rapor yazar, gerçek emir göndermez |

## Nasıl kullanılır?

### 1) Sadece okuyarak denetleme
`03_BAGIMSIZ_TEST_PROMPTI.md` dosyasının içindeki metnin tamamını başka bir
yapay zekaya gönderin. O zeka, yalnızca bu dokümanlarla sistem hakkında
bağımsız bir VAR/YOK raporu üretebilir.

### 2) Kod erişimi varsa gerçek test
Projeyi şu dizinde tutun: `C:\Users\hakan\OneDrive\Desktop\al sat boto`

```powershell
cd 'C:\Users\hakan\OneDrive\Desktop\al sat boto'
.\.venv\Scripts\python.exe tests\dogrula.py
```

Beklenen çıktı: **14/14 PASS** ve `reports/DOGRULAMA_RAPORU.md` güncellenmiş.

> `test_araclari/dogrula.py` bir kopyasıdır; betiğin `ROOT` hesabı
> `../../` varsaydığından, çalıştırmak için projenin `tests/dogrula.py`
> yolundaki asıl dosyayı kullanın (içerikleri aynıdır).

### 3) Sunum
`04_SUNU_OZETI.md` dosyasını doğrudan slayt taslağı olarak kullanabilirsiniz.

## Beklenen doğru sonuçlar (paket boyunca tutarlı)

- Gerçek emir: **YOK** (çift kilit + edge kapısı + default-deny)
- Edge kapısı: **NO-GO** (DSR 0,000 / PBO 0,333 / net −%4,18)
- Testler: **95 pytest + 68 run_all + 14 doğrulama**, tümü geçiyor
- Kâr iddiası: **YOK** — sistem ölçer ve reddeder, üretmez

## ÖNEMLİ

- Pakette **API anahtarı değeri yoktur** (yalnızca konumlar belirtilir).
- Pakette **emir gönderen kod çağrısı yoktur**; `dogrula.py` ağ çağrısını
  monkeypatch ile engeller.
- Git commit henüz atılmadı; bu klasör çalışma ağacındaki güncel durumu yansıtır.

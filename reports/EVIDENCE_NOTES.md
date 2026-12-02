# Sermaye Defteri — Kanıt Notları

Bu klasördeki `capital_ledger.csv`, **yalnızca yerel dosyalarda bulunan kanıtlardan**
üretilmiş bir kayıttır. Borsa/banka API'sine, ekstreye veya üçüncü taraf bir
doğrulamaya **başvurulmamıştır**. Bu yüzden buradaki bakiyeler **doğrulanmış
sermaye (verified capital) olarak kabul edilmemelidir.**

## Kanıt kaynakları

| Kaynak | Gözlenen değer |
| --- | --- |
| `performance_summary.csv`, satır 2 (2026-W47) | Başlangıç ₺506,33 → Bitiş ₺506,26 |
| `performance_summary.csv`, satır 3 (2026-W48) | Başlangıç ₺5.525,35 → Bitiş ₺5.525,28 |
| `users/daily_report.json` (`day=2026-11-23`, `at=11:22:43`) | `balance: 5175.17` |
| `manual_log.csv` | Elle alım/satım ve bot durdurma/başlatma kayıtları (örn. satır 44: 2026-11-22 07:14:45, TRY 5000, "bakiye değişimi ile tespit edildi (bot emri yok)") |

## Açıklanamayan fark

1. **W47 → W48 sıçraması:** 2026-W47 bitiş bakiyesi **₺506,26**, 2026-W48 başlangıç
   bakiyesi **₺5.525,35**. İki yerel kayıt arasındaki fark **₺5.019,09**'dur.
   `manual_log.csv` içinde 2026-11-22 07:14:45'te ₺5000 TRY "Elle Alım" kaydı
   bulunmakla birlikte, bu kaydın bir para **yatırması** olduğu doğrulanmadığı gibi
   ₺5.019,09'luk farkı da tam olarak kapatmaz. Aradaki kalan tutarın kaynağı
   yerel kanıtlarla açıklanamaz → `durum=ACIKLANAMADI`.
2. **Günlük rapor vs. haftalık başlangıç:** `users/daily_report.json` 2026-11-23
   11:22:43 için ₺5.175,17 bakiye bildirir; `performance_summary.csv` aynı haftanın
   başlangıcı için ₺5.525,35 gösterir (fark ₺350,18). Zaman noktası ve kaynak
   farkı yerel kanıtlarla doğrulanamadığından bu satır da `ACIKLANAMADI`.

₺5.019,09 ve ₺350,18 değerleri, yukarıdaki ikişer yerel kaydın **aritmetik
farkıdır**; gözlenmiş bir transfer/havale tutarı değildir.

## Kullanım sınırı

- Bu defter bir **adli/denetim izi** niteliğindedir; "elimizde şu kadar gerçek
  sermaye var" iddiası için **kullanılamaz**.
- `DOĞRULANDI` durumu yalnızca "bu değer şu yerel dosyada şu satırda geçiyor"
  anlamına gelir; borsa bakiyesinin doğruluğunu imply etmez.
- `MANUEL_MUDAHALE` satırları, `manual_log.csv`'de "bakiye değişimi ile tespit
  edildi (bot emri yok)" notuyla geçen kullanıcı işlemleridir; bot emri veya
  doğrulanmış yatırma/çekme kanıtı değildir.
- Gerçek sermaye iddiası için borsa hesap ekstresi / bağımsız mutabakat gerekir.
  Bu doğrulama yapılmadan defterdeki hiçbir tutar **doğrulanmış sermaye** sayılamaz.

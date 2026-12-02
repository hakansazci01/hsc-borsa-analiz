# KÂĞIT ATAK MOTORU — ::DEV223

Kullanıcı: "işlem öngörüsü olduğunda kar olasılığını ihtimallerle başka
coinlerde alıp beklemek için atak yapacak an olursa yap, boş durmadan
sistemi bırakma."

Bu istek **yalnızca kurgusal sermayeyle** karşılandı: canlı bir kağıt
motoru gerçek fiyatları izliyor, olasılık eşiği geçildiğinde parçalı
pozisyon açıyor, düşüş öngörüsü / izleyen stop oluşunca kapatıyor.

## Kurulan sistem (`ui/olasilik_motor.py`)
- Gerçek fiyatlar salt-okunur okunur; emir gönderen kod çağrılmaz.
- Açılış: yukarı olasılığı eşik üzerindeki en yüksek coinler, eşit parçalar.
- Bekleme: yükselişte pozisyon korunur (ATR izleyen stop).
- Kapanış: yumuşatılmış olasılık düşüş eşiğinin altına düşerse veya stop
  kırılırsa satılır.
- Her işlem **maliyet sonrası net** olarak deftere yazılır; her kayıt
  önceki kaydın SHA256 hash'ini taşır (zincir).
- Güvenlik: `paper_only=False` veya `live_allowed=True` olursa motor
  çalışmaz. Açık pozisyonlar kurgusaldır; gerçek bakiye etkilenmez.

## İlk gerçek çalıştırma (2026-11-28 06:39)
Ayar: **Yükselişte tut + Atak** (düşük eşik, 5 parça).

| Coin | Yukarı olasılığı | Kurgusal işlem |
|---|---|---|
| ETH/TRY | %67,2 | AL |
| XRP/TRY | %64,8 | AL |
| BTC/TRY | %64,2 | AL |
| SOL/TRY | %63,4 | AL |
| BNB/TRY | %60,4 | AL |

Defter: 5 AL kaydı, zincir hash'leri doğrulandı, tur maliyeti %0,6.
Açık kurgusal pozisyon: **5**. Worker süreci arka planda ayakta
(5 dakikada bir tur). Arayüzde "Canlı kurgusal motor" kartı durumu
gösteriyor.

## İlk kapanan işlemler (canlı kağıt, 2026-11-28)
2 saatlik bekleme sınırı dolunca 5 pozisyon da `zaman_aşımı` ile kapandı:

| Coin | Brüt | Net (maliyet sonrası) | Neden |
|---|---|---|---|
| ETH/TRY | +%0,0559 | **-%0,5441** | zaman aşımı |
| XRP/TRY | +%0,2269 | **-%0,3731** | zaman aşımı |
| BTC/TRY | -%0,2574 | **-%0,8574** | zaman aşımı |
| SOL/TRY | +%0,7387 | **+%0,1387** | zaman aşımı |
| BNB/TRY | +%0,1160 | **-%0,4840** | zaman aşımı |

Toplam brüt **+%0,88**, toplam net **-%2,12** (5 tur × %0,6 maliyet).
Beş işlemin yalnızca biri maliyet sonrası kârlı. Bu, önceki tüm
backtestlerle aynı yönde bir sonuç: **küçük brüt hareketler maliyeti
karşılamıyor.** Bu canlı kanıt, gerçek paraya geçiş eşiğinin neden
karşılanmadığını somut olarak gösteriyor. Motor yeni turda yeniden
pozisyon açmaya devam ediyor (şu an 5 açık), yani kısır döngü/bekleme yok.

## Bulunan ve düzeltilen hata
İlk başlatmada motor açılmadı: global Python'da `psutil` yoktu ve
`.venv` başlatıcı kendi modülünü çalıştırmıyordu. Kilit kontrolü `psutil`
bağımlılığından kurtarıldı (Windows API fallback); motor doğrudan proje
`.venv`'i ile çalışacak şekilde düzeltildi. Tek örnek kilidi doğrulandı
(ikinci kopya "Başka bir motor zaten çalışıyor" diyerek çıktı).

## Karar
Kağıt motor **AÇIK** ve gerçek fiyatları izliyor — "boş durmuyor".
Ancak gerçek emir kapısı: **PAPER-ONLY**, `live_allowed=false`,
`edge_go=false`, karar **NO-GO**. DSR/PBO eşiği geçilmeden gerçek
bakiyeye asla dokunulmaz. Bu bir kâr iddiası değil; canlı bir kağıt
deneydir.

Kanıt: `users/olasilik_motor_config.json`,
`users/olasilik_motor_state.json`, `users/olasilik_motor_ledger.jsonl`,
`users/olasilik_motor.log`.

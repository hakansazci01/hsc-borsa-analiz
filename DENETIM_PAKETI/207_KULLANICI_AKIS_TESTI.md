# BAĞIMSIZ KULLANICI AKIŞI TESTİ — ::DEV221

Amaç: olasılık tabanlı parçalı dağıtım özelliğini, bir kullanıcının
yaptığı şekilde arayüzden açıp çalıştırmak ve akışı test etmek.

## Yapılan (gerçek kullanıcı gibi)
1. Uygulama `calistir.bat` / EXE ile açılan adreste başlatıldı
   (`127.0.0.1:8501`). Sunucu bir ara düştü; health kontrolü 200 olana
   kadar yeniden başlatıldı.
2. Giriş ekranından **"Misafir olarak devam"** ile oturum açıldı.
3. Sol menüden **"Olasılık Portföyü"** sayfasına tıklandı.
4. **"Olasılık portföyünü etkinleştir (kağıt mod)"** anahtarı açıldı.
5. Yöntem **"Yükselişte tut"**, risk düzeyi **"Atak"** seçildi —
   kullanıcının "ihtimallerle biraz risk alınabilir" isteği bu ayarla
   karşılandı (daha düşük eşik, daha fazla parça).
6. **"Ayarı kaydet"** tuşuna basıldı. Misafir oturumu salt okunur
   olduğu için uygulama doğru şekilde şunu gösterdi: "ayar yalnızca
   bu oturum için geçerli, dosyaya kaydedilmedi."
7. Hesaplama tamamlandı, sonuçlar ekranda okundu. Hata ekranı yok.

## Gözlenen sonuç
| Görüntülenen değer | Sonuç |
|---|---|
| Net (maliyet sonrası) | **-%383,83** |
| Kurgusal işlem | 540 |
| DSR | 0,0 |
| PBO | 0,357 |
| Karar | Eşikler karşılanmadı → gerçek mod açılmıyor, **NO-GO** |

Parçalı dağıtım önerisi 5 coin için gösterildi (XRP, BTC, SOL, ETH,
BNB; parça başına kurgusal ağırlık ~%4). Gerçek emir, çekme ve
transfer kapalı kaldı; bakiye riske atılmadı.

## Bulunan ve düzeltilen hata
İlk denemede "Parçalı rotasyon" yöntemiyle `TypeError` oluştu:
arayüz risk parametrelerini hesaplama modülüne geçiriyordu ama
fonksiyon bunları kabul etmiyordu. Sayfa hatalı sonucu göstermek
yerine güvenli uyarı verdi; sorun giderildi ve 9/9 test geçti.
Bu hata yalnızca gerçek kullanıcı akışı testiyle ortaya çıktı.

## Sonuç
Özellik bir kullanıcı tarafından **arayüzden açılabiliyor ve
çalışıyor**. Ancak "Atak" risk ayarıyla bile sonuç büyük net zarar
ve istatistiksel olarak şansla uyumlu. Bu, "biraz risk alalım"
varsayımının gerçek veride kâr getirmediğini bir kez daha gösteriyor.

Karar: **NO-GO** · `live_allowed=false` · gerçek emir kapalı.
Kanıt: `reports/KULLANICI_AKIS_OLASILIK.jpg`.

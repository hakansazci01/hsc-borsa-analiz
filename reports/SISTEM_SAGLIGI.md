# SİSTEM SAĞLIĞI VE SÜREÇ DENETİMİ — ::DEV222

Bağımsız kullanıcı testi sırasında iki gözlem: arayüz bir kez düştü
(502 / bağlantı yok) ve süreç listesinde hem `.venv` hem global Python
çocukları göründü. İkisi de incelendi.

## Bulgu 1 — Streamlit izlenmiyordu (gerçek hata)
`users\keepalive.ps1` her 5 dakikada çalışıyor ama yalnızca dört arka plan
modülünü kontrol ediyordu; arayüzü (Streamlit) izlemiyordu. Sunucu
düştüğünde kendiliğinden ayağa kalkmıyordu.

**Düzeltme:** keepalive artık `127.0.0.1:8501/_stcore/health` kontrolü
yapıyor; 200/`ok` gelmezse tek otoriter başlatıcı olan `launch_app.py`
üzerinden yeniden başlatıyor (çift süreç açmıyor).

**Doğrulama:** sunucu kasten durduruldu, keepalive çalıştırıldı, 8 saniye
sonra health **200 ok** ve logda `RESTART streamlit` görüldü.

## Bulgu 2 — "Çift süreç" aslında launcher + worker
`.venv\Scripts\python.exe` bu makinede bir **launcher**; gerçek işi global
Python child yapar. Bu durum kodda zaten dokümante edilmiştir
(`ui\autonomous_ops.py` süreç sayma notu). Yani görünen çiftler hatalı
kopya değil, normal iş çiftidir.

**Yanlış müdahale geri alındı:** ilk denemede global süreçleri "temizle"
mantığı eklendi; bu gerçek işçileri 5 dakikada bir öldürüyordu. Derhal
geri alındı. Temiz yeniden başlatma sonrası süreç sayısı sabit kaldı
(4 launcher + 4 worker + 1 arayüz), yeni çoğalma olmadı.

## Durum
- Arayüz otomatik iyileşiyor: **doğrulandı**
- Süreç çoğalması: **yok** (launcher+worker çifti normal)
- Gerçek emir kapısı: **PAPER-ONLY**, `live_allowed=false`, karar **NO-GO**

Karar: sistem sağlığı düzeltildi; gerçek risk alınmadı.

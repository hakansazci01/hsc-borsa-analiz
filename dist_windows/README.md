# HSC BORSA ANALİZ — WINDOWS TEK EXE

## Dosya
`HSC_Borsa_Analiz.exe` — **gerçek, test edilmiş EXE** (~102 MB).
- PyInstaller 6.22.3 ile tek dosya olarak derlendi
- Python 3.12 + Streamlit + tüm 27 sayfa + ui/ + borsa_bot/ + config.yaml gömülü
- Test: EXE başlatıldı, `http://127.0.0.1:8501/_stcore/health` → **200 ok**,
  tarayıcıda uygulama başlığı ve içeriği doğrulandı.

## Kullanım
1. EXE'ye çift tıkla (ilk açılış 10-20 sn sürebilir — dosyalar geçici dizine açılır).
2. Tarayıcı otomatik açılmazsa `http://127.0.0.1:8501/` adresine git.
3. Giriş: kullanıcı `hakansazci`, şifre `Hsc2026Guvenli!` — veya **Misafir olarak devam** (salt okunur).

## Notlar
- Windows Defender "bilinmeyen yayımcı" uyarısı verebilir → **Daha fazla bilgi → Yine de çalıştır**.
- Port 8501 kullanıdaysa EXE başlatılamaz; önce eski Streamlit sürecini kapat.
- Uygulama verileri `users/` klasörüne yazılır (EXE'nin açıldığı dizinde).

## Güvenlik
**CANLI İŞLEM YOK.** NO-GO onaylı. Gerçek para emri hiç gönderilmez.
Sadece masraf sonrası NET gösterilir; kâr kanıtı yoksa sistem durur.

## Yeniden derleme
Proje kökünde `build_windows_exe.ps1` çalıştır.

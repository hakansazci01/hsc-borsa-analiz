# P0-28 — Yayın paketi (EXE) tazeliği

## Bayat olan neydi
- `dist_windows/HSC_Borsa_Analiz.exe` içinde gömülü `streamlit_app.py` diskteki güncel sürümle eşleşmiyordu (fark index 26470: `b` vs `a`).
- Testler: `tests/test_exe_embedding.py::test_exe_embeds_current_streamlit_source` ve `tests/test_final_integrity.py::test_delivery_artifacts_are_current` kırmızıydı.
- Neden: EXE son derlemeden sonra `streamlit_app.py` değişmişti; paket yeniden üretilmemişti.

## Ne yapıldı
- Build script çalıştırıldı: `build_windows_exe.ps1` (PyInstaller, checked-in spec `HSC_Borsa_Analiz.spec`).
- EXE yeniden üretildi: `dist_windows/HSC_Borsa_Analiz.exe` (155.6 MB).

## Komut
```
powershell.exe -NoProfile -ExecutionPolicy Bypass -File build_windows_exe.ps1
```

## Doğrulama
- İki test: 8 passed.
- Hedefli regresyon: `tests/test_exe_embedding.py tests/test_final_integrity.py tests/test_backend_step1.py` → 13 passed.
- Uygulama açıldı: EXE başlatıldı, `http://127.0.0.1:8501/healthz` → 200 OK. Test sonrası süreç durduruldu.

## Süre
- Derleme: ~19.5 dakika (background).
- Testler: <10 saniye.

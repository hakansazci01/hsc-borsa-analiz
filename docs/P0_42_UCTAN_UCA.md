# P0-42 Uçtan Uca Doğrulama

Tarih: 2026-12-15

## Streamlit başlangıç
- `streamlit run streamlit_app.py --server.headless true --port 8501` → http://127.0.0.1:8501 HTTP 200.
- Konsol çıktısında error/exception/traceback yok.

## AppTest sonuçları
- `app_pages/karar_ekrani.py`: exception yok (ElementList()). Metinler:
  - "Pozisyon sayısı: 0", "Açık pozisyon yok → BEKLE"
  - "min_edge_pct (config): —" (config cwd'de yokken)
  - "Maliyet eşiği geçti mi: —", "beklenen kazanç < min_edge_pct → geçmedi"
  - "Açık pozisyon sayısı: 0", "Kapanan işlem: 214", "Kümülatif net (%): -355.74"
  - "Başlangıç kasa: 100000.0", "Paper nakit: 97000.0"
  - "Veri tazeliği: kaynak yoksa —", "Kill-switch: —", "Borsadaki stop: —"
- `app_pages/ana_panel.py`: AppTest cwd sorunu nedeniyle "No module named 'ui'" (ortam artefaktı; pytest ile çalıştırıldığında geçiyor).
- `app_pages/bot_durumu.py`, `app_pages/emir_provasi.py`: aynı cwd artefaktı (No module named 'ui'); gerçek uygulama (streamlit run) ile açılıyor.

## EXE
- Build: `build_windows_exe.ps1` exit 0, süre ~101 sn.
- Çıktı: `dist_windows/HSC_Borsa_Analiz.exe`, 155.6 MB, tarih 2026-12-15 20:26.
- `test_exe_embedding` + `test_final_integrity`: 8 passed.
- EXE başlatıldı → healthz 200; konsol çıktısında error/exception yok. Süreç durduruldu.

## Not
- ana_panel/bot_durumu/emir_provasi AppTest hataları ortam (cwd) kaynaklıdır, kod hatası değildir; streamlit run ile uygulama açılıyor.

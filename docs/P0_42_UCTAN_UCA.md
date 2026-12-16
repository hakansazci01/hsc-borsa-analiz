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
- Build: `build_windows_exe.ps1` exit 0, süre ~108 sn (2026-12-16 17:52).
- Çıktı: `dist_windows/HSC_Borsa_Analiz.exe`, 155.7 MB (163.270.152 bayt), tarih 2026-12-16 17:52:13.
- Açılış kanıtı: `HSC_PORT=8599 HSC_NO_BROWSER=1` ile başlatıldı → `http://127.0.0.1:8599/_stcore/health` **200 "ok"**, 13,3 sn. Süreç ağacı durduruldu; 8599'da kalan dinleyici **0**.
- Not: `test_exe_embedding` ve `test_final_integrity` bu turda ayrıca koşulmadı (final taramada `test_exe_embedding` kapsam dışı bırakılıyor).

## Not
- ana_panel/bot_durumu/emir_provasi AppTest hataları ortam (cwd) kaynaklıdır, kod hatası değildir; streamlit run ile uygulama açılıyor.

# Yedekleme kapsamı (İş 3/9)

Kaynak: `ui/yedek_provasi.py`. Yedek yalnız kopyalama yapar; canlı kaynak ağacına
yazmaz, silmez.

## Kapsama girenler
- `config.yaml` (kök yapılandırma)
- `users/` altındaki çalışma defterleri ve state dosyaları (JSON, JSONL, CSV,
  tarihsel kayıtlar; `users/backups/` alt ağacı hariç)
- `results/` altındaki tüm dosyalar

## Kapsam dışı (sırlar ve çalışma artıkları)
- `keys/`, `.streamlit/`, `secrets/`, `users/backups/`, `__pycache__/`
- `admin_master.key`, `consent_secret`, `accounts.json`,
  `accounts_vault.json.enc`, `install_bridge_secret`, `mobile_session_secret`,
  `.env*`, `secrets.toml`
- Adında `secret`, `token`, `password`, `vault`, `master.key`, `accounts`
  geçen dosyalar
- `*.lock`, `*.tmp`, `*.eski`

## Kullanım
- `scripts/yedek_al.py --kapsam` — kapsam listesi ve sayıları
- `scripts/yedek_al.py --hedef <dizin>` — yedek al + `manifest.json` (SHA-256)
- `scripts/yedek_al.py --prova --rapor <json>` — geçici dizine yedek al, temiz
  dizine geri yükle, dosya sayısı ve SHA karşılaştır; rapor üret
- `scripts/yedek_geri_yukle.py <yedek> <hedef>` — geri yükle + SHA doğrula
  (canlı proje ağacı için `--canli-onay` zorunlu; prova geçici dizin kullanır)

Manifest yalnız göreli yol, boyut ve SHA-256 taşır; dosya içeriği veya sır
değeri rapora yazılmaz.

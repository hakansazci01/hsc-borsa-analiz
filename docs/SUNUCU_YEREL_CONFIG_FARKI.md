# Sunucu (AWS) ↔ yerel sır dışı config farkı

Tarih: 2026-12-16 · Sunucu: `ubuntu@13.60.38.51:/home/ubuntu/hsc-borsa-analiz` · Yöntem: iki dosya scp ile alındı, YAML anahtar anahtar karşılaştırıldı; sır benzeri anahtarların DEĞERİ yazılmadı.

## Sonuç

| Dosya | Fark |
|---|---|
| kök `config.yaml` | **0 fark** (birebir aynı) |
| `backend/config.yaml` | **1 fark**: `database.path` → yerel `":memory:"`, sunucu `"users/hsc_backend.db"` |

Sunucudaki fark bilinçli görünüyor: mobil oturum token'ları (`mobile_auth_tokens`) ve backend kayıtları yeniden başlatmada kaybolmasın diye kalıcı SQLite kullanılıyor. Yerelde `:memory:` test/izolasyon için.

## Karar gereken

- Yerel backend de kalıcı DB kullanmalı mı (ör. `users/hsc_backend.db`), yoksa `:memory:` yalnız testte mi kalmalı?
- Sunucuya yedek/geri yükleme politikası: `users/hsc_backend.db` mevcut günlük yedek kapsamında mı?

Sır dosyaları (`.env`, `.streamlit/secrets.toml`, `users/` anahtarları) bu karşılaştırmaya DAHİL EDİLMEDİ ve okunmadı.

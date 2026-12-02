# Güvenlik politikası

Bu depo **gerçek para emirleri üretebilen** bir sistemin kaynak kodunu içerir.
Bu yüzden aşağıdaki kurallar pazarlık konusu değildir.

## Depoya asla girmeyenler

| Veri | Nerede tutulur | Git durumu |
|---|---|---|
| Binance TR / borsa API anahtarları ve secret'ları | `.streamlit/secrets.toml` (yerel) | `.gitignore` ile hariç |
| Kullanıcı hesapları, şifre hash'leri, oturumlar | `users/` (yerel) | `.gitignore` ile hariç |
| Gerçek emir geçmişi, bakiye, pozisyonlar | `users/` (yerel) | `.gitignore` ile hariç |
| Telegram / bildirim token'ları | ortam değişkeni veya secrets.toml | hariç |
| `.env`, yerel ayarlar, log'lar | `.env`, `*.log` | hariç |

`config.yaml` içindeki `telegram_bot_token: "BOT_TOKEN_BURAYA"` bir
**placeholder**'dur; gerçek token asla bu dosyaya yazılmaz.

## Otomatik kontroller

- `.github/workflows/ci.yml` her push'ta gizli anahtar deseni taraması yapar.
- `guvenlik_tarama.py` commit öncesi tüm izlenen + izlenmeyen dosyaları tarar,
  **değerleri yazdırmadan** yalnızca dosya/satır/kategori raporlar.
- `tests/test_safety_contract.py` hiçbir GET endpoint'in `go/live_allowed/armed`
  değerini `True` döndürmediğini ve secret sızdırmadığını kanıtlar.

## Anahtar sızdıysa

1. Borsa arayüzünden ilgili API anahtarını **hemen iptal et**.
2. Yeni anahtar üret, IP allowlist'i açıkça doğrula, `secrets.toml`'a yaz.
3. Git geçmişinde anahtar varsa `git filter-repo` ile temizle ve **force push**;
   ancak iptal edilmiş anahtarın geçmişte kalması güvenli değildir.
4. Bu olayı `users/` altındaki denetim defterine (yerel) kaydet.

## Gerçek emir yetkisi

İnsan imzası/tıklaması gerekmez. `ui/otonom_yetki.py` yalnızca sistemin kendi
ölçtüğü kanıt (istatistiksel edge + maliyet + taze veri + temiz fren + makine
denetimi) geçtiğinde gerçek alımı açar; kanıt düşünce anında kapatır.
`kill-switch` / `HALT` her zaman üstünlük sağlar. Satış yolu bu yetkiye bağlı
değildir — açık pozisyonun stop/kâr çıkışı her zaman çalışır.

## İkili dosyalar

`dist_windows/*.exe` ve `app/build/**/app-release.apk` Git LFS ile saklanır.
Derleme ara dosyaları (`app/build/intermediates`, `build_exe`, Flutter
`ephemeral` çıktıları) depoya alınmaz; kaynaklardan yeniden üretilebilirler.

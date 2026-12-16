# AWS senkron planı (UYGULANMADI — Hakan onayı bekliyor)

Tarih: 2026-12-16 · Bu belge yalnız yerel git bilgisiyle hazırlandı; sunucuya bağlanılmadı, hiçbir şey yazılmadı.

## Mevcut durum (kanıt)

- Sunucu: `ubuntu@13.60.38.51`, `/home/ubuntu/hsc-borsa-analiz`, dal `p0-edge-gate`, **HEAD `a9918b9`** (yalnız doküman commit'i alınmış).
- Sunucudaki çalışan backend `/health version=64401cc` gösteriyor: süreç `a9918b9`'dan önce başladı; doküman commit'i kodu değiştirmediği için süreç hâlâ `64401cc`.
- Yerel: `p0-edge-gate`, **HEAD `f97aaf2`**.
- Yerel-sunucu farkı: `git rev-list --count a9918b9..HEAD` → **29 commit**; `git diff --stat a9918b9..HEAD` → **60 dosya, +3446/−155**.
- Sunucu çalışma ağacında izlenen tek bilinçli fark: `backend/config.yaml` (`database.path: users/hsc_backend.db`, yerelde `:memory:`). Sunucuda önceki senkronlardan kalan `git stash` kayıtları ve `/home/ubuntu/hsc-borsa-yedek/` arşivleri var.

## Yöntem: git bundle (push YOK)

| Yöntem | Neden değil / neden |
|---|---|
| `git push` | Kural: origin'e push yok; ayrıca onay bekliyor. |
| `rsync` | `users/`, `.env`, `.streamlit`, `keys/` gibi sır/veri dosyalarını yanlışlıkla ezer; geri dönüşü zor. |
| **git bundle** | Yalnız commit nesnelerini taşır, sunucuda `merge --ff-only` ile atomik ilerler, eski SHA'ya dönüş tek komuttur. |

## 1) Yerelde hazırlık (uygulanınca)

```powershell
cd "C:\Users\hakan\OneDrive\Desktop\al sat boto"
$HEAD = git rev-parse --short HEAD          # uygulama anındaki SHA
git bundle create "$env:TEMP\p0-sync.bundle" a9918b9..p0-edge-gate
git bundle verify "$env:TEMP\p0-sync.bundle"
scp -i "$HOME\.ssh\hsc_aws" "$env:TEMP\p0-sync.bundle" ubuntu@13.60.38.51:/tmp/p0-sync.bundle
```

## 2) Sunucuda sırayla

```bash
set -e
cd /home/ubuntu/hsc-borsa-analiz

# 2.1 YEDEK (kod + mevcut config + çalışma ağacı izi)
B=/home/ubuntu/hsc-borsa-yedek/$(date +%Y%m%d-%H%M%S)
mkdir -p "$B"
git rev-parse HEAD > "$B/eski-sha.txt"
git status --porcelain > "$B/durum.txt"
git diff > "$B/calisma.patch"
cp backend/config.yaml "$B/backend-config.yaml"
tar --exclude=.git --exclude=.venv --exclude=users --exclude=__pycache__ \
    --exclude=dist_windows --exclude=build --exclude=backups --exclude=.cache \
    -czf "$B/kod.tar.gz" .
cp /tmp/p0-sync.bundle "$B/"
echo "YEDEK=$B"

# 2.2 Sunucuya özel config'i geçici olarak sakla
git stash push -u -m "pre-sync-$(date +%s)"

# 2.3 Bundle'dan al ve ilerlet (push yok)
git fetch /tmp/p0-sync.bundle p0-edge-gate
git merge --ff-only FETCH_HEAD

# 2.4 Sunucuya özel DB yolunu geri koy
cp "$B/backend-config.yaml" backend/config.yaml

# 2.5 Kod açılıyor mu (servis başlatmadan)
.venv/bin/python -c "import backend.app.main as m; print('APP_VERSION=', m.APP_VERSION)"
```

Beklenen: `APP_VERSION` = yerel `$HEAD`.

## 3) Servisleri yeniden başlatma ve /health kontrolü

```bash
cd /home/ubuntu/hsc-borsa-analiz
nohup .venv/bin/python launch_all.py > /tmp/launch_sync.out 2>&1 &
sleep 30
tail -8 /tmp/launch_sync.out
curl -s http://127.0.0.1:8010/health    # version == $HEAD, paper_only true, live_allowed false
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8501/
python3 -c "import json;d=json.load(open('users/koruma_surucusu.json'));print(d.get('tur'))"
```

Panel yeni kodu yüklesin diye Streamlit ayrıca yeniden başlatılır (kısa kesinti):

```bash
kill <eski-streamlit-pid>; sleep 5
cd /home/ubuntu/hsc-borsa-analiz && .venv/bin/python launch_app.py
```

## 4) Geri dönüş

```bash
cd /home/ubuntu/hsc-borsa-analiz
ESKI=$(cat /home/ubuntu/hsc-borsa-yedek/<YEDEK>/eski-sha.txt)
git checkout "$ESKI"                 # veya: git reset --hard "$ESKI"
cp /home/ubuntu/hsc-borsa-yedek/<YEDEK>/backend-config.yaml backend/config.yaml
nohup .venv/bin/python launch_all.py > /tmp/launch_rollback.out 2>&1 &
curl -s http://127.0.0.1:8010/health   # version == $ESKI
# İstenirse stash geri: git stash list && git stash pop
```

## 5) Dokunulmayacaklar

- `users/` (canlı veri, defter, kasa, 2FA sırları, `KILL_SWITCH`), `.env`, `.streamlit/secrets.toml`, `keys/`.
- Mevcut `git stash` kayıtları ve `/home/ubuntu/hsc-borsa-yedek/` arşivleri.
- `allow_real_parameters`/`users/aktif_parametreler.json` oluşturulmaz; `allow_real_orders` açılmaz.

## Riskler

- 29 commit'lik fark büyük; `merge --ff-only` çakışma yaratmaz ama çalışma anında hata olursa geri dönüş yukarıdaki gibidir.
- Sunucuya özel `backend/config.yaml` unutulursa backend `:memory:` ile açılır (mobil oturumlar kaybolur).
- Streamlit yeniden başlatma kısa kesinti yaratır.

**Hakan onayı bekleniyor** (uygulama, SSH bağlantısı ve sunucuya yazma yapılmadı).

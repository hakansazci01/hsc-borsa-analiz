#!/usr/bin/env bash
# HSC Borsa Analiz — Ubuntu tabanli bulut kurulumu
#   - Oracle Cloud Always Free (ARM/aarch64 veya AMD x86)
#   - Google Cloud Free Tier e2-micro (x86_64)
# Ayrintili secenek karsilastirmasi: docs/UCRETSIZ_SUNUCU_SECENEKLERI.md
#
# Kullanim (Oracle instance icinde, SSH ile):
#   bash oracle_kurulum.sh
#
# Notlar:
# - users/ (sirlar, bakiye) ve dist_windows/ REPOYA GIRMEZ; bu betik onlari
#   olusturmaz. Panel ilk acilista kendi yerel dosyalarini kurar.
# - Gercek emir kapisi NO-GO kalir; bu betik yalnizca uygulamayi barindirir.
set -euo pipefail

REPO="${REPO:-https://github.com/hakansazci01/hsc-borsa-analiz.git}"
BRANCH="${BRANCH:-main}"
DIR="${DIR:-$HOME/hsc-borsa-analiz}"
PORT_BACKEND="${PORT_BACKEND:-8010}"
PORT_PANEL="${PORT_PANEL:-8501}"

echo "== 1) Sistem paketleri"
sudo apt-get update -y
sudo apt-get install -y python3-venv python3-pip git nginx curl

echo "== 1b) Swap (1 GB VM'lerde OOM'a karşı stabilite)"
if ! swapon --show | grep -q '/swapfile'; then
  if [ "$(free -m | awk '/Mem:/{print $2}')" -lt 2048 ]; then
    sudo fallocate -l 2G /swapfile
    sudo chmod 600 /swapfile
    sudo mkswap /swapfile
    sudo swapon /swapfile
    grep -q '/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
    echo "2 GB swap etkin"
  fi
fi

echo "== 2) Kaynak kodu ($BRANCH)"
if [ ! -d "$DIR/.git" ]; then
  git clone --branch "$BRANCH" "$REPO" "$DIR"
else
  git -C "$DIR" fetch origin && git -C "$DIR" checkout "$BRANCH" && git -C "$DIR" pull --ff-only
fi
cd "$DIR"

echo "== 3) Python ortami"
python3 -m venv .venv
# shellcheck disable=SC1091
. .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# Backend'in kendi bagimliliklari (kok requirements'ta yok).
# ta-lib sistem kutuphanesi ister ve backend cekirdegi icin zorunlu degil.
if [ -f backend/requirements.txt ]; then
  grep -viE '^[[:space:]]*ta-lib' backend/requirements.txt > /tmp/backend_req.txt || true
  pip install -r /tmp/backend_req.txt || pip install fastapi 'uvicorn[standard]' \
    websockets aiohttp aiofiles python-dotenv pydantic-settings sqlalchemy \
    aiosqlite httpx python-multipart jinja2 email-validator loguru \
    prometheus-client scipy scikit-learn
  pip install greenlet || true   # SQLAlchemy asyncio
fi

mkdir -p users logs

echo "== 4) systemd servisleri"
sudo tee /etc/systemd/system/hsc-app.service >/dev/null <<EOF
[Unit]
Description=HSC Borsa Analiz (backend + panel)
After=network-online.target
Wants=network-online.target

[Service]
# launch_all.py iscileri baslatip cikar; forking + RemainAfterExit servisi
# ayakta tutar (Type=simple tum cgroup'u oldururdu).
Type=forking
RemainAfterExit=yes
User=$USER
WorkingDirectory=$DIR
Environment=PYTHONUNBUFFERED=1
Environment=MALLOC_ARENA_MAX=2
ExecStart=$DIR/.venv/bin/python launch_all.py
Restart=on-failure
RestartSec=10
TimeoutStopSec=30

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable hsc-app.service
sudo systemctl restart hsc-app.service

echo "== 4b) Saglik kontrolu (5 dk'da bir, gerekirse yeniden baslat)"
sudo install -m 755 scripts/hsc-saglik-kontrol.sh /usr/local/bin/hsc-saglik-kontrol.sh
sudo install -m 644 scripts/hsc-saglik-kontrol.service scripts/hsc-saglik-kontrol.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now hsc-saglik-kontrol.timer

echo "== 5) Yerel erisim kontrolu"
sleep 8
curl -fsS "http://127.0.0.1:${PORT_BACKEND}/health" || echo "UYARI: backend henuz yanit vermedi (log: journalctl -u hsc-app -n 100)"
curl -fsSI "http://127.0.0.1:${PORT_PANEL}/" | head -n 1 || echo "UYARI: panel henuz yanit vermedi"

cat <<'SON'

== Kurulum tamam ==
Kontroller:
  systemctl status hsc-app
  journalctl -u hsc-app -f

Uzak erisim (ucretsiz) icin iki secenek:
  A) Cloudflare Quick Tunnel:  cloudflared tunnel --url http://localhost:8501
     (ve backend icin ikinci tunel: cloudflared tunnel --url http://localhost:8010)
  B) Oracle guvenlik listesinde 8501/8010 portlarini YALNIZ kendi IP'ne ac
     (0.0.0.0/0 degil) + nginx ters vekil + Let's Encrypt.

GUVENLIK: Gercek emir kapisi varsayilan NO-GO'dur; burada acilmaz.
SON

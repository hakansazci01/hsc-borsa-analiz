#!/usr/bin/env bash
# HSC saglik kontrolu: panel ve backend yanit vermiyorsa servisi yeniden baslat.
# systemd timer (hsc-saglik-kontrol.timer) 5 dakikada bir calistirir.
set -u

if ! curl -fsS -m 10 http://127.0.0.1:8010/health >/dev/null 2>&1; then
    logger -t hsc "backend :8010 yanit yok"
    systemctl restart hsc-app
    exit 0
fi
if ! curl -fsS -m 10 http://127.0.0.1:8501/_stcore/health >/dev/null 2>&1; then
    logger -t hsc "panel :8501 yanit yok"
    systemctl restart hsc-app
    exit 0
fi
exit 0

"""Hücresel erişim için cloudflared tünellerini başlatır ve URL'leri kaydeder.

Kullanım:
    .venv\\Scripts\\python.exe scripts/tunnel_baslat.py

- 8010 (mobil API) ve 8501 (panel) için iki HTTPS tüneli açar.
- Zaten çalışan tünel varsa yeniden başlatmaz, mevcut URL'i kullanır.
- URL'leri users/public_tunnel.json dosyasına yazar (sır içermez).
- NO-GO: bu yalnızca bağlantı adresidir; emir yetkisi vermez.
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import time
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
CF = ROOT / "tools" / "cloudflared.exe"
OUT = ROOT / "users" / "public_tunnel.json"
URL_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")

HEDEFLER = {"api": 8010, "ui": 8501}


def _log(ad: str) -> pathlib.Path:
    return ROOT / "users" / f"tunnel_{ad}.log"


def _mevcut_url(ad: str) -> str | None:
    try:
        metin = _log(ad).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    bulunan = URL_RE.findall(metin)
    return bulunan[-1] if bulunan else None


def _baslat(ad: str, port: int) -> None:
    giris = (ROOT / "users" / f"tunnel_{ad}.log").open("w", encoding="utf-8")
    subprocess.Popen(
        [str(CF), "tunnel", "--url", f"http://127.0.0.1:{port}", "--no-autoupdate"],
        stdout=subprocess.DEVNULL, stderr=giris,
        creationflags=0x00000008 | 0x00000200,  # DETACHED | NEW_GROUP
    )


def _calisan_var() -> bool:
    """Gerçekten çalışan bir cloudflared süreci var mı? (log tek başına yetmez)"""
    try:
        import psutil

        for p in psutil.process_iter(["name"]):
            if "cloudflared" in (p.info.get("name") or "").lower():
                return True
    except Exception:
        pass
    return False


def main() -> dict[str, Any]:
    if not CF.exists():
        raise SystemExit(f"cloudflared yok: {CF}")
    urls: dict[str, str] = {}
    calisan = _calisan_var()
    for ad, port in HEDEFLER.items():
        # Eski logdaki URL yalnızca süreç gerçekten çalışıyorsa geçerli.
        url = _mevcut_url(ad) if calisan else None
        if not url:
            _baslat(ad, port)
            for _ in range(45):
                time.sleep(2)
                url = _mevcut_url(ad)
                if url:
                    break
        if url:
            urls[ad] = url
    kayit = {"updated_at": time.strftime("%Y-%m-%dT%H:%M:%S"), **urls,
             "not": "HTTPS tünel adresleri; emir yetkisi DEĞİL · NO-GO",
             "live_allowed": False}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(kayit, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(kayit, ensure_ascii=False, indent=2))
    return kayit


if __name__ == "__main__":
    main()

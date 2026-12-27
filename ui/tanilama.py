"""Tanılama paketi — Hakan'ın tek dosyayla destek verebilmesi için.

Üretilen Markdown YALNIZ şunları taşır: sürüm/commit, `/health` alanları,
çalışma süresi, işletim sistemi, maskelenmiş son log satırları, sır içermeyen
durum dosyası özetleri (boyut/satır/son değişiklik) ve maskelenmiş son hatalar.
Dosyaların ham içeriği paketlenmez; kasa/sır dosyaları hiç OKUNMAZ.

Paket diske kendiliğinden yazılmaz; paneldeki indirme düğmesi üretir.
"""
from __future__ import annotations

import json
import os
import platform
import re
import subprocess
import time
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
MASKE = "[MASKELENDİ]"
BOYUT_SINIRI = 2_000_000
LOG_SATIR = 200
HATA_SATIR = 20

#: Maskelenen alan adları (kodda TEK liste).
MASKE_ALANLARI = (
    "password", "passwd", "parola", "secret", "token", "api_key", "apikey",
    "cookie", "authorization", "private_key", "master_key", "consent",
    "x-hsc-token",
)
#: Okunmasına İZİN verilen durum dosyaları (sır dosyaları asla girmez).
DURUM_DOSYALARI = ("users/koruma_surucusu.json", "users/takilma_kalp.jsonl")
#: Özet için okunacak loglar.
LOG_DOSYALARI = ("users/autostart.log", "users/backend.log",
                 "users/launch_app.log", "users/takilma_kalp.jsonl",
                 "users/kill_switch.log")
_SIR_YOL = re.compile(
    r"(?i)[^\s\"']*(accounts_vault|totp_2fa|totp_master|admin_master|"
    r"consent_secret|secrets\.toml|\.env)[^\s\"']*")


def maskele(metin: Any) -> str:
    """Parola/anahtar/token/çerez/e-posta/uzun hex-base64 ve kasa yollarını gizle."""
    s = str(metin)
    for alan in MASKE_ALANLARI:
        s = re.sub(
            rf"(?i)({re.escape(alan)}\s*[\"']?\s*[:=]\s*)"
            r"(\"[^\"]*\"|'[^']*'|[^\s,;}\]]+)",
            lambda m: m.group(1) + MASKE, s)
    s = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", MASKE, s)
    s = re.sub(r"\b[A-Fa-f0-9]{32,}\b", MASKE, s)
    s = re.sub(r"\b[A-Za-z0-9+/]{32,}={0,2}\b", MASKE, s)
    s = _SIR_YOL.sub(MASKE, s)
    return s


def _kok(kok: Path | str | None) -> Path:
    return Path(kok) if kok is not None else ROOT


def _oku_satirlar(p: Path, n: int) -> list[str]:
    try:
        ham = p.read_bytes()
    except OSError:
        return []
    return [maskele(x.decode("utf-8", errors="replace"))
            for x in ham.splitlines()[-int(n):]]


def log_ozeti(kok: Path | str | None = None, n: int = LOG_SATIR,
              dosyalar: tuple[str, ...] = LOG_DOSYALARI) -> dict[str, list[str]]:
    base = _kok(kok)
    return {ad: _oku_satirlar(base / ad, n) for ad in dosyalar}


def son_hatalar(kok: Path | str | None = None, n: int = HATA_SATIR) -> list[str]:
    base = _kok(kok)
    out: list[str] = []
    for ad in LOG_DOSYALARI:
        for satir in reversed(_oku_satirlar(base / ad, LOG_SATIR)):
            if any(x in satir.upper() for x in ("HATA", "UYARI", "ERROR",
                                               "WARNING", "FAILED")):
                out.append(f"{ad}: {satir.strip()}")
                if len(out) >= int(n):
                    return out
    return out


def durum_istatistikleri(kok: Path | str | None = None,
                         dosyalar: tuple[str, ...] = DURUM_DOSYALARI
                         ) -> list[dict[str, Any]]:
    """SIR İÇERMEYEN özet: boyut, satır, son değişiklik. İçerik döndürülmez."""
    base = _kok(kok)
    out: list[dict[str, Any]] = []
    for ad in dosyalar:
        p = base / ad
        try:
            st = p.stat()
            satir = sum(1 for _ in p.open("rb"))
        except OSError:
            continue
        out.append({"ad": ad, "boyut": int(st.st_size), "satir": int(satir),
                    "son": time.strftime("%Y-%m-%d %H:%M:%S",
                                         time.localtime(st.st_mtime))})
    return out


def sistem_bilgisi() -> dict[str, Any]:
    try:
        sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"],
                             cwd=str(ROOT), capture_output=True, text=True,
                             timeout=3).stdout.strip()
    except Exception:
        sha = ""
    try:
        import psutil

        sure = time.time() - float(psutil.Process(os.getpid()).create_time())
    except Exception:
        sure = None
    health: dict[str, Any] = {}
    try:
        _api = os.environ.get("HSC_API_URL", "http://127.0.0.1:8010").rstrip("/")
        with urllib.request.urlopen(_api + "/health",
                                    timeout=1.5) as r:
            d = json.loads(r.read().decode("utf-8"))
            if isinstance(d, dict):
                health = {k: d.get(k) for k in (
                    "ok", "status", "paper_only", "live_allowed", "version",
                    "timestamp")}
    except Exception:
        health = {"ok": None, "neden": "health okunamadi"}
    return {"commit": sha or "bilinmiyor", "os": platform.system(),
            "python": platform.python_version(),
            "calisma_sn": None if sure is None else round(sure, 1),
            "health": health}


def paket_olustur(kok: Path | str | None = None, *,
                  log_satir: int = LOG_SATIR,
                  boyut_siniri: int = BOYUT_SINIRI) -> str:
    """Maskelenmiş tek Markdown metni üret (diske yazmaz)."""
    bilgi = sistem_bilgisi()
    durum = durum_istatistikleri(kok)
    hatalar = son_hatalar(kok)
    logs = log_ozeti(kok, log_satir)
    parcalar = [
        "# HSC Tanılama Paketi",
        f"- üretim: {time.strftime('%Y-%m-%d %H:%M:%S')}",
        f"- commit: {bilgi['commit']} · OS: {bilgi['os']} · Python: {bilgi['python']}",
        f"- panel çalışma süresi: {bilgi['calisma_sn']} sn",
        f"- /health: {json.dumps(bilgi['health'], ensure_ascii=False)}",
        "",
        "## Durum dosyaları (yalnız sır içermeyen özet)",
        "| dosya | boyut | satır | son değişiklik |",
        "|---|---|---|---|",
    ]
    if durum:
        parcalar += [f"| {d['ad']} | {d['boyut']} | {d['satir']} | {d['son']} |"
                     for d in durum]
    else:
        parcalar.append("| veri yok | — | — | — |")
    parcalar += ["", "## Son hatalar / uyarılar (maskeli)"]
    parcalar += [f"- {x}" for x in hatalar] or ["- veri yok"]
    for ad, satirlar in logs.items():
        parcalar += ["", f"## Log: {ad} (son {len(satirlar)} satır, maskeli)",
                     "```"]
        parcalar += satirlar or ["veri yok"]
        parcalar.append("```")
    metin = "\n".join(parcalar) + "\n"
    ham = metin.encode("utf-8")
    if len(ham) > int(boyut_siniri):
        kes = ham[:max(0, int(boyut_siniri) - 120)].decode("utf-8", errors="ignore")
        metin = kes + "\n\n[... boyut sınırı nedeniyle kısaltıldı ...]\n"
    return metin

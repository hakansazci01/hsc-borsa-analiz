"""8c/P0-66 devamı — panel ana sayfa SAĞLIK ŞERİDİ.

Beş kart: API /health, panel :8501, koruma turu, açık pozisyon sayısı, son hata.
Her kart dört durumdan birini taşır: ``yukleniyor`` (render anı), ``ok``,
``hata`` (istisna metni) veya ``bos`` (veri yok). Ağ çağrısı kısa zaman aşımlı;
sır dosyası okunmaz.
"""
from __future__ import annotations

import json
import os
import socket
import time
import urllib.request
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent
KORUMA = ROOT / "users" / "koruma_surucusu.json"
AUTOSTART = ROOT / "users" / "autostart.log"
# Docker/uzak kurulumda API başka servis adındadır (ör. http://api:8010).
# Varsayılan yerel kurulum aynen korunur.
API_BASE = os.environ.get("HSC_API_URL", "http://127.0.0.1:8010").rstrip("/")
HEALTH_URL = API_BASE + "/health"
PANEL_PORT = 8501


def health_kaynagi() -> dict[str, Any]:
    with urllib.request.urlopen(HEALTH_URL, timeout=1.5) as r:
        veri = json.loads(r.read().decode("utf-8"))
    return veri if isinstance(veri, dict) else {}


def panel_kaynagi() -> dict[str, Any]:
    with socket.create_connection(("127.0.0.1", PANEL_PORT), timeout=0.5):
        return {"port": PANEL_PORT}


def koruma_kaynagi() -> dict[str, Any]:
    veri = json.loads(KORUMA.read_text(encoding="utf-8"))
    if not isinstance(veri, dict):
        return {}
    return {"tur": int(veri.get("tur") or 0), "at": veri.get("at")}


def pozisyon_kaynagi() -> int:
    from ui import state_store

    return int(state_store.central_position_count())


def son_hata_kaynagi() -> str:
    try:
        satirlar = AUTOSTART.read_text(encoding="utf-8").splitlines()
    except OSError:
        return ""
    for satir in reversed(satirlar):
        if any(x in satir.upper() for x in ("BAŞARISIZ", "HATA", "UYARI")):
            return satir.strip()
    return ""


def _health(d: dict[str, Any]) -> str:
    return (f"{'200 OK' if d.get('ok') else 'HATA'}"
            f" · sürüm {d.get('version') or '?'}")


def _panel(d: dict[str, Any]) -> str:
    return f"port {d.get('port')} açık"


def _koruma(d: dict[str, Any]) -> str:
    at = float(d.get("at") or 0)
    yas = max(0, int(time.time() - at)) if at else None
    return f"tur {d.get('tur')}" + (f" · {yas} sn önce" if yas is not None else "")


def _pozisyon(d: Any) -> str:
    return f"{int(d)} pozisyon"


def _son_hata(d: Any) -> str:
    return str(d)[:120]


#: (ad, varsayılan kaynak, değer biçimlendirici)
TANIMLAR: tuple[tuple[str, Callable[[], Any], Callable[[Any], str]], ...] = (
    ("API /health", health_kaynagi, _health),
    ("Panel :8501", panel_kaynagi, _panel),
    ("Koruma turu", koruma_kaynagi, _koruma),
    ("Açık pozisyon", pozisyon_kaynagi, _pozisyon),
    ("Son hata", son_hata_kaynagi, _son_hata),
)


def kart(ad: str, fn: Callable[[], Any], bicim: Callable[[Any], str]) -> dict[str, Any]:
    """Tek kart: kaynak hatası → hata, boş → bos, aksi halde ok."""
    try:
        veri = fn()
    except Exception as exc:  # noqa: BLE001 - her kaynak hatası aynı karta düşer
        return {"ad": ad, "durum": "hata", "deger": "—",
                "detay": f"{type(exc).__name__}: {exc}"[:160]}
    if veri is None or veri == "" or veri == {} or veri == []:
        return {"ad": ad, "durum": "bos", "deger": "—", "detay": "veri yok"}
    try:
        deger = bicim(veri)
    except Exception as exc:  # noqa: BLE001
        return {"ad": ad, "durum": "hata", "deger": "—",
                "detay": f"bicim: {type(exc).__name__}"}
    return {"ad": ad, "durum": "ok", "deger": deger, "detay": ""}


def topla(kaynaklar: dict[str, Callable[[], Any]] | None = None) -> list[dict[str, Any]]:
    """Beş kartı topla; testler kaynakları sözlükle değiştirir (anahtar: ad)."""
    k = kaynaklar or {}
    return [kart(ad, k.get(ad, fn), bicim) for ad, fn, bicim in TANIMLAR]

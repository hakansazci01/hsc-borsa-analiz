"""OTONOM KONTROL MERKEZİ — tüm veri/süreç sahipliği tek dosyada.

Kullanıcı yetkiyi devretti: araştırma → kod → test → dağıtım → izleme →
rapor döngüsünün tamamı otonom yürür. Bu modül saatlik olarak:

- kritik süreçleri (psutil),
- kritik durum dosyalarının varlığı/yaşı/boyutu,
- asistan akışlarının son kayıt zamanı,
- merkezi kapı ve kanıt durumunu

`users/otonom_kontrol.json` dosyasına yazar. Sır (token/chat ID/API anahtarı)
ASLA yazılmaz; yalnızca dosya adı, boyut, yaş ve durum.
"""
from __future__ import annotations

import json
import pathlib
import time
from typing import Any

from ui import autonomous_ops as ops
from ui import state_store

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "users" / "otonom_kontrol.json"

PROCESS_PATTERNS = (
    "ui.olasilik_motor", "ui.tr_runner", "ui.watchdog_runner",
    "ui.autonomous", "ui.autonomous_scheduler",
    # P0-27 — süreçten bağımsız koruma sürücüsü.
    "backend.app.services.koruma_surucusu",
)

STATE_FILES = (
    "olasilik_motor_state.json", "olasilik_motor_ledger.jsonl",
    "btc_asistan_state.json", "btc_asistan_state_ETH_TRY.json",
    "telegram_feed.json", "telegram_state.json",
    "strategy_research.json", "hyperopt_state.json",
    "edge_verdict.json", "otonom_yetki.json", "error_events.jsonl",
    "btc_asistan.log", "olasilik_motor.log",
)


def _file_info(name: str) -> dict[str, Any]:
    p = ROOT / "users" / name
    try:
        if not p.exists():
            return {"var": False}
        st = p.stat()
        return {
            "var": True,
            "bayt": int(st.st_size),
            "yas_sn": max(0, int(time.time() - st.st_mtime)),
        }
    except OSError:
        return {"var": False, "hata": "okunamadi"}


def snapshot() -> dict[str, Any]:
    """Tek komuta görüntüsü (ağ isteği YOK; yalnızca yerel kanıt)."""
    surecler = {}
    for p in PROCESS_PATTERNS:
        try:
            alive, pid, basla = ops.process_state(p)
            surecler[p] = {"calisiyor": bool(alive), "pid": pid, "baslangic": basla}
        except Exception as exc:
            surecler[p] = {"calisiyor": False, "hata": type(exc).__name__}

    kapi: dict[str, Any] = {}
    try:
        from ui import order_gate as og

        st = og.status()
        kapi = {
            "go": bool(st.get("go")),
            "paper_only": bool(st.get("paper_only", True)),
            "verdict": st.get("verdict"),
            "kaynak": st.get("kaynak"),
        }
    except Exception as exc:
        kapi = {"hata": type(exc).__name__}

    return {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "surecler": surecler,
        "dosyalar": {name: _file_info(name) for name in STATE_FILES},
        "kapi": kapi,
        "otonom": True,
        "insan_onayi_gerekli": False,
        "live_allowed": False,
        "verdict": "NO-GO",
        "not": "kanit yoksa kapı açılmaz; otomasyon yalnızca kanıt üretir ve izler",
    }


def run() -> dict[str, Any]:
    """Anlık görüntüyü alıp atomik olarak diske yazar (scheduler/sağlık için)."""
    data = snapshot()
    try:
        state_store.atomic_write_json(OUT, data)
    except Exception:
        pass
    return data

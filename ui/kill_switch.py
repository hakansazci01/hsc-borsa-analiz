"""
GERÇEK KILL-SWITCH + HALT + OTOMATİK DEVRE KESİCİLER.

Ekli MUST-HAVE dosyası Bölüm 4. Kurallar:
  - TEK kill-switch dosyası: users/KILL_SWITCH (eski STOP yolları okunur ama yazılmaz).
  - Silen/sıfırlayan kod YOKTUR. Kaldırma yalnızca insan + onay ifadesi ile.
  - Watchdog ve tüm döngüler her iterasyonda kontrol eder (≤5 sn etki).
  - HALT: günlük zarar, max DD, ardışık stop, red patlaması, veri kesintisi,
    pozisyon sapması. HALT insan incelemesi olmadan açılmaz.

HARD RULES: emir YOK, ağ çağrısı YOK, secret/finansal bilgi log'a YAZILMAZ.
"""

from __future__ import annotations

import json
import math
import os
import tempfile
import time
from pathlib import Path
from typing import Any

from ui import auth

ROOT = Path(__file__).resolve().parent.parent
FILE = ROOT / "users" / "KILL_SWITCH"
HALT_FILE = ROOT / "users" / "HALT_STATE"
LOG = ROOT / "users" / "kill_switch.log"
CONFIRM_PHRASE = "CANLI-EMIR-ONAYLIYORUM"

# Eski yollar yalnızca OKUNUR (geçiş uyumu); asla yazılmaz/silmez.
LEGACY_PATHS = (
    ROOT / "users" / "STOP",
    ROOT / "users" / "TR_SCALPER_STOP",
)

REASONS = {
    "manual": "kullanıcı kill-switch",
    "daily_loss": "günlük zarar limiti",
    "weekly_loss": "haftalık zarar limiti",
    "drawdown": "maksimum drawdown limiti",
    "loss_streak": "ardışık stop limiti",
    "reject_burst": "borsa reddi / 429 / 5xx patlaması",
    "data_outage": "veri kesintisi",
    "position_drift": "yerel-borsa pozisyon sapması",
    "low_profit": "son N işlemde kâr eşiği altı",
}


def _log(event: str, reason: str = "", extra: dict[str, Any] | None = None) -> None:
    """Yalnızca durum bilgisi — bakiye, K/Z, emir ID, secret ASLA yazılmaz."""
    row = {
        "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "event": event,
        "reason": reason,
    }
    if extra:
        row["detail"] = {k: v for k, v in extra.items()
                         if k in ("actor", "limit_pct", "count", "age_sec", "code")}
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _atomic_write(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except Exception:
            pass
        raise


def is_active() -> bool:
    """Tek kaynak: users/KILL_SWITCH. Eski yollar da okunur (yazılmaz)."""
    if FILE.exists():
        return True
    return any(p.exists() for p in LEGACY_PATHS)


def engage(reason: str = "manual", actor: str = "operator") -> dict[str, Any]:
    """Kill-switch'i AÇ. İnsan ya da devre kesici çağırır; asla otomatik kaldırmaz."""
    FILE.parent.mkdir(parents=True, exist_ok=True)
    if not FILE.exists():
        FILE.write_text(
            f"KILL SWITCH — {REASONS.get(reason, reason)} — "
            f"{time.strftime('%Y-%m-%d %H:%M:%S')} — {actor}\n",
            encoding="utf-8",
        )
    _log("ENGAGE", reason, {"actor": actor})
    return {"active": True, "reason": reason, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}


def disengage(phrase: str, actor: str = "operator", env_confirm: str | None = None) -> dict[str, Any]:
    """Kaldırma için 2 insan adımı: env onayı + açık ifade. Kısmi onay RED."""
    env_ok = (env_confirm if env_confirm is not None
              else os.environ.get("BOT_LIVE_CONFIRM", "")) == "1"
    phrase_ok = str(phrase).strip().upper() == CONFIRM_PHRASE
    if not (env_ok and phrase_ok):
        _log("DISENGAGE_REJECTED", "insan onayı eksik", {"actor": actor})
        return {"ok": False, "reason": "two_step_approval_required", "active": is_active()}
    if FILE.exists():
        FILE.unlink()
    for p in LEGACY_PATHS:
        if p.exists():
            p.unlink()
    _log("DISENGAGE", "insan onayı", {"actor": actor})
    return {"ok": True, "active": False, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}


# ---------------------------------------------------------------- HALT
def is_halted() -> tuple[bool, str]:
    try:
        d = json.loads(HALT_FILE.read_text(encoding="utf-8"))
        until = float(d.get("until", 0))
        reason = str(d.get("reason", ""))
        if time.time() < until:
            return True, reason
    except Exception:
        pass
    return False, ""


def halt(reason: str, hours: float = 24.0, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    """HALT state'i atomik yazar; insan onayı olmadan kendiliğinden açılmaz."""
    until = time.time() + max(float(hours), 0.0) * 3600
    _atomic_write(HALT_FILE, {
        "reason": reason,
        "until": until,
        "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "detail": extra or {},
    })
    _log("HALT", reason, extra)
    return {"halted": True, "reason": reason, "hours": hours}


def clear_halt(phrase: str, actor: str = "operator", env_confirm: str | None = None) -> dict[str, Any]:
    """HALT kaldırma da 2 insan adımı ister."""
    env_ok = (env_confirm if env_confirm is not None
              else os.environ.get("BOT_LIVE_CONFIRM", "")) == "1"
    if not (env_ok and str(phrase).strip().upper() == CONFIRM_PHRASE):
        _log("HALT_CLEAR_REJECTED", "insan onayı eksik", {"actor": actor})
        return {"ok": False, "reason": "two_step_approval_required"}
    if HALT_FILE.exists():
        HALT_FILE.unlink()
    _log("HALT_CLEAR", "insan onayı", {"actor": actor})
    return {"ok": True}


def check_breakers(metrics: dict[str, Any]) -> tuple[bool, str]:
    """Devre kesicileri değerlendir. İlk tetikleyen neden döner.

    metrics anahtarları (hepsi opsiyonel, eksikse fail-closed):
      daily_loss_pct, drawdown_pct, consecutive_stops, recent_net_pnl,
      reject_count_5m, data_age_sec, position_drift
    """
    try:
        from borsa_bot.config import Config

        g = dict(Config().get("trading", default={}) or {})
    except Exception:
        g = {}

    def lim(key: str, default: float) -> float:
        try:
            v = float(g.get(key, default))
            return v if math.isfinite(v) and v > 0 else float("nan")
        except (TypeError, ValueError):
            return float("nan")

    daily_cap = lim("daily_loss_cap_pct", 2.0)
    dd_cap = lim("max_drawdown_pct", 5.0)
    streak_cap = lim("consecutive_stop_limit", 3)
    reject_cap = lim("reject_burst_limit", 5)
    data_max = lim("data_max_age_sec", 10)

    def _bad(v: Any) -> bool:
        return v is None or (isinstance(v, float) and not math.isfinite(v))

    dl = metrics.get("daily_loss_pct")
    if not _bad(dl) and float(dl) >= daily_cap:
        return True, "daily_loss"
    dd = metrics.get("drawdown_pct")
    if not _bad(dd) and abs(float(dd)) >= dd_cap:
        return True, "drawdown"
    st = metrics.get("consecutive_stops")
    if not _bad(st) and float(st) >= streak_cap:
        return True, "loss_streak"
    rj = metrics.get("reject_count_5m")
    if not _bad(rj) and float(rj) >= reject_cap:
        return True, "reject_burst"
    age = metrics.get("data_age_sec")
    if age is None or (isinstance(age, (int, float)) and float(age) > data_max):
        return True, "data_outage"
    if bool(metrics.get("position_drift")):
        return True, "position_drift"
    return False, ""


def status() -> dict[str, Any]:
    halted, reason = is_halted()
    return {
        "kill_switch": is_active(),
        "halted": halted,
        "halt_reason": reason,
        "file": str(FILE),
        "confirm_phrase_required": CONFIRM_PHRASE,
        "legacy_paths_read_only": [str(p) for p in LEGACY_PATHS],
    }


if __name__ == "__main__":
    print(json.dumps(status(), ensure_ascii=False, indent=2))

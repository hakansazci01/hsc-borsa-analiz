"""ÇİHAZ AYNASI — mobil ↔ masaüstü çift yönlü oturum aynası ve kontrolü.

Mimari:
- Her iki cihaz da aynı Streamlit sunucusuna bağlanır (PC).
- Ortak katman: `users/session_mirror.jsonl` (olay akışı) + `users/session_commands.json` (komut kuyruğu).
- Cihaz kimliği: URL query param `?device=mobil|masaustu` (APK/EXE bunu otomatik ekler).
- Her sayfa gezinmesi/aksiyon olay olarak yazılır; diğer cihaz 1 sn'de bir okur.
- Komut kuyruğu ile cihazlar birbirine yönlendirme/isteğ gönderebilir.

HARD RULES: emir YOK (ticari emir), ağ YOK (sadece dosya), canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import json
import threading
import time
import uuid
from typing import TYPE_CHECKING, Any

from ui import auth

if TYPE_CHECKING:
    from pathlib import Path

EVENTS = auth.USERS_DIR / "session_mirror.jsonl"
COMMANDS = auth.USERS_DIR / "session_commands.json"
_LOCK = threading.RLock()

DEVICE_MOBILE = "MOBİL"
DEVICE_DESKTOP = "MASAÜSTÜ"
KNOWN_DEVICES = (DEVICE_MOBILE, DEVICE_DESKTOP)

# Kontrol yetkileri —neticidir: sadece okunur yönlendirme/isteğ.
ALLOWED_ACTIONS = ("navigate", "status_request", "focus_page", "pause_monitor",
                   "alert_notify")  # ::DEV107 salt bildirim — emir DEĞİL


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def _read_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def device_from_query(param: Any) -> str:
    value = str(param or "").strip().lower()
    if value in ("mobil", "mobile", "android", "phone"):
        return DEVICE_MOBILE
    if value in ("masaustu", "masaüstü", "desktop", "pc", "windows"):
        return DEVICE_DESKTOP
    return ""


def session_device(device: str = "") -> str:
    """Oturum için cihaz adı — query param yoksa masaüstü varsayılır."""
    found = device_from_query(device)
    return found or DEVICE_DESKTOP


def log_event(device: str, action: str, detail: Any = "", *, user: str = "") -> dict[str, Any]:
    event = {
        "id": uuid.uuid4().hex[:12],
        "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "ts": time.time(),
        "device": str(device),
        "action": str(action)[:80],
        "detail": str(detail)[:200],
        "user": str(user or "")[:40],
    }
    with _LOCK:
        EVENTS.parent.mkdir(parents=True, exist_ok=True)
        with EVENTS.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(event, ensure_ascii=False) + "\n")
    return event


def read_events(limit: int = 40, since_ts: float = 0.0) -> list[dict[str, Any]]:
    try:
        lines = EVENTS.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for line in lines[-max(limit * 3, 120):]:
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if float(e.get("ts", 0)) >= since_ts:
            out.append(e)
    return out[-limit:]


def send_command(source: str, target: str, action: str, payload: Any = "") -> dict[str, Any]:
    if action not in ALLOWED_ACTIONS:
        return {"ok": False, "reason": "command:izin_verilmedi", "live_allowed": False}
    if target == source:
        return {"ok": False, "reason": "command:kendi_cihazina", "live_allowed": False}
    cmd = {
        "id": uuid.uuid4().hex[:12],
        "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "ts": time.time(),
        "from": str(source), "to": str(target),
        "action": action, "payload": str(payload)[:120],
        "status": "pending",
    }
    with _LOCK:
        data = _read_json(COMMANDS, {"commands": []})
        cmds = data.get("commands", []) if isinstance(data, dict) else []
        cmds = [c for c in cmds if c.get("status") != "done"][-40:]
        cmds.append(cmd)
        _write_json(COMMANDS, {"commands": cmds})
    log_event(source, f"komut:{action}", f"→ {target}: {payload}")
    return {"ok": True, "command": cmd, "live_allowed": False}


def poll_commands(device: str) -> list[dict[str, Any]]:
    """Cihaza gelen bekleyen komutlar (okunur, silinmez — denetim için)."""
    data = _read_json(COMMANDS, {"commands": []})
    cmds = data.get("commands", []) if isinstance(data, dict) else []
    return [c for c in cmds if c.get("to") == device and c.get("status") == "pending"]


def apply_command(command: dict[str, Any]) -> dict[str, Any]:
    """Komutu cihazda gerçekten uygula (salt okunur yönlendirme/isteğ).

    Aynı komut iki kez çalışmaz (idempotent): status 'done' ise tekrar uygulanmaz.
    10 sn'den eski komut timeout olarak işaretlenir, uygulanmaz.
    """
    if not isinstance(command, dict):
        return {"ok": False, "reason": "apply:gecersiz_komut", "live_allowed": False}
    cid = str(command.get("id", ""))
    status = str(command.get("status", ""))
    if status == "done":
        return {"ok": True, "applied": False, "reason": "apply:zaten_uygulandi",
                "live_allowed": False}
    age = time.time() - float(command.get("ts", 0) or 0)
    if age > 10.0:
        mark_done(cid)
        return {"ok": True, "applied": False, "timeout": True,
                "reason": "apply:10sn_timeout", "live_allowed": False}
    action = command.get("action")
    payload = str(command.get("payload", ""))
    applied = {
        "navigate": f"sayfa isteği kaydedildi: {payload}",
        "status_request": "durum isteği kaydedildi (durum/net/NO-GO)",
        "focus_page": f"odak isteği kaydedildi: {payload}",
        "pause_monitor": "izleme duraklatma isteği kaydedildi",
    }.get(action, "")
    if not applied:
        return {"ok": False, "reason": "apply:bilinmeyen_eylem", "live_allowed": False}
    log_event(str(command.get("to", "")), f"apply:{action}", applied[:120])
    mark_done(cid)
    return {"ok": True, "applied": True, "detail": applied,
            "command_id": cid, "live_allowed": False}


def auto_acknowledge(device: str) -> dict[str, Any]:
    """Cihaz kendi komutlarını okuyunca otomatik 'görüldü' işareti bırakır.

    Kullanıcı elle 'Tamamlandı' yapmak zorunda kalmasın; ama komut kuyruğu
    denetim için silinmez — sadece status 'seen' olur.
    """
    changes = 0
    with _LOCK:
        data = _read_json(COMMANDS, {"commands": []})
        cmds = data.get("commands", []) if isinstance(data, dict) else []
        for c in cmds:
            if c.get("to") == device and c.get("status") == "pending":
                c["status"] = "seen"
                c["seen_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
                changes += 1
        if changes:
            _write_json(COMMANDS, {"commands": cmds})
    return {"ok": True, "acknowledged": changes, "live_allowed": False}


def all_commands() -> list[dict[str, Any]]:
    """Denetim için tüm komutlar (pending/seen/done dahil)."""
    data = _read_json(COMMANDS, {"commands": []})
    return data.get("commands", []) if isinstance(data, dict) else []


def mark_done(command_id: str) -> bool:
    with _LOCK:
        data = _read_json(COMMANDS, {"commands": []})
        cmds = data.get("commands", []) if isinstance(data, dict) else []
        changed = False
        for c in cmds:
            if c.get("id") == command_id:
                c["status"] = "done"
                changed = True
        if changed:
            _write_json(COMMANDS, {"commands": cmds})
        return changed


def mirror_state(device: str, limit: int = 30) -> dict[str, Any]:
    """Tek çağrıda ayna durumu: olaylar + bekleyen komutlar."""
    events = read_events(limit)
    commands = poll_commands(device)
    other = DEVICE_MOBILE if device == DEVICE_DESKTOP else DEVICE_DESKTOP
    other_events = [e for e in events if e.get("device") == other][-10:]
    return {
        "ok": True, "device": device, "other": other,
        "other_events": other_events, "pending_commands": commands,
        "total_events": len(events), "live_allowed": False,
    }

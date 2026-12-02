"""ARDIŞIK CİHAZ AYNASI — sıralı, idempotent, denetlenebilir komut akışı.

SORUN (tespit edildi): auto_acknowledge komutu pending→seen yapıyordu, ama
poll_commands sadece pending döndürüyordu → otomatik uygulama hiç çalışmıyordu.

YENİ SIRALI DURUM MAKİNESİ (Meta ::SIRA + ::SIRA2):
    pending  --görüldü-->  seen  --uygulandı-->  done
  - seq: monoton sıra no — diskde kalıcı, yeniden başlatmada kaldığı yerden
  - sadece sıradaki (en küçük seq) komut uygulanır, atlanmaz
  - GÖRÜLEN komut ASLA timeout'a düşmez (komut kaybı yok)
  - her cihaz 2 sn'de heartbeat yazar; 6 sn sessizlik = çevrimdışı
  - tüm geçişler olay akışına yazılır (denetim)

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import json
import threading
import time
import uuid
from pathlib import Path
from typing import Any

from ui import auth

EVENTS = auth.USERS_DIR / "session_mirror.jsonl"
COMMANDS = auth.USERS_DIR / "session_commands.json"
HEARTBEATS = auth.USERS_DIR / "mirror_heartbeats.json"
DEVICE_FILE = auth.USERS_DIR / "mirror_devices.json"
REPLIES = auth.USERS_DIR / "mirror_replies.jsonl"
_LOCK = threading.RLock()

PENDING, SEEN, DONE, TIMEOUT = "pending", "seen", "done", "timeout"
ACTIVE = (PENDING, SEEN)
# Görülen (seen) komut ASLA timeout'a düşmez — cihaz geri dönünce sırayla uygulanır.
# Sadece hiç görülmemiş, 24 saatten eski komutlar "terk edilmiş" sayılır.
ABANDON_AFTER_SEC = 86400.0
# ::DEV107 — fiyat bildirimi haber niteliğindedir; 10 dk'dan eski bildirim
# gösterilmez (araştırma: alarm TTL / stale push). Diğer komutlar etkilenmez.
NOTIFY_MAX_AGE_SEC = 600.0
HEARTBEAT_INTERVAL_SEC = 2.0
STALE_AFTER_SEC = 6.0  # 3 atlama = çevrimdışı

DEVICE_MOBILE = "MOBİL"
DEVICE_DESKTOP = "MASAÜSTÜ"
ALLOWED_ACTIONS = ("navigate", "status_request", "focus_page", "pause_monitor",
                   "alert_notify")  # ::DEV107 salt bildirim — emir DEĞİL


def _normalize(cmds: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Eski (seq'siz) komutları güvenli hale getir — geriye dönük uyumluluk.

    Eski session_mirror komutlarında `seq` yoktu. Bunlara negatif seq verilir:
    böylece sıradaki (en küçük seq) olarak önce onlar işlenir ve eski olduğu
    için timeout'a düşer — kuyruk temizlenir, yeni komutların sırası bozulmaz.
    """
    total = len(cmds)
    dirty = False
    for i, c in enumerate(cmds):
        if not isinstance(c, dict):
            cmds[i] = {}
            c = cmds[i]
            dirty = True
        if c.get("seq") is None:
            c["seq"] = i - total  # negatif: eski komutlar önce temizlenir
            dirty = True
        if c.get("status") not in (PENDING, SEEN, DONE, TIMEOUT):
            c["status"] = PENDING
            dirty = True
        for key, default in (("ts", 0.0), ("action", ""), ("from", ""), ("to", ""),
                             ("user", ""),  # ::DEV110 kullanıcı bazlı izolasyon
                             ("id", uuid.uuid4().hex[:12])):
            if key not in c:
                c[key] = default
                dirty = True
        if not isinstance(c.get("history"), list):
            c["history"] = [{"status": c["status"], "at": float(c.get("ts", 0) or 0)}]
            dirty = True
    if dirty:
        _write(cmds)
    return cmds


def _read() -> list[dict[str, Any]]:
    try:
        data = json.loads(COMMANDS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    cmds = data.get("commands", []) if isinstance(data, dict) else []
    return _normalize(cmds) if isinstance(cmds, list) else []


def _write(cmds: list[dict[str, Any]]) -> None:
    COMMANDS.parent.mkdir(parents=True, exist_ok=True)
    tmp = COMMANDS.with_suffix(".tmp")
    tmp.write_text(json.dumps({"commands": cmds}, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    tmp.replace(COMMANDS)


def write_reply(to: str, seq: Any, summary: Any) -> dict[str, Any]:
    """Durum isteğine yanıt yaz (seq başına TEK — idempotent)."""
    key = str(seq)
    with _LOCK:
        seen: set[str] = set()
        if REPLIES.exists():
            for line in REPLIES.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                except (ValueError, TypeError):
                    continue
                if isinstance(obj, dict) and obj.get("to") == to:
                    seen.add(str(obj.get("seq", "")))
        if key in seen:
            return {"ok": True, "duplicate": True, "live_allowed": False}
        REPLIES.parent.mkdir(parents=True, exist_ok=True)
        rec = {"to": str(to), "seq": key, "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
               "ts": time.time(), "summary": str(summary)[:400],
               "live_allowed": False}
        with REPLIES.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {"ok": True, "duplicate": False, "live_allowed": False}


def read_replies(to: str, limit: int = 10) -> list[dict[str, Any]]:
    """Cihaza gelen durum yanıtlarını oku (yeni→eski)."""
    if not REPLIES.exists():
        return []
    out = []
    for line in REPLIES.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(obj, dict) and obj.get("to") == to:
            out.append(obj)
    return out[-int(limit):][::-1]


def _log(device: str, action: str, detail: Any = "") -> None:
    ev = {"id": uuid.uuid4().hex[:12], "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
          "ts": time.time(), "device": device, "action": action,
          "detail": str(detail)[:200], "live_allowed": False}
    with _LOCK:
        with EVENTS.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(ev, ensure_ascii=False) + "\n")


def notify_key(alert: Any, target: str, user: str = "") -> str:
    """::DEV173 — alarm bildirimi için kararlı, alıcıyı içeren anahtar.

    2026 idempotent-consumer kılavuzuna göre anahtar teslimatlar arasında
    değişmemeli, bağımsız alıcıları (cihazları) ayırt etmeli ve uçuşan
    alım zaman damgasından türetilmemelidir. `fired_at` üreticinin olay
    zamanıdır: aynı tetiklemede sabit, gerçek yeniden tetiklemede değişir.
    """
    row = alert if isinstance(alert, dict) else {}
    return "|".join(("alert", str(row.get("id", "")),
                     str(row.get("symbol", "")), str(row.get("fired_at", "")),
                     str(target), str(user or "")))


def enqueue(source: str, target: str, action: str, payload: Any = "",
            user: str = "", idempotency_key: str = "") -> dict[str, Any]:
    if action not in ALLOWED_ACTIONS or source == target:
        return {"ok": False, "reason": "seq:gecersiz_komut", "live_allowed": False}
    key = str(idempotency_key or "")
    with _LOCK:
        cmds = _read()
        if key:
            for c in cmds:
                if (str(c.get("to") or "") == str(target)
                        and str(c.get("user") or "") == str(user or "")
                        and c.get("action") == action
                        and str(c.get("idempotency_key") or "") == key):
                    return {"ok": True, "duplicate": True,
                            "seq": c.get("seq"), "live_allowed": False}
        seq = max(0, max([int(c.get("seq", 0) or 0) for c in cmds], default=0)) + 1
        cmd = {"id": uuid.uuid4().hex[:12], "seq": seq,
               "idempotency_key": key,  # ::DEV173 kuyruk + denetim aynı anahtar
               "at": time.strftime("%Y-%m-%dT%H:%M:%S"), "ts": time.time(),
               "from": str(source), "to": str(target), "action": action,
               "user": str(user or ""),  # ::DEV110 yalnızca bu kullanıcı görür
               "payload": str(payload)[:120], "status": PENDING,
               "history": [{"status": PENDING, "at": time.time()}]}
        cmds.append(cmd)
        _write(cmds)
    _log(source, f"seq:{action}", f"#{seq} → {target}")
    return {"ok": True, "command": cmd, "seq": seq,
            "duplicate": False, "live_allowed": False}


def ack(device: str, user: str = "") -> dict[str, Any]:
    """Hedef cihaz komutları GÖRDÜ → pending→seen (uygulamadan önce)."""
    n = 0
    with _LOCK:
        cmds = _read()
        now = time.time()
        for c in cmds:
            if (c.get("to") == device and c.get("status") == PENDING
                    and str(c.get("user") or "") == str(user or "")):
                c["status"] = SEEN
                # Timeout görülme anından başlar: cihaz biraz geç döndüğünde
                # sıradaki komutlar sırf işlem gecikmesi yüzünden atlanmaz.
                c["seen_ts"] = now
                c.setdefault("history", []).append({"status": SEEN, "at": now})
                n += 1
        if n:
            _write(cmds)
    if n:
        _log(device, "seq:ack", f"{n} komut görüldü")
    return {"ok": True, "acknowledged": n, "live_allowed": False}


def next_for(device: str, user: str = "") -> dict[str, Any]:
    """SIRADAKİ (en küçük seq) aktif komut — atlama yok, ardışık uygulama."""
    active = [c for c in _read() if c.get("to") == device
              and str(c.get("user") or "") == str(user or "")
              and c.get("status") in ACTIVE]
    if not active:
        return {"ok": True, "command": None, "live_allowed": False}
    cmd = min(active, key=lambda c: int(c.get("seq", 0)))
    return {"ok": True, "command": cmd, "seq": cmd.get("seq"),
            "live_allowed": False}


def apply_next(device: str, effect: Any = None, user: str = "") -> dict[str, Any]:
    """Sıradaki komutu uygula → done / timeout. Idempotent ve sıralı.

    Meta ::ONAY20: `effect` verilirse GERÇEK etki uygulanır. Etki başarısızsa
    komut `done` YAZILMAZ, aktif kuyrukta kalır (fail-closed); böylece
    "uygulandı" iddiası ile gerçek etki birbirinden ayrılmaz. Etki yoksa
    eski davranış korunur (geriye dönük uyumluluk).
    """
    item = next_for(device, user)
    cmd = item.get("command")
    if not cmd:
        return {"ok": True, "applied": False, "reason": "seq:bekleyen_yok",
                "live_allowed": False}
    # Meta ::SIRA2: görülen komut asla kaybolmaz. Timeout yalnızca hiç
    # görülmemiş (pending) ve 24 saatten eski terk edilmiş komutlar için.
    seen = cmd.get("status") == SEEN
    age = time.time() - float(cmd.get("ts", 0) or 0)
    stale_notify = (cmd.get("action") == "alert_notify"
                    and age > NOTIFY_MAX_AGE_SEC)
    final = TIMEOUT if ((not seen and age > ABANDON_AFTER_SEC)
                        or stale_notify) else DONE

    if final == DONE and callable(effect):
        # Dual-write: önce kalıcı state yazılır (switch_page script'i kesebilir),
        # etki başarısızsa geri alınır — fail-closed ve idempotent.
        previous = None
        with _LOCK:
            cmds = _read()
            for c in cmds:
                if c.get("id") == cmd.get("id") and c.get("status") in ACTIVE:
                    previous = c.get("status")
                    c["status"] = DONE
                    c.setdefault("history", []).append({"status": DONE, "at": time.time()})
            _write(cmds)
        try:
            outcome = effect(cmd)
        except Exception as exc:
            name = type(exc).__name__
            # Streamlit sayfa değişimi akış kontrolü exception'ı kullanabilir;
            # bu GERÇEK etkidir, geri alınmamalı.
            if "Rerun" in name or "Stop" in name:
                outcome = {"ok": True, "note": "sayfa_degisti"}
            else:
                outcome = {"ok": False, "reason": f"etki_hatasi:{name}"}
        if not isinstance(outcome, dict) or outcome.get("ok") is not True:
            why = str(outcome.get("reason", "etki_basarisiz"))[:120] \
                if isinstance(outcome, dict) else "etki_basarisiz"
            with _LOCK:
                cmds = _read()
                for c in cmds:
                    if c.get("id") == cmd.get("id") and c.get("status") == DONE:
                        c["status"] = previous or SEEN
                        c.setdefault("history", []).append(
                            {"status": c["status"], "at": time.time(),
                             "reason": "etki_basarisiz"})
                _write(cmds)
            _log(device, f"seq:effect_failed:{cmd.get('action')}", f"#{cmd.get('seq')} · {why}")
            return {"ok": True, "applied": False, "effect_ok": False,
                    "reason": f"seq:etki_basarisiz:{why}",
                    "action": cmd.get("action"), "seq": cmd.get("seq"),
                    "live_allowed": False}
        _log(device, f"seq:apply:{cmd.get('action')}", f"#{cmd.get('seq')} → {final}")
        return {"ok": True, "applied": True, "timeout": False, "effect_ok": True,
                "action": cmd.get("action"), "seq": cmd.get("seq"), "reason": "",
                "note": str(outcome.get("note", "")),  # ::DEV177 sayfa değişimi sinyali
                "live_allowed": False}

    with _LOCK:
        cmds = _read()
        for c in cmds:
            if c.get("id") == cmd.get("id") and c.get("status") in ACTIVE:
                c["status"] = final
                if final == TIMEOUT and stale_notify:
                    c["idempotency_key"] = ""  # ::DEV175 süresi dolan anahtar serbest
                c.setdefault("history", []).append({"status": final, "at": time.time()})
        _write(cmds)
    _log(device, f"seq:apply:{cmd.get('action')}", f"#{cmd.get('seq')} → {final}")
    return {"ok": True, "applied": final == DONE, "timeout": final == TIMEOUT,
            "effect_ok": True if final == DONE else None,
            "action": cmd.get("action"), "seq": cmd.get("seq"),
            "reason": ("" if final == DONE else
                       "seq:eski_bildirim" if stale_notify else
                       "seq:terk_edilmis_komut"),
            "live_allowed": False}


def purge_expired_notify(device: str, user: str = "") -> dict[str, Any]:
    """::DEV174 — süresi dolmuş bildirimleri TEK geçişte temizler.

    Bayat bildirim zaten gösterilmez (DEV107); ancak kuyruğun başında
    birikmiş bayat bildirimler taze olanların her birini 60 sn'lik döngü
    kadar geciktiriyordu (baştan engelleme). TTL'yi aşan yalnızca
    `alert_notify` komutları TIMEOUT'a düşürülür; diğer komutların sırası
    ve görülmüş (seen) durumu korunur.
    """
    now = time.time()
    purged = 0
    with _LOCK:
        cmds = _read()
        for c in cmds:
            if (c.get("to") == device
                    and str(c.get("user") or "") == str(user or "")
                    and c.get("action") == "alert_notify"
                    and c.get("status") in ACTIVE
                    and (now - float(c.get("ts", 0) or 0)) > NOTIFY_MAX_AGE_SEC):
                c["status"] = TIMEOUT
                c["idempotency_key"] = ""  # ::DEV175 TTL sonu anahtar serbest
                c.setdefault("history", []).append(
                    {"status": TIMEOUT, "at": now,
                     "reason": "seq:eski_bildirim"})
                purged += 1
        if purged:
            _write(cmds)
    if purged:
        _log(device, "seq:purge_eski_bildirim", str(purged))
    return {"ok": True, "purged": purged, "live_allowed": False}


def apply_notify(device: str, effect: Any = None, user: str = "") -> dict[str, Any]:
    """::DEV108 — yalnızca SIRADAKİ komut bildirimse teslim et.

    Cihaz aynası sayfası kapalıyken de alarm bildirimlerinin görünmesi için
    genel zamanlayıcıdan çağrılır. Sıra korunur: başka bir komut öndeyse
    dokunulmaz, cihaz aynası sayfası o komutu uygular.
    """
    purge_expired_notify(device, user)  # ::DEV174 bayatlar taze bildirimi geciktirmesin
    item = next_for(device, user)
    cmd = item.get("command")
    if not cmd:
        return {"ok": True, "applied": False, "reason": "seq:bekleyen_yok",
                "live_allowed": False}
    if str(cmd.get("action") or "") != "alert_notify":
        return {"ok": True, "applied": False, "reason": "seq:sira_baska_komut",
                "live_allowed": False}
    # ::DEV177 — arka arkaya taze bildirimler aynı 60 sn döngüsünde teslim
    # edilir; sıra korunur, başka tür komut görülür görülmez durulur.
    delivered = 0
    last: dict[str, Any] = {}
    for _ in range(5):  # güvenli üst sınır
        last = apply_next(device, effect=effect, user=user)
        if not last.get("applied"):
            break
        delivered += 1
        if last.get("note") == "sayfa_degisti":
            break
        nxt = next_for(device, user).get("command")
        if not nxt or str(nxt.get("action") or "") != "alert_notify":
            break
    return {"ok": True, "applied": delivered > 0, "delivered": delivered,
            "seq": last.get("seq"), "reason": last.get("reason", ""),
            "live_allowed": False}


def drain(device: str, effect: Any = None, user: str = "") -> list[dict[str, Any]]:
    """Bekleyen tüm komutları SIRA İLE uygula (ardışık çalışma)."""
    out = []
    while True:
        r = apply_next(device, effect=effect, user=user)
        if not r.get("applied") and not r.get("timeout"):
            break
        out.append(r)
        if len(out) >= 50:  # güvenlik sınırı
            break
    return out


def history(limit: int = 30) -> list[dict[str, Any]]:
    return _read()[-limit:]


def state_of(device: str, user: str = "") -> dict[str, Any]:
    cmds = _read()
    mine = [c for c in cmds if c.get("to") == device
            and str(c.get("user") or "") == str(user or "")]
    active = [c for c in mine if c.get("status") in ACTIVE]
    done = [c for c in mine if c.get("status") == DONE]
    return {"ok": True, "device": device, "active": len(active),
            "done": len(done), "next_seq": min([int(c.get("seq", 0)) for c in active], default=None),
            "total": len(mine), "live_allowed": False}


def _read_heartbeats() -> dict[str, Any]:
    try:
        d = json.loads(HEARTBEATS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def heartbeat(device: str) -> dict[str, Any]:
    """Cihaz 2 sn'de bir yaşam işareti yazar (diskde kalıcı)."""
    with _LOCK:
        d = _read_heartbeats()
        entry = d.get(device) if isinstance(d.get(device), dict) else {}
        now = time.time()
        d[device] = {
            "last_seen": now,
            "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "first_seen": entry.get("first_seen", now),
            "beats": int(entry.get("beats", 0)) + 1,
        }
        HEARTBEATS.parent.mkdir(parents=True, exist_ok=True)
        tmp = HEARTBEATS.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(HEARTBEATS)
    return {"ok": True, "device": device, "beats": d[device]["beats"],
            "live_allowed": False}


def heartbeat_status(device: str) -> dict[str, Any]:
    """Son heartbeat yaşını döndürür; 6 sn'den eskiyse çevrimdışı."""
    entry = _read_heartbeats().get(device, {})
    last = float(entry.get("last_seen", 0) or 0)
    age = time.time() - last if last else None
    online = age is not None and age <= STALE_AFTER_SEC
    return {"ok": True, "device": device, "online": online,
            "age_sec": None if age is None else round(age, 1),
            "beats": int(entry.get("beats", 0) or 0),
            "last_seen": entry.get("at", ""),
            "live_allowed": False}


def persist_device(user: str, device: str) -> dict[str, Any]:
    """Cihaz kimliğini kullanıcı başına diskde sakla — tam yenilemede kaybolmaz."""
    with _LOCK:
        try:
            data = json.loads(DEVICE_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        data[str(user)] = str(device)
        DEVICE_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = DEVICE_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(DEVICE_FILE)
    return {"ok": True, "user": str(user), "device": str(device), "live_allowed": False}


def load_device(user: str) -> str | None:
    """Query param yoksa Son bilinen cihazı geri yükle."""
    try:
        data = json.loads(DEVICE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    value = data.get(str(user)) if isinstance(data, dict) else None
    if value in (DEVICE_MOBILE, DEVICE_DESKTOP):
        return str(value)
    return None


def queue_resume_state(device: str, user: str = "") -> dict[str, Any]:
    """Yeniden başlatmada kuyruğun kaldığı yer — seq kaybolmaz."""
    cmds = _read()
    active = [c for c in cmds if c.get("to") == device
              and str(c.get("user") or "") == str(user or "")
              and c.get("status") in ACTIVE]
    max_seq = max([int(c.get("seq", 0) or 0) for c in cmds], default=0)
    return {"ok": True, "device": device, "pending": len(active),
            "resume_seq": min([int(c.get("seq", 0)) for c in active], default=None),
            "next_new_seq": max_seq + 1, "persisted": COMMANDS.exists(),
            "live_allowed": False}

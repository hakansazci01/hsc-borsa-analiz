# -*- coding: utf-8 -*-
"""GÜVENLİ KURULUM KÖPRÜSÜ — Meta ::DEV47.

Ana ekrandaki "kendini hazırla" temalı kurulum butonunun arkası:
    * tek kullanımlık HMAC + TTL kurulum belirteci (sızdığında işe yaramaz),
    * LAN üzerinden APK indirme (SHA256 manifest ile),
    * SMS gönderimi API ANAHTARI OLMAKZ `sms:<numara>?body=` ile cihazın
      SMS uygulamasına devir (Windows'ta kopyala + QR/bağlantı),
    * son kurulum onayı KULLANICIDA (Android 8+ sessiz yükleme yasaktır).

Emir YOK, canlı işlem YOK, NO-GO korunur. Dış ağ çağrısı YOK, secret istenmez.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import tempfile
import time
from pathlib import Path
from typing import Any

from ui import auth, setup_code

ROOT = Path(__file__).resolve().parent.parent
SECRET_FILE = "install_bridge_secret"
TOKEN_FILE = "install_tokens.jsonl"
FILE_SESSION_FILE = "install_file_sessions.json"
FILE_TTL = 900  # indirme anahtarı 15 dk (Range/parçalı istekler için)
APK_CANDIDATES = (
    ROOT / "app" / "build" / "app" / "outputs" / "flutter-apk" / "app-release.apk",
    ROOT.parent / "HSC_APP_PAKETI" / "Android" / "Flutter" /
    "HSC_Borsa_Analiz_Flutter.apk",
)
DEFAULT_TTL = 600
MIN_TTL, MAX_TTL = 60, 3600


def direct_url(port: int = 8010) -> str:
    """SÜRESİZ, tek tıklamalık APK bağlantısı (token/etkileşim YOK).

    Kullanıcı "bağlantı sınırsız olsun" istedi: 10 dk'lık tek kullanımlık
    token yerine LAN üzerinden doğrudan indirme. Secret/anahtar içermez,
    NO-GO korunur; yalnızca imzalı APK dosyasını sunar.
    """
    ip = setup_code.lan_ip()
    if not ip:
        return ""
    return f"http://{ip}:{int(port)}/apk"


def permanent_link(port: int = 8010) -> dict[str, Any]:
    """Doğrudan bağlantı durumu — süre yok, tüketim yok, etkileşim yok."""
    mf = manifest()
    url = direct_url(port)
    if not url or not mf.get("ok"):
        return {"ok": False, "reason": "lan_ip_yok" if not url else mf.get("reason"),
                "go": False, "verdict": "NO-GO", "live_allowed": False}
    return {"ok": True, "url": url, "expires_in": None, "one_time": False,
            "filename": mf["filename"], "size": mf["size"],
            "sha256": mf["sha256"], "go": False, "verdict": "NO-GO",
            "live_allowed": False,
            "reason": "süresiz doğrudan bağlantı; APK indirildi, gerçek emir YOK"}


def _path(name: str) -> Path:
    return auth.USERS_DIR / name


def _secret() -> bytes:
    """Yerel, kendiliğinden üretilen HMAC anahtarı — kullanıcı girmez."""
    p = _path(SECRET_FILE)
    try:
        if p.exists():
            data = p.read_bytes().strip()
            if len(data) >= 32:
                return data
        p.parent.mkdir(parents=True, exist_ok=True)
        key = secrets.token_hex(32).encode("ascii")
        fd, tmp = tempfile.mkstemp(prefix=p.name + ".", dir=str(p.parent))
        with os.fdopen(fd, "wb") as fh:
            fh.write(key)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, p)
        return key
    except OSError:
        return b""  # fail-closed: anahtar yoksa token üretilemez


def _phone(raw: Any) -> str | None:
    s = re.sub(r"[^0-9+]", "", str(raw or ""))
    if s.count("+") > 1 or not s.lstrip("+").isdigit():
        return None
    digits = s.lstrip("+")
    if not (8 <= len(digits) <= 15):
        return None
    return s


def _mask(phone: str) -> str:
    d = phone.lstrip("+")
    return ("+" if phone.startswith("+") else "") + d[:3] + "*" * (len(d) - 5) + d[-2:]


def _phone_hash(phone: str) -> str:
    return hashlib.sha256(phone.encode("utf-8")).hexdigest()[:12]


def apk_path() -> Path | None:
    for p in APK_CANDIDATES:
        try:
            if p.exists() and p.stat().st_size > 0:
                return p
        except OSError:
            continue
    return None


def manifest() -> dict[str, Any]:
    p = apk_path()
    if p is None:
        return {"ok": False, "reason": "apk_bulunamadi", "live_allowed": False}
    try:
        data = p.read_bytes()
    except OSError:
        return {"ok": False, "reason": "apk_okunamadi", "live_allowed": False}
    return {"ok": True, "filename": p.name, "size": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "content_type": "application/vnd.android.package-archive",
            "live_allowed": False}


def _read_tokens() -> list[dict[str, Any]]:
    p = _path(TOKEN_FILE)
    if not p.exists():
        return []
    out: list[dict[str, Any]] = []
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(obj, dict):
            out.append(obj)
    return out


def _append_token(row: dict[str, Any]) -> None:
    p = _path(TOKEN_FILE)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        fh.flush()
        os.fsync(fh.fileno())


def _rewrite_tokens(rows: list[dict[str, Any]]) -> None:
    """Durum değişikliğini atomik yazımla uygula (append-only geçmiş korunur)."""
    p = _path(TOKEN_FILE)
    fd, tmp = tempfile.mkstemp(prefix=p.name + ".", suffix=".tmp", dir=str(p.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            for row in rows:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, p)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _sign(payload: str, key: bytes) -> str:
    return hmac.new(key, payload.encode("ascii"), hashlib.sha256).hexdigest()[:16]


def issue(target: str, phone: Any, ttl_sec: int = DEFAULT_TTL,
          port: int = 8010) -> dict[str, Any]:
    """Kurulum bağlantısını oluşturur — SMS GÖNDERMEZ, yalnızca hazırlar."""
    key = _secret()
    if not key:
        return {"ok": False, "reason": "anahtar_yok", "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    tgt = str(target or "").strip().lower()
    if tgt not in ("mobile", "windows"):
        return {"ok": False, "reason": "hedef_gecersiz", "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    num = _phone(phone)
    if num is None:
        return {"ok": False, "reason": "telefon_gecersiz", "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    try:
        ttl = int(ttl_sec)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "sure_gecersiz", "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    if not (MIN_TTL <= ttl <= MAX_TTL):
        return {"ok": False, "reason": "sure_aralik_disi", "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    mf = manifest()
    if not mf["ok"]:
        return {"ok": False, "reason": mf["reason"], "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    ip = setup_code.lan_ip()
    if not ip:
        return {"ok": False, "reason": "lan_ip_yok", "go": False,
                "verdict": "NO-GO", "live_allowed": False}

    now = int(time.time())
    body = json.dumps({"t": tgt, "p": _phone_hash(num), "e": now + ttl,
                       "n": secrets.token_hex(8), "s": mf["sha256"][:12]},
                      separators=(",", ":"), sort_keys=True)
    payload = base64.urlsafe_b64encode(body.encode("utf-8")).decode("ascii").rstrip("=")
    token = f"{payload}.{_sign(payload, key)}"
    url = f"http://{ip}:{int(port)}/install/download?t={token}"
    from urllib.parse import quote
    # ::DEV87 — SMS metnindeki süre, gerçek TTL ile tutarlı olsun.
    sms_uri = ("sms:" + num + "?body=" +
               quote(f"HSC kurulum bağlantısı ({ttl // 60} dk): " + url, safe=""))
    row = {"id": token[-12:], "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "ts": now, "target": tgt, "phone": _mask(num),
           "expires": now + ttl, "used": False, "sha256": mf["sha256"][:12],
           "live_allowed": False}
    _append_token(row)
    return {"ok": True, "go": False, "verdict": "NO-GO", "live_allowed": False,
            "auto_run": False, "requires_user_consent": True,
            "token": token, "url": url, "sms_uri": sms_uri,
            "phone": _mask(num), "target": tgt, "expires_in": ttl,
            "sha256": mf["sha256"], "size": mf["size"],
            "steps": [
                "SMS uygulamasında bağlantıyı gönderin (API anahtarı YOK)",
                "Telefonda bağlantıyı açın, APK'yı indirin",
                "Bilinmeyen kaynaklardan yüklemeye izin verin (Android zorunlu onayı)",
                "APK'yı yükleyin ve uygulamayı açın",
                "Ayarlardan PC IP adresini girin (ilk açılış sihirbazı)",
            ],
            "reason": ("otonom hazırlık tamam; son kurulum onayı kullanıcıda, "
                       "gerçek emir YOK, NO-GO korunur")}


def verify(token: str) -> dict[str, Any]:
    """Belirteci DOĞRULAR ama TÜKETMEZ (salt okunur)."""
    key = _secret()
    if not key or not isinstance(token, str) or "." not in token:
        return {"ok": False, "reason": "belirteç_bicimi", "live_allowed": False}
    payload, sig = token.rsplit(".", 1)
    if not hmac.compare_digest(_sign(payload, key), sig):
        return {"ok": False, "reason": "imza_bozuk", "live_allowed": False}
    try:
        raw = base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))
        body = json.loads(raw.decode("utf-8"))
    except (ValueError, TypeError, UnicodeDecodeError):
        return {"ok": False, "reason": "belirteç_cozulemedi", "live_allowed": False}
    if int(body.get("e", 0)) <= int(time.time()):
        return {"ok": False, "reason": "belirteç_suresi_doldu", "live_allowed": False}
    rows = _read_tokens()
    row = next((r for r in rows if str(r.get("id", "")) == token[-12:]), None)
    if row is None:
        return {"ok": False, "reason": "belirteç_kayıt_yok", "live_allowed": False}
    if row.get("used") is True or str(body.get("s")) != str(row.get("sha256")):
        return {"ok": False, "reason": "belirteç_kullanıldı_veya_degisti",
                "live_allowed": False}
    return {"ok": True, "target": body.get("t"), "expires": body.get("e"),
            "phone": row.get("phone"), "live_allowed": False,
            "go": False, "verdict": "NO-GO"}


def consume(token: str) -> dict[str, Any]:
    """Doğrular, TEK KULLANIM için tüketir ve APK yolunu döndürür."""
    v = verify(token)
    if not v["ok"]:
        return {"ok": False, "reason": v["reason"], "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    rows = _read_tokens()
    changed = False
    for row in rows:
        if str(row.get("id", "")) == token[-12:] and row.get("used") is not True:
            row["used"] = True
            row["used_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            changed = True
            break
    if not changed:
        return {"ok": False, "reason": "belirteç_tek_kullanim", "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    _rewrite_tokens(rows)
    p = apk_path()
    if p is None:
        return {"ok": False, "reason": "apk_bulunamadi", "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    return {"ok": True, "path": str(p), "go": False, "verdict": "NO-GO",
            "live_allowed": False,
            "reason": "tek kullanımlık bağlantı tüketildi; APK sunulabilir"}


def open_file_session(token: str) -> dict[str, Any]:
    """::DEV90 — tek kullanımlık kodu TÜKETİR, dosya anahtarı üretir.

    Tarayıcı/indirme yöneticisi parçalı (Range) istek yapabilir; bu yüzden
    gerçek dosya, token'ın kendisi yerine rastgele ve kısa ömürlü bir anahtarla
    servis edilir. Token yine TEK kez tüketilir.
    """
    c = consume(token)
    if not c.get("ok"):
        return {"ok": False, "reason": c.get("reason"), "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    p = Path(c["path"])
    key = secrets.token_urlsafe(18)
    rows = _read_file_sessions()
    now = int(time.time())
    rows[key] = {"at": now, "expires": now + FILE_TTL,
                 "path": str(p), "sha256": hashlib.sha256(
                     p.read_bytes()).hexdigest()[:12], "live_allowed": False}
    _write_file_sessions(rows)
    return {"ok": True, "key": key, "path": str(p), "expires_in": FILE_TTL,
            "go": False, "verdict": "NO-GO", "live_allowed": False}


def _read_file_sessions() -> dict[str, Any]:
    p = _path(FILE_SESSION_FILE)
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_file_sessions(rows: dict[str, Any]) -> None:
    p = _path(FILE_SESSION_FILE)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=p.name + ".", suffix=".tmp",
                               dir=str(p.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(rows, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, p)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def file_session(key: str) -> dict[str, Any]:
    """İndirme anahtarını doğrular (salt okunur); süresi dolmuşsa RED."""
    row = _read_file_sessions().get(str(key or ""))
    if not isinstance(row, dict) or int(row.get("expires", 0)) <= int(time.time()):
        return {"ok": False, "reason": "indirme_anahtari_gecersiz", "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    p = Path(str(row.get("path") or ""))
    if not p.exists() or p.stat().st_size <= 0:
        return {"ok": False, "reason": "apk_bulunamadi", "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    return {"ok": True, "path": str(p), "sha256": row.get("sha256"),
            "go": False, "verdict": "NO-GO", "live_allowed": False}


def snapshot(limit: int = 20) -> dict[str, Any]:
    rows = list(reversed(_read_tokens()))[:max(1, int(limit))]
    return {"ok": True, "go": False, "verdict": "NO-GO", "live_allowed": False,
            "auto_run": False, "requires_user_consent": True,
            "lan_ip": setup_code.lan_ip(), "manifest": manifest(),
            "issued": len(_read_tokens()), "recent": rows,
            "reason": ("SMS API anahtarı YOK; sms: URI ile cihaz uygulamasına "
                       "devir. Son onay kullanıcıda.")}


def _state(row: dict[str, Any], now: int) -> str:
    if row.get("used") is True:
        return "kullanıldı"
    if int(row.get("expires", 0) or 0) <= now:
        return "süresi doldu"
    return "geçerli"


def status(limit: int = 20) -> dict[str, Any]:
    """Kurulum köprüsü tek ekran durum takibi (salt okunur, GO vermez)."""
    now = int(time.time())
    all_rows = _read_tokens()
    counts = {"geçerli": 0, "kullanıldı": 0, "süresi doldu": 0}
    items: list[dict[str, Any]] = []
    for row in reversed(all_rows):
        state = _state(row, now)
        counts[state] = counts.get(state, 0) + 1
        items.append({"id": row.get("id"), "at": row.get("at"),
                      "target": row.get("target"), "phone": row.get("phone"),
                      "expires": row.get("expires"), "state": state,
                      "live_allowed": False})
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "live_allowed": False, "auto_run": False,
            "requires_user_consent": True, "counts": counts,
            "total": len(all_rows), "items": items[:max(1, int(limit))],
            "reason": ("tek kullanımlık token durumları izlenir; indirme "
                       "onayı kullanıcıda, otomatik GO YOK")}

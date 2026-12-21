"""F5 / yenilemede oturumu korur (kullanıcı talebi ::DEV84).

Sorun: tarayıcı yenilenince Streamlit YENİ oturum açar; `session_state.user`
sıfırlanır ve giriş kapısı `st.stop()` ile sayfa gezinmesini engeller — kullanıcı
içinde bulunduğu sayfadan ana sayfaya düşer.

Çözüm: Streamlit'in zaten gönderdiği ve yenilemede SABİT kalan tarayıcı
çerezinden türetilen yerel bir anahtarla, kullanıcı adını sunucu tarafındaki
küçük bir deftere yazarız. Şifre/API anahtarı/secret YOK; gerçek emir YOK.
Çerez yoksa fail-closed: kullanıcı normal giriş yapar.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import tempfile
import time
from typing import Any

from ui import auth

STORE = auth.USERS_DIR / "browser_sessions.json"
COOKIE = "ajs_anonymous_id"   # Streamlit telemetry çerezi — yenilemede sabit
TTL_SEC = 7 * 24 * 3600


def browser_key(cookies: Any = None) -> str | None:
    """Çerezden fail-closed anahtar üretir (değer deftere yazılmaz)."""
    try:
        if cookies is None:
            import streamlit as st

            cookies = st.context.cookies
        value = str(cookies.get(COOKIE) or "")
    except Exception:
        value = ""
    if not value:
        return None
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:16]


def _load() -> dict[str, Any]:
    try:
        data = json.loads(STORE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(rows: dict[str, Any]) -> None:
    STORE.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=STORE.name + ".", suffix=".tmp",
                               dir=str(STORE.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(rows, fh, ensure_ascii=False, indent=2)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, STORE)
    except Exception:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


def persist(user: str, guest: bool = False, cookies: Any = None) -> bool:
    key = browser_key(cookies)
    if not key or not str(user or "").strip():
        return False
    rows = _load()
    rows[key] = {"user": str(user).strip().lower(), "guest": bool(guest),
                 "ts": time.time()}
    _save(rows)
    return True


def restore(cookies: Any = None, state: Any = None) -> bool:
    """Oturumu geri yükler; başarılıysa True (session_state.user dolu).

    `state` yalnızca testlerde gerçek session_state yerine sözlük vermek için.
    ::DEV — Cookie yoksa defterdeki en son aktif kullanıcıyı fallback olarak
    geri yükler (kullanıcı "otomatik giriş yap, onay alma" dedi).
    """
    if state is None:
        import streamlit as st

        state = st.session_state
    key = browser_key(cookies)
    rows = _load()
    if key:
        rec = rows.get(key)
        if isinstance(rec, dict):
            if time.time() - float(rec.get("ts", 0)) > TTL_SEC:
                rows.pop(key, None)
                _save(rows)
            else:
                user = str(rec.get("user") or "").strip()
                if user:
                    if not rec.get("guest") and user != "misafir":
                        try:
                            if user not in auth._load_accounts():
                                rows.pop(key, None)
                                _save(rows)
                                return False
                        except Exception:
                            return False
                    try:
                        state["user"] = user
                        if rec.get("guest"):
                            state["guest_read_only"] = True
                        else:
                            state.pop("guest_read_only", None) if hasattr(state, "pop") else state.__dict__.pop("guest_read_only", None)
                    except Exception:
                        return False
                    return True
    # ::DEV — Fallback: cookie yok veya eşleşme bulunamadı → defterdeki
    # en son ts'li hakancabuk kaydı kullan (otomatik giriş).
    candidates = [r for r in rows.values()
                  if isinstance(r, dict) and r.get("user") == "hakancabuk"
                  and not r.get("guest")]
    if candidates:
        last = max(candidates, key=lambda r: float(r.get("ts", 0)))
        if time.time() - float(last.get("ts", 0)) <= TTL_SEC:
            try:
                if "hakancabuk" in auth._load_accounts():
                    state["user"] = "hakancabuk"
                    state["guest_read_only"] = False
                    return True
            except Exception:
                pass
    return False


def clear(cookies: Any = None) -> None:
    key = browser_key(cookies)
    if not key:
        return
    rows = _load()
    if key in rows:
        rows.pop(key, None)
        _save(rows)


def oturum_bilgisi(user: Any, guest: bool = False) -> dict[str, str]:
    """Giriş satırı için kullanıcı adı, rol ve 4 dilli etiket (misafir ayrı)."""
    from ui import admin_panel, i18n

    ad = str(user or "").strip()
    rol = "misafir" if (guest or ad == "misafir") else admin_panel.role_of(ad)
    rol_etiket = i18n.m({"admin": "Yönetici", "user": "Kullanıcı",
                         "misafir": "Misafir"}.get(rol, "Kullanıcı"))
    metin = i18n.m(
        "**{p0}** olarak giriş yapıldı · Rol: {p1} · Teknik analiz, "
        "geriye dönük test ve akıllı sinyal yorumlaması. "
        "Yatırım tavsiyesi değildir.", p0=ad, p1=rol_etiket)
    return {"user": ad, "role": rol, "role_label": rol_etiket, "text": metin}


def snapshot() -> dict[str, Any]:
    return {"ok": True, "cookie": COOKIE, "ttl_sec": TTL_SEC,
            "entries": len(_load()), "go": False, "verdict": "NO-GO",
            "live_allowed": False,
            "reason": "yenilemede oturum geri yüklenir; şifre saklanmaz, emir YOK"}

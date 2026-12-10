"""TELEGRAM KONTROLÜ — izin listeli, fail-closed, salt güvenli yönde.

Yalnızca ``ui.tr_runner`` içinde thread olarak çalışır (ayrı süreç YOK).
Token/izin listesi yapılandırılmamışsa kontrol KAPALIDIR (polling başlamaz).

Komutlar (yalnızca izin listesindeki sohbetler):
- ``/bakiye``  — canlı portföy bakiyesi (sahip sohbetine)
- ``/durum``   — merkezi kapı özeti (sayı içermez)
- ``/islem``   — canlı bakiye/K-Z/komisyon (15 sn'de bir tazelenir)
- ``/ozet``    — bakiyeli sistem özeti + son karar
- ``/kar``     — gerçek dolumlardan kâr özeti
- ``/pozisyon``— açık varlıklar (ilk 5)
- ``/btc``     — BTC asistanı son gözlemi (danışmanlık)
- ``/eth``     — ETH asistanı son gözlemi (danışmanlık)
- ``/durdur``  — HALT yazar (24 sa); kaldırma yalnızca paneldeki onaylı akışla
- ``/yardim``  — komut listesi

Başlatma komutu YOKTUR: bot HALT'u kaldıramaz, emir gönderemez.
Token/chat kimliği asla loglanmaz; durum çıktısında değerler görünmez.

Yapılandırma sırası:
- Token: ``TELEGRAM_BOT_TOKEN`` ortamı → sır deposu (``alerts``) →
  ``users/telegram_token`` dosyası.
- İzin listesi: ``TELEGRAM_ALLOWED_CHAT_IDS`` ortamı (virgüllü) → sır deposu
  ``telegram_chat_id`` → ``users/telegram_allowed.txt`` (satır başına bir ID).
"""
from __future__ import annotations

import threading
import time
from typing import Any, Callable

from ui import auth, state_store

_ENV_TOKEN = "TELEGRAM_BOT_TOKEN"
_ENV_ALLOWED = "TELEGRAM_ALLOWED_CHAT_IDS"
_POLL_TIMEOUT_SEC = 25

_STOP = threading.Event()
_THREAD: threading.Thread | None = None
_LAST_COMMAND = ""
_PROCESSED = 0


# --------------------------------------------------------------------- yapılandırma
def _token_path():
    return auth.USERS_DIR / "telegram_token"


def token_gecerli_format(token: str) -> bool:
    """BotFather token biçimi: ``<en az 6 haneli id>:<en az 20 karakter>``."""
    import re

    return bool(re.fullmatch(r"\d{6,}:[A-Za-z0-9_-]{20,}", str(token or "").strip()))


def _allowed_path():
    return auth.USERS_DIR / "telegram_allowed.txt"


def _state_path():
    return auth.USERS_DIR / "telegram_state.json"


def _store_value(key: str) -> str:
    try:
        from ui import secrets_access

        return str(secrets_access.get("alerts", key, "") or "")
    except Exception:
        return ""


def _token() -> str:
    import os

    env = str(os.environ.get(_ENV_TOKEN) or "").strip()
    if token_gecerli_format(env):
        return env
    stored = _store_value("telegram_bot_token").strip()
    if token_gecerli_format(stored):
        return stored
    try:
        text = _token_path().read_text(encoding="utf-8").strip()
    except OSError:
        return ""
    first = text.splitlines()[0].strip() if text else ""
    return first if token_gecerli_format(first) else ""


def _allowed_chat_ids() -> set[str]:
    import os

    out: set[str] = set()
    env = str(os.environ.get(_ENV_ALLOWED) or "")
    out.update(x.strip() for x in env.split(",") if x.strip())
    stored = _store_value("telegram_chat_id").strip()
    if stored:
        out.add(stored)
    try:
        for line in _allowed_path().read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                out.add(line)
    except OSError:
        pass
    return out


def configured() -> bool:
    return bool(_token()) and bool(_allowed_chat_ids())


def status() -> dict[str, Any]:
    cur = state_store.read_json(_state_path(), default={})
    if not isinstance(cur, dict):
        cur = {}
    return {
        "running": bool(_THREAD is not None and _THREAD.is_alive()),
        "configured": configured(),
        "token_configured": bool(_token()),
        "token_format_ok": token_gecerli_format(_token()),
        "allowlist_count": len(_allowed_chat_ids()),
        "last_command": cur.get("last_command") or _LAST_COMMAND or None,
        "last_at": cur.get("updated_at"),
        "processed": int(cur.get("processed") or _PROCESSED or 0),
        "feed_guncelleme": (read_cached().get("updated_at")
                            if configured() else None),
        "verdict": "NO-GO",
        "live_allowed": False,
    }


# --------------------------------------------------------------------- sağlayıcılar
def _balance_provider() -> float:
    from ui import risk_brakes

    return float(risk_brakes.portfolio_balance())


def _durum_provider() -> dict[str, Any]:
    from ui import order_gate

    st = dict(order_gate.status())
    st["trip"] = order_gate.trip_reason()
    return st


def _btc_provider() -> dict[str, Any]:
    """BTC asistanı arka plan durumu (ağ çağrısı yok, dosya okur)."""
    from ui import btc_asistan

    return btc_asistan.durum_oku()


def _halt_provider() -> Any:
    from ui import kill_switch

    return kill_switch.halt("telegram_durdur")


def _feed_provider() -> dict[str, Any]:
    """Canlı işlem akışının son önbelleği (ağ isteği YOK)."""
    from ui import telegram_feed

    return telegram_feed.read_cached()


def read_cached() -> dict[str, Any]:
    """Feed önbelleği — durum satırı için (ağ YOK)."""
    from ui import telegram_feed

    return telegram_feed.read_cached()


def _read_feed(provider: Callable[[], dict[str, Any]] | None) -> dict[str, Any]:
    try:
        return (provider or _feed_provider)() or {}
    except Exception:
        return {}


HELP_TEXT = (
    "HSC Kontrol — komutlar:\n"
    "/bakiye — canlı portföy bakiyesi\n"
    "/durum — merkezi kapı özeti\n"
    "/islem — canlı bakiye/K-Z/komisyon\n"
    "/ozet — bakiyeli sistem özeti + son karar\n"
    "/kar — gerçek dolumlardan kâr özeti\n"
    "/pozisyon — açık varlıklar (ilk 5)\n"
    "/btc — BTC asistanı son gözlemi\n"
    "/eth — ETH asistanı son gözlemi\n"
    "/durdur — HALT yaz (24 saat)\n"
    "/yardim — bu liste\n"
    "Tümü salt okunur; emir gönderilmez (paper-only/NO-GO)."
)


def _touch_state() -> None:
    global _PROCESSED
    try:
        state_store.atomic_write_json(_state_path(), {
            "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "last_command": _LAST_COMMAND or None,
            "processed": _PROCESSED,
        })
    except Exception:
        pass


def handle_command(chat_id: Any, text: str, *,
                   balance_provider: Callable[[], float] | None = None,
                   durum_provider: Callable[[], dict[str, Any]] | None = None,
                   btc_provider: Callable[[], dict[str, Any]] | None = None,
                   feed_provider: Callable[[], dict[str, Any]] | None = None,
                   halt_provider: Callable[[], Any] | None = None) -> str | None:
    """Tek komutu işler. İzin listesinde olmayan sohbete sessizce None döner."""
    global _LAST_COMMAND, _PROCESSED
    if str(chat_id) not in _allowed_chat_ids():
        return None
    raw = str(text or "").strip()
    cmd = raw.split()[0].lower().split("@")[0] if raw.split() else ""
    _LAST_COMMAND = cmd or "(bos)"
    _PROCESSED += 1
    try:
        if cmd in ("/start", "/yardim", "/help"):
            reply = HELP_TEXT
        elif cmd == "/bakiye":
            try:
                bal = float((balance_provider or _balance_provider)())
                reply = f"Bakiye (canlı): {bal:,.2f} TL"
            except Exception:
                reply = "Bakiye okunamadı (fail-closed)."
        elif cmd == "/durum":
            try:
                st = (durum_provider or _durum_provider)()
                reply = (f"Kapı: {st.get('verdict', '?')} · "
                         f"paper_only={st.get('paper_only')} · go={st.get('go')} · "
                         f"HALT/KILL: {st.get('trip') or 'temiz'}")
            except Exception:
                reply = "Durum okunamadı (fail-closed)."
        elif cmd in ("/islem", "/islemler", "/bakiye2"):
            from ui import telegram_feed as _tf

            feed = _read_feed(feed_provider)
            reply = _tf.mesaj_islem(feed) if feed.get("ozet") else (
                "Canlı işlem akışı henüz tazelenmedi (fail-closed); "
                "birkaç saniye sonra tekrar deneyin."
            )
        elif cmd in ("/ozet", "/summary"):
            from ui import telegram_feed as _tf

            feed = _read_feed(feed_provider)
            reply = _tf.mesaj_ozet(feed) if feed.get("updated_at") else (
                "Canlı özet henüz tazelenmedi (fail-closed)."
            )
        elif cmd == "/kar":
            from ui import telegram_feed as _tf

            feed = _read_feed(feed_provider)
            reply = _tf.mesaj_kar(feed) if feed.get("updated_at") else (
                "Kâr akışı henüz tazelenmedi (fail-closed)."
            )
        elif cmd in ("/pozisyon", "/pozisyonlar"):
            from ui import telegram_feed as _tf

            reply = _tf.mesaj_pozisyon(_read_feed(feed_provider))
        elif cmd == "/btc":
            try:
                bs = (btc_provider or _btc_provider)() or {}
                if bs.get("decision"):
                    reply = (
                        f"BTC asistanı: {bs.get('decision')} · "
                        f"₺{bs.get('price')} · RSI {bs.get('rsi')} · "
                        f"{bs.get('updated_at')} "
                        "(salt danışmanlık, paper-only/NO-GO, emir yok)"
                    )
                else:
                    reply = ("BTC asistanı kaydı bekleniyor "
                             "(arka plan thread'i ilk turda yazar).")
            except Exception:
                reply = "BTC asistanı okunamadı (fail-closed)."
        elif cmd == "/eth":
            from ui import telegram_feed as _tf

            feed = _read_feed(feed_provider)
            eth = feed.get("eth") or {}
            if eth.get("decision"):
                reply = (
                    f"ETH asistanı: {eth.get('decision')} · "
                    f"₺{eth.get('price')} · RSI {eth.get('rsi')} · "
                    f"{eth.get('updated_at')} "
                    "(salt danışmanlık, paper-only/NO-GO, emir yok)"
                )
            else:
                reply = "ETH asistanı kaydı bekleniyor (arka plan thread'i yazar)."
        elif cmd == "/durdur":
            try:
                (halt_provider or _halt_provider)()
                reply = ("DURDURULDU: HALT yazıldı (24 saat). "
                         "Kaldırmak için paneldeki Acil Denetim akışını kullanın.")
            except Exception:
                reply = "Durdurma yazılamadı."
        else:
            reply = "Bilinmeyen komut. /yardim yazın."
    finally:
        _touch_state()
    try:
        state_store.audit("TELEGRAM_CMD", {"command": _LAST_COMMAND, "ok": True})
    except Exception:
        pass
    return reply


# --------------------------------------------------------------------- Telegram API
def _api_get_updates(token: str, offset: int) -> list[dict[str, Any]]:
    import requests

    resp = requests.get(
        f"https://api.telegram.org/bot{token}/getUpdates",
        params={"offset": offset, "timeout": _POLL_TIMEOUT_SEC}, timeout=35)
    if resp.status_code != 200:
        raise RuntimeError(f"Telegram HTTP {resp.status_code}")
    result = resp.json().get("result", [])
    return result if isinstance(result, list) else []


def _api_send(token: str, chat_id: str, text: str) -> bool:
    import requests

    try:
        resp = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": text}, timeout=10)
        return resp.status_code == 200
    except Exception:
        return False


def poll_once(*, token: str | None = None, offset: int = 0,
              getter: Callable[[str, int], list[dict[str, Any]]] | None = None,
              sender: Callable[[str, str, str], Any] | None = None,
              **providers: Any) -> int:
    """Bir getUpdates turu işler; yeni offset'i döner."""
    tok = token or _token()
    updates = (getter or _api_get_updates)(tok, offset)
    send = sender or _api_send
    new_offset = offset
    for upd in updates or []:
        uid = upd.get("update_id")
        if isinstance(uid, int) and uid >= new_offset:
            new_offset = uid + 1
        msg = upd.get("message") or {}
        chat = str((msg.get("chat") or {}).get("id") or "")
        text = str(msg.get("text") or "")
        reply = handle_command(chat, text, **providers)
        if reply:
            try:
                send(tok, chat, reply)
            except Exception:
                pass
    return new_offset


def _run() -> None:
    offset = 0
    token = _token()
    while not _STOP.is_set():
        try:
            offset = poll_once(token=token, offset=offset)
            _touch_state()
        except Exception:
            _STOP.wait(10.0)


def start() -> dict[str, Any]:
    """Polling thread'ini başlatır. Yapılandırma yoksa KAPALI döner."""
    global _THREAD
    if _THREAD is not None and _THREAD.is_alive():
        return status()
    if not configured():
        return {**status(), "disabled": True,
                "reason": "token ve/veya izin listesi tanımlı değil"}
    _STOP.clear()
    try:
        from ui import telegram_feed

        telegram_feed.start()
    except Exception:
        pass
    thread = threading.Thread(target=_run, name="telegram-control", daemon=True)
    thread.start()
    _THREAD = thread
    return status()


def stop() -> None:
    _STOP.set()
    try:
        from ui import telegram_feed

        telegram_feed.stop()
    except Exception:
        pass
    if _THREAD is not None:
        _THREAD.join(timeout=5.0)

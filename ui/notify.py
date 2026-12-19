"""
Aktif bildirimler: Telegram, ntfy.sh ve e-posta.

Öncelik: `.streamlit/secrets.toml` -> kullanıcı ayarları.
Gizli değerler arayüzde gösterilmez.
"""

from __future__ import annotations

import json
import re
import secrets
import smtplib
import string
import time
from email.message import EmailMessage

try:
    import tomllib
except ImportError:  # Python 3.10
    import tomli as tomllib
try:
    import yaml
except ImportError:  # pragma: no cover - PyYAML requirements.txt'te
    yaml = None
from pathlib import Path
from typing import Any

import requests
import streamlit as st

from ui import auth, secrets_access

DRILL_LOG = Path(auth.USERS_DIR) / "alarm_drill.jsonl"
DRILL_PATH: Path | None = None


SECRETS_PATH = Path(__file__).resolve().parent.parent / ".streamlit" / "secrets.toml"
CONFIG_PATH = Path(__file__).resolve().parent.parent / "config.yaml"


# ------------------------------------------------ Bölüm 7 — bildirim gizliliği
# Dışarı çıkan her metinde bu alanlar YASAK: bakiye, Kar/Zarar, emir no, adet,
# pozisyon, fiyat ve para birimi. Satır bazında ayıklanır; durum korunur.
_FINANCIAL_RE = re.compile(
    r"(bakiye|kasa|sermaye|net\s*k\s*/\s*z|k\s*/\s*z|kâr|kârlı|karlı|zarar|"
    r"pnl|komisyon|adet|miktar|fiyat|pozisyon|sembol|sipariş|emir\s*(no|id)|"
    r"order|\u20ba|\btl\b|win\s*rate|kazanan|kaybeden|maliyet|giriş|çıkış|dolum)",
    re.IGNORECASE,
)
# Loglara anahtar/token benzeri değerlerin sızmasını engeller (değer okunmaz).
_SECRET_RE = re.compile(
    r"[A-Za-z0-9_-]*(?:sk_live|rk_live|pk_live|api[_-]?key|bot[_-]?token|"
    r"password|secret|token)[A-Za-z0-9_-]*",
    re.IGNORECASE,
)
_EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
_LONG_TOKEN_RE = re.compile(
    r"\b(?=[A-Za-z0-9_-]{20,}\b)(?=.*\d)(?=.*[A-Za-z])[A-Za-z0-9_-]+\b"
)
_PREDICTABLE_TOPICS = {
    "test", "topic", "ntfy", "hsc", "borsa", "borsa-analiz",
    "demo", "changeme", "mytopic", "default",
}


def status_only(text: str, fallback: str = "DURUM BİLDİRİMİ") -> str:
    """Metni yalnızca durum satırlarına indirger.

    Finansal alan içeren satırlar tamamen çıkarılır; 'BOT YAŞIYOR',
    'Bot: AÇIK', 'FREN DEVREYE GİRDİ' gibi durum satırları korunur.
    """
    kept = [
        line.strip() for line in (text or "").splitlines()
        if line.strip() and not _FINANCIAL_RE.search(line)
    ]
    return "\n".join(kept) if kept else fallback


def scrub_secrets(text: str) -> str:
    """Log satırındaki anahtar/token benzeri değerleri maskeler.

    Gizli değerleri OKUMAZ; yalnızca gelen metindeki kalıpları '***' yapar.
    """
    out = _SECRET_RE.sub("***", str(text or ""))
    out = _EMAIL_RE.sub("***", out)
    return _LONG_TOKEN_RE.sub("***", out)


def _load_config() -> dict[str, Any]:
    """config.yaml'i güvenli oku; hata durumunda boş sözlük (asla değer basmaz)."""
    try:
        if yaml is None or not CONFIG_PATH.exists():
            return {}
        data = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8")) or {}
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _topic_predictable(topic: str) -> bool:
    """Konunun tahmin edilebilir olup olmadığını DEĞERİ GÖSTERMEDEN belirler."""
    value = (topic or "").strip().lower()
    if not value or value in _PREDICTABLE_TOPICS:
        return True
    parts = re.split(r"[^a-z0-9]+", value)
    randomish = any(
        len(part) >= 8 and any(c.isdigit() for c in part) and any(c.isalpha() for c in part)
        for part in parts
    )
    return not randomish


def privacy_status() -> dict[str, bool]:
    """Bölüm 7 hazırlık/preflight göstergeleri — YALNIZCA boolean bayraklar.

    API anahtarları, token'lar, konu veya bakiye gibi değerler ASLA
    döndürülmez / loglanmaz.
    """
    cfg = _load_config()
    security = cfg.get("security") or {}
    alerts = cfg.get("alerts") or {}
    return {
        "withdraw_permission": bool(security.get("withdraw_permission", False)),
        "api_key_ip_allowlist": bool(security.get("api_key_ip_allowlist", False)),
        "paper_live_keys_separate": bool(security.get("paper_live_keys_separate", False)),
        "ntfy_enabled": bool(alerts.get("ntfy_enabled", False)),
        "topic_predictable": _topic_predictable(str(alerts.get("ntfy_topic", "") or "")),
    }


def ntfy_topic(settings: dict[str, Any] | None = None) -> str:
    """ntfy konusunu secrets -> settings sırasıyla okur (değer loglanmaz)."""
    secret_topic = secrets_access.get("alerts", "ntfy_topic", "")
    return (secret_topic or _alerts(settings).get("ntfy_topic", "") or "").strip()


def ntfy_channel(
    settings: dict[str, Any] | None = None,
    topic_override: str | None = None,
) -> tuple[bool, str, str]:
    """Merkezi ntfy kanal kontrolü: (gönderilebilir, konu, durum mesajı).

    Kanal kapalıysa konu okunmaz bile; test düğmeleri bu tek kontrolü kullanır.
    """
    if not ntfy_enabled(settings):
        return False, "", "ntfy kapalı"
    topic = (topic_override or ntfy_topic(settings)).strip()
    if not topic:
        return False, "", "ntfy konusu tanımlı değil"
    return True, topic, "ntfy hazır"


def test_notification(
    channel: str,
    settings: dict[str, Any] | None = None,
    topic: str | None = None,
) -> tuple[bool, str]:
    """Test düğmeleri için TEK kanal kontrolü. Kapalı kanalda AĞA ÇIKMAZ."""
    ch = (channel or "").strip().lower()
    if ch == "ntfy":
        ok, target, why = ntfy_channel(settings, topic)
        if not ok:
            return False, why
        return send_ntfy("HSC test bildirimi — sistem çalışıyor.", target)
    if ch == "telegram":
        if not telegram_enabled(settings):
            return False, "Telegram kapalı"
        return send_telegram("HSC test bildirimi — sistem çalışıyor.", settings)
    if ch in ("email", "e-posta", "eposta"):
        if not email_enabled(settings):
            return False, "E-posta kapalı"
        return send_email("HSC test bildirimi — sistem çalışıyor.", settings)
    return False, "Bilinmeyen bildirim kanalı."


def alarm_drill(settings: dict[str, Any] | None = None,
                *, channels: Any = None) -> dict[str, Any]:
    """Test alarm TATBİKATI — AĞA ÇIKMAZ, gerçek bildirim GÖNDERMEZ.

    Meta ::ONAY24: her kanalın hazırlığını ve mesaj gizliliğini doğrular,
    sonucu append-only deftere yazar. Alarm çalışmazsa escalation bilinmez;
    drill yalnızca uyarıdır, GO kanıtı değildir.
    """
    cfg = dict(settings or {})
    names = list(channels or ("ntfy", "telegram", "email"))
    results: list[dict[str, Any]] = []
    for name in names:
        if name == "ntfy":
            ready, _target, why = ntfy_channel(cfg)
        elif name == "telegram":
            ready, why = telegram_enabled(cfg), (
                "telegram hazır" if telegram_enabled(cfg) else "telegram kapalı")
        elif name == "email":
            ready, why = email_enabled(cfg), (
                "e-posta hazır" if email_enabled(cfg) else "e-posta kapalı")
        else:
            ready, why = False, "bilinmeyen kanal"
        results.append({"channel": name, "ready": bool(ready), "reason": str(why)[:120]})

    sample = status_only("BOT YAŞIYOR — HSC test alarmı")
    scrubbed = scrub_secrets(sample)
    privacy_ok = ("₺" not in scrubbed and "bakiye" not in scrubbed.lower()
                  and "token" not in scrubbed.lower())
    p = Path(DRILL_PATH) if DRILL_PATH is not None else DRILL_LOG
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                             "ts": time.time(), "results": results,
                             "privacy_ok": privacy_ok,
                             "live_allowed": False}, ensure_ascii=False) + "\n")
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "channels": len(results),
            "ready": sum(1 for r in results if r["ready"]),
            "privacy_ok": privacy_ok, "records": len(results),
            "reason": ("test alarm drill'i kanal hazırlığını ve gizliliği ölçer; "
                       "ağa çıkmaz, GO kanıtı değildir"),
            "live_allowed": False}


def _alerts(settings: dict[str, Any] | None = None) -> dict[str, Any]:
    settings = settings or (st.session_state.get("settings", {}) if st.session_state else {})
    return settings.get("alerts", {}) or {}


def credentials(settings: dict[str, Any] | None = None) -> tuple[str, str]:
    alerts = _alerts(settings)
    token = secrets_access.get("alerts", "telegram_bot_token", "") or alerts.get("telegram_bot_token", "")
    chat = secrets_access.get("alerts", "telegram_chat_id", "") or alerts.get("telegram_chat_id", "")
    return token, chat


def telegram_enabled(settings: dict[str, Any] | None = None) -> bool:
    return bool(_alerts(settings).get("telegram_enabled", False))


def ntfy_enabled(settings: dict[str, Any] | None = None) -> bool:
    return bool(_alerts(settings).get("ntfy_enabled", False))


def email_enabled(settings: dict[str, Any] | None = None) -> bool:
    return bool(_alerts(settings).get("email_enabled", False))


def send_telegram(text: str, settings: dict[str, Any] | None = None) -> tuple[bool, str]:
    token, chat = credentials(settings)
    if not token or not chat or token.startswith("BOT_TOKEN"):
        return False, "Telegram token veya chat id tanımlı değil."
    try:
        resp = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat, "text": text, "parse_mode": "HTML"},
            timeout=10,
        )
        if resp.status_code == 200:
            return True, "Telegram bildirimi gönderildi."
        return False, f"Telegram HTTP {resp.status_code}: {resp.text[:120]}"
    except Exception as exc:
        return False, f"Bağlantı hatası ({type(exc).__name__})."


def detect_chat_id(token: str) -> tuple[str | None, str]:
    """Botunuza gönderilen son mesajdan chat id'yi otomatik bulur."""
    token = (token or "").strip()
    if not token or token.startswith("BOT_TOKEN"):
        return None, "Önce BotFather'dan aldığınız token'ı girin."
    try:
        resp = requests.get(
            f"https://api.telegram.org/bot{token}/getUpdates",
            params={"limit": 10, "timeout": 3},
            timeout=10,
        )
        if resp.status_code != 200:
            return None, f"Telegram HTTP {resp.status_code}: {resp.text[:120]}"
        results = resp.json().get("result", [])
        for item in reversed(results):
            chat = (item.get("message") or item.get("callback_query") or {}).get("chat", {})
            if chat.get("id"):
                return str(chat["id"]), "Chat ID bulundu."
        return None, "Henüz botunuza mesaj yok. Telegram'da botunuza /start yazın, sonra tekrar deneyin."
    except Exception as exc:
        return None, f"Bağlantı hatası ({type(exc).__name__})."


def new_topic() -> str:
    """ntfy için tahmin edilemez, benzersiz bir konu adı üretir."""
    alphabet = string.ascii_lowercase + string.digits
    return "borsa-" + "".join(secrets.choice(alphabet) for _ in range(12))


def send_ntfy(text: str, topic: str, title: str = "HSC Borsa Analiz") -> tuple[bool, str]:
    topic = (topic or "").strip()
    if not topic:
        return False, "ntfy konusu tanımlı değil."
    try:
        safe_title = "".join(c if ord(c) < 128 else " " for c in title)
        resp = requests.post(
            f"https://ntfy.sh/{topic}",
            data=text.encode("utf-8"),
            headers={"Title": safe_title, "Priority": "high",
                     "Tag": "chart_with_upwards_trend"},
            timeout=10,
        )
        if resp.status_code == 200:
            return True, "ntfy bildirimi gönderildi."
        return False, f"ntfy HTTP {resp.status_code}: {resp.text[:120]}"
    except Exception as exc:
        return False, f"Bağlantı hatası ({type(exc).__name__})."


def send_email(text: str, settings: dict[str, Any] | None = None) -> tuple[bool, str]:
    alerts = _alerts(settings)
    host = secrets_access.get("smtp", "host", "") or alerts.get("smtp_host", "smtp.gmail.com")
    port_raw = secrets_access.get("smtp", "port", "") or alerts.get("smtp_port", 587)
    user = secrets_access.get("smtp", "user", "") or alerts.get("smtp_user", "")
    password = secrets_access.get("smtp", "password", "") or alerts.get("smtp_password", "")
    to = secrets_access.get("smtp", "to", "") or alerts.get("smtp_to", user)
    if not user or not password or not to:
        return False, "E-posta ayarları eksik (kullanıcı, uygulama şifresi veya alıcı)."
    try:
        # Port dönüşümü try içinde: bozuk/garbage ayar(Exception) dışarı sızmasın.
        port = int(port_raw)
        msg = EmailMessage()
        msg["Subject"] = "HSC Borsa Analiz bildirimi"
        msg["From"] = user
        msg["To"] = to
        msg.set_content(text)
        with smtplib.SMTP(host, port, timeout=15) as server:
            server.starttls()
            server.login(user, password)
            server.send_message(msg)
        return True, "E-posta gönderildi."
    except Exception as exc:
        return False, f"E-posta hatası ({type(exc).__name__})."


def trade_alert(
    reason: str,
    results: list[dict[str, Any]],
    settings: dict[str, Any] | None = None,
    username: str | None = None,
) -> str:
    """AL / BEKLE / SAT için net zamanlama + fiyat seviyeleri + 15 dk Kar/Zarar içeren bildirim metni."""
    from ui.market_session import now
    from ui.market_session import status as session_status

    session = session_status()
    timing = (
        f"İŞLEM ZAMANI: ŞİMDİ ({now().strftime('%H:%M')}, seans açık)"
        if session["in_session"]
        else f"İŞLEM ZAMANI: BEKLE — {session['detail']} (seans içinde teyit et)"
    )
    lines = [f"BIST AL/SAT SİNYALİ — {reason}", timing, ""]

    actionable = [
        r for r in results
        if isinstance(r.get("info"), dict)
        and r["info"].get("signal") in ("STRONG_BUY", "BUY", "STRONG_SELL", "SELL")
    ]
    if actionable:
        for r in actionable[:8]:
            info = r["info"]
            price = float(info.get("last_close", 0) or 0)
            stop = round(price * 0.95, 2)
            target = round(price * 1.10, 2)
            score = info.get("score")
            score_txt = f"{float(score):+.2f}" if score is not None else "—"
            lines.append(
                f"• {r.get('symbol', '—')}: {info.get('signal', '—')} | puan {score_txt} | "
                f"giriş ~{price:,.2f} | stop {stop:,.2f} | hedef {target:,.2f}"
            )
    else:
        lines.append("Yönlü sinyal yok: BEKLE. Yeni onay gelene kadar işlem yapmayın.")

    if username:
        try:
            from ui.pnl_tracker import today_table

            table = today_table(username)
            # GAP dilimlerinde değer yok; uydurulmuş sayı basmayız.
            real = table[table["Net Kar/Zarar"].notna()] if not table.empty else table
            if not real.empty:
                last = real.iloc[-1]
                lines += ["", "15-DK NET Kar/Zarar TABLOSU (son 4 gerçek dilim)"]
                for _, row in real.tail(4).iterrows():
                    lines.append(
                        f"{row['Saat']}: net {float(row['Net Kar/Zarar']):+,.2f} ₺ "
                        f"(gerç. {float(row['Gerçekleşen']):+,.2f} / açık {float(row['Açık Kar/Zarar']):+,.2f})"
                    )
                lines.append(f"Sermaye: {float(last['Sermaye']):,.2f} ₺")
        except Exception:
            pass

    lines += ["", "Yatırım tavsiyesi değildir. Seviyeleri KAP ve güncel fiyattan teyit edin."]
    return "\n".join(lines)


def send_notification(text: str, settings: dict[str, Any] | None = None) -> list[tuple[str, bool, str]]:
    """Etkin kanallara YALNIZCA durum metni gönderir; kanal bazlı sonuç döndürür.

    Bölüm 7: bakiye / K-Z / emir no / adet / pozisyon içeren satırlar
    merkezi olarak ayıklanır. ntfy konusu secrets -> settings sırasıyla okunur.
    """
    safe_text = status_only(text)
    results: list[tuple[str, bool, str]] = []
    if telegram_enabled(settings):
        results.append(("Telegram", *send_telegram(safe_text, settings)))
    if ntfy_enabled(settings):
        results.append(("ntfy", *send_ntfy(safe_text, ntfy_topic(settings))))
    if email_enabled(settings):
        results.append(("E-posta", *send_email(safe_text, settings)))
    if not results:
        results.append(("Hiçbiri", False, "Aktif bildirim kanalı yok."))
    return results


def _read_secrets() -> dict[str, Any]:
    if not SECRETS_PATH.exists():
        return {}
    try:
        return tomllib.loads(SECRETS_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError, tomllib.TOMLDecodeError):
        return {}


def save_secrets_section(section: str, values: dict[str, str]) -> None:
    data = _read_secrets()
    current = dict(data.get(section, {}) or {})
    current.update({k: v for k, v in values.items() if v})
    data[section] = current
    lines = ["# YEREL GİZLİ ANAHTARLAR - COMMIT ETMEYİN", ""]
    for name, section_values in data.items():
        if not isinstance(section_values, dict):
            continue
        lines.append(f"[{name}]")
        for key, value in section_values.items():
            lines.append(f"{key} = {json.dumps(str(value), ensure_ascii=False)}")
        lines.append("")
    SECRETS_PATH.parent.mkdir(parents=True, exist_ok=True)
    SECRETS_PATH.write_text("\n".join(lines), encoding="utf-8")


def save_credentials(token: str, chat_id: str) -> None:
    save_secrets_section("alerts", {
        "telegram_bot_token": token,
        "telegram_chat_id": chat_id,
    })

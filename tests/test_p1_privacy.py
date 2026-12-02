"""
MUST-HAVE BÖLÜM 7 KABUL TESTLERİ — Sırlar, anahtar ve bildirim gizliliği.

HARD RULES: gerçek emir YOK, ağa çıkış YOK, gizli değer okunmaz/yazdırılmaz.
Tüm dış bildirim çağrıları (``send_ntfy`` / ``send_notification``) monkeypatch
ile taklit edilir; loglar ``tmp_path`` içine yönlendirilir.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

# Bildirim metninde ASLA bulunmaması gereken finansal belirteçler.
_WORD_TOKENS = {
    "kar", "kâr", "karlı", "kârlı", "zarar", "order", "net", "fiyat",
    "sermaye", "kasa", "komisyon", "tl", "adet", "miktar", "pozisyon",
}


def _assert_no_financial(text: str) -> None:
    """Metinde finansal alan sızıntısı olmadığını kanıtlar."""
    low = (text or "").lower()
    for literal in ("₺", "bakiye", "k/z", "miktar", "adet", "pozisyon"):
        assert literal not in low, f"finansal sızıntı ({literal!r}): {text!r}"
    words = {m.group() for m in re.finditer(r"\b\w+\b", low)}
    banned = words & _WORD_TOKENS
    assert not banned, f"finansal sızıntı ({sorted(banned)}): {text!r}"


# ------------------------------------------------------------------ 1) KANALLAR
def test_disabled_channel_no_send_on_both_ui_paths(monkeypatch) -> None:
    """İki UI test düğmesi de merkezi kontrolden geçer; kapalıysa AĞA ÇIKMAZ."""
    from ui import notify

    calls: list[tuple[str, str]] = []

    def spy_send_ntfy(text: str, topic: str, title: str = "HSC Borsa Analiz"):
        calls.append((text, topic))
        return True, "gönderildi"

    monkeypatch.setattr(notify, "send_ntfy", spy_send_ntfy)

    disabled = {"alerts": {"ntfy_enabled": False, "ntfy_topic": "topic-123456789abc"}}

    # app_pages/otonom_durum.py -> notify.test_notification("ntfy", settings, topic=...)
    ok1, msg1 = notify.test_notification("ntfy", disabled, topic="topic-123456789abc")
    # app_pages/ayarlar.py -> notify.test_notification("ntfy", settings)
    ok2, msg2 = notify.test_notification("ntfy", disabled)

    assert (ok1, ok2) == (False, False)
    assert calls == [], "kapalı ntfy kanalında ağa çıkıldı!"
    assert "kapalı" in msg1.lower() and "kapalı" in msg2.lower()

    # Doğrudan send_ntfy çağrısı kalmadığını KAYNAKTAN kanıtla.
    for rel in ("app_pages/otonom_durum.py", "app_pages/ayarlar.py"):
        src = (ROOT / rel).read_text(encoding="utf-8")
        assert "send_ntfy(" not in src, f"{rel} hâlâ doğrudan send_ntfy çağırıyor"
        assert "test_notification(" in src, f"{rel} merkezi kontrolü kullanmıyor"

    # Telegram / e-posta test düğmeleri de aynı kilide bağlı.
    called: list[str] = []
    monkeypatch.setattr(notify, "send_telegram", lambda *a, **k: called.append("tg") or (True, "ok"))
    monkeypatch.setattr(notify, "send_email", lambda *a, **k: called.append("mail") or (True, "ok"))
    assert notify.test_notification("telegram", disabled)[0] is False
    assert notify.test_notification("email", disabled)[0] is False
    assert called == []


def test_ntfy_channel_prefers_secrets_topic(monkeypatch) -> None:
    """Konu secrets'ta varsa ayarlar dosyasındakinden önce kullanılır."""
    from ui import notify

    seen: list[str] = []
    monkeypatch.setattr(
        notify, "send_ntfy",
        lambda text, topic, title="HSC Borsa Analiz": seen.append(topic) or (True, "ok"),
    )
    monkeypatch.setattr(
        notify.secrets_access, "get",
        lambda section, key, default="": "secret-konu-9f8e7d6c5b4a" if key == "ntfy_topic" else default,
    )
    settings = {"alerts": {"ntfy_enabled": True, "ntfy_topic": "settings-konu-12345678"}}

    assert notify.test_notification("ntfy", settings)[0] is True
    assert seen == ["secret-konu-9f8e7d6c5b4a"]

    # secrets boşsa settings'e düşer.
    monkeypatch.setattr(notify.secrets_access, "get", lambda section, key, default="": default)
    assert notify.ntfy_channel(settings)[1] == "settings-konu-12345678"


# --------------------------------------------------------- 2) PAYLOAD GİZLİLİĞİ
def test_notification_text_has_no_financial_keywords() -> None:
    """Bildirim yükleri bakiye/K-Z/adet/fiyat/pozisyon taşımaz, durum korunur."""
    from ui import autonomous_ops as ops, notify

    payloads = [
        ops._safe_payload(
            "HSC GERÇEK İŞLEM",
            "sembol: BTC_TRY\n"
            "alış fiyatı: 100.0000 TL\n"
            "adet: 0.5\n"
            "net kâr/zarar: +1.00 TL\n"
            "güncel bakiye: 507.26 TL\n"
            "işlem: SAT",
        ),
        ops._safe_payload(
            "HSC BOT YAŞIYOR",
            "Saat: 2026-11-24 10:00:00\n"
            "Bot: AÇIK\n"
            "Bakiye: 507.26 TL\n"
            "Son cycle: 5 dk 12 sn önce\n"
            "Açık pozisyon: BTC_TRY · ₺100.00 · 5 dk",
        ),
        ops._safe_payload(
            "HSC FREN",
            "FREN DEVREYE GİRDİ\nSebep: günlük zarar limiti -50 TL aşıldı (order 1234)",
        ),
        notify.status_only("HSC HAFTALIK RAPOR\nToplam K/Z: -12.50 TL\nWin rate: %40"),
    ]
    for payload in payloads:
        assert payload.strip(), "durum metni tamamen boşaldı"
        _assert_no_financial(payload)

    # Anlam korunur: yalnızca durum satırları kalır.
    assert "BOT YAŞIYOR" in payloads[1]
    assert "Bot: AÇIK" in payloads[1]
    assert "Son cycle" in payloads[1]
    assert "FREN DEVREYE GİRDİ" in payloads[2]

    # Fren sebepleri kanonik durum cümlelerine çevrilir (sebep metni sızmaz).
    assert ops._brake_status("HALT: günlük limit -50 TL aşıldı") == "HALT oldu"
    assert ops._brake_status("kill-switch aktif — bakiye 100 TL") == "Kill-switch aktif"
    assert ops._brake_status("stop file mevcut, bot durdu") == "Bot durdu"
    _assert_no_financial(ops._brake_status("zarar 12 TL, order 99, adet 3"))


def test_send_notification_sanitizes_every_payload(monkeypatch) -> None:
    """Merkezi gönderici, hangi modülden gelirse gelsin metni süzer."""
    from ui import notify

    seen: list[str] = []
    monkeypatch.setattr(
        notify, "send_ntfy",
        lambda text, topic, title="HSC Borsa Analiz": seen.append(text) or (True, "ok"),
    )
    settings = {"alerts": {"ntfy_enabled": True, "ntfy_topic": "konu-abcdef12345678"}}

    notify.send_notification(
        "BOT YAŞIYOR\nBot: AÇIK\nBakiye: 500 TL\nNet K/Z: -12 TL\nAçık pozisyon: BTC",
        settings,
    )
    assert len(seen) == 1
    assert "BOT YAŞIYOR" in seen[0] and "Bot: AÇIK" in seen[0]
    _assert_no_financial(seen[0])


def test_trade_notify_payloads_are_status_only(monkeypatch) -> None:
    """Emir/karar bildirimleri sembol, adet, fiyat ve detay taşımaz."""
    from ui import notify, trade_notify

    seen: list[str] = []
    monkeypatch.setattr(
        notify, "send_notification",
        lambda text, settings=None: seen.append(text) or [("ntfy", True, "ok")],
    )
    # Bu üst seviye fonksiyonlar settings parametresi almaz; test için enjekte et.
    settings = {"alerts": {"ntfy_enabled": True}}
    monkeypatch.setattr(trade_notify, "_settings", lambda settings=None: settings or {"alerts": {"ntfy_enabled": True}})

    trade_notify.order_alert(
        "BTC_TRY", "AL", 0.5, 100.0, True,
        "order 887766 balance 50000 TL qty 0.5",
    )
    trade_notify.decision_alert("OPEN", ["bakiye 100 TL", "zarar 5 TL"], 5,
                                {"rate": 80, "n": 10})

    assert seen
    for text in seen:
        _assert_no_financial(text)
    assert any("EMİR" in text for text in seen)
    assert any("KARAR: OPEN" in text for text in seen)


# ---------------------------------------------------------- 3) HAZIRLIK BAYRAKLARI
def test_privacy_status_flags_from_config(monkeypatch, tmp_path) -> None:
    """privacy_status config'den yalnızca boolean bayraklar okur, değer basmaz."""
    from ui import notify

    cfg = tmp_path / "config.yaml"
    cfg.write_text(
        "security:\n"
        "  withdraw_permission: false\n"
        "  api_key_ip_allowlist: true\n"
        "  paper_live_keys_separate: false\n"
        "alerts:\n"
        "  ntfy_enabled: true\n"
        '  ntfy_topic: "hsc-7f3a91c4e82d6b05"\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(notify, "CONFIG_PATH", cfg)

    assert notify.privacy_status() == {
        "withdraw_permission": False,
        "api_key_ip_allowlist": True,
        "paper_live_keys_separate": False,
        "ntfy_enabled": True,
        "topic_predictable": False,
    }

    # Tahmin edilebilir konu tespiti (değer gösterilmeden).
    cfg.write_text(
        "security:\n  withdraw_permission: true\n  api_key_ip_allowlist: false\n"
        "  paper_live_keys_separate: true\nalerts:\n  ntfy_enabled: false\n"
        '  ntfy_topic: "test"\n',
        encoding="utf-8",
    )
    result = notify.privacy_status()
    assert result["topic_predictable"] is True
    assert result["withdraw_permission"] is True
    assert result["ntfy_enabled"] is False

    # Bozuk/missing config patlamaz.
    cfg.write_text("not: [valid", encoding="utf-8")
    assert set(notify.privacy_status()) == {
        "withdraw_permission", "api_key_ip_allowlist", "paper_live_keys_separate",
        "ntfy_enabled", "topic_predictable",
    }


def test_privacy_status_never_returns_secret_values() -> None:
    """ Gerçek config okunsa bile sonuç yalnızca bool'lardan oluşur."""
    from ui import notify

    result = notify.privacy_status()
    assert all(isinstance(value, bool) for value in result.values())
    # Konu / anahtar benzeri hiçbir değer repr içinde görünmez.
    assert not re.search(r"[0-9a-f]{12,}", repr(result))
    assert "hsc-" not in repr(result)
    assert "BOT_TOKEN" not in repr(result)


# --------------------------------------------------------------- 4) LOG GİZLİLİĞİ
def test_no_secret_values_in_module_logs(monkeypatch, tmp_path) -> None:
    """Bu modüllerin oluşturduğu loglara gizli değer yazılmaz (tmp_path)."""
    from ui import autonomous_ops as ops, notify

    log = tmp_path / "autonomous_ops.log"
    monkeypatch.setattr(ops, "LOG", log)

    secret_values = [
        "hsc_sk_live_TOPSECRET123456789",
        "BOT_TOKEN_SUPERSECRET123456",
        "smtp-password-SUPERSECRET99",
        "secret.owner@example.com",
    ]
    # Modüller bu değerleri OKUMAZ; hata metni/log satırı olarak gelen
    # değerleri scrub_secrets maskelemek zorundadır.
    for value in secret_values:
        ops._log(f"bağlantı hatası: {value}")

    ops.weekly_report()  # gerçek bir log üreten modül yolu
    content = log.read_text(encoding="utf-8")
    for value in secret_values:
        assert value not in content, f"gizli değer loga sızdı: {value}"
    assert "***" in content, "maskelendiğine dair kanıt yok"


def test_no_hardcoded_predictable_topic_in_code() -> None:
    """Kodda sabit/tahmin edilebilir konu veya doğrudan konu ataması yok."""
    files = [
        ROOT / "ui" / "notify.py",
        ROOT / "ui" / "trade_notify.py",
        ROOT / "ui" / "autonomous_ops.py",
        ROOT / "app_pages" / "otonom_durum.py",
        ROOT / "app_pages" / "ayarlar.py",
    ]
    for path in files:
        src = path.read_text(encoding="utf-8")
        assert not re.search(r"(?i)\btopic\w*\s*[:=]\s*[\"'][^\"']{3,}[\"']", src), path.name
        assert "ntfy.sh/hsc-" not in src

    src = (ROOT / "ui" / "notify.py").read_text(encoding="utf-8")
    assert "secrets.choice" in src, "rastgele konu üretimi zayıflamış"

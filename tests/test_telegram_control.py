"""TELEGRAM KONTROLÜ — izin listesi fail-closed, /durdur güvenli yönde."""
from __future__ import annotations

import json

import pytest

from ui import auth
from ui import telegram_control as tgc

SECRET = "123456789:" + "A1b2" * 9  # BotFather biçimi: id + 36 karakter


@pytest.fixture()
def tg_env(tmp_path, monkeypatch):
    monkeypatch.setattr(auth, "USERS_DIR", tmp_path)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", SECRET)
    monkeypatch.setenv("TELEGRAM_ALLOWED_CHAT_IDS", "42, 43")
    monkeypatch.setattr(tgc, "_store_value", lambda key: "")
    yield tmp_path
    tgc.stop()


def test_yardim_ve_izin_listesi(tg_env):
    r = tgc.handle_command(42, "/yardim")
    assert r is not None and "/bakiye" in r and "/durdur" in r
    assert tgc.handle_command(99, "/bakiye") is None
    assert tgc.handle_command("yabanci", "/yardim") is None


def test_bakiye_saglayici_kullanir(tg_env):
    r = tgc.handle_command(43, "/bakiye", balance_provider=lambda: 1234.5)
    assert r is not None and "1,234" in r


def test_durdur_yalnizca_izinli_sohbette(tg_env):
    calls = []
    r = tgc.handle_command(42, "/durdur",
                           halt_provider=lambda: calls.append(1))
    assert r is not None and "DURDURULDU" in r and calls == [1]
    r2 = tgc.handle_command(99, "/durdur",
                            halt_provider=lambda: calls.append(1))
    assert r2 is None and calls == [1]


def test_poll_once_offset_ve_cevap(tg_env):
    sent = []

    def getter(token, offset):
        assert token == SECRET
        return [{"update_id": 7,
                 "message": {"chat": {"id": 42}, "text": "/durum"}}]

    off = tgc.poll_once(offset=0, getter=getter,
                        sender=lambda tok, chat, text: sent.append((chat, text)),
                        durum_provider=lambda: {"verdict": "NO-GO",
                                                "paper_only": True, "go": False,
                                                "trip": ""})
    assert off == 8
    assert sent and sent[0][0] == "42" and "NO-GO" in sent[0][1]


def test_yapilandirma_yoksa_kapali(tmp_path, monkeypatch):
    monkeypatch.setattr(auth, "USERS_DIR", tmp_path)
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_ALLOWED_CHAT_IDS", raising=False)
    monkeypatch.setattr(tgc, "_store_value", lambda key: "")
    assert tgc.configured() is False
    st = tgc.start()
    assert st["disabled"] is True and st["running"] is False


def test_durum_sir_yazdirilmaz(tg_env):
    st = tgc.status()
    assert st["configured"] is True and st["allowlist_count"] == 2
    assert st["token_format_ok"] is True
    assert SECRET not in json.dumps(st)
    assert "42" not in json.dumps(st)


def test_token_format_dogrulama():
    assert tgc.token_gecerli_format(SECRET) is True
    assert tgc.token_gecerli_format("BOT_TOKEN_BURAYA") is False
    assert tgc.token_gecerli_format("123:kisa") is False
    assert tgc.token_gecerli_format("") is False

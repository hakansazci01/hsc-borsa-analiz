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


def test_btc_komutu_asistan_durumunu_soyler(tg_env):
    durum = {"decision": "SAT", "price": 2381820.0, "rsi": 22.4,
             "updated_at": "2026-12-08T18:41:02"}
    r = tgc.handle_command(42, "/btc", btc_provider=lambda: durum)
    assert r is not None and "SAT" in r and "NO-GO" in r and "emir yok" in r
    # İzin listesinde olmayan sohbet BTC durumunu da göremez
    assert tgc.handle_command(99, "/btc", btc_provider=lambda: durum) is None
    # Kayıt yoksa dürüst "bekleniyor" yanıtı
    r2 = tgc.handle_command(42, "/btc", btc_provider=lambda: {})
    assert r2 is not None and "bekleniyor" in r2
    assert "/btc" in tgc.HELP_TEXT


def test_canli_islem_komutlari_izinli_sohbette(tg_env):
    feed = {
        "updated_at": "2026-12-08 20:20:00",
        "ozet": {"nakit_try": 194.85, "varlik_degeri_try": 52.11,
                 "acik_kz_try": 41.92, "gerceklesen_kz_try": 918.65,
                 "odenen_komisyon_try": 26.02},
        "bakiye_try": 267.05, "gun_net_try": -3.2, "fren_ihlal": False,
        "son_karar": {"reason_code": "NO_GO", "net": -1.5},
        "kapi": {"go": False, "paper_only": True},
        "kar": {"gerceklesen_try": 918.65, "acik_kz_try": 41.92,
                "toplam_try": 960.57, "medyan_net_pct": -0.304,
                "beklenen_emir": 0, "guven": "DÜŞÜK"},
        "ilk_varliklar": [{"sembol": "BTC_TRY", "kz_try": 24.17,
                           "anlik_degeri_try": 24.17}],
        "varlik_sayisi": 1,
        "btc": {"decision": "SAT"}, "eth": {"decision": "BEKLE"},
    }
    for cmd, parca in (
        ("/islem", "194.85"), ("/ozet", "KAPALI"),
        ("/kar", "960.57"), ("/pozisyon", "BTC_TRY"),
        ("/eth", "BEKLE"),
    ):
        r = tgc.handle_command(42, cmd, feed_provider=lambda: feed)
        assert r is not None and parca in r, (cmd, r)
        assert tgc.handle_command(99, cmd, feed_provider=lambda: feed) is None
    for cmd in ("/islem", "/ozet", "/kar", "/eth"):
        assert cmd in tgc.HELP_TEXT


def test_feed_yoksa_komutlar_fail_closed(tg_env):
    r = tgc.handle_command(42, "/islem", feed_provider=lambda: {})
    assert r is not None and "fail-closed" in r
    r2 = tgc.handle_command(42, "/ozet", feed_provider=lambda: {})
    assert r2 is not None and "fail-closed" in r2

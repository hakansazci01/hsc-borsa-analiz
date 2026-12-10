"""Telegram canlı işlem akışı — salt okunur, fail-closed, NO-GO sözleşmesi."""

from __future__ import annotations

import json

import pytest

from ui import auth
from ui import telegram_feed as tf


@pytest.fixture()
def feed_env(tmp_path, monkeypatch):
    monkeypatch.setattr(auth, "USERS_DIR", tmp_path)
    monkeypatch.setattr(tf, "_CACHE", {})
    yield tmp_path
    tf.stop()
    monkeypatch.setattr(tf, "_CACHE", {})


def _providers():
    return dict(
        varlik_provider=lambda: {
            "zaman": "08.12.2026 20:20:00",
            "ozet": {"nakit_try": 194.85, "varlik_degeri_try": 52.11,
                     "acik_kz_try": 41.92, "gerceklesen_kz_try": 918.65,
                     "odenen_komisyon_try": 26.02},
            "varliklar": [{"sembol": "BTC_TRY", "kz_try": 24.17,
                           "anlik_degeri_try": 24.17}],
        },
        fren_provider=lambda: {"balance": 267.05, "day_net_pnl": -3.2,
                              "week_net_pnl": -7.1, "daily_breached": False,
                              "weekly_breached": False, "dd_breached": False},
        kar_provider=lambda: {"gerceklesen_try": 918.65, "acik_kz_try": 41.92,
                             "toplam_try": 960.57, "medyan_net_pct": -0.304,
                             "beklenen_emir": 0, "guven": "DÜŞÜK"},
        karar_provider=lambda: [{"reason_code": "NO_GO", "net": -1.5}],
        defter_provider=lambda: {"acik": 0, "toplam": 3},
        btc_provider=lambda: {"decision": "SAT", "price": 2378090.0,
                             "rsi": 42.9, "updated_at": "20:20:00"},
        eth_provider=lambda: {"decision": "BEKLE", "price": 72018.0,
                             "rsi": 50.0, "updated_at": "20:20:00"},
        kapi_provider=lambda: {"go": False, "paper_only": True,
                              "kaynak": "kapalı"},
    )


def test_olustur_gercek_veriyi_okur_ve_gondermez(feed_env):
    feed = tf.olustur(**_providers())
    assert feed["ozet"]["nakit_try"] == 194.85
    assert feed["bakiye_try"] == 267.05
    assert feed["son_karar"]["reason_code"] == "NO_GO"
    assert feed["btc"]["decision"] == "SAT"
    assert feed["eth"]["decision"] == "BEKLE"
    assert feed["kapi"]["go"] is False
    assert feed["live_allowed"] is False
    assert feed["verdict"] == "NO-GO"


def test_hata_olursa_fail_soft(feed_env):
    def patla():
        raise RuntimeError("ag kapali")

    p = _providers()
    p["varlik_provider"] = patla
    p["fren_provider"] = patla
    feed = tf.olustur(**p)
    assert any("RuntimeError" in e for e in feed["errors"])
    assert feed["ozet"]["nakit_try"] is None
    assert feed["live_allowed"] is False


def test_refresh_ve_disk_onbellek(feed_env):
    feed = tf.refresh_and_cache(**_providers())
    assert tf.read_cached()["updated_at"] == feed["updated_at"]
    disk = json.loads((feed_env / "telegram_feed.json").read_text(encoding="utf-8"))
    assert disk["ozet"]["gerceklesen_kz_try"] == 918.65
    metin = json.dumps(disk)
    assert "BOT_TOKEN" not in metin and "chat_id" not in metin
    assert disk["live_allowed"] is False


def test_mesajlar_gercek_veri_ve_nogo_icerir(feed_env):
    feed = tf.refresh_and_cache(**_providers())
    islem = tf.mesaj_islem(feed)
    ozet = tf.mesaj_ozet(feed)
    kar = tf.mesaj_kar(feed)
    poz = tf.mesaj_pozisyon(feed)
    assert "194.85" in islem and "26.02" in islem and "emir yok" in islem
    assert "KAPALI" in ozet and "NO_GO" in ozet and "emir gönderilmez" in ozet
    assert "960.57" in kar and "Garanti değildir" in kar
    assert "BTC_TRY" in poz and "ilk 5" not in poz.lower() or "BTC_TRY" in poz

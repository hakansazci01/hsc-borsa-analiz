"""İş 3/7 — Tek bildirim noktası (ui.bildirimler): hata, durdurma, günlük özet.

Kuru çalışma modu varsayılan; dış kanala gerçek gönderim YOK. Günlük özet
aynı gün için yalnızca bir kez kayıt üretir. Tüm yollar tmp_path.
"""
from __future__ import annotations

import pytest

from ui import bildirimler as b


@pytest.fixture(autouse=True)
def _izole(monkeypatch, tmp_path):
    monkeypatch.setattr(b, "FILE", tmp_path / "bildirim.jsonl")
    monkeypatch.delenv("HSC_NOTIFY_DRY_RUN", raising=False)
    return tmp_path


def _patlat(*a, **k):
    raise AssertionError("kuru modda dış kanal çağrılmamalı")


def test_kuru_mod_varsayilan_ve_hata_durdurma_tek_noktadan(monkeypatch):
    from ui import notify

    monkeypatch.setattr(notify, "send_notification", _patlat)
    assert b.dry_run() is True
    h = b.hata_bildir("bağlantı hatası token=GIZLI", anahtar="hata:api")
    assert h["dry_run"] is True and h["gonderildi"] is False
    assert h["onem"] == "kritik" and h["kaynak"] == "hata"
    assert "GIZLI" not in h["mesaj"] and "[MASKELENDİ]" in h["mesaj"]

    d = b.durdurma_bildir("günlük zarar limiti aşıldı", anahtar="durdurma:x")
    assert d["onem"] == "kritik" and d["kaynak"] == "durdurma"
    assert d["dry_run"] is True and d["gonderildi"] is False
    rows = b.liste(10)
    assert {r["kaynak"] for r in rows} == {"hata", "durdurma"}


def test_gunluk_ozet_ayni_gun_bir_kez_uretilir(monkeypatch):
    from ui import notify

    monkeypatch.setattr(notify, "send_notification", _patlat)
    r1 = b.gunluk_ozet_bildir("2026-12-20", net=12.5, islem=3, simdi=1000.0)
    r2 = b.gunluk_ozet_bildir("2026-12-20", net=99.9, islem=9, simdi=2000.0)
    assert r1["tekrar"] is False and r2["tekrar"] is True
    assert r1["dry_run"] is True and r1["gonderildi"] is False
    rows = [r for r in b.liste(10) if r["anahtar"] == "gunluk_ozet:2026-12-20"]
    assert len(rows) == 1
    assert "2026-12-20" in rows[0]["mesaj"] and "+12.50 TL" in rows[0]["mesaj"]
    # Ertesi gün yeni kayıt.
    r3 = b.gunluk_ozet_bildir("2026-12-21", net=-4.0, islem=1, simdi=90000.0)
    assert r3["tekrar"] is False
    assert len([r for r in b.liste(10)
                if str(r["anahtar"]).startswith("gunluk_ozet:")]) == 2


def test_kuru_degilken_mevcut_kanal_cagrilir(monkeypatch):
    from ui import notify

    calls: list[str] = []

    def fake_send(text, settings=None):
        calls.append(text)
        return [("ntfy", True, "ok")]

    monkeypatch.setattr(notify, "send_notification", fake_send)
    r = b.gonder("test", "deneme", onem="bilgi", anahtar="t:1", kuru=False)
    assert r["dry_run"] is False and r["gonderildi"] is True
    assert len(calls) == 1 and "deneme" in calls[0]
    # Kuru mod açıkken aynı çağrı kanala gitmez.
    b.gonder("test", "deneme2", anahtar="t:2", kuru=True)
    assert len(calls) == 1


def test_kill_switch_engage_durdurma_bildirimi_uretir(monkeypatch, tmp_path):
    from ui import kill_switch as ks

    monkeypatch.setattr(ks, "FILE", tmp_path / "KILL_SWITCH")
    monkeypatch.setattr(ks, "LOG", tmp_path / "kill_switch.log")
    ks.engage("manual", "pytest")
    rows = [r for r in b.liste(10) if r["kaynak"] == "durdurma"]
    assert len(rows) == 1 and rows[0]["onem"] == "kritik"
    assert rows[0]["anahtar"] == "durdurma:kill_switch"
    assert b.dry_run() is True

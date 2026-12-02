"""Ardışık cihaz aynası testleri — sıra, idempotency, timeout."""

from __future__ import annotations

import json
import time

from ui import mirror_sequence as m


def _clear(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "COMMANDS", tmp_path / "cmds.json")
    monkeypatch.setattr(m, "EVENTS", tmp_path / "events.jsonl")
    monkeypatch.setattr(m, "HEARTBEATS", tmp_path / "beats.json")
    monkeypatch.setattr(m, "REPLIES", tmp_path / "replies.jsonl")
    (tmp_path / "cmds.json").write_text(json.dumps({"commands": []}), encoding="utf-8")
    (tmp_path / "events.jsonl").write_text("", encoding="utf-8")
    (tmp_path / "beats.json").write_text("{}", encoding="utf-8")


def test_enqueue_sequence_order(tmp_path, monkeypatch):
    _clear(tmp_path, monkeypatch)
    a = m.enqueue("MOBİL", "MASAÜSTÜ", "navigate", "A")
    b = m.enqueue("MOBİL", "MASAÜSTÜ", "status_request", "B")
    c = m.enqueue("MOBİL", "MASAÜSTÜ", "focus_page", "C")
    assert [a["seq"], b["seq"], c["seq"]] == [1, 2, 3]
    assert m.next_for("MASAÜSTÜ")["seq"] == 1  # sıradaki her zaman en küçük


def test_ack_then_apply_ordered(tmp_path, monkeypatch):
    _clear(tmp_path, monkeypatch)
    m.enqueue("MOBİL", "MASAÜSTÜ", "navigate", "A")
    m.enqueue("MOBİL", "MASAÜSTÜ", "status_request", "B")
    m.ack("MASAÜSTÜ")
    assert m.next_for("MASAÜSTÜ")["command"]["status"] == "seen"
    r1 = m.apply_next("MASAÜSTÜ")
    r2 = m.apply_next("MASAÜSTÜ")
    assert r1["seq"] == 1 and r2["seq"] == 2  # ARDIŞIK, atlama yok
    assert m.state_of("MASAÜSTÜ")["active"] == 0
    assert m.state_of("MASAÜSTÜ")["done"] == 2


def test_drain_all_in_order(tmp_path, monkeypatch):
    _clear(tmp_path, monkeypatch)
    for i in range(5):
        m.enqueue("MOBİL", "MASAÜSTÜ", "navigate", f"P{i}")
    m.ack("MASAÜSTÜ")
    out = m.drain("MASAÜSTÜ")
    assert [r["seq"] for r in out] == [1, 2, 3, 4, 5]
    assert m.state_of("MASAÜSTÜ")["done"] == 5


def test_alert_notify_idempotency_key(tmp_path, monkeypatch):
    """::DEV173 — aynı tetikleme tekrar edilmez; alıcı/kullanıcı ayrılır."""
    _clear(tmp_path, monkeypatch)
    alert = {"id": "a1", "symbol": "BTC_TRY",
             "fired_at": "2026-11-27T09:00:00"}
    key = m.notify_key(alert, "MOBİL", "ahmet")
    a = m.enqueue("MASAÜSTÜ", "MOBİL", "alert_notify", "x",
                  user="ahmet", idempotency_key=key)
    b = m.enqueue("MASAÜSTÜ", "MOBİL", "alert_notify", "x",
                  user="ahmet", idempotency_key=key)
    assert a["duplicate"] is False and b["duplicate"] is True
    assert a["seq"] == b["seq"] == 1  # ikinci komut kuyruğa girmedi
    # farklı alıcı (bağımsız tüketici) bastırılmaz
    c = m.enqueue("MOBİL", "MASAÜSTÜ", "alert_notify", "x", user="ahmet",
                  idempotency_key=m.notify_key(alert, "MASAÜSTÜ", "ahmet"))
    assert c["duplicate"] is False and c["seq"] == 2
    # farklı kullanıcı bastırılmaz
    d = m.enqueue("MASAÜSTÜ", "MOBİL", "alert_notify", "x", user="biri",
                  idempotency_key=m.notify_key(alert, "MOBİL", "biri"))
    assert d["duplicate"] is False and d["seq"] == 3
    # gerçek yeniden tetikleme (yeni olay zamanı) geçer
    again = dict(alert, fired_at="2026-11-27T09:01:00")
    e = m.enqueue("MASAÜSTÜ", "MOBİL", "alert_notify", "x", user="ahmet",
                  idempotency_key=m.notify_key(again, "MOBİL", "ahmet"))
    assert e["duplicate"] is False and e["seq"] == 4


def test_idempotent_timeout(tmp_path, monkeypatch):
    _clear(tmp_path, monkeypatch)
    e = m.enqueue("MOBİL", "MASAÜSTÜ", "navigate", "A")
    first = m.apply_next("MASAÜSTÜ")
    again = m.apply_next("MASAÜSTÜ")
    assert first["applied"] is True
    assert again["applied"] is False and "yok" in again["reason"]

    # GÖRÜLEN (seen) ve çok eski komut ASLA timeout'a düşmez (Meta ::SIRA2)
    m.enqueue("MOBİL", "MASAÜSTÜ", "navigate", "B")
    m.ack("MASAÜSTÜ")
    p = tmp_path / "cmds.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    d["commands"][-1]["ts"] = time.time() - 30
    p.write_text(json.dumps(d), encoding="utf-8")
    t = m.apply_next("MASAÜSTÜ")
    assert t["applied"] is True and t["timeout"] is False

    # Sadece hiç GÖRÜLMEMİŞ (pending) ve 24 saatten eski komut terk edilir
    m.enqueue("MOBİL", "MASAÜSTÜ", "navigate", "C")
    d = json.loads(p.read_text(encoding="utf-8"))
    d["commands"][-1]["ts"] = time.time() - (m.ABANDON_AFTER_SEC + 10)
    p.write_text(json.dumps(d), encoding="utf-8")
    ab = m.apply_next("MASAÜSTÜ")
    assert ab["timeout"] is True and ab["applied"] is False


def test_effect_gate_fail_closed(tmp_path, monkeypatch):
    """Meta ::ONAY20 — etki başarısızsa done yazılmaz, kuyruk korunur."""
    _clear(tmp_path, monkeypatch)
    m.enqueue("MOBİL", "MASAÜSTÜ", "navigate", "ANA PANEL")
    m.ack("MASAÜSTÜ")

    failed = m.apply_next("MASAÜSTÜ", effect=lambda c: {"ok": False, "reason": "sayfa_yok"})
    assert failed["applied"] is False and failed["effect_ok"] is False
    assert m.state_of("MASAÜSTÜ")["active"] == 1  # hâlâ kuyrukta, kayıp yok

    ok = m.apply_next("MASAÜSTÜ", effect=lambda c: {"ok": True})
    assert ok["applied"] is True and ok["effect_ok"] is True
    assert m.state_of("MASAÜSTÜ")["done"] == 1
    assert m.apply_next("MASAÜSTÜ", effect=lambda c: {"ok": True})["applied"] is False


def test_effect_rerun_is_success(tmp_path, monkeypatch):
    """Sayfa değişimi akış kontrolü exception'ı gerçek etkidir, geri alınmaz."""
    _clear(tmp_path, monkeypatch)
    m.enqueue("MOBİL", "MASAÜSTÜ", "navigate", "ANA PANEL")
    m.ack("MASAÜSTÜ")

    class RerunException(Exception):
        pass

    def effect(_cmd):
        raise RerunException("page change")

    r = m.apply_next("MASAÜSTÜ", effect=effect)
    assert r["applied"] is True and r["effect_ok"] is True
    assert m.state_of("MASAÜSTÜ")["done"] == 1


def test_reply_idempotent(tmp_path, monkeypatch):
    _clear(tmp_path, monkeypatch)
    r1 = m.write_reply("MOBİL", 7, "NO-GO · çevrimiçi")
    r2 = m.write_reply("MOBİL", 7, "NO-GO · çevrimiçi")
    assert r1["duplicate"] is False and r2["duplicate"] is True
    rows = m.read_replies("MOBİL")
    assert len(rows) == 1 and rows[0]["summary"].startswith("NO-GO")


def test_reject_invalid(tmp_path, monkeypatch):
    _clear(tmp_path, monkeypatch)
    assert m.enqueue("A", "A", "navigate")["ok"] is False
    assert m.enqueue("A", "B", "place_order")["ok"] is False


def test_legacy_commands_normalized(tmp_path, monkeypatch):
    """Eski seq'siz komutlar güvenli hale gelir, yeni komutların sırası bozulmaz."""
    _clear(tmp_path, monkeypatch)
    (tmp_path / "cmds.json").write_text(json.dumps({"commands": [
        {"id": "old1", "to": "MOBİL", "status": "seen", "ts": 1, "action": "navigate"},
        {"id": "old2", "to": "MOBİL", "status": "seen", "ts": 2, "action": "focus_page"},
    ]}), encoding="utf-8")
    assert m.next_for("MOBİL")["seq"] == -2  # normalize edildi, KeyError yok
    new = m.enqueue("MASAÜSTÜ", "MOBİL", "status_request")
    assert new["seq"] == 1  # eski negatif seq'ler yeni sırayı etkilemez
    assert m.state_of("MOBİL")["done"] == 0
    # eski komutlar da sırayla uygulanır, kuyruk temizlenir
    out = m.drain("MOBİL")
    assert len(out) == 3 and out[-1]["seq"] == 1
    assert m.state_of("MOBİL")["active"] == 0


def test_timeout_starts_at_seen_not_enqueue(tmp_path, monkeypatch):
    """Geç dönen cihazda sıradaki komutlar gecikme yüzünden atlanmamalı."""
    _clear(tmp_path, monkeypatch)
    for i in range(3):
        m.enqueue("MASAÜSTÜ", "MOBİL", "navigate", f"B{i}")
    # gönderim zamanını 30 sn geriye çek (cihaz geç döndü)
    p = tmp_path / "cmds.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    for c in d["commands"]:
        c["ts"] = time.time() - 30
    p.write_text(json.dumps(d), encoding="utf-8")
    # cihaz döndüğünde hepsini görür → seen anı şimdi
    assert m.ack("MOBİL")["acknowledged"] == 3
    out = m.drain("MOBİL")
    assert [r["seq"] for r in out] == [1, 2, 3]
    assert all(r["applied"] and not r["timeout"] for r in out)
    assert m.state_of("MOBİL")["done"] == 3


def test_heartbeat_online_offline(tmp_path, monkeypatch):
    """2 sn heartbeat, 6 sn sessizlik = çevrimdışı."""
    _clear(tmp_path, monkeypatch)
    assert m.heartbeat_status("MOBİL")["online"] is False
    b = m.heartbeat("MOBİL")
    assert b["beats"] == 1
    st = m.heartbeat_status("MOBİL")
    assert st["online"] is True and st["beats"] == 1
    # eski heartbeat -> çevrimdışı
    d = json.loads((tmp_path / "beats.json").read_text(encoding="utf-8"))
    d["MOBİL"]["last_seen"] = time.time() - 10
    (tmp_path / "beats.json").write_text(json.dumps(d), encoding="utf-8")
    assert m.heartbeat_status("MOBİL")["online"] is False
    assert m.heartbeat("MOBİL")["beats"] == 2


def test_device_identity_persists_across_reload(tmp_path, monkeypatch):
    """Tam sayfa yenilemesinde query param olmasa bile cihaz korunur."""
    _clear(tmp_path, monkeypatch)
    monkeypatch.setattr(m, "DEVICE_FILE", tmp_path / "devices.json")
    assert m.load_device("kullanici") is None
    m.persist_device("kullanici", m.DEVICE_MOBILE)
    assert m.load_device("kullanici") == m.DEVICE_MOBILE
    m.persist_device("diger", m.DEVICE_DESKTOP)
    assert m.load_device("kullanici") == m.DEVICE_MOBILE
    assert m.load_device("diger") == m.DEVICE_DESKTOP


def test_restart_resume_no_command_loss(tmp_path, monkeypatch):
    """Yeniden başlatma sonrası seq kaldığı yerden devam eder, komut kaybolmaz."""
    _clear(tmp_path, monkeypatch)
    for i in range(3):
        m.enqueue("MOBİL", "MASAÜSTÜ", "navigate", f"R{i}")
    # "yeniden başlatma": dosyayı yeniden oku, süreç hafızası sıfır
    before = m.queue_resume_state("MASAÜSTÜ")
    assert before["pending"] == 3 and before["resume_seq"] == 1
    assert before["next_new_seq"] == 4 and before["persisted"] is True
    after = m.enqueue("MOBİL", "MASAÜSTÜ", "status_request", "R3")
    assert after["seq"] == 4
    out = m.drain("MASAÜSTÜ")
    assert [r["seq"] for r in out] == [1, 2, 3, 4]
    assert m.state_of("MASAÜSTÜ")["done"] == 4

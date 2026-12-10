"""::DEV107 — alarm bildirimi sıralı kuyruğa GERÇEKTEN giriyor mu?"""
from __future__ import annotations

import json

import pytest

from ui import mirror_sequence as mq
from ui import session_mirror as sm


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    monkeypatch.setattr(mq, "COMMANDS", tmp_path / "cmds.json")
    monkeypatch.setattr(mq, "EVENTS", tmp_path / "ev.jsonl")
    monkeypatch.setattr(sm, "COMMANDS", tmp_path / "sm_cmds.json")
    monkeypatch.setattr(sm, "EVENTS", tmp_path / "sm_ev.jsonl")
    yield


def test_alert_notify_is_allowed_in_both_queues():
    assert "alert_notify" in mq.ALLOWED_ACTIONS
    assert "alert_notify" in sm.ALLOWED_ACTIONS

    a = mq.enqueue("MASAÜSTÜ", "MOBİL", "alert_notify", "BTC_TRY above 100")
    assert a["ok"] is True
    assert mq.next_for("MOBİL")["command"]["action"] == "alert_notify"

    b = sm.send_command("MASAÜSTÜ", "MOBİL", "alert_notify", "ETH_TRY below 10")
    assert b["ok"] is True


def test_order_still_forbidden():
    assert mq.enqueue("A", "B", "place_order")["ok"] is False
    assert sm.send_command("A", "B", "place_order")["ok"] is False


def test_global_delivery_preserves_order(monkeypatch):
    """DEV108: bildirim, sıradaki komutsa her sayfada teslim edilir."""
    mq.enqueue("MASAÜSTÜ", "MOBİL", "navigate", "ANA PANEL")
    mq.enqueue("MASAÜSTÜ", "MOBİL", "alert_notify", "BTC_TRY above 1")
    effects: list[str] = []

    def effect(cmd):
        effects.append(str(cmd.get("payload")))
        return {"ok": True}

    first = mq.apply_notify("MOBİL", effect=effect)
    assert first["applied"] is False and first["reason"] == "seq:sira_baska_komut"
    assert effects == []  # öndeki gezinme komutu atlanmıyor

    mq.apply_next("MOBİL", effect=lambda c: {"ok": True})  # sıradaki navigate
    second = mq.apply_notify("MOBİL", effect=effect)
    assert second["applied"] is True
    assert effects == ["BTC_TRY above 1"]


def test_notification_effect_and_stale_drop(monkeypatch):
    mq.enqueue("MASAÜSTÜ", "MOBİL", "alert_notify", "BTC_TRY above 100")
    seen: list[str] = []

    def effect(cmd):
        seen.append(str(cmd.get("payload")))
        return {"ok": True, "note": "alarm_gosterildi"}

    r = mq.apply_next("MOBİL", effect=effect)
    assert r["applied"] is True and r["action"] == "alert_notify"
    assert seen == ["BTC_TRY above 100"]

    # Bayat bildirim (10 dk) gösterilmez — eski alarm kafa karıştırmaz.
    mq.enqueue("MASAÜSTÜ", "MOBİL", "alert_notify", "ESKI alarm")
    p = mq.COMMANDS
    data = json.loads(p.read_text(encoding="utf-8"))
    for c in data["commands"]:
        if c.get("status") == "pending":
            c["ts"] -= mq.NOTIFY_MAX_AGE_SEC + 1
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    seen.clear()
    out = mq.apply_next("MOBİL", effect=effect)
    assert out["applied"] is False and out["timeout"] is True
    assert seen == []  # etki hiç çağrılmadı


def test_fresh_notifications_batch_in_one_cycle(monkeypatch):
    """::DEV177 — ardışık taze bildirimler tek 60 sn döngüsünde teslim edilir."""
    for i in range(3):
        mq.enqueue("MASAÜSTÜ", "MOBİL", "alert_notify", f"ALARM-{i}",
                   user="ahmet", idempotency_key=f"alert|b{i}")
    seen: list[str] = []

    def effect(cmd):
        seen.append(str(cmd.get("payload")))
        return {"ok": True}

    out = mq.apply_notify("MOBİL", effect=effect, user="ahmet")
    assert out["applied"] is True and out["delivered"] == 3
    assert seen == ["ALARM-0", "ALARM-1", "ALARM-2"]
    assert mq.state_of("MOBİL", "ahmet")["active"] == 0


def test_batch_stops_at_other_command(monkeypatch):
    """::DEV177 — sıra korunur; gezinme komutu görülür görülmez durulur."""
    mq.enqueue("MASAÜSTÜ", "MOBİL", "alert_notify", "ALARM-1",
               user="ahmet", idempotency_key="alert|c1")
    mq.enqueue("MASAÜSTÜ", "MOBİL", "navigate", "ANA PANEL", user="ahmet")
    mq.enqueue("MASAÜSTÜ", "MOBİL", "alert_notify", "ALARM-2",
               user="ahmet", idempotency_key="alert|c2")
    seen: list[str] = []
    def effect(c):
        return seen.append(str(c.get("payload"))) or {"ok": True}

    out = mq.apply_notify("MOBİL", effect=effect, user="ahmet")
    assert out["delivered"] == 1 and seen == ["ALARM-1"]
    assert mq.next_for("MOBİL", "ahmet")["command"]["action"] == "navigate"
    mq.apply_next("MOBİL", effect=lambda c: {"ok": True}, user="ahmet")
    assert mq.apply_notify("MOBİL", effect=effect, user="ahmet")["delivered"] == 1
    assert seen == ["ALARM-1", "ALARM-2"]


def test_stale_notifications_do_not_block_fresh_one(monkeypatch):
    """::DEV174 — bayatlar tek geçişte temizlenir, taze aynı turda teslim edilir."""
    for i, payload in enumerate(("ESKI-1", "ESKI-2", "TAZE")):
        mq.enqueue("MASAÜSTÜ", "MOBİL", "alert_notify", payload, user="ahmet",
                   idempotency_key=f"alert|test{i}")
    p = mq.COMMANDS
    data = json.loads(p.read_text(encoding="utf-8"))
    for c in data["commands"][:2]:
        c["ts"] -= mq.NOTIFY_MAX_AGE_SEC + 1
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    seen: list[str] = []

    def effect(cmd):
        seen.append(str(cmd.get("payload")))
        return {"ok": True}

    purge = mq.purge_expired_notify("MOBİL", "ahmet")
    assert purge["purged"] == 2
    out = mq.apply_notify("MOBİL", effect=effect, user="ahmet")
    assert out["applied"] is True and seen == ["TAZE"]
    assert mq.state_of("MOBİL", "ahmet")["active"] == 0


def test_purge_releases_expired_dedupe_key(monkeypatch):
    """::DEV175 — TTL dolan bildirimin anahtarı serbest, geç teslim gelebilir."""
    key = "alert|a1|BTC_TRY|2026-11-27T09:00:00|MOBİL|ahmet"
    mq.enqueue("MASAÜSTÜ", "MOBİL", "alert_notify", "ESKI",
               user="ahmet", idempotency_key=key)
    p = mq.COMMANDS
    data = json.loads(p.read_text(encoding="utf-8"))
    data["commands"][0]["ts"] -= mq.NOTIFY_MAX_AGE_SEC + 1
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    assert mq.purge_expired_notify("MOBİL", "ahmet")["purged"] == 1
    retry = mq.enqueue("MASAÜSTÜ", "MOBİL", "alert_notify", "GEC-TEKRAR",
                       user="ahmet", idempotency_key=key)
    assert retry["duplicate"] is False and retry["seq"] == 2


def test_apply_next_timeout_releases_dedupe_key(monkeypatch):
    """::DEV175 — tekil TTL düşüşü de aynı serbest bırakmayı yapar."""
    key = "alert|a2|BTC_TRY|2026-11-27T09:10:00|MOBİL|ahmet"
    mq.enqueue("MASAÜSTÜ", "MOBİL", "alert_notify", "ESKI",
               user="ahmet", idempotency_key=key)
    p = mq.COMMANDS
    data = json.loads(p.read_text(encoding="utf-8"))
    data["commands"][0]["ts"] -= mq.NOTIFY_MAX_AGE_SEC + 1
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    out = mq.apply_next("MOBİL", user="ahmet")
    assert out["timeout"] is True
    retry = mq.enqueue("MASAÜSTÜ", "MOBİL", "alert_notify", "GEC-TEKRAR",
                       user="ahmet", idempotency_key=key)
    assert retry["duplicate"] is False


def test_queue_is_user_scoped(monkeypatch):
    """DEV110: A'nın bildirimi B'nin oturumuna teslim edilmez."""
    mq.enqueue("MASAÜSTÜ", "MOBİL", "alert_notify", "A'nin alarmi", user="ahmet")
    assert mq.next_for("MOBİL", "ahmet")["command"]["payload"] == "A'nin alarmi"
    assert mq.next_for("MOBİL", "biri")["command"] is None
    assert mq.state_of("MOBİL", "biri")["active"] == 0

    # B kendi cihazında ack/apply yapsa da A'nın komutuna dokunmaz.
    assert mq.ack("MOBİL", "biri")["acknowledged"] == 0
    assert mq.apply_notify("MOBİL", user="biri")["reason"] == "seq:bekleyen_yok"

    seen: list[str] = []
    out = mq.apply_notify("MOBİL", effect=lambda c: seen.append(str(c.get("payload"))) or {"ok": True},
                          user="ahmet")
    assert out["applied"] is True and seen == ["A'nin alarmi"]
    assert mq.state_of("MOBİL", "ahmet")["active"] == 0


def test_global_wiring():
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    entry = (root / "streamlit_app.py").read_text(encoding="utf-8")
    assert "apply_notify(" in entry
    assert "_ms2.ack(_dev2, st.session_state.user)" in entry
    assert "st.toast(" in entry
    assert '"ok": True, "note": "alarm_gosterildi"' in entry  # None dönüşü RED
    assert "user=st.session_state.user" in entry  # ::DEV110
    src = (root / "ui" / "mirror_sequence.py").read_text(encoding="utf-8")
    assert "def apply_notify(" in src
    assert "seq:sira_baska_komut" in src
    assert '("user", "")' in src  # eski komutlar için geriye uyumluluk

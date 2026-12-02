"""Meta 23. parti — ipucu/log filtresi/hata/saglik/akis testleri."""

from __future__ import annotations

from ui import meta_tasks_batch23 as m


def test_g1_tip_card():
    r = m.tip_card("Grid neti ile HODL karşılaştırması")
    assert r["visible"] is True and r["styled"] is True
    assert m.tip_card("")["ok"] is False
    assert m.tip_card("x" * 201)["ok"] is False


def test_g2_log_filter():
    r = m.log_filter(["ERROR fee", "INFO ok", "ERROR spread"], "error")
    assert r["count"] == 2 and all("ERROR" in x for x in r["rows"])
    assert m.log_filter([], "x")["count"] == 0
    assert m.log_filter(None, "")["ok"] is False


def test_g3_error_sane():
    assert m.error_message_sane("Kullanıcı bulunamadı")["sade"] is True
    r = m.error_message_sane("Traceback: KeyError")
    assert r["sade"] is False and "ham_istisna" in r["reason"]


def test_g4_health_refresh():
    assert m.health_refresh(["YESIL", "KIRMIZI"])["refreshed"] is True
    assert m.health_refresh(["YESIL", "YESIL"])["refreshed"] is False
    assert m.health_refresh(["YESIL"])["ok"] is False


def test_g5_full_flow_return():
    r = m.full_flow_and_return(True, True, True, True)
    assert r["all_ok"] is True and r["return_to_meta"] is True
    assert r["live_opened"] is False

"""Meta 22. parti — ipucu/ayarlar/bos durum/log/tam akis testleri."""

from __future__ import annotations

from ui import meta_tasks_batch22 as m


def test_g1_card_tips():
    cards = list(m.CARD_TIPS.keys())
    r = m.card_tips(cards)
    assert r["all_covered"] is True and r["cards"] == 5
    assert m.card_tips(cards + ["bilinmeyen"])["all_covered"] is False
    assert m.card_tips(None)["ok"] is False


def test_g2_settings_card_guest():
    r = m.settings_card(True, save_attempted=True)
    assert r["save_blocked"] is True and r["guest_read_only"] is True
    assert m.settings_card(False, save_attempted=True)["save_blocked"] is False


def test_g3_empty_state():
    assert m.empty_state_check(["veri yok", "bekleniyor"])["sade"] is True
    r = m.empty_state_check(["Traceback:KeyError"])
    assert r["sade"] is False and len(r["bad"]) == 1
    assert m.empty_state_check(None)["ok"] is False


def test_g4_log_viewer():
    r = m.log_viewer(["satir1", "satir2"])
    assert r["lines"] == 2 and r["preview"] == ["satir1", "satir2"]
    assert m.log_viewer(None)["ok"] is False


def test_g5_full_flow():
    assert m.full_flow(True, True, True, True, True)["all_ok"] is True
    assert m.full_flow(True, True, False, True, True)["all_ok"] is False

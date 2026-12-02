"""Meta 27. parti — misafir/arama/yedek/mobil testleri."""

from __future__ import annotations

from ui import meta_tasks_batch27 as m


def test_g1_guest_desc():
    r = m.plugin_desc("misafir", {"user": "misafir"})
    assert r["works"] is True and "salt okunur" in r["description"]
    assert m.guest_login_works(True, True)["works"] is True
    assert m.guest_login_works(True, False)["works"] is False


def test_g2_search():
    r = m.search_works("btc", ["BTC_TRY", "ETH_TRY"])
    assert r["works"] is True and r["count"] == 1
    assert m.search_works("xyz", ["BTC_TRY"])["works"] is False
    assert m.search_works("", None)["ok"] is False


def test_g3_backup_intent():
    r = m.backup_intent(True)
    assert r["intent_recorded"] is True and r["file_written"] is False
    assert r["live_allowed"] is False


def test_g4_mobile_sade():
    assert m.mobile_cards_sade({"durum": 1, "net": 2, "neden": 3})["sade"] is True
    assert m.mobile_cards_sade({"a": 1, "b": 2, "c": 3, "d": 4})["sade"] is False


def test_g5_all():
    assert m.all_plugins({"misafir": True, "arama": True, "yedek": True})["all_work"] is True
    assert m.all_plugins({"misafir": False})["all_work"] is False

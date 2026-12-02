"""Meta 31. parti — kanit/grafik/kilit/mobil testleri."""

from __future__ import annotations

from ui import meta_tasks_batch31 as m


def test_g1_evidence_desc():
    assert m.evidence_desc({"a": True})["works"] is True
    assert m.evidence_desc({"a": False})["works"] is False
    assert m.evidence_desc(None)["ok"] is False


def test_g2_chart_desc():
    good = dict(m.CHART_DATA)
    assert m.chart_desc(good)["correct"] is True
    assert m.chart_desc({"hodl": (0, 0), "fee": m.CHART_DATA["fee"]})["correct"] is False


def test_g3_lock_desc():
    r = m.lock_desc(0, False)
    assert r["works"] is True and "0 emir" in r["description"]
    assert m.lock_desc(1, False)["works"] is False
    assert m.lock_desc(0, True)["works"] is False


def test_g4_mobile_sade():
    assert m.mobile_sade(["a", "b"])["sade"] is True
    assert m.mobile_sade([])["sade"] is False


def test_g5_all():
    assert m.all_plugins({"kanit": True, "grafik": True, "kilit": True})["all_work"] is True

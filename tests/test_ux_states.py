"""Meta ::DEV8 — UX durumları testleri. Canlı emir YOK."""
from __future__ import annotations

from ui import ux_states as ux


def test_states_contract():
    e = ux.empty_state("feed_yok")
    assert e["kind"] == "empty" and e["retry"] is True
    assert e["title"] == "VERİ-YOK" and e["live_allowed"] is False
    l = ux.loading_state("veri bekleniyor")
    assert l["kind"] == "loading" and l["retry"] is False
    err = ux.error_state(ValueError("bozuk"), line="satır 10")
    assert err["kind"] == "error" and "ValueError" in err["title"]
    assert "satır 10" in err["detail"] and err["retry"] is True
    assert ux.audit()["verdict"] == "NO-GO"


def test_from_feed_status_fail_closed():
    assert ux.from_feed_status("VERİ-YOK")["kind"] == "empty"
    assert ux.from_feed_status("KOPTU")["retry"] is True
    assert ux.from_feed_status("GECİKMELİ", age_min=20)["kind"] == "loading"
    assert ux.from_feed_status("TAZE")["kind"] == "ok"

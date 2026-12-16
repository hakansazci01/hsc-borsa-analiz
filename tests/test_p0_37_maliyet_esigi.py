"""P0-37 — maliyet esigi."""
from __future__ import annotations

from pathlib import Path

from ui import decision_audit
from ui import maliyet_esigi as me

ROOT = Path(__file__).resolve().parent.parent


def test_maliyeti_karsilamayan_reddedilir():
    assert me.geciyor(0.3, cost_pct=0.6) is False


def test_maliyeti_karsilayan_gecer():
    assert me.geciyor(1.0, cost_pct=0.6) is True


def test_esik_configten_okunur():
    assert me.esik_oku() is not None
    assert abs(me.esik_oku() - 0.6) < 1e-9


def test_denetim_kaydi_yazilir():
    decision_audit.LEDGER_PATH = None
    r = me.red_kaydet(expected_pct=0.3, cost_pct=0.6, note="test")
    assert r.get("ok") is True
    rows = decision_audit._rows()
    assert any(x.get("reason_code") == "MALIYET_ESIGI" for x in rows)


def test_esik_yoksa_guvenli_taraf_red():
    assert me.geciyor(1.0, cost_pct=0.6, min_edge_pct=None) is False


def test_panel_render_olur():
    from streamlit.testing.v1 import AppTest
    a = AppTest.from_file(str(ROOT / "app_pages" / "ana_panel.py"), default_timeout=120)
    a.run()
    assert len(a.exception) == 0

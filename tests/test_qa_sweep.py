"""Meta ::DEV63 — QA taramasında bulunan kusurların regresiyon testleri."""
from __future__ import annotations

import contextlib
from pathlib import Path

from streamlit.testing.v1 import AppTest

from ui import user_labels as ul

ROOT = Path(__file__).resolve().parent.parent


def test_technical_paths_become_labels():
    sample = ("reports/ADVERSE_SELECTION_ARASTIRMA.md · "
              "reports/META_OPENCODE_ORTAK_CALISMA_RAPORU.md · "
              "reports/OTONOM_OZET.md · tests/test_live_guard.py · "
              "ui/order_gateway.py · ui/risk_brakes.py")
    out = ul.clean(sample)
    assert ".py" not in out and ".md" not in out
    assert "Olumsuz seçim araştırması" in out
    assert "Emir kapısı" in out and "Risk frenleri" in out


def test_lab_page_no_heavy_compute_on_load():
    from ui.auth import delete_account, register
    from ui.core import default_settings

    with contextlib.suppress(Exception):
        delete_account("qa_lab_ci")
    register("qa_lab_ci", "QaLabPass12345")
    settings = default_settings()
    app = AppTest.from_file(str(ROOT / "app_pages" / "laboratuvar.py"),
                            default_timeout=60)
    app.session_state["user"] = "qa_lab_ci"
    app.session_state["settings"] = settings
    app.session_state["settings_owner"] = "qa_lab_ci"
    app.session_state["selected_symbol"] = (
        settings.get("symbols") or ["THYAO"])[0]
    app.run()
    with contextlib.suppress(Exception):
        delete_account("qa_lab_ci")
    assert not app.exception
    texts = [c.value for c in app.caption]
    assert any("Analiz çalıştırılmadı" in t for t in texts)


def test_endpoint_scan_has_no_script_errors():
    from tests.qa_tarama import scan_endpoints

    rows = scan_endpoints()
    assert rows and all(r["status"] >= 200 for r in rows)
    assert all("ERROR" not in str(r["verdict"]) for r in rows)
    tf = next((r for r in rows if r["path"] == "/timeframes"), None)
    assert tf is not None and tf["status"] == 200

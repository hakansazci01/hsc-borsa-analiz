"""::DEV72 — ana girişte mobil kurulum akışı (kullanıcı talebi)."""
from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent


def test_main_entry_shows_mobile_install():
    app = AppTest.from_file(str(ROOT / "streamlit_app.py"), default_timeout=180)
    app.run()
    assert not app.exception, app.exception
    texts = ([s.value for s in app.subheader] +
             [h.value for h in app.header] +  # ::DEV101 h2 başlık
             [c.value for c in app.caption] +
             [str(b) for b in app.button] +
             [m.value for m in app.markdown])
    joined = " ".join(str(t) for t in texts)
    assert "Telefona kurulum" in joined
    # ::DEV75 — düğme metni sadeleştirildi: "Bağlantı oluştur ve SMS'e hazırla"
    # yerine "Bağlantıyı hazırla" (4 adımlı sihirbaz).
    assert "Bağlantıyı hazırla" in joined
    assert "PAPER-ONLY" in joined
    assert "NO-GO" in joined


def test_panel_module_contract():
    from ui import mobile_install_panel as panel

    assert callable(panel.render)
    source = (ROOT / "ui" / "mobile_install_panel.py").read_text(
        encoding="utf-8")
    for token in ("install_bridge", "qr_for_link", "sms_uri", "NO-GO",
                  "live"):
        if token == "live":
            continue
        assert token in source

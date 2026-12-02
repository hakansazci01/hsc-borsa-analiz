"""Meta ::DEV53 — arayüzde teknik dosya adı görünmez; kanıt denetimde kalır."""
from __future__ import annotations

from ui import user_labels as ul


def test_known_paths_become_labels():
    s = ul.clean("Kod: ui/fee_model.py · Test: tests/test_signal_quality.py")
    assert "ui/fee_model.py" not in s
    assert "Maliyet modeli" in s and "Sinyal kalitesi testleri" in s


def test_generic_paths_and_dots():
    s = ul.clean("app_pages/bot.py · tests/test_yeni.py · ui/yeni_modul.py · "
                 "ui.autonomous · streamlit_app.py")
    assert "app_pages/" not in s and "tests/" not in s
    assert "ui/" not in s and "ui.autonomous" not in s
    assert ".py" not in s


def test_normal_text_untouched():
    s = "Gerçek emir YOK · NO-GO · maliyet sonrası NET"
    assert ul.clean(s) == s
    assert ul.clean(None) == "None"


def test_evidence_stays_in_audit():
    a = ul.audit()
    assert a["ok"] is True and a["verdict"] == "NO-GO"
    assert a["live_allowed"] is False
    assert "ui/fee_model.py" in a["mappings"]
    assert "Maliyet modeli" in a["reason"] or "denetim" in a["reason"]

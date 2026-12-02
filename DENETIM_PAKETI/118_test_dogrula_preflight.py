# -*- coding: utf-8 -*-
"""::DEV115 — doğrulama ön hazırlığı servisleri açar, kontrolü gevşetmez."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_preflight_skips_when_services_up(monkeypatch):
    import tests.dogrula as dg

    monkeypatch.setattr(dg, "_port_open", lambda port: True)
    assert dg.ensure_local_services() == []


def test_health_check_remains_strict():
    src = (ROOT / "tests" / "dogrula.py").read_text(encoding="utf-8")
    assert 'body == "ok"' in src  # gevşetilmedi
    assert "def ensure_local_services()" in src
    assert "bir kez yeniden dene" in src  # ::DEV138 sağlık kontrolü tekrarı
    assert "ensure_local_services()" in src
    assert "--server.address" in src  # telefon LAN erişimi için 0.0.0.0

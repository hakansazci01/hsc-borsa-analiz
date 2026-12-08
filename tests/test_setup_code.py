"""Meta ::DEV35 — telefon kurulum kodu testleri. Yalnızca yapılandırma taşır."""
from __future__ import annotations

from ui import setup_code as sc


def test_encode_decode_roundtrip():
    code = sc.encode('192.168.1.42', 8010)
    assert code.startswith(sc.PREFIX)
    r = sc.decode(code)
    assert r["ok"] is True and r["host"] == "192.168.1.42"
    assert r["port"] == 8010 and r["value"] == "192.168.1.42:8010"
    assert r["live_allowed"] is False


def test_tamper_and_bad_codes_fail_closed():
    code = sc.encode('10.0.2.2')
    bad = code[:-1] + ('0' if code[-1] != '0' else '1')
    assert sc.decode(bad)["ok"] is False
    assert sc.decode("rastgele")["ok"] is False
    assert sc.decode("")["ok"] is False
    assert sc.decode(sc.PREFIX + "xxx")["ok"] is False


def test_setup_code_snapshot_and_endpoint():
    s = sc.setup_code()
    assert "host" in s and "port" in s and "live_allowed" in s
    assert s["live_allowed"] is False
    if s["ok"]:
        assert sc.decode(s["code"])["value"] == f"{s['host']}:{s['port']}"

    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        r = c.get("/setup-code?port=8010")
    assert r.status_code == 200 and r.json()["live_allowed"] is False
    assert "host" in r.json()

"""Meta ::DEV50 — gerçek QR görseli (salt çizim, kamera izni YOK)."""
from __future__ import annotations

from ui import qr_display as qd


def test_png_contract():
    b = qd.png("HSC1-MTkyLjE2OC4xLjQyOjgwMTA-646B")
    assert b is not None and b[:8] == b"\x89PNG\r\n\x1a\n"
    assert len(b) > 100
    assert qd.png("") is None and qd.png(None) is None  # type: ignore[arg-type]
    assert qd.png("x" * 3000) is None


def test_only_known_payloads():
    assert qd.qr_for_link("http://192.168.1.42:8010/install/download?t=abc.sig")
    assert qd.qr_for_link("http://örnek.test/kötü") is None
    assert qd.qr_for_setup_code("HSC1-abc-1234")
    assert qd.qr_for_setup_code("rastgele") is None


def test_audit_never_live():
    a = qd.audit()
    assert a["ok"] is True and a["verdict"] == "NO-GO"
    assert a["live_allowed"] is False and "kamera izni istenmez" in a["reason"]

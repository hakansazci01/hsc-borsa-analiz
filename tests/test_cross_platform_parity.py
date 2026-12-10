"""Meta ::DEV71 — Windows ↔ Android çapraz platform uyum testi.

Flutter client'larının kullandığı endpoint'ler backend'de aynı sözleşmeyle
var olmalı; NO-GO / paper_only / tazelik alanları iki tarafta aynı olmalı.
"""
from __future__ import annotations

import re
from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.main import app

ROOT = Path(__file__).resolve().parent.parent
CORE = ROOT / "app" / "lib" / "core"
PAGES = ROOT / "app_pages"

# Flutter model alanları ↔ backend yanıt anahtarları
KEY_CONTRACT = {
    "/go-gap": ("gap_count", "evidence_entered", "criteria"),
    "/overview": ("health", "risk", "last_decision", "regressions"),
    "/digest": ("decisions", "nogo_count", "top_reason"),
    "/performance/panel": ("verify_seconds", "budget_seconds", "pytest_count"),
    "/install/status": ("counts", "total", "items"),
    "/experiment-plan": ("experiment_count", "total_trials", "auto_run"),
    "/report/modules": ("modules", "verdict"),
    "/freshness": ("evidence",),
    "/decisions": ("decisions",),
    "/journal": ("entries",),
}
SAFE_PARAMS = {"t": "", "criterion": "DSR ≥ 0.95", "limit": 100,
               "symbol": "BTC_TRY", "format": "csv", "port": 8010}


def _dart_endpoints() -> set[str]:
    paths: set[str] = set()
    for p in CORE.glob("*.dart"):
        # Eski biçim: http://$host:8010/yol · Yeni biçim: ${apiBase(host)}/yol
        for m in re.finditer(r"(?:8010|apiBase\(host\)\})/([A-Za-z0-9/_-]+)",
                             p.read_text(encoding="utf-8")):
            path = "/" + m.group(1).rstrip("/")
            if "$" not in path:
                paths.add(path)
    return paths


def test_backend_serves_every_flutter_endpoint():
    endpoints = _dart_endpoints()
    assert len(endpoints) >= 20
    routes = {getattr(r, "path", "") for r in app.routes}
    missing = sorted(
        e for e in endpoints
        if e not in routes and not any(r.startswith(e + "/{") for r in routes)
    )
    assert not missing, f"Flutter endpoint'i backend'de yok: {missing}"


def test_response_contract_parity():
    endpoints = _dart_endpoints()
    checked = 0
    with TestClient(app) as client:
        for path in sorted(endpoints):
            resp = client.get(path, params=SAFE_PARAMS)
            if resp.status_code >= 400:
                continue  # yazma/parametreli yollar modellerde ayrı ele alınır
            if not resp.headers.get("content-type", "").startswith(
                    "application/json"):
                continue  # /export CSV döner; JSON sözleşmesi yok
            payload = resp.json()
            assert isinstance(payload, dict), path
            assert payload.get("verdict", "NO-GO") == "NO-GO", path
            assert payload.get("go") is not True, path
            assert payload.get("live_allowed") is not True, path
            for key in KEY_CONTRACT.get(path, ()):
                assert key in payload, f"{path}: {key} anahtarı yok"
            checked += 1
    assert checked >= 15, f"yetersiz uyum kontrolü: {checked}"


def test_safety_message_parity():
    windows = (ROOT / "ui" / "windows_safety.py").read_text(encoding="utf-8")
    dart = (ROOT / "app" / "lib" / "core" / "safety_banner.dart").read_text(
        encoding="utf-8")
    for token in ("PAPER-ONLY", "NO-GO"):
        assert token in windows and token in dart
    # ::DEV83 — şerit yalnızca ana girişte; alt sayfalarda tekrar edilmez.
    main = (ROOT / "streamlit_app.py").read_text(encoding="utf-8")
    assert "windows_safety" in main
    for p in PAGES.glob("*.py"):
        assert "windows_safety" not in p.read_text(encoding="utf-8"), p.name

"""Meta ::DEV15 — dağıtım smoke kontrolü testleri. Fail-closed, canlı emir YOK."""
from __future__ import annotations

import subprocess
from types import SimpleNamespace

from tests import smoke_release as sr


def test_artifacts_check(tmp_path):
    for rel in sr.ARTIFACTS:
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"x" * 2000)
    report = sr.check_artifacts(tmp_path)
    assert len(report) == len(sr.ARTIFACTS)
    assert all(x["ok"] and x["bytes"] >= 1000 for x in report)

    missing = sr.check_artifacts(tmp_path / "yok")
    assert all(not x["ok"] for x in missing)


def test_endpoints_and_no_go_fail_closed():
    def good(url):
        if url.endswith("/health"):
            return {"ok": True, "status": "ok", "paper_only": True,
                    "live_allowed": False}
        if url.endswith("/state"):
            return {"events": 0, "confirmed": {}, "live_allowed": False}
        if url.endswith("/decisions") or url.endswith("/history"):
            return {"ok": True, "verdict": "NO-GO", "points": []}
        if url.endswith("/suggestions"):
            return {"ok": True, "applied_any": False, "suggestions": [
                {"applied": False}]}
        return {"ok": True, "live_allowed": False}  # /metrics

    eps = sr.check_endpoints("http://x", getter=good)
    assert len(eps) == 6 and all(e["ok"] for e in eps)
    assert sr.check_no_go("http://x", getter=good)["ok"] is True

    def bad(url):
        if url.endswith("/health"):
            return {"ok": True, "status": "ok", "paper_only": False,
                    "live_allowed": True}
        if url.endswith("/suggestions"):
            return {"ok": True, "applied_any": True, "suggestions": [
                {"applied": True}]}
        return {"ok": True}

    assert sr.check_no_go("http://x", getter=bad)["ok"] is False

    def down(_url):
        raise OSError("connection refused")

    assert all(not e["ok"] for e in sr.check_endpoints("http://x", getter=down))


def test_adb_skip_and_result(monkeypatch, tmp_path):
    monkeypatch.setattr(sr.shutil, "which", lambda _x: None)
    assert sr.check_adb(tmp_path / "a.apk")["status"] == "SKIP"

    monkeypatch.setattr(sr.shutil, "which", lambda _x: "adb")

    def runner(args, **_kw):
        if args[1] == "devices":
            return SimpleNamespace(returncode=0, stdout="List\nabc\tdevice\n",
                                   stderr="")
        return SimpleNamespace(returncode=0, stdout="Success", stderr="")

    r = sr.check_adb(tmp_path / "a.apk", runner=runner)
    assert r["status"] == "PASS" and r["ok"] is True

    def fail_runner(args, **_kw):
        if args[1] == "devices":
            return SimpleNamespace(returncode=0, stdout="abc\tdevice\n", stderr="")
        return SimpleNamespace(returncode=1, stdout="Failure [INSTALL_FAILED]",
                               stderr="")

    assert sr.check_adb(tmp_path / "a.apk", runner=fail_runner)["status"] == "FAIL"


def test_run_smoke_aggregation(tmp_path):
    def good(url):
        if url.endswith("/health"):
            return {"ok": True, "status": "ok", "paper_only": True,
                    "live_allowed": False}
        if url.endswith("/state"):
            return {"events": 0, "confirmed": {}, "live_allowed": False}
        if url.endswith("/decisions") or url.endswith("/history"):
            return {"ok": True, "verdict": "NO-GO", "points": []}
        return {"ok": True, "live_allowed": False, "applied_any": False,
                "suggestions": []}

    for rel in sr.ARTIFACTS:
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"x" * 2000)

    r = sr.run_smoke(tmp_path, "http://x", getter=good)
    assert r["ok"] is True and r["verdict"] == "PASS"
    assert r["live_allowed"] is False and r["adb"]["status"] == "SKIP"

    (tmp_path / sr.ARTIFACTS[0]).unlink()
    r2 = sr.run_smoke(tmp_path, "http://x", getter=good)
    assert r2["ok"] is False and r2["verdict"] == "FAIL"

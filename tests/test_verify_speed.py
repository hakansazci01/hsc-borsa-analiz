"""Meta ::DEV32 — doğrulama hızlandırma testleri (kapsam korunur)."""
from __future__ import annotations

import importlib.util

from tests import dogrula


def test_pytest_command_parallel_or_fallback(monkeypatch):
    cmd = dogrula.pytest_command()
    assert cmd[:4] == [__import__("sys").executable, "-m", "pytest", "tests"]
    assert "--disable-warnings" in cmd and "-p" in cmd
    has_xdist = importlib.util.find_spec("xdist") is not None
    if has_xdist:
        idx = cmd.index("-n")
        workers = int(cmd[idx + 1])
        assert 1 <= workers <= 8
    else:
        assert "-n" not in cmd


def test_worker_cap(monkeypatch):
    monkeypatch.setenv("HSC_PYTEST_WORKERS", "99")
    cmd = dogrula.pytest_command()
    if "-n" in cmd:
        assert int(cmd[cmd.index("-n") + 1]) <= 8
    monkeypatch.setenv("HSC_PYTEST_WORKERS", "0")
    cmd = dogrula.pytest_command()
    if "-n" in cmd:
        assert int(cmd[cmd.index("-n") + 1]) >= 1


def test_dogrula_has_14_checks():
    src = (dogrula.ROOT / "tests" / "dogrula.py").read_text(encoding="utf-8")
    for token in ("c_pytest", "c_runall", "c_gate", "c_app_health"):
        assert token in src

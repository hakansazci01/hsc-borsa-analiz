"""P0-61 — app_alive gerçek panel sürecini tanır, benzer adlı süreçle karışmaz."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import launch_app  # noqa: E402


class _SahteSurec:
    def __init__(self, pid: int, cmdline: list[str]):
        self.info = {"pid": pid, "cmdline": cmdline}


def _kur(monkeypatch, surecler):
    monkeypatch.setattr(launch_app.psutil, "process_iter",
                        lambda alanlar=None: iter(surecler))


PY = str(launch_app.ROOT / ".venv" / "Scripts" / "pythonw.exe")
APP = str(launch_app.ROOT / "streamlit_app.py")


def test_bosluklu_yol_dogru_surec(monkeypatch):
    assert " " in str(launch_app.ROOT)  # "al sat boto" gerçekten boşluklu
    _kur(monkeypatch, [_SahteSurec(10, [
        PY, "-m", "streamlit", "run", APP, "--server.port", "8501"])])
    assert launch_app.app_alive() is True


def test_streamlit_exe_yolu(monkeypatch):
    exe = str(launch_app.ROOT / ".venv" / "Scripts" / "streamlit.exe")
    _kur(monkeypatch, [_SahteSurec(11, [exe, "run", APP])])
    assert launch_app.app_alive() is True


def test_surec_yoksa_false(monkeypatch):
    _kur(monkeypatch, [_SahteSurec(12, [PY, "-m", "ui.tr_runner"])])
    assert launch_app.app_alive() is False


def test_kabuk_filtre_metni_sayilmaz(monkeypatch):
    """pwsh komutu içinde geçen 'streamlit run streamlit_app.py' panel değildir."""
    _kur(monkeypatch, [_SahteSurec(13, [
        "pwsh.exe", "-Command",
        "Get-Process | Where-Object { $_.CommandLine -match "
        "'streamlit run streamlit_app.py' }"])])
    assert launch_app.app_alive() is False


def test_yanlis_betik_sayilmaz(monkeypatch):
    _kur(monkeypatch, [_SahteSurec(14, [
        PY, "-m", "streamlit", "run", "dashboard.py"])])
    assert launch_app.app_alive() is False


def test_pytest_argumani_sayilmaz(monkeypatch):
    """streamlit_app.py yalnız test argümanıysa panel süreci değildir."""
    _kur(monkeypatch, [_SahteSurec(15, [
        PY, "-m", "pytest", "streamlit_app.py", "-q"])])
    assert launch_app.app_alive() is False


def test_kendi_pidHaric(monkeypatch):
    monkeypatch.setattr(launch_app.os, "getpid", lambda: 16)
    _kur(monkeypatch, [_SahteSurec(16, [
        PY, "-m", "streamlit", "run", APP])])
    assert launch_app.app_alive() is False

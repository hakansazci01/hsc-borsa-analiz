"""P0-73 — Windows venv launcher'ı tek sürece indirildi mi."""
from __future__ import annotations

import os
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import python_launcher as pl  # noqa: E402


@pytest.mark.skipif(os.name != "nt", reason="Windows venv launcher davranışı")
def test_windows_launcher_yerine_taban_yorumlayici(tmp_path):
    scripts = tmp_path / ".venv" / "Scripts"
    scripts.mkdir(parents=True)
    (scripts / "pythonw.exe").write_bytes(b"x")
    (tmp_path / ".venv" / "pyvenv.cfg").write_text(
        f"home = {tmp_path / 'Base'}\n", encoding="utf-8")
    taban = tmp_path / "Base"
    taban.mkdir()
    (taban / "pythonw.exe").write_bytes(b"x")

    exe, env = pl.python_cmd(tmp_path)
    assert exe == taban / "pythonw.exe"
    assert env["__PYVENV_LAUNCHER__"] == str(scripts / "pythonw.exe")


@pytest.mark.skipif(os.name != "nt", reason="Windows venv launcher davranışı")
def test_pyvenv_yoksa_venv_exe_aynen_doner(tmp_path):
    scripts = tmp_path / ".venv" / "Scripts"
    scripts.mkdir(parents=True)
    (scripts / "python.exe").write_bytes(b"x")
    exe, env = pl.python_cmd(tmp_path)
    assert exe == scripts / "python.exe"
    assert "__PYVENV_LAUNCHER__" not in env


def test_pop_kwargs_platforma_uygun():
    kw = pl.pop_kwargs()
    if os.name == "nt":
        assert kw == {"creationflags": 0x00000008 | 0x00000200}
    else:
        assert kw == {"start_new_session": True}

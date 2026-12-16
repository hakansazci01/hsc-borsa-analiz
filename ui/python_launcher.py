"""P0-73 — TEK SÜREÇLE Python başlatma (Windows venv launcher'ı olmadan).

Sorun: Windows'ta ``.venv\\Scripts\\python(w).exe`` bir *launcher*'dır; her
başlatmada taban yorumlayıcıyı ÇOCUK süreç olarak açar. ``launch_all.py`` her
modül için iki süreç (venv + sistem Python) üretiyordu.

Çözüm: taban yorumlayıcıyı doğrudan aç, ``__PYVENV_LAUNCHER__`` ile venv
kökünü bildir. CPython getpath bu değişkeni görünce ``sys.prefix``i venv yapar;
tek süreç, aynı paketler. Linux/macOS'ta venv Python'u zaten sembolik bağdır:
değişiklik yapılmaz.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path


def venv_python(root: Path) -> Path | None:
    """Platforma uygun venv Python'u (Windows: Scripts, Linux/macOS: bin)."""
    adaylar = (
        [root / ".venv" / "Scripts" / "pythonw.exe",
         root / ".venv" / "Scripts" / "python.exe"]
        if os.name == "nt"
        else [root / ".venv" / "bin" / "python"]
    )
    for aday in adaylar:
        if aday.exists():
            return aday
    mevcut = Path(sys.executable)
    return mevcut if mevcut.exists() else None


def _base_python(exe: Path) -> Path | None:
    """pyvenv.cfg ``home`` altındaki gerçek yorumlayıcı (sır değil)."""
    cfg = exe.parent.parent / "pyvenv.cfg"
    try:
        satirlar = cfg.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for satir in satirlar:
        if satir.lower().startswith("home"):
            home = satir.split("=", 1)[1].strip()
            adlar = ("pythonw.exe", "python.exe") if os.name == "nt" else ("python",)
            for ad in adlar:
                aday = Path(home) / ad
                if aday.exists():
                    return aday
    return None


def python_cmd(root: Path) -> tuple[Path | None, dict[str, str]]:
    """(yorumlayıcı, ortam). Windows'ta launcher yerine taban exe + venv ortamı."""
    env = os.environ.copy()
    exe = venv_python(root)
    if os.name == "nt" and exe is not None and exe.parent.name.lower() == "scripts":
        taban = _base_python(exe)
        if taban is not None:
            env["__PYVENV_LAUNCHER__"] = str(exe)
            return taban, env
    return exe, env


def pop_kwargs() -> dict:
    """Windows'ta penceresiz/detached; diğer platformlarda yeni oturum."""
    if os.name == "nt":
        return {"creationflags": 0x00000008 | 0x00000200}
    return {"start_new_session": True}

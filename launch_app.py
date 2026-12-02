"""Streamlit uygulamasını kalıcı başlatır (zaten ayakta değilse).

Sadece ANALİZ / ARAYÜZ sürecini (``streamlit_app.py``) yönetir. Bu dosya
hiçbir emir gönderen döngü başlatmaz; gerçek emir yolları merkezi kapı
``ui/order_gate.py`` + ``config.yaml -> security.allow_real_orders: false``
ile hard-blocked'dır (paper-only).
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parent
_LOG = ROOT / "users" / "launch_app.log"


def _log(msg: str) -> None:
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    try:
        _LOG.parent.mkdir(parents=True, exist_ok=True)
        with _LOG.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except Exception:
        pass
    print(line, flush=True)


def app_alive() -> bool:
    me = os.getpid()
    for p in psutil.process_iter(["pid", "cmdline"]):
        cmd = " ".join(p.info.get("cmdline") or [])
        if ("streamlit" in cmd and "streamlit_app.py" in cmd) and p.info["pid"] != me:
            return True
    return False


def main() -> None:
    try:
        if app_alive():
            _log("Streamlit zaten ayakta — yeni süreç başlatılmadı")
            return
        exe = str(ROOT / ".venv" / "Scripts" / "streamlit.exe")
        subprocess.Popen(
            [exe, "run", "streamlit_app.py", "--server.port", "8501",
             "--server.headless", "true"],
            cwd=str(ROOT),
            creationflags=0x00000008 | 0x00000200,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        _log("Streamlit (analiz/arayüz) başlatıldı — gerçek emir gönderilmez")
    except SystemExit as exc:
        _log(f"BAŞARISIZ — SystemExit(code={exc.code})")
        raise
    except Exception as exc:
        _log(f"BAŞARISIZ — {type(exc).__name__}: {exc}")
        raise


if __name__ == "__main__":
    main()

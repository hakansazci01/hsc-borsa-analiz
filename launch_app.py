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


def _kis_yanlis_surecleri() -> int:
    """::DEV — global Python streamlit / dashboard.py ghost süreçlerini öldür.

    Ölçüldü: global Python312/Scripts/streamlit.exe run dashboard.py port 8501
    işgal ediyor; .venv streamlit_app.py başlatılamıyor (port conflict).
    """
    n = 0
    me = os.getpid()
    for p in psutil.process_iter(["pid", "cmdline"]):
        pid = p.info.get("pid") or 0
        if pid == me:
            continue
        cmd = " ".join(p.info.get("cmdline") or [])
        # dashboard.py ile çalışan streamlit (yanlış dosya)
        if "streamlit" in cmd and "dashboard.py" in cmd:
            try:
                p.terminate()
                n += 1
            except Exception:
                pass
        # global Python'un streamlit.exe'si (venv değil)
        if ("streamlit.exe" in cmd and "dashboard" in cmd
                and ".venv" not in cmd):
            try:
                p.terminate()
                n += 1
            except Exception:
                pass
    return n


def main() -> None:
    try:
        # ::DEV — önce yanlış ghost süreçleri temizle (dashboard.py, global streamlit)
        kisli = _kis_yanlis_surecleri()
        if kisli:
            _log(f"{kisli} yanlış streamlit süreci kapatıldı (dashboard.py / global)")
            time.sleep(2)
        if app_alive():
            _log("Streamlit zaten ayakta — yeni süreç başlatılmadı")
            return
        # Windows: pythonw ile penceresiz. Linux/macOS: venv/bin/python.
        adaylar = (
            [ROOT / ".venv" / "Scripts" / "pythonw.exe",
             ROOT / ".venv" / "Scripts" / "python.exe"]
            if os.name == "nt"
            else [ROOT / ".venv" / "bin" / "python"]
        )
        py = next((a for a in adaylar if a.exists()), Path(sys.executable))
        cmd = [str(py), "-m", "streamlit", "run", "streamlit_app.py",
               "--server.port", "8501", "--server.headless", "true",
               "--server.address", "0.0.0.0",
               # Dosya izleyici bellek/CPU tüketir; sunucuda gerekmez.
               "--server.fileWatcherType", "none"]
        kwargs = ({"creationflags": 0x00000008 | 0x00000200}
                  if os.name == "nt" else {"start_new_session": True})
        subprocess.Popen(
            cmd,
            cwd=str(ROOT),
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            **kwargs,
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

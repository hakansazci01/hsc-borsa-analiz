"""Streamlit uygulamasını kalıcı başlatır (zaten ayakta değilse).

Sadece ANALİZ / ARAYÜZ sürecini (``streamlit_app.py``) yönetir. Bu dosya
hiçbir emir gönderen döngü başlatmaz; gerçek emir yolları merkezi kapı
``ui/order_gate.py`` + ``config.yaml -> security.allow_real_orders: false``
ile hard-blocked'dır (paper-only).
"""

from __future__ import annotations

import os
import subprocess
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


def _python_veya_streamlit(argv: list[str]) -> bool:
    ad = Path(argv[0]).name.lower() if argv else ""
    return ad.startswith("python") or ad.startswith("streamlit")


def _streamlit_cagrisi(argv: list[str]) -> bool:
    """Gerçek çağrı mı: ``python -m streamlit ...`` veya ``streamlit.exe ...``."""
    if not argv:
        return False
    for i, a in enumerate(argv[:-1]):
        if a == "-m" and argv[i + 1].lower() == "streamlit":
            return True
    return Path(argv[0]).stem.lower() == "streamlit"


def _streamlit_app_argumani(argv: list[str]) -> bool:
    """streamlit_app.py bir ARGÜMAN mı (argv[0] değil), doğru dosya mı."""
    hedef = (ROOT / "streamlit_app.py").resolve()
    for a in argv[1:]:
        try:
            yol = Path(a)
            if yol.name.lower() != "streamlit_app.py":
                continue
            if not yol.is_absolute():
                return True  # göreli ad: cwd bilinmiyor, ad yeterli
            if yol.resolve() == hedef:
                return True
        except OSError:
            continue
    return False


def app_alive() -> bool:
    """Gerçek panel süreci mi?

    P0-61: eski kontrol ham komut satırında "streamlit" + "streamlit_app.py"
    arıyordu; ``pwsh -Command "... streamlit run streamlit_app.py ..."`` gibi
    filtre metni taşıyan KABUK süreçlerini de "çalışıyor" sanıyordu. Artık
    yorumlayıcı, streamlit çağrısı ve betik argümanı ayrı ayrı doğrulanır.
    """
    me = os.getpid()
    for p in psutil.process_iter(["pid", "cmdline"]):
        if p.info.get("pid") == me:
            continue
        argv = [str(x) for x in (p.info.get("cmdline") or [])]
        if not _python_veya_streamlit(argv):
            continue
        if _streamlit_cagrisi(argv) and _streamlit_app_argumani(argv):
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
        # P0-73: Windows venv launcher'ı çocuk süreç açar; tek süreçle başlat.
        from ui.python_launcher import pop_kwargs, python_cmd

        py, env = python_cmd(ROOT)
        cmd = [str(py), "-m", "streamlit", "run", "streamlit_app.py",
               "--server.port", "8501", "--server.headless", "true",
               "--server.address", "0.0.0.0",
               # Dosya izleyici bellek/CPU tüketir; sunucuda gerekmez.
               "--server.fileWatcherType", "none"]
        subprocess.Popen(
            cmd,
            cwd=str(ROOT), env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            **pop_kwargs(),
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

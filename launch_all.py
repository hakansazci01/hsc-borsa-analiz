"""
TEK (PRİMER / OTORİTATİF) BAŞLATMA MEKANİZMASI — Bölüm 12 / RUNBOOK §5.

Bu depoda otomatik başlatma YALNIZCA bir yoldan yapılır:

    Startup\\HSC_Bot_Start.bat  ->  launch_all.py  ->  5 arka plan süreci + Streamlit

setup_autostart.ps1 bu bat'ı $PSScriptRoot'tan türetilen yollarla oluşturur ve
tekrar çalıştırıldığında ASLA silmez/bozmaz. HSC_Bot_Launcher zamanlanmış
görevi varsayılan olarak DEVRE DIŞI tutulur; yalnızca Startup bat'ı yoksa VE
yönetici yetkisi varsa etkinleştirilir. Registry Run key KULLANILMAZ. İkinci
bir başlatıcı, `-m <modul>` ile elle başlatma veya zamanlanmış görev YOKTUR
(Exactly-One kuralı). Her açılış _kill_old_runners() ile eski kopyaları kapatır.

Her açılış şunu yazar: users/autostart.log -> tarih - saat - sonuç
BAŞARILI/BAŞARISIZ + hata. Sağlık satırları tek mekanizmayı ve paper-only
durumu her çalıştırmada yeniden doğrular.

CANLI EMİR — KANITA BAĞLI OTONOM KONTROL
----------------------------------------
İnsan onayı/tıklaması GEREKMEZ. `ui/otonom_yetki.py` kendi ölçtüğü kanıt
(istatistiksel edge + maliyet + taze veri + temiz fren + makine denetimi)
geçtiğinde GERÇEK ALIM yetkisini KENDİ açar; kanıt düşünce ANINDA kapatır.
Satış (stop/kâr/rotasyon) bu yetkiye BAĞLI DEĞİLDİR — açık pozisyonun
sermaye koruması her zaman çalışır. kill-switch/HALT her zaman üstündür.
Başlatıcı bu kararı DAYATMAZ; yalnızca mevcut kapı durumunu raporlar.

Başlatılan süreçler (değişmez):
    - ui.watchdog_runner        (süreç gözetimi)
    - ui.tr_runner              (analiz/cycle motoru)
    - ui.autonomous_scheduler   (saatlik/günlük/haftalık görevler)
    - ui.autonomous             (YÖNETİCİ karar analizi)
    - ui.olasilik_motor         (kağıt olasılık motoru — gerçek emir YOK)
    - backend (uvicorn :8010)   (mobil API + /apk; install_bridge/setup_code bu porta bağlı)
    - Streamlit                 (31 sayfalık arayüz — app_pages otomatik sayılır)
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _venv_python() -> Path | None:
    """Platforma uygun venv Python'u (Windows: Scripts, Linux/macOS: bin)."""
    adaylar = (
        [ROOT / ".venv" / "Scripts" / "pythonw.exe",
         ROOT / ".venv" / "Scripts" / "python.exe"]
        if os.name == "nt"
        else [ROOT / ".venv" / "bin" / "python"]
    )
    for aday in adaylar:
        if aday.exists():
            return aday
    mevcut = Path(sys.executable)
    return mevcut if mevcut.exists() else None


def _pop_kwargs() -> dict:
    """Windows'ta penceresiz/detached; diğer platformlarda yeni oturum."""
    if os.name == "nt":
        return {"creationflags": 0x00000008 | 0x00000200}
    return {"start_new_session": True}
sys.path.insert(0, str(ROOT))
# Masaüstü simgesi HSC_START_LOG=manual_start.log geçirir; aksi halde autostart.log
AUTOSTART_LOG = ROOT / "users" / os.environ.get("HSC_START_LOG", "autostart.log")


def _autolog(msg: str) -> None:
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    try:
        AUTOSTART_LOG.parent.mkdir(parents=True, exist_ok=True)
        with AUTOSTART_LOG.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except Exception:
        pass
    print(line, flush=True)


_RUNNER_TARGETS = (
    "ui.watchdog_runner", "ui.tr_runner", "ui.autonomous_scheduler",
    "ui.autonomous", "ui.olasilik_motor",
    # P0-27 — koruma sürücüsü; yeniden başlatmada eski kopya kapatılır.
    "backend.app.services.koruma_surucusu",
)


def _runner_processes() -> list:
    """Çalışan yönetici/motor süreçleri (venv başlatıcı + global çocuk)."""
    import psutil

    me = os.getpid()
    found = []
    for p in psutil.process_iter(["pid", "cmdline", "exe"]):
        if p.info["pid"] == me:
            continue
        cmd = " ".join(p.info.get("cmdline") or [])
        exe = (p.info.get("exe") or "").lower()
        if "python" not in exe:
            continue
        if any(t in cmd for t in _RUNNER_TARGETS) or "backend.app.main" in cmd:
            found.append(p)
    return found


def _kill_old_runners() -> int:
    """Eski watchdog/motor/scheduler/yönetici kopyalarını kapat."""
    killed = 0
    for p in _runner_processes():
        try:
            p.kill()
            killed += 1
        except Exception:
            pass
    return killed


def _wait_old_gone(timeout_sec: float = 15.0) -> int:
    """Eski kopyaların GERÇEKTEN kapanmasını bekler (mutex/kilit yarışı).

    ``kill()`` asenkron: eski yönetici kapanırken yeni örnek mutex'e takılıp
    sessizce çıkabiliyor ve watchdog yöneticiyi izlemediği için süreç
    hiç geri gelmiyordu (2026-12-08 10:08 restartında ölçüldü).
    """
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        if not _runner_processes():
            return 0
        time.sleep(0.5)
    return len(_runner_processes())


def _start_module(name: str) -> int | None:
    """Tek bir arka plan modülünü proje .venv'i ile başlatır; PID döner."""
    # pythonw (Windows): penceresiz başlatma. Linux/macOS'ta venv/bin/python.
    exe = _venv_python()
    if exe is None:
        _autolog(f"UYARI: venv Python yok, {name} başlatılamadı")
        return None
    try:
        proc = subprocess.Popen(
            [str(exe), "-m", name], cwd=str(ROOT),
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            **_pop_kwargs(),
        )
        return proc.pid
    except Exception as exc:
        _autolog(f"UYARI: {name} başlatılamadı — {type(exc).__name__}: {exc}")
        return None


def _start_backend(port: int = 8010) -> int | None:
    """FastAPI mobil backend'i (uvicorn :8010) başlatır.

    install_bridge kalıcı bağlantısı, setup_code, paneldeki /apk linki ve
    mobil uygulama (HostConfig varsayılanı) bu porta bağlıdır; eskiden
    hiçbir başlatıcı bunu açmıyordu (denetim 2026-12-08). Port başka bir
    süreçte doluysa dokunulmaz — yalnızca loglanır.
    """
    import socket

    exe = _venv_python()
    if exe is None:
        _autolog("UYARI: venv Python yok, backend başlatılamadı")
        return None
    probe = socket.socket()
    try:
        # TIME_WAIT'teki eski dinleyici yüzünden yanlış "dolu" sanmayalım;
        # gerçek bir dinleyici varsa bind yine başarısız olur.
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        probe.bind(("0.0.0.0", port))
        probe.close()
    except OSError:
        _autolog(
            f"Backend :{port} dolu — mevcut dinleyen korunuyor, "
            "yeni backend başlatılmadı"
        )
        return None
    try:
        log_path = ROOT / "users" / "backend.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        fh = log_path.open("ab")
        try:
            proc = subprocess.Popen(
                [str(exe), "-m", "uvicorn", "backend.app.main:app",
                 "--host", "0.0.0.0", "--port", str(port)],
                cwd=str(ROOT),
                stdout=fh, stderr=subprocess.STDOUT,
                **_pop_kwargs(),
            )
        finally:
            fh.close()
        return proc.pid
    except Exception as exc:
        _autolog(f"UYARI: backend başlatılamadı — {type(exc).__name__}: {exc}")
        return None


def _backend_up(port: int = 8010, timeout_sec: float = 20.0) -> bool:
    """Backend /health yanıt verene dek bekler (kısa yoklama)."""
    import urllib.request

    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/health", timeout=3
            ) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(1.0)
    return False


def main() -> None:
    _label = ("Masaüstünden başlatıldı"
              if os.environ.get("HSC_START_SOURCE") == "masaustu"
              else "Bilgisayar açıldı")
    _autolog(f"{_label}, sistem başlatılıyor (TÜM süreçler)...")
    try:
        n = _kill_old_runners()
        _autolog(f"Eski süreç temizliği: {n} kopya kapatıldı")
        kalan = _wait_old_gone()
        _autolog(f"Eski süreçlerin kapanması beklendi: kalan={kalan}")

        from ui import autonomous_ops as ops
        from ui import disaster_recovery, order_gate

        disaster_recovery.recover()

        gate = order_gate.status()
        _autolog(
            "TEK BAŞLATMA MEKANİZMASI: Startup\\HSC_Bot_Start.bat -> launch_all.py "
            "(Registry Run YOK, zamanlanmış görev DEVRE DIŞI, ikinci başlatıcı YOK)"
        )
        _autolog(
            "GERÇEK EMİR KAPISI (kanıt bazlı otonom; insan onayı GEREKMEZ): "
            f"paper_only={gate.get('paper_only')} "
            f"kaynak={gate.get('kaynak')} "
            f"verdict={gate.get('verdict')} "
            f"edge_go={gate.get('edge_go')} "
            "— kanıt geçince sistem KENDİ açar, düşünce KENDİ kapatır; "
            "kill/HALT her zaman üstündür"
        )

        # TÜM arka plan süreçleri çalışır. Emir güvenliği süreç sayısına
        # bağlı değil; merkezi kapı her emir isteğini ayrıca reddeder.
        for name in (
            "ui.watchdog_runner",
            "ui.tr_runner",
            "ui.autonomous_scheduler",
            "ui.autonomous",
            "ui.olasilik_motor",  # ::DEV223 — kağıt olasılık motoru
            # P0-27 — süreçten bağımsız koruma sürücüsü (durmadan çalışır).
            "backend.app.services.koruma_surucusu",
        ):
            pid = _start_module(name)
            _autolog(f"Başlatıldı: {name} (PID {pid})")

        backend_pid = _start_backend()
        backend_ok = _backend_up() if backend_pid else False
        _autolog(
            f"Backend (uvicorn :8010): PID {backend_pid} health={'OK' if backend_ok else 'YANIT YOK'}"
        )

        from launch_app import main as launch_app_main

        launch_app_main()

        time.sleep(3)
        states = {
            n: ops.process_state(n)[0]
            for n in (
                "ui.watchdog_runner", "ui.tr_runner",
                "ui.autonomous_scheduler", "ui.autonomous",
            )
        }
        _autolog(
            "Sonuç: BAŞARILI — tüm süreçler başlatıldı; "
            + ", ".join(f"{k.split('.')[-1]}={v}" for k, v in states.items())
            + " (kanıt geçince otonom gerçek alım açılır; satış/koruma her zaman açık)"
        )
    except SystemExit as exc:
        _autolog(f"Sonuç: BAŞARISIZ — SystemExit(code={exc.code})")
        raise
    except Exception as exc:
        _autolog(f"Sonuç: BAŞARISIZ — {type(exc).__name__}: {exc}")
        raise


if __name__ == "__main__":
    main()

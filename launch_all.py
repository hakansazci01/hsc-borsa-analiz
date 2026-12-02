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
    - Streamlit                 (31 sayfalık arayüz — app_pages otomatik sayılır)
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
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


def _kill_old_runners() -> int:
    """Eski watchdog/motor/scheduler/yönetici kopyalarını kapat."""
    import psutil

    me = os.getpid()
    targets = (
        "ui.watchdog_runner", "ui.tr_runner", "ui.autonomous_scheduler",
        "ui.autonomous", "ui.olasilik_motor",
    )
    killed = 0
    for p in psutil.process_iter(["pid", "cmdline", "exe"]):
        if p.info["pid"] == me:
            continue
        cmd = " ".join(p.info.get("cmdline") or [])
        exe = (p.info.get("exe") or "").lower()
        if "python" not in exe:
            continue
        if any(t in cmd for t in targets):
            try:
                p.kill()
                killed += 1
            except Exception:
                pass
    return killed


def _start_module(name: str) -> int | None:
    """Tek bir arka plan modülünü proje .venv'i ile başlatır; PID döner."""
    exe = ROOT / ".venv" / "Scripts" / "python.exe"
    if not exe.exists():
        _autolog(f"UYARI: {exe} yok, {name} başlatılamadı")
        return None
    try:
        proc = subprocess.Popen(
            [str(exe), "-m", name], cwd=str(ROOT),
            creationflags=0x00000008 | 0x00000200,  # DETACHED + NEW_PROCESS_GROUP
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        return proc.pid
    except Exception as exc:
        _autolog(f"UYARI: {name} başlatılamadı — {type(exc).__name__}: {exc}")
        return None


def main() -> None:
    _label = ("Masaüstünden başlatıldı"
              if os.environ.get("HSC_START_SOURCE") == "masaustu"
              else "Bilgisayar açıldı")
    _autolog(f"{_label}, sistem başlatılıyor (TÜM süreçler)...")
    try:
        n = _kill_old_runners()
        _autolog(f"Eski süreç temizliği: {n} kopya kapatıldı")

        from ui import autonomous_ops as ops
        from ui import disaster_recovery
        from ui import order_gate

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
        ):
            pid = _start_module(name)
            _autolog(f"Başlatıldı: {name} (PID {pid})")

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

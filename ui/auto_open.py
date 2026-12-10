"""
Otomatik açma — PAPER-ONLY Güvenlik Duvarı.

GEÇMİŞTE bu modül test guard'ı geçince üç şey yapıyordu:
    a) config.yaml -> binance_tr.enabled = true
    b) onay ifadesini kod içinden doğruluyordu
    c) STOP_FILE'ı siliyordu

Bu üç davranış kullanıcı onayı ve acil durdurma kilidini fiilen etkisiz
kıldığı için KALDIRILDI. Artık bu modül asla gerçek emir yolunu açmaz;
yalnızca durumu raporlar. Sistemin tamamı `ui/order_gate.py` tarafından
varsayılan olarak paper-only tutulur.

`emergency_stop()` çalışmaya devam eder (durdurmak her zaman güvenlidir).
`emergency_start()` ise yalnızca bilgilendirme döndürür.
"""

from __future__ import annotations
import os

import contextlib
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from ui import autonomous_ops as ops
from ui import tr_scalper as t

ROOT = Path(__file__).resolve().parent.parent
MIN_TESTS = 28


def run_tests() -> tuple[bool, int, int, str]:
    """tests/run_all.py çalıştır, 'N/M test geçti' çıktısını ayrıştır."""
    exe = str(ROOT / ".venv" / "Scripts" / "python.exe")
    if not Path(exe).exists():
        exe = sys.executable
    try:
        proc = subprocess.run(
            [exe, "tests/run_all.py"], cwd=str(ROOT),
            capture_output=True, text=True, timeout=600, check=False,
            creationflags=(0x08000000 if os.name == "nt" else 0),
        )
        out = proc.stdout + proc.stderr
    except Exception as exc:
        return False, 0, 0, f"{type(exc).__name__}: {exc}"
    passed = failed = 0
    for line in out.splitlines():
        line = line.strip()
        if " test geçti" in line:
            token = line.split()[0]
            try:
                p, total = token.split("/")
                passed, failed = int(p), int(total) - int(p)
            except (ValueError, IndexError):
                pass
    ok = bool(passed >= MIN_TESTS and failed == 0)
    return ok, passed, failed, out[-2000:]


def _blocked_state() -> dict[str, Any]:
    from ui import order_gate

    return {
        "paper_only": True,
        "opened": False,
        "reason": order_gate.BLOCK_MESSAGE,
        "gate": t.config_gate(),
        "stop_file": t.STOP_FILE.exists(),
        "enabled": t.cfg().get("enabled"),
        "at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }


def open_robot() -> dict[str, Any]:
    """PAPER-ONLY: testler geçse bile gerçek emir yolu açılmaz."""
    ok, passed, failed, _log = run_tests()
    state = _blocked_state()
    state.update({"passed": passed, "failed": failed, "tests_ok": ok})
    msg = (
        "PAPER-ONLY — otomatik açma devre dışı.\n"
        f"Testler: {passed}/{passed + failed} (guard: {ok})\n"
        f"config_gate: {state['gate']}\n"
        f"Not: {state['reason']}"
    )
    with contextlib.suppress(Exception):
        ops._log(msg)
    return state


def emergency_stop() -> dict[str, Any]:
    """ACİL DURDURMA: STOP_FILE yazar. Açık pozisyona dokunmaz."""
    t.STOP_FILE.parent.mkdir(parents=True, exist_ok=True)
    t.STOP_FILE.write_text("ACİL DURDURMA — kullanıcı talebi", encoding="utf-8")
    try:
        from ui import manual_log

        manual_log.log("Bot Durduruldu", note="kullanıcı acil durdurma")
    except Exception:
        pass
    state = {
        "stopped": True,
        "enabled": t.cfg().get("enabled"),
        "stop_file": t.STOP_FILE.exists(),
        "at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    with contextlib.suppress(Exception):
        ops._log("ACİL DURDURMA: STOP_FILE yazıldı (paper-only doğrulandı)")
    return state


def emergency_start() -> dict[str, Any]:
    """PAPER-ONLY: STOP silmez, config açmaz, phrase doğrulamaz."""
    state = _blocked_state()
    try:
        from ui import manual_log

        manual_log.log("Bot Başlatıldı",
                       note="paper-only: gerçek emir yolu açılmadı")
    except Exception:
        pass
    with contextlib.suppress(Exception):
        ops._log("TEKRAR BAŞLAT ENGELLENDİ (paper-only): " + state["reason"])
    return state


if __name__ == "__main__":
    print(open_robot())

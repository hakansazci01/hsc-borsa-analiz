"""B.3 — Otomatik başlatma denetimi (SALT OKUNUR; hiçbir sistem kaydı değiştirilmez).

Kayıtlar: Startup bat, HKCU Run değeri, HSC_Bot_Launcher zamanlanmış görevi.
Durum: ``var`` / ``yok`` / ``olculemedi``. Sistem değiştirme yolu YOKTUR."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable

GOREV_ADI = "HSC_Bot_Launcher"
RUN_ADI = "HSC_Bot"
BAT_ADI = "HSC_Bot_Start.bat"


def startup_bat_yolu() -> Path:
    appdata = os.environ.get("APPDATA") or ""
    if not appdata:
        raise OSError("APPDATA yok")
    return Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / BAT_ADI


def _bat_durumu(bat: Path | str | None) -> dict[str, Any]:
    try:
        p = Path(bat) if bat is not None else startup_bat_yolu()
        return {"ad": "startup_bat", "durum": "var" if p.is_file() else "yok",
                "yol": str(p)}
    except Exception as exc:  # noqa: BLE001
        return {"ad": "startup_bat", "durum": "olculemedi",
                "yol": "", "mesaj": type(exc).__name__}


def _registry_durumu(run_fn: Callable[[], str | None] | None = None) -> dict[str, Any]:
    if run_fn is None:
        if sys.platform != "win32":
            return {"ad": "registry_run", "durum": "olculemedi", "mesaj": "Windows değil"}
        def run_fn() -> str | None:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Run") as k:
                try:
                    v, _ = winreg.QueryValueEx(k, RUN_ADI)
                    return str(v)
                except FileNotFoundError:
                    return None
    try:
        v = run_fn()
    except Exception as exc:  # noqa: BLE001
        return {"ad": "registry_run", "durum": "olculemedi", "mesaj": type(exc).__name__}
    return {"ad": "registry_run", "durum": "var" if v else "yok",
            "deger": str(v or "")[:120]}


def _gorev_durumu(gorev_fn: Callable[[], str | None] | None = None) -> dict[str, Any]:
    if gorev_fn is None:
        if sys.platform != "win32":
            return {"ad": "zamanlanmis_gorev", "durum": "olculemedi", "mesaj": "Windows değil"}
        def gorev_fn() -> str | None:
            r = subprocess.run(["schtasks", "/Query", "/TN", GOREV_ADI, "/FO", "LIST"],
                               capture_output=True, text=True, timeout=8)
            if r.returncode != 0:
                return None
            d = r.stdout
            for line in d.splitlines():
                if "Status" in line or "Durum" in line:
                    return line.split(":", 1)[-1].strip() or "var"
            return "var"
    try:
        v = gorev_fn()
    except Exception as exc:  # noqa: BLE001
        return {"ad": "zamanlanmis_gorev", "durum": "olculemedi", "mesaj": type(exc).__name__}
    return {"ad": "zamanlanmis_gorev", "durum": "var" if v else "yok",
            "deger": str(v or "")[:80]}


def denetle(*, bat: Path | str | None = None,
            run_fn: Callable[[], str | None] | None = None,
            gorev_fn: Callable[[], str | None] | None = None) -> dict[str, Any]:
    kayitlar = [_bat_durumu(bat), _registry_durumu(run_fn), _gorev_durumu(gorev_fn)]
    var = [k for k in kayitlar if k["durum"] == "var"]
    olculemeyen = [k for k in kayitlar if k["durum"] == "olculemedi"]
    uyari = ""
    if len(var) > 1:
        uyari = f"{len(var)} başlatma kaydı birden açık — çift başlatma riski."
    elif not var and len(olculemeyen) < len(kayitlar):
        uyari = "Otomatik başlatma kaydı yok."
    return {"kayitlar": kayitlar, "acik_sayisi": len(var),
            "olculemeyen_sayisi": len(olculemeyen), "uyari": uyari,
            "sistem_degistirildi": False}

"""DAĞITIM SMOKE KONTROLÜ — Meta ::DEV15 + Gemini.

Gerçek cihaz/kurulum doğrulaması: paket dosyaları, HTTP endpoint'leri,
NO-GO kilidi ve (varsa) adb ile Android cihaz. Canlı emir YOK, secret YOK.
Bağımlılık: yalnızca standart kütüphane + opsiyonel `adb`.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import urllib.error
import urllib.request
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Callable

DEFAULT_URL = "http://127.0.0.1:8010"
ARTIFACTS = (
    "Windows/HSC_Borsa_Analiz.exe",
    "Windows/HSC_Borsa_Analiz_Kurulum.exe",
    "Windows/Flutter/hsc_borsa_analiz.exe",
    "Android/Flutter/HSC_Borsa_Analiz_Flutter.apk",
)


def http_get(url: str, *, timeout: float = 5.0) -> dict[str, Any]:
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def check_artifacts(package_dir: str | Path) -> list[dict[str, Any]]:
    root = Path(package_dir)
    out = []
    for rel in ARTIFACTS:
        p = root / rel
        size = p.stat().st_size if p.exists() else 0
        out.append({"name": rel, "ok": p.exists() and size > 1000,
                    "bytes": size})
    return out


# Endpoint'lerin GERÇEK kontratı — hepsi aynı alanı döndürmez.
_ENDPOINT_EXPECTATIONS: dict[str, Callable[[dict[str, Any]], bool]] = {
    "/health": lambda d: d.get("status") == "ok"
                         and d.get("paper_only") is True
                         and d.get("live_allowed") is False,
    "/state": lambda d: "events" in d and "confirmed" in d
                        and d.get("live_allowed") is False,
    "/metrics": lambda d: d.get("ok") is True
                          and d.get("live_allowed") is False,
    "/decisions": lambda d: d.get("ok") is True
                            and d.get("verdict") == "NO-GO",
    "/history": lambda d: d.get("ok") is True and "points" in d
                          and d.get("verdict") == "NO-GO",
    "/suggestions": lambda d: d.get("ok") is True
                              and d.get("applied_any") is False,
}


def check_endpoints(base_url: str = DEFAULT_URL,
                    getter: Callable[[str], dict[str, Any]] = http_get
                    ) -> list[dict[str, Any]]:
    checks = []
    for path, expected in _ENDPOINT_EXPECTATIONS.items():
        try:
            data = getter(base_url.rstrip("/") + path)
            ok = isinstance(data, dict) and expected(data)
            checks.append({"endpoint": path, "ok": bool(ok),
                           "error": "" if ok else "beklenen alan yok"})
        except Exception as exc:
            checks.append({"endpoint": path, "ok": False,
                           "error": type(exc).__name__})
    return checks


def check_no_go(base_url: str = DEFAULT_URL,
                getter: Callable[[str], dict[str, Any]] = http_get
                ) -> dict[str, Any]:
    try:
        health = getter(base_url.rstrip("/") + "/health")
        sugg = getter(base_url.rstrip("/") + "/suggestions")
    except Exception as exc:
        return {"ok": False, "verdict": "NO-GO", "reason": type(exc).__name__,
                "live_allowed": False}
    ok = (health.get("paper_only") is True
          and health.get("live_allowed") is False
          and sugg.get("applied_any") is False
          and all(s.get("applied") is False
                  for s in sugg.get("suggestions", [])))
    return {"ok": ok, "verdict": "NO-GO",
            "reason": "" if ok else "canli/uygulama kilidi acik",
            "live_allowed": False}


def check_adb(package_apk: str | Path,
              runner: Callable[..., subprocess.CompletedProcess] = subprocess.run
              ) -> dict[str, Any]:
    adb = shutil.which("adb")
    if adb is None:
        return {"ok": True, "status": "SKIP", "reason": "adb kurulu değil"}
    try:
        devices = runner([adb, "devices"], capture_output=True, text=True,
                         timeout=10)
        lines = [ln for ln in (devices.stdout or "").splitlines()
                 if "\tdevice" in ln]
        if not lines:
            return {"ok": True, "status": "SKIP",
                    "reason": "bağlı Android cihaz yok"}
        apk = str(package_apk)
        install = runner([adb, "install", "-r", apk], capture_output=True,
                         text=True, timeout=180)
        ok = install.returncode == 0 and "Failure" not in (install.stdout or "")
        return {"ok": ok, "status": "PASS" if ok else "FAIL",
                "reason": (install.stdout or install.stderr or "")[:200]}
    except Exception as exc:
        return {"ok": False, "status": "FAIL", "reason": type(exc).__name__}


def run_smoke(package_dir: str | Path, base_url: str = DEFAULT_URL,
              *, with_adb: bool = False,
              getter: Callable[[str], dict[str, Any]] = http_get,
              runner: Callable[..., subprocess.CompletedProcess] = subprocess.run
              ) -> dict[str, Any]:
    artifacts = check_artifacts(package_dir)
    endpoints = check_endpoints(base_url, getter)
    nogoo = check_no_go(base_url, getter)
    adb = (check_adb(Path(package_dir) / ARTIFACTS[-1], runner) if with_adb
           else {"ok": True, "status": "SKIP", "reason": "adb kontrolü istenmedi"})
    ok = (all(a["ok"] for a in artifacts)
          and all(e["ok"] for e in endpoints)
          and nogoo["ok"] and adb["ok"])
    return {"ok": ok, "verdict": "PASS" if ok else "FAIL",
            "artifacts": artifacts, "endpoints": endpoints,
            "no_go": nogoo, "adb": adb, "live_allowed": False}


def main() -> int:
    import argparse

    ap = argparse.ArgumentParser(description="HSC dağıtım smoke kontrolü")
    ap.add_argument("--package", default=r"C:\Users\hakan\Desktop\HSC_APP_PAKETI")
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--adb", action="store_true")
    args = ap.parse_args()
    report = run_smoke(args.package, args.url, with_adb=args.adb)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

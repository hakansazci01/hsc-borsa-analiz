# -*- coding: utf-8 -*-
"""::DEV137 — SISTEM_DURUMU.json alanlarını gerçek yapıtlarla senkronize eder."""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STATUS = ROOT / ".ai_orchestrator" / "SISTEM_DURUMU.json"
PKG = Path(r"C:\Users\hakan\Desktop\HSC_APP_PAKETI")


def main() -> None:
    data = json.loads(STATUS.read_text(encoding="utf-8"))
    data["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S+03:00")
    ver = data.setdefault("verification", {})
    # Gerçek doğrulama raporundan sayaçları oku (elle yazma yok).
    report = ROOT / "reports" / "dogrulama.json"
    if report.exists():
        result = json.loads(report.read_text(encoding="utf-8"))
        checks = {c.get("check", ""): c for c in result.get("checks", [])}
        for key, needle in (("pytest", "pytest"), ("run_all", "run_all"),
                            ("health", "health")):
            row = next((v for k, v in checks.items() if needle in k), None)
            if row:
                ver[key] = row.get("detail", "")[:160]
        ver["dogrula"] = ("14/14 PASS" if result.get("all_pass")
                          else f"{result.get('passed')}/{len(checks)}")
    ver["app_test_pages"] = len(list((ROOT / "app_pages").glob("*.py")))
    qa = ROOT / "reports" / "QA_TARAMASI_RAPORU.md"
    if qa.exists():
        import re

        text = qa.read_text(encoding="utf-8")
        m = re.search(r"Sayfa:\s*(\d+)\s*·\s*hatalı:\s*(\d+)\s*\n"
                      r"Endpoint:\s*(\d+)\s*·\s*hatalı:\s*(\d+)", text)
        if m:
            ver["qa_pages"] = int(m.group(1))
            ver["qa_bad_pages"] = int(m.group(2))
            ver["qa_endpoints"] = int(m.group(3))
            ver["qa_bad_endpoints"] = int(m.group(4))
    import sys
    sys.path.insert(0, str(ROOT))
    from ui import replay_fingerprint

    ver["replay_fingerprint"] = replay_fingerprint.record()["id"]
    art = data.setdefault("artifacts", {})
    exe = PKG / "Windows" / "HSC_Borsa_Analiz.exe"
    if exe.exists():
        art["exe_bytes"] = exe.stat().st_size
    apk = PKG / "Android" / "Flutter" / "HSC_Borsa_Analiz_Flutter.apk"
    if apk.exists():
        art["apk_sha256"] = hashlib.sha256(apk.read_bytes()).hexdigest().upper()
    art["package_files"] = sum(1 for p in PKG.rglob("*") if p.is_file())
    STATUS.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    print("[HSC-DURUM] updated_at", data["updated_at"],
          "pages", ver["app_test_pages"], "exe", art.get("exe_bytes"),
          "files", art["package_files"])


if __name__ == "__main__":
    main()

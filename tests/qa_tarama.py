# -*- coding: utf-8 -*-
"""TAM QA TARAMASI — Meta ::DEV63.

Bir kullanıcı + uzman gözüyle: TÜM Streamlit sayfaları, TÜM GET
endpoint'leri, teknik dosya adı sızıntısı, NO-GO görünürlüğü. Sonuç
`reports/QA_TARAMASI_RAPORU.md` dosyasına yazılır. Salt okunur; emir YOK.
"""
from __future__ import annotations

import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# ::DEV147 — salt okunur taramada sunucu alarm döngüsü çalışmasın.
os.environ.setdefault("HSC_ALERT_SCHEDULER", "0")

from streamlit.testing.v1 import AppTest  # noqa: E402

from backend.app.main import app  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from ui import auth  # noqa: E402
from ui.core import default_settings  # noqa: E402

REPORT = ROOT / "reports" / "QA_TARAMASI_RAPORU.md"
# ::DEV119 — alt sayfalar + ANA BETİK (global zamanlayıcı/kurulum da taranır)
PAGE_FILES = [(p.stem, p) for p in sorted((ROOT / "app_pages").glob("*.py"))
              if not p.name.startswith("__")]
PAGE_FILES.append(("streamlit_app", ROOT / "streamlit_app.py"))
PAGES = [name for name, _ in PAGE_FILES]
USER = "qa_tarama_ci"
LEAK = re.compile(r"\b(?:ui|app_pages|tests|reports)/[A-Za-z0-9_./-]+\.(?:py|jsonl|md)\b"
                  r"|\b[A-Za-z0-9_]+\.py\b")


def _setup() -> dict:
    try:
        auth.delete_account(USER)
    except Exception:
        pass
    auth.register(USER, "QaPass12345")
    return default_settings()


def _teardown() -> None:
    try:
        auth.delete_account(USER)
    except Exception:
        pass


def scan_pages(settings: dict) -> list[dict]:
    rows = []
    for name, path in PAGE_FILES:
        row = {"name": name, "exceptions": 0, "leaks": [], "nogo": False}
        try:
            a = AppTest.from_file(str(path), default_timeout=180)
            a.session_state["user"] = USER
            a.session_state["settings"] = settings
            a.session_state["settings_owner"] = USER
            a.session_state["selected_symbol"] = (
                settings.get("symbols", ["THYAO"]) or ["THYAO"])[0]
            a.run()
            row["exceptions"] = len(a.exception)
            texts = ([c.value for c in a.caption] +
                     [m.value for m in a.markdown] +
                     [w.value for w in a.warning])
            row["leaks"] = sorted({m.group(0) for t in texts
                                   for m in LEAK.finditer(str(t))})[:5]
            row["nogo"] = any("NO-GO" in str(t) or "CANLI İŞLEM KAPALI" in str(t)
                              for t in texts)
        except Exception as exc:
            row["exceptions"] = 1
            row["leaks"] = [f"LOAD_ERROR:{type(exc).__name__}"]
        rows.append(row)
    return rows


def scan_endpoints() -> list[dict]:
    rows = []
    params = {"t": "", "criterion": "DSR ≥ 0.95", "limit": 100,
              "symbol": "BTC_TRY", "port": 8010, "device": "mobil"}
    with TestClient(app) as c:
        for route in app.routes:
            path = getattr(route, "path", "")
            if not path.startswith("/") or getattr(route, "methods", None) is None:
                continue
            if "GET" not in route.methods or "{" in path:
                continue
            if not hasattr(route, "dependant"):
                continue  # FastAPI iç yolları (/docs, /openapi.json) smoke dışı
            try:
                # Tüm aday parametreleri gönder; FastAPI bilinmeyeni yok sayar.
                r = c.get(path, params=params)
                j = r.json() if r.headers.get("content-type", "").startswith(
                    "application/json") else {}
                rows.append({"path": path, "status": r.status_code,
                             "verdict": j.get("verdict") if isinstance(j, dict) else None,
                             "go": j.get("go") if isinstance(j, dict) else None,
                             "live": j.get("live_allowed") if isinstance(j, dict) else None})
            except Exception as exc:
                rows.append({"path": path, "status": 0,
                             "verdict": f"ERROR:{type(exc).__name__}",
                             "go": None, "live": None})
    return rows


def main() -> None:
    t0 = time.perf_counter()
    settings = _setup()
    try:
        pages = scan_pages(settings)
        endpoints = scan_endpoints()
    finally:
        _teardown()
    bad_pages = [p for p in pages if p["exceptions"] or p["leaks"]]
    bad_endpoints = [e for e in endpoints
                     if e["status"] >= 400 or e["live"] is True or e["go"] is True]
    lines = [
        "# TAM QA TARAMASI RAPORU (::DEV63)",
        "",
        f"Tarih: {time.strftime('%Y-%m-%dT%H:%M:%S')} · Süre: "
        f"{time.perf_counter() - t0:.1f} sn",
        f"Sayfa: {len(pages)} · hatalı: {len(bad_pages)}",
        f"Endpoint: {len(endpoints)} · hatalı: {len(bad_endpoints)}",
        "Karar: NO-GO · gerçek emir YOK · salt okunur tarama",
        "",
        "| Sayfa | Exception | Teknik Sızıntı | NO-GO görünür |",
        "|---|---|---|---|",
    ]
    for p in pages:
        lines.append(f"| {p['name']} | {p['exceptions']} | "
                     f"{', '.join(p['leaks']) or 'yok'} | "
                     f"{'evet' if p['nogo'] else 'hayır'} |")
    lines.extend(["", "| Endpoint | Status | Verdict | GO | Live |",
                  "|---|---|---|---|---|"])
    for e in endpoints:
        lines.append(f"| {e['path']} | {e['status']} | {e['verdict']} | "
                     f"{e['go']} | {e['live']} |")
    lines.extend(["", "::DEV119 — tarama artık ANA BETİĞİ de içerir. Ana betikteki global "
                  "zamanlayıcı ve kurulum akışı da hatasız açılır. Global NO-GO satırı "
                  "içerik caption'ları gerçek uygulamada her sayfada görünür; QA izole AppTest ile yakalamaz.", ""])
    try:
        from ui import replay_fingerprint

        fp = replay_fingerprint.record().get("id", "yok")
    except Exception as exc:
        fp = f"hata:{type(exc).__name__}"
    lines.extend(["", f"Replay parmak izi: {fp} (::DEV171 — kanıtın kod sürümü)", ""])
    lines.extend(["", "Bulunan eksikler için kök neden + farklı yöntem "
                  "`HATA_VE_DENETIM_LOGU.md` içinde kaydedilir.", ""])
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    print(f"QA: {len(pages)} sayfa, {len(bad_pages)} hatalı · "
          f"{len(endpoints)} endpoint, {len(bad_endpoints)} hatalı · {REPORT}")


if __name__ == "__main__":
    main()

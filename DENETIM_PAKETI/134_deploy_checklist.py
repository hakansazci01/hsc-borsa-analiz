# -*- coding: utf-8 -*-
"""DAĞITIM ÖNCESİ KONTROL LİSTESİ — Meta + Gemini ::DEV89.

Hızlı, salt okunur kontroller. Tam doğrulamanın YERİNE GEÇMEZ;
`.venv\Scripts\python.exe tests\dogrula.py` ayrıca koşulmalı.
Secret/log finansal detay gösterilmez; gerçek emir YOK, NO-GO korunur.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from ui import auth, order_gate

ROOT = Path(__file__).resolve().parent.parent
EXE = ROOT / "dist_windows" / "HSC_Borsa_Analiz.exe"


def _row(name: str, ok: bool, detail: str) -> dict[str, Any]:
    return {"kontrol": name, "ok": bool(ok), "detay": str(detail)[:160],
            "go": False, "verdict": "NO-GO", "live_allowed": False}


def _qa_fp_matches(text: str, current: str) -> bool:
    """::DEV176 — QA kanıtının hangi kod sürümüne ait olduğunu doğrular."""
    for line in str(text or "").splitlines():
        if line.startswith("Replay parmak izi:"):
            reported = line.split(":", 1)[1].strip().split()
            return bool(reported) and reported[0] == str(current or "")
    return False  # footer yoksa kanıt sürümü iddia edilemez


def snapshot() -> dict[str, Any]:
    rows: list[dict[str, Any]] = []

    try:
        from ui import replay_fingerprint as rf

        v = rf.verify()
        rows.append(_row("Replay parmak izi", v.get("matches") is True,
                         str(v.get("current") or "yok")))
    except Exception as exc:
        rows.append(_row("Replay parmak izi", False, type(exc).__name__))

    gate = order_gate.status()
    rows.append(_row("İki kilit kapalı", gate.get("paper_only") is True,
                     f"config={gate.get('config_flag')} env={gate.get('env_flag')}"))
    rows.append(_row("Kill-switch / HALT yok", not gate.get("kill_switch"),
                     str(gate.get("kill_switch") or "temiz")))

    try:
        from ui import bot_audit

        b = bot_audit.snapshot()
        rows.append(_row("Emir yolları kapılı", b.get("flags") == []
                         and b.get("guarded") == b.get("order_calls"),
                         f"{b.get('guarded')}/{b.get('order_calls')} kapılı"))
    except Exception as exc:
        rows.append(_row("Emir yolları kapılı", False, type(exc).__name__))

    try:
        from PyInstaller.archive.readers import CArchiveReader

        names = CArchiveReader(str(EXE)).toc
        embedded = "streamlit_app.py" in names
        rows.append(_row("EXE ana giriş gömülü", embedded,
                         f"{len(names)} giriş"))
    except Exception as exc:
        rows.append(_row("EXE ana giriş gömülü", False, type(exc).__name__))

    qa = ROOT / "reports" / "QA_TARAMASI_RAPORU.md"
    try:
        text = qa.read_text(encoding="utf-8")
        pages = [ln for ln in text.splitlines() if ln.startswith("Sayfa:")]
        endpoints = [ln for ln in text.splitlines() if ln.startswith("Endpoint:")]
        clean = bool(pages and endpoints and "hatalı: 0" in pages[0]
                     and "hatalı: 0" in endpoints[0])
        rows.append(_row("Son QA raporu temiz", clean,
                         "sayfa/endpoint 0 hata" if clean else "rapor eski/hatalı"))
    except OSError as exc:
        rows.append(_row("Son QA raporu temiz", False, type(exc).__name__))

    # ::DEV176 — temiz QA bile eski kod sürümüne ait olabilir.
    try:
        from ui import replay_fingerprint as rf

        current = rf.fingerprint()["sha256"][:12]
        same = _qa_fp_matches(text, current)
        rows.append(_row("QA kanıtı kod sürümüyle eşleşiyor", same,
                         current if same else f"rapor eski: {current}"))
    except Exception as exc:
        rows.append(_row("QA kanıtı kod sürümüyle eşleşiyor", False,
                         type(exc).__name__))

    # ::DEV168 — paper/gerçek sınırı kullanıcıya açıkça anlatılmalı.
    try:
        text = (ROOT / "ui" / "disclosure.py").read_text(encoding="utf-8")
        stated = ("Kurgusal sonuçlar gerçek hesapta aynen tekrarlanmaz" in text
                  and "simüle dolumlar gerçek koşullardan daha iyi olabilir"
                  in text)
        rows.append(_row("Paper sınırı açıkça yazılı", stated,
                         "uyarı metni" if stated else "eksik uyarı"))
    except OSError as exc:
        rows.append(_row("Paper sınırı açıkça yazılı", False, type(exc).__name__))

    rows.append(_row("Tam doğrulama komutu",
                     (ROOT / "tests" / "dogrula.py").exists(),
                     "dogrula.py 14/14 ayrıca koşulmalı"))

    ready = all(r["ok"] for r in rows)
    return {"ok": True, "ready": ready, "checks": rows, "passed": sum(
        r["ok"] for r in rows), "total": len(rows),
        "go": False, "verdict": "NO-GO", "live_allowed": False,
        "reason": "hızlı kontrol; tam doğrulama yerine geçmez, emir YOK"}

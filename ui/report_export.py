# -*- coding: utf-8 -*-
"""RAPOR DIŞA AKTARIM — 40 kontrolün paylaşılabilir kanıt paketi.

Meta ::HATIRLAT31: KÂR MERKEZİ ekranda kalıyor; ekran dışı denetçi kanıtı
göremiyor. Markdown + CSV + manifest üretir (PDF için harici kütüphane yok).

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import time
from pathlib import Path
from typing import Any

VERDICT = "NO-GO"


def _rows(controls: Any) -> list[dict[str, Any]]:
    out = []
    for c in controls or []:
        if isinstance(c, dict):
            out.append({"kontrol": str(c.get("name", c.get("label", "?"))),
                        "karar": str(c.get("verdict", VERDICT)),
                        "kanit": str(c.get("evidence", ""))[:200],
                        "canli": "hayir"})
    return out


def markdown(controls: Any) -> str:
    rows = _rows(controls)
    lines = ["# HSC BORS ANALİZ — DENETİM RAPORU", "",
             f"- Tarih: {time.strftime('%Y-%m-%d %H:%M:%S')}",
             f"- Karar: **{VERDICT}** · canlı işlem kapalı · gerçek emir yok",
             f"- Kontrol sayısı: {len(rows)}", "",
             "| Kontrol | Karar | Kanıt |", "|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['kontrol']} | {r['karar']} | {r['kanit']} |")
    lines += ["", "Bu rapor kâr iddiası değildir; tüm kontroller fail-closed çalışır."]
    return "\n".join(lines)


def csv_text(controls: Any) -> str:
    rows = _rows(controls)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=["kontrol", "karar", "kanit", "canli"])
    w.writeheader()
    for r in rows:
        w.writerow(r)
    return buf.getvalue()


def export_bundle(controls: Any, directory: Any) -> dict[str, Any]:
    """Markdown + CSV + SHA256 manifest yaz."""
    d = Path(directory)
    d.mkdir(parents=True, exist_ok=True)
    (d / "denetim_raporu.md").write_text(markdown(controls), encoding="utf-8")
    (d / "denetim_raporu.csv").write_text(csv_text(controls), encoding="utf-8-sig")
    hashes = {}
    for name in ("denetim_raporu.md", "denetim_raporu.csv"):
        hashes[name] = hashlib.sha256((d / name).read_bytes()).hexdigest()
    manifest = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "verdict": VERDICT,
                "controls": len(_rows(controls)), "files": hashes,
                "live_allowed": False}
    (d / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2),
                                     encoding="utf-8")
    return {"ok": True, "directory": str(d), "files": list(hashes) + ["manifest.json"],
            "live_allowed": False}


def audit(controls: Any) -> dict[str, Any]:
    rows = _rows(controls)
    return {"ok": True, "go": False, "verdict": VERDICT,
            "controls": len(rows), "live_allowed": False}

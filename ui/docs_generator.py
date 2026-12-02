# -*- coding: utf-8 -*-
"""DOKÜMANTASYON — 60 modülün indeksi ve yeni geliştirici başlangıcı.

Meta ::HATIRLAT52: modül sayısı artınca yeni geliştirici nereden başlayacağını
bilmez. Otomatik modül indeksi + README üretir.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent


def module_index() -> dict[str, Any]:
    items = []
    for p in sorted((ROOT / "ui").glob("*.py")):
        if p.name.startswith("_"):
            continue
        try:
            tree = ast.parse(p.read_text(encoding="utf-8"))
        except (OSError, SyntaxError):
            continue
        doc = (ast.get_docstring(tree) or "").strip().splitlines()
        funcs = [n.name for n in tree.body
                 if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                 and not n.name.startswith("_")]
        items.append({"module": f"ui.{p.stem}",
                      "summary": doc[0][:140] if doc else "(docstring yok)",
                      "public_functions": len(funcs),
                      "functions": funcs[:6]})
    return {"ok": True, "modules": items, "count": len(items),
            "live_allowed": False}


def readme() -> str:
    idx = module_index()
    lines = [
        "# HSC BORS ANALİZ — GELİŞTİRİCİ BAŞLANGICI", "",
        "## KURAL (önce bunu oku)",
        "- CANLI İŞLEM YOK: `paper_only=True`, `edge_go=False`, `live=false`.",
        "- Yalnızca maliyet-sonrası NET sonuçlar değerlendirilir.",
        "- Brüt kâr iddiası YOK; hiçbir modül emir göndermez.",
        "- `DEVAM_HATIRLATMA.md`: her iş sonunda durma, bir sonraki adımı başlat.", "",
        "## Hızlı başlangıç",
        "1. `pytest tests -q` ve `python tests/dogrula.py` ile doğrula.",
        "2. `streamlit_app.py` uygulamayı başlatır; 28 sayfa `app_pages/` altında.",
        "3. Yeni denetim modülü `ui/` altına yaz, testini `tests/` altına ekle.",
        "4. KÂR MERKEZİ'ne izole blok olarak bağla (hata yalıtımı şart).", "",
        "## Birleştirilmiş paneller (5/5)",
        "- **Maliyet paneli** — maliyet rejimi + dinamik kayma + ücret + fonlama",
        "- **Etiket sızıntısı paneli** — HAC + PBO + Holm + purged/CPCV + meta-labeling",
        "- **Emir uygulama paneli** — adverse + kuyruk + emir tipi + derinlik + kapasite",
        "- **Risk paneli** — VaR/CVaR + stres + Kelly + alpha decay",
        "- **Operasyon paneli** — gözlemsel kapı + paper + izleme + yedek + config + güvenlik",
        "",
        f"## Modül indeksi ({idx['count']} modül)", "",
    ]
    for m in idx["modules"]:
        lines.append(f"- **{m['module']}** — {m['summary']} "
                     f"({m['public_functions']} public fonksiyon)")
    lines += ["", "Bu doküman otomatik üretilir; kaynak: `ui/docs_generator.py`."]
    return "\n".join(lines)


def audit() -> dict[str, Any]:
    idx = module_index()
    undocumented = [m["module"] for m in idx["modules"]
                    if m["summary"] == "(docstring yok)"]
    return {"ok": True, "go": False, "verdict": "NO-GO" if not undocumented else "İNCELENECEK",
            "modules": idx["count"], "undocumented": undocumented[:10],
            "reason": ("dokümantasyon bakımı kolaylaştırır; karar vermez, NO-GO korunur"),
            "live_allowed": False}

# -*- coding: utf-8 -*-
"""KULLANICI DESTEK — takılınca yardım, destek izi, sık sorulan sorular.

Meta ::HATIRLAT60: 68 kontrol var; kullanıcı takılınca yardım yoksa sistem
kullanılamaz. Yerel FAQ + append-only soru kaydı + SSS sıralaması.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import json
import time
import uuid
from collections import Counter
from pathlib import Path
from typing import Any

from ui import auth

SUPPORT_FILENAME = "support_requests.jsonl"
SUPPORT_PATH: Path | None = None

FAQ = {
    "neden islem yok": "NO-GO: maliyet sonrası net edge yok; 4 kapı geçilmedi.",
    "canli nede kapali": "paper_only=True, allow_real_orders=false; gerçek emir gönderilmez.",
    "cihaz aynasi": "Mobil ↔ PC sıralı kuyruk (seq), 2 sn heartbeat; ?device=mobil/masaustu.",
    "veri gecikmesi": "Ücretsiz veri ~15 dk gecikmeli; bu yüzden cadence 15 dk.",
    "apk kurulum": "HSC_APP_PAKETI/Android içindeki imzalı APK; aynı Wi-Fi'de PC IP'si gerekir.",
    "karmerkezi": "KÂR MERKEZİ 68 kontrolün canlı gerekçesini gösterir; kâr iddiası değildir.",
}


def _path() -> Path:
    return Path(SUPPORT_PATH) if SUPPORT_PATH is not None else Path(auth.USERS_DIR) / SUPPORT_FILENAME


def _normalize(text: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFKD", str(text).lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return "".join(c for c in s if c.isalnum() or c == " ")[:200]


def answer(question: str) -> dict[str, Any]:
    q = _normalize(question)
    for key, value in FAQ.items():
        if _normalize(key) in q or q in _normalize(key):
            return {"ok": True, "answer": value, "matched": key, "live_allowed": False}
    return {"ok": False, "reason": "destek:yanit_yok", "live_allowed": False}


def ask(user: Any, question: str) -> dict[str, Any]:
    q = str(question or "").strip()
    if not q:
        return {"ok": False, "reason": "destek:soru_yok", "live_allowed": False}
    a = answer(q)
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {"id": uuid.uuid4().hex[:12], "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "ts": time.time(), "user": str(user or "anon"),
           "question": q[:200], "answered": a["ok"],
           "answer": a.get("answer", ""), "live_allowed": False}
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {"ok": True, "answered": a["ok"], "answer": a.get("answer", ""),
            "live_allowed": False}


def read_requests(limit: int = 200) -> list[dict[str, Any]]:
    p = _path()
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(obj, dict):
            out.append(obj)
    return out[-int(limit):]


def common_questions(limit: int = 10) -> dict[str, Any]:
    rows = read_requests()
    c = Counter(str(r.get("question", "?")) for r in rows)
    top = [{"question": k, "count": v} for k, v in c.most_common(int(limit))]
    return {"ok": True, "top": top, "total": len(rows), "live_allowed": False}


def audit() -> dict[str, Any]:
    c = common_questions()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "requests": c["total"], "faq_entries": len(FAQ),
            "top": c["top"][0]["question"] if c["top"] else None,
            "reason": ("destek izi yardımı iyileştirir; karar vermez, NO-GO korunur"),
            "live_allowed": False}

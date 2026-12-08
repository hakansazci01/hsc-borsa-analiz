"""İLK KAĞIT ÜSTÜ DENEY YAPILANDIRMASI — Meta ::DEV52.

En yakın GO eşiği için planlanan backtest/walk-forward ayarlarını ve BOŞ
kanıt iskeletini dosyaya hazırlar. ÇALIŞTIRMA YOK, emir YOK, GO YOK;
kullanıcı onaylamadan hiçbir kanıt kaydı oluşmaz.
"""
from __future__ import annotations

import contextlib
import json
import os
import re
import tempfile
from typing import TYPE_CHECKING, Any

from ui import auth
from ui import experiment_plan as ep
from ui import go_gap as gg

if TYPE_CHECKING:
    from pathlib import Path

CONFIG_DIR = "experiment_configs"


def _slug(code: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", code.lower()).strip("-")[:28]


def nearest() -> str | None:
    """Sayısal olarak hedefe en yakın başarısız eşik (salt okunur)."""
    rows = gg.report().get("criteria", [])
    numeric = [r for r in rows
               if isinstance(r.get("delta"), (int, float)) and not r["pass"]]
    if not numeric:
        return None
    return str(min(numeric, key=lambda r: abs(float(r["delta"])))["code"])


def build(criterion: str | None = None) -> dict[str, Any]:
    code = str(criterion or nearest() or "").strip()
    plan = next((e for e in ep.EXPERIMENTS if e["code"] == code), None)
    if plan is None:
        return {"ok": False, "reason": "esik_or_plan_yok", "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    skeleton = {k: (dict(v) if isinstance(v, dict) else v)
                for k, v in ep.EVIDENCE_TEMPLATE.items()}
    skeleton["criterion"] = code
    skeleton["run_id"] = f"paper-{_slug(code)}"
    skeleton["trials"] = int(plan["trials"])
    skeleton["data_window"] = dict(plan["data_window"])
    skeleton["walk_forward"] = dict(plan["walk_forward"])
    return {
        "ok": True, "go": False, "verdict": "NO-GO", "live_allowed": False,
        "auto_run": False, "executable": False,
        "requires_user_confirmation": True, "criterion": code,
        "config": {
            "paper_only": True, "live": False,
            "backtest": dict(plan["backtest"]),
            "walk_forward": dict(plan["walk_forward"]),
            "data_window": dict(plan["data_window"]),
            "trials": int(plan["trials"]),
            "success_criterion": plan["success_criterion"],
        },
        "evidence_skeleton": skeleton,
        "next_steps": [
            "Yapılandırmayı inceleyin (hiçbir şey çalıştırılmadı)",
            "Kanıt iskeletini doldurun (maliyet sonrası NET zorunlu)",
            "Kanıtı /experiment-log ile kaydedin",
            "GO açık hesap raporunda eşik durumunu izleyin",
        ],
        "reason": ("yapılandırma + boş kanıt iskeletidir; ÇALIŞTIRMA YOK, "
                   "GO kararı kullanıcıda, canlı işlem YOK"),
    }


def _path(criterion: str) -> Path:
    return auth.USERS_DIR / CONFIG_DIR / f"{_slug(criterion)}.json"


def save(criterion: str | None = None) -> dict[str, Any]:
    r = build(criterion)
    if not r["ok"]:
        return r
    p = _path(r["criterion"])
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=p.name + ".", suffix=".tmp",
                               dir=str(p.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(r, fh, ensure_ascii=False, indent=2, allow_nan=False)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, p)
    except Exception:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "live_allowed": False, "auto_run": False,
            "criterion": r["criterion"], "path": str(p),
            "reason": "yapılandırma dosyasi yazildi; deneme CALISTIRILMADI"}


def load(criterion: str) -> dict[str, Any]:
    p = _path(str(criterion or ""))
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (ValueError, TypeError, OSError):
        return {"ok": False, "reason": "dosya_yok", "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    if not isinstance(data, dict) or data.get("go") is not False:
        return {"ok": False, "reason": "dosya_bozuk", "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    return data

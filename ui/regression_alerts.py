"""PERFORMANS REGRESYON ALARMI — Meta ::DEV24 + Gemini.

Sürüm değişimi sonrası NET/drawdown/NO-GO kötüleşirse uygulama İÇİ uyarı
ve roll-back ÖNERİSİ. ASLA otomatik uygulanmaz; karar kullanıcıda.
Canlı emir YOK, secret YOK, NO-GO korunur.
"""
from __future__ import annotations

from typing import Any

from ui import decision_audit as da
from ui import param_versions as pv
from ui import risk_metrics as rm


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _nets(rows: list[dict[str, Any]]) -> list[float]:
    out = []
    for r in rows:
        v = r.get("net")
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            out.append(float(v))
    return out


def analyze() -> dict[str, Any]:
    rows = da.recent(200)  # en yeniden eskiye
    half = len(rows) // 2
    newer, older = rows[:half], rows[half:]
    new_net, old_net = _mean(_nets(newer)), _mean(_nets(older))
    new_blocks = sum(1 for r in newer
                     if str(r.get("reason_code", "")).strip()) / len(newer) if newer else 0
    old_blocks = sum(1 for r in older
                     if str(r.get("reason_code", "")).strip()) / len(older) if older else 0

    cur = pv.current() or {}
    version = int(cur.get("version", 0))
    rollback_to = version - 1 if version >= 2 else None
    risk = rm.metrics()
    dd = float(risk.get("max_drawdown") or 0)

    alerts: list[dict[str, Any]] = []
    if new_net is not None and old_net is not None and new_net < old_net * 0.8:
        alerts.append({"code": "net_regresyon",
                       "message": f"NET eğilimi kötüleşti: {round(old_net, 2)} → {round(new_net, 2)}"})
    if dd > 50:
        alerts.append({"code": "drawdown_kotilesme",
                       "message": f"Maksimum drawdown yüksek: ₺{dd}"})
    if new_blocks > old_blocks + 0.2:
        alerts.append({"code": "nogo_artisi",
                       "message": f"NO-GO blok oranı arttı: %{old_blocks*100:.0f} → %{new_blocks*100:.0f}"})

    for a in alerts:
        a["rollback_suggestion"] = f"v{rollback_to}" if rollback_to else "yok"
        a["applied"] = False
        a["live_allowed"] = False
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "current_version": version, "alerts": alerts,
            "has_alert": bool(alerts), "applied_any": False,
            "reason": ("regresyon alarmı öneridir, ASLA otomatik uygulanmaz")}


def audit() -> dict[str, Any]:
    a = analyze()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "alerts": len(a["alerts"]), "applied_any": False,
            "live_allowed": False}

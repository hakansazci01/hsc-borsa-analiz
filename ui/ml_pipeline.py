"""ML PIPELINE — feature store, model registry, drift detection (P1).

FreqAI-benzeri model eğitim/versiyonlama iskeleti. Gerçek emir yok.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, go=False sabit.
"""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

_MODELS: dict[str, dict[str, Any]] = {}
_FEATURES: dict[str, list[str]] = {}


def register_features(name: str, features: list[str]) -> dict[str, Any]:
    _FEATURES[name] = list(features)
    return {"ok": True, "name": name, "count": len(features),
            "live_allowed": False, "go": False}


def register_model(name: str, version: str, metrics: dict[str, Any] | None = None,
                   feature_set: str | None = None) -> dict[str, Any]:
    mid = f"{name}@{version}"
    _MODELS[mid] = {"name": name, "version": version, "metrics": dict(metrics or {}),
                    "feature_set": feature_set, "registered_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    "hash": hashlib.sha256(json.dumps(metrics or {}, sort_keys=True).encode()).hexdigest()[:12]}
    return {"ok": True, "model_id": mid, "live_allowed": False, "go": False}


def get_model(name: str, version: str | None = None) -> dict[str, Any] | None:
    if version:
        return _MODELS.get(f"{name}@{version}")
    # en son sürüm
    cands = [v for k, v in _MODELS.items() if v["name"] == name]
    if not cands:
        return None
    return cands[-1]


def list_models() -> list[str]:
    return sorted(_MODELS.keys())


def drift_check(reference: list[float], current: list[float], *, threshold: float = 0.1) -> dict[str, Any]:
    """Basit PSI (Population Stability Index) tabanlı drift tespiti."""
    import math
    ref = [float(x) for x in (reference or [])]
    cur = [float(x) for x in (current or [])]
    if len(ref) < 10 or len(cur) < 10:
        return {"ok": False, "reason": "yetersiz_veri", "drift": False, "live_allowed": False}
    # 10 bin
    bins = 10
    lo = min(min(ref), min(cur)); hi = max(max(ref), max(cur))
    if hi - lo <= 0:
        return {"ok": True, "drift": False, "psi": 0.0, "live_allowed": False, "go": False}
    edges = [lo + (hi - lo) * i / bins for i in range(bins + 1)]
    def hist(data):
        h = [0] * bins
        for x in data:
            for i in range(bins):
                if edges[i] <= x < edges[i + 1] or (i == bins - 1 and x == edges[-1]):
                    h[i] += 1
                    break
        return [max(c, 1) for c in h]
    hr = hist(ref); hc = hist(cur)
    sr = sum(hr); sc = sum(hc)
    psi = 0.0
    for a, b in zip(hr, hc):
        pa = a / sr; pc = b / sc
        if pa > 0 and pc > 0:
            psi += (pc - pa) * math.log(pc / pa)
    drift = psi > threshold
    return {"ok": True, "psi": round(psi, 6), "threshold": threshold,
            "drift": drift, "action": ("retrain" if drift else "ok"),
            "live_allowed": False, "go": False}


def reset() -> None:
    _MODELS.clear()
    _FEATURES.clear()


__all__ = ["register_features", "register_model", "get_model", "list_models",
           "drift_check", "reset"]

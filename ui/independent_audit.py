"""BAĞIMSIZ DENETİM — 15 kontrolün kod/hesap doğrulaması + ölü kod + güvenlik.

Meta ::HATIRLAT3: pct→bp hatası yakalandı; 15 kontrol birikince tek gizli hata
hepsini bozar. Bu modül birim tutarlılığını, canlı bayraklarını ve ölü kodları
otomatik tarar.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent

FORBIDDEN = (
    re.compile(r"\ballow_real_orders\s*=\s*True\b"),
    re.compile(r"\bpaper_only\s*=\s*False\b"),
    re.compile(r"\blive\s*=\s*True\b"),
    re.compile(r"\barmed\s*=\s*True\b"),
    re.compile(r"\bplace_order\s*\("),
    re.compile(r"\bcreate_order\s*\("),
)

AUDITED_MODULES = (
    "meta_labeling_audit", "alpha_decay", "purged_cv", "cost_regime",
    "queue_fill_model", "data_quality", "capital_preservation",
    "grid_attribution", "robustness_matrix", "fee_sensitivity",
    "mirror_sequence", "observed_signal_gate", "advanced_market",
)


def unit_consistency() -> dict[str, Any]:
    """Yüzde↔bp dönüşümleri — yakalanan hatanın tekrarını engeller."""
    from ui import cost_regime, fee_model, fee_sensitivity
    fm = fee_model.from_config()
    fixed_pct = float(fm["round_trip_taker_pct"])
    fixed_bp = fixed_pct * 10000.0
    cr = cost_regime.regime_cost(0.0, 0.0, 0.0)
    fs = fee_sensitivity.round_trip_bps(0.0010)
    checks = {
        "fee_model_pct_to_bp": abs(fixed_bp - 60.0) < 1e-6,
        "cost_regime_matches": abs(float(cr["fixed_round_trip_bps"]) - fixed_bp) < 1e-6,
        "fee_sensitivity_pct_to_bp": abs(fs - 50.0) < 1e-6,
        "no_100x_unit_error": abs(fixed_bp - 0.6) > 1.0,
    }
    return {"ok": True, "fixed_round_trip_bps": round(fixed_bp, 4),
            "checks": checks, "consistent": all(checks.values()),
            "live_allowed": False}


def arithmetic_spotchecks() -> dict[str, Any]:
    """Bilinen girdilerle formül doğrulama."""
    from ui import capital_preservation as cp
    from ui import purged_cv as pc
    from ui import queue_fill_model as qm
    k = cp.kelly_fraction(0.55, 2.0)
    q = qm.queue_fill_probability(0, 1.0, 0.0, 1.0)
    qm.net_after_cost_bps if hasattr(qm, "net_after_cost_bps") else None
    checks = {
        "kelly_0.55_2.0": abs(float(k["kelly"]) - 0.325) < 1e-9,
        "queue_p_at_zero": abs(float(q["fill_probability"]) - (1 - 2.718281828 ** -1)) < 1e-4,
        "cpcv_6_2_paths": pc.cpcv(120, list(range(120)), n_groups=6, n_test=2)["n_paths"] == 15,
    }
    return {"ok": True, "checks": checks, "consistent": all(checks.values()),
            "live_allowed": False}


def live_flag_scan() -> dict[str, Any]:
    """ui/ ve app_pages/ altında canlı emir bayrağı/kodu var mı?"""
    hits = []
    files = list((ROOT / "ui").glob("*.py")) + list((ROOT / "app_pages").glob("*.py"))
    for path in files:
        if path.name.startswith("_"):
            continue
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            continue
        for no, line in enumerate(lines, 1):
            if any(p.search(line) for p in FORBIDDEN):
                hits.append(f"{path.name}:{no}:{line.strip()[:90]}")
    return {"ok": True, "files_scanned": len(files), "hits": hits,
            "clean": not hits, "live_allowed": False}


def dead_code_scan() -> dict[str, Any]:
    """Denetlenen modüllerin tanımlı fonksiyonları başka yerde kullanılıyor mu?"""
    sources = {}
    paths = list((ROOT / "ui").glob("*.py")) + list((ROOT / "app_pages").glob("*.py")) + \
             list((ROOT / "tests").glob("*.py")) + [ROOT / "streamlit_app.py"]
    for p in paths:
        try:
            sources[p.name] = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
    all_text = "\n".join(sources.values())
    dead = []
    for mod in AUDITED_MODULES:
        p = ROOT / "ui" / f"{mod}.py"
        if not p.exists():
            continue
        try:
            tree = ast.parse(p.read_text(encoding="utf-8"))
        except (OSError, SyntaxError):
            continue
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith("_"):
                uses = len(re.findall(r"\b" + re.escape(node.name) + r"\b", all_text))
                if uses <= 1:
                    dead.append(f"{mod}.{node.name}")
    return {"ok": True, "dead_functions": dead, "clean": not dead,
            "live_allowed": False}


def audit() -> dict[str, Any]:
    """Birleşik bağımsız denetim."""
    u, a, live_flags, d = unit_consistency(), arithmetic_spotchecks(), live_flag_scan(), dead_code_scan()
    clean = bool(u["consistent"] and a["consistent"] and live_flags["clean"])
    go = False  # denetim geçse bile GO değil; sadece altyapı sağlığı
    return {"ok": True, "go": go, "verdict": "NO-GO" if clean else "İNCELENECEK",
            "unit_consistent": u["consistent"], "arithmetic_consistent": a["consistent"],
            "live_flags_clean": live_flags["clean"], "live_hits": live_flags["hits"][:10],
            "dead_functions": d["dead_functions"][:20],
            "reason": ("bağımsız denetim yalnızca kod sağlığını doğrular; "
                       "edge/canlı kararını değiştirmez"),
            "live_allowed": False}

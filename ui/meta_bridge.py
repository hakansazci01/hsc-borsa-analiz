"""Meta AI <-> OpenCode ortak köprüsü — ÖNERİ DOĞRULAYICISI (salt okunur).

Meta AI "Tek mantık" belgesinde öneri ÜRETİR; bu modül o öneriyi projedeki
gerçek kapılara karşı DOĞRULAR; OpenCode yalnızca doğrulanmış öneriyi kod +
test + kanıt ile uygular. Köprü hiçbir zaman emir göndermez, ağa çıkmaz,
sır okumaz/ yazmaz ve dosyaya yazmaz.

HARD RULES:
- EMİR YOK, AĞ YOK, SECRET YOK, YAZMA YOK.
- Tüm bağımlılıklar ÇAĞRI ANINDA (lazy) içe aktarılır; import sırasında hiçbir
  ui.* modülü yüklenmez.
- Bilinmeyen anahtar, okunamayan bağımlılık, bozuk tip -> RED (fail-closed).
- Çıktıda öneri DEĞERİ ve gizli alan ASLA yer almaz; yalnızca sabit sebep
  kodları ve kapıların boolean durumları döner.

API:
    validate_proposal(proposal: dict) -> {"accepted": bool, "reasons": [...],
                                          "checks": {name: {...}}}
    digest(proposal) -> deterministic sha256 (denetim izi için).
"""

from __future__ import annotations

import hashlib
import importlib
import json
import math
import re
from typing import Any

# --- fail-closed sözlük -------------------------------------------------------
ALLOWED_KEYS = frozenset({
    "symbol", "strategy", "data_source", "leverage", "martingale",
    "enable_live", "grid_gap_pct", "capital_try", "notification_topic",
})
STRATEGIES_FALLBACK = ("EMA50_PULLBACK", "QUICK_PROFIT", "BTC_TRY_SPOT_GRID")
_REQUIRED_FLAGS = (
    "own_account", "own_keys", "no_signal_subscription", "no_cloud_api_keys",
    "binance_tr_only", "no_leverage", "no_withdraw_permission",
    "no_third_party_exe", "human_approval_required", "weekly_human_review",
)
_SYMBOL = "BTC_TRY"
_DATA_SOURCE = "binance_tr"

# Bildirim konusu: yalnızca DURUM metni taşınır; finansal alan dışa sızmaz.
_PREDICTABLE_TOPICS = frozenset({
    "test", "topic", "ntfy", "hsc", "borsa", "borsa-analiz",
    "demo", "changeme", "mytopic", "default", "",
})
_FINANCIAL_TOKEN = re.compile(
    r"(bakiye|kasa|sermaye|k\s*/\s*z|kâr|karlı|kar|zarar|pnl|komisyon|"
    r"adet|miktar|fiyat|pozisyon|sembol|sipariş|emir|order|\btl\b|₺)",
    re.IGNORECASE,
)


def _load(name: str) -> Any:
    """Tek lazy import noktası — testler bu kancayı izole eder."""
    return importlib.import_module(name)


def _add(reasons: list[str], token: str) -> None:
    if token not in reasons:
        reasons.append(token)


def _finite(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        out = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return out if math.isfinite(out) else None


def _symbol_ok(value: Any) -> bool:
    return str(value or "").strip().upper() == _SYMBOL


def _topic_ok(value: Any) -> tuple[bool, str]:
    """Konuyu DEĞERİ GÖSTERMEDEN doğrular (notify.privacy_status ile aynı ölçüt)."""
    if not isinstance(value, str):
        return False, "notify:notification_topic_predictable"
    text = value.strip().lower()
    if not text or text in _PREDICTABLE_TOPICS:
        return False, "notify:notification_topic_predictable"
    # Finansal alan her koşulda RED; tahmin edilebilirlik ondan SONRA bakılır.
    if _FINANCIAL_TOKEN.search(text):
        return False, "notify:notification_topic_contains_financial_data"
    parts = re.split(r"[^a-z0-9]+", text)
    randomish = any(
        len(part) >= 8 and any(c.isdigit() for c in part) and any(c.isalpha() for c in part)
        for part in parts
    )
    if not randomish:
        return False, "notify:notification_topic_predictable"
    return True, ""


# ------------------------------------------------------------------- kontroller
def _check_structure(proposal: Any) -> dict[str, Any]:
    """Anahtar sözlüğü ve tipleri — hiçbir bağımlılık gerektirmez."""
    reasons: list[str] = []
    if not isinstance(proposal, dict):
        return {"ok": False, "reasons": ["structure:invalid_proposal_type"],
                "unknown_count": 0}
    if not proposal:
        _add(reasons, "structure:empty_proposal")
    unknown = sorted(str(k) for k in proposal if str(k) not in ALLOWED_KEYS)
    if unknown:
        _add(reasons, "structure:unknown_keys")

    bad_types: list[str] = []
    for key in ("symbol", "strategy", "data_source", "notification_topic"):
        if key in proposal and not isinstance(proposal[key], str):
            bad_types.append(key)
    for key in ("leverage", "martingale", "enable_live"):
        if key in proposal and not isinstance(proposal[key], bool):
            bad_types.append(key)
    for key in ("grid_gap_pct", "capital_try"):
        if key in proposal:
            value = _finite(proposal[key])
            if value is None or value <= 0:
                bad_types.append(key)
    if bad_types:
        _add(reasons, "structure:invalid_field_types")

    return {"ok": not reasons, "reasons": reasons,
            "unknown_count": len(unknown), "invalid_type_count": len(bad_types)}


def _check_compliance(proposal: dict[str, Any]) -> dict[str, Any]:
    """Bölüm 2: kendi anahtar/hesap, TR Only, kaldıraç/emir/sinyon yok."""
    reasons: list[str] = []
    mod = _load("ui.compliance")
    status = mod.status()
    all_ok = isinstance(status, dict) and status.get("all_ok") is True
    failed_flags = [f for f in _REQUIRED_FLAGS
                    if not (isinstance(status, dict) and status.get(f) is True)]
    if not all_ok or failed_flags:
        _add(reasons, "compliance:flags_not_ok")
    scan = mod.source_scan()
    scan_ok = isinstance(scan, dict) and scan.get("ok") is True
    if not scan_ok:
        _add(reasons, "compliance:source_scan_violations")

    if "data_source" in proposal:
        source = str(proposal["data_source"]).strip().lower().replace("-", "_")
        if source != _DATA_SOURCE:
            _add(reasons, "compliance:data_source_not_binance_tr")
    if bool(proposal.get("leverage")):
        _add(reasons, "compliance:leverage_requested")

    return {"ok": not reasons, "reasons": reasons, "all_ok": all_ok,
            "scan_ok": scan_ok, "failed_flag_count": len(failed_flags)}


def _cfg_from_contract(contract: dict[str, Any]) -> dict[str, Any]:
    """Kontratı türetilmiş olduğu girdilere geri çevir (yeniden türetme için).

    Eksik alanlarda izin VEREN varsayılan YOK: 0/false geçersiz türetme üretir.
    """
    return {
        "strategy": {
            "single_pair": contract.get("single_pair", ""),
            "grid_gap_multiplier": contract.get("multiplier", 0.0),
            "max_grid_layers": contract.get("max_layers", 0),
            "martingale": contract.get("martingale", True),
            "signal_only_entry": contract.get("signal_only_entry", True),
        },
        "risk": {
            "commission_pct": contract.get("commission", 0.0),
            "spread_pct": contract.get("spread_pct", 0.0),
        },
        "trading": {
            "initial_capital_try": contract.get("capital_try", 0.0),
            "max_exposure_pct": contract.get("exposure_pct", 0.0),
            "min_order_try": contract.get("min_order_try", 0.0),
        },
    }


def _check_grid(proposal: dict[str, Any]) -> dict[str, Any]:
    """Bölüm 4: tek parite BTC_TRY, aralık >= 4x komisyon, martingale YOK."""
    reasons: list[str] = []
    mode = _load("ui.strategy_mode")
    contract = mode.grid_contract()
    strategy_mod = _load("ui.grid_strategy")
    rederived = strategy_mod.derive_contract(
        _cfg_from_contract(contract if isinstance(contract, dict) else {})
    )

    go_contract = isinstance(contract, dict) and contract.get("go") is True
    go_rederived = isinstance(rederived, dict) and rederived.get("go") is True
    if not go_contract:
        _add(reasons, "grid:contract_not_go")
    if not go_rederived:
        _add(reasons, "grid:rederive_not_go")

    for item in (contract, rederived):
        if not isinstance(item, dict):
            continue
        if not _symbol_ok(item.get("single_pair")) or not _symbol_ok(item.get("symbol")):
            _add(reasons, "grid:pair_not_btc_try")
        if bool(item.get("martingale")) or bool(item.get("signal_only_entry")):
            _add(reasons, "grid:martingale_or_signal_entry")
        if bool(item.get("auto_widen")) or bool(item.get("auto_multiply")):
            _add(reasons, "grid:auto_widen_or_multiply")

    if "symbol" in proposal and not _symbol_ok(proposal["symbol"]):
        _add(reasons, "grid:symbol_not_btc_try")
    if "strategy" in proposal:
        valid = getattr(mode, "VALID", ()) or ()
        allowed = {str(x).upper() for x in valid} or {str(x).upper() for x in STRATEGIES_FALLBACK}
        if str(proposal["strategy"]).upper() not in allowed:
            _add(reasons, "grid:strategy_not_allowed")
    if bool(proposal.get("martingale")):
        _add(reasons, "grid:martingale_requested")

    floor: float | None = None
    if isinstance(contract, dict):
        floor = _finite(contract.get("gap_floor_pct"))
        if floor is None:
            commission = _finite(contract.get("commission"))
            floor = 4.0 * commission if commission is not None else None
    if "grid_gap_pct" in proposal:
        gap = _finite(proposal["grid_gap_pct"])
        if gap is None or gap <= 0:
            _add(reasons, "grid:gap_invalid")
        elif floor is not None and gap + 1e-12 < floor:
            _add(reasons, "grid:gap_below_floor")
    if "capital_try" in proposal:
        capital = _finite(proposal["capital_try"])
        if capital is None or capital <= 0:
            _add(reasons, "grid:capital_try_invalid")

    return {"ok": not reasons, "reasons": reasons, "contract_go": go_contract,
            "rederived_go": go_rederived, "gap_floor_pct": floor}


def _check_order_gate(proposal: dict[str, Any]) -> dict[str, Any]:
    """Merkezi kapı: paper_only KALMALI; canlı talep her koşulda RED."""
    reasons: list[str] = []
    status = _load("ui.order_gate").status()
    paper_only = isinstance(status, dict) and status.get("paper_only") is True
    if not paper_only:
        _add(reasons, "order_gate:paper_only_lost")
    live_flags_open = (isinstance(status, dict)
                       and (status.get("config_flag") is True or status.get("env_flag") is True))
    if live_flags_open:
        _add(reasons, "order_gate:live_flags_open")
    if proposal.get("enable_live") is True:
        _add(reasons, "order_gate:enable_live_always_rejected")
    return {"ok": not reasons, "reasons": reasons, "paper_only": paper_only,
            "live_flags_open": live_flags_open}


def _check_evidence(proposal: dict[str, Any]) -> dict[str, Any]:
    """Kanıt yoksa CANLI DEĞİŞİKLİK RED — paper bağlamı etkilenmez."""
    reasons: list[str] = []
    paper = _load("ui.paper_forward").edge_ready()
    paper_go = (isinstance(paper, dict) and paper.get("go") is True
                and not paper.get("reason_codes"))
    gate = _load("ui.weekly_audit").go_gate()
    if isinstance(gate, tuple):
        audit_go = bool(gate[0]) if gate else False
    elif isinstance(gate, dict):
        audit_go = gate.get("go") is True
    else:
        audit_go = bool(gate)
    live_change = proposal.get("enable_live") is True
    if live_change and not (paper_go and audit_go):
        _add(reasons, "evidence:missing_for_live_change")
    return {"ok": not reasons, "reasons": reasons, "paper_go": paper_go,
            "weekly_audit_go": audit_go, "live_change_requested": live_change}


def _check_notify(proposal: dict[str, Any]) -> dict[str, Any]:
    """Bölüm 7: finansal veri yok, konu tahmin edilemez (değer basılmaz)."""
    reasons: list[str] = []
    privacy = _load("ui.notify").privacy_status()
    predictable = not (isinstance(privacy, dict)
                       and privacy.get("topic_predictable") is False)
    if predictable:
        _add(reasons, "notify:notification_topic_predictable")
    if "notification_topic" in proposal:
        ok, token = _topic_ok(proposal["notification_topic"])
        if not ok:
            _add(reasons, token)
    return {"ok": not reasons, "reasons": reasons, "topic_predictable": predictable}


_CHECKS = (
    ("structure", _check_structure),
    ("compliance", _check_compliance),
    ("grid", _check_grid),
    ("order_gate", _check_order_gate),
    ("evidence", _check_evidence),
    ("notify", _check_notify),
)


def validate_proposal(proposal: dict) -> dict[str, Any]:
    """Meta önerisini tüm kapılara karşı doğrula. Yan etki YOK.

    Dönen sözlük: ``accepted`` (bool), ``reasons`` (sabit sebep kodları),
    ``checks`` (kapı bazlı ayrıntı). Okunamayan bağımlılık ``validation_error``
    üretir ve öneriyi REDdeder (fail-closed).
    """
    checks: dict[str, Any] = {}
    reasons: list[str] = []
    for name, fn in _CHECKS:
        try:
            result = fn(proposal)
            if not isinstance(result, dict):
                raise TypeError("check result must be a dict")
        except Exception as exc:  # import/read/parse hatası dahil HER şey RED
            result = {
                "ok": False,
                "reasons": [f"{name}:validation_error:{type(exc).__name__}"],
                "error": type(exc).__name__,
                "dependency_error": True,
            }
        checks[name] = result
        reasons.extend(str(item) for item in (result.get("reasons") or []))

    return {
        "accepted": all(bool(item.get("ok")) for item in checks.values()) and not reasons,
        "reasons": reasons,
        "checks": checks,
    }


def _canonical(value: Any) -> Any:
    """Anahtar sırasından bağımsız, JSON-safe gösterim (sır basmaz)."""
    if isinstance(value, dict):
        return {str(k): _canonical(value[k]) for k in sorted(value, key=str)}
    if isinstance(value, (list, tuple)):
        return [_canonical(item) for item in value]
    if isinstance(value, bool) or value is None or isinstance(value, int):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else str(value)
    if isinstance(value, str):
        return value
    return str(value)


def digest(proposal: Any) -> str:
    """Öneri için deterministik sha256 — denetim izi, sır/tekrar güvenli."""
    payload = json.dumps(_canonical(proposal), ensure_ascii=False,
                         separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(("meta_bridge:v1|" + payload).encode("utf-8")).hexdigest()

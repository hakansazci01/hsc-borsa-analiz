"""Meta AI <-> OpenCode işbirliği döngüsü — protokol motoru (salt okunur, fail-closed).

Meta'nın 5 maddelik protokolü (reports/META_ISBIRLIGI_PROTOKOLU.md) bir durum
makinesi olarak uygulanır:

  1. OpenCode ham veri verir (yorum yok).
  2. Meta her turda TEK hipotez, TEK değişen parametre, beklenen net etki ve
     çürütme koşulu üretir.
  3. OpenCode paper/backtest'te doğrular: fee + kayma düşülür, gecikmeli veri
     canlı sanılmaz, tüm emirler loglanır.
  4. Kabul: >=30 döngü, fee-sonrası net > 0, min emir üstü, log tam, brüt iddia yok.
     Red: net <= 0, log eksik, maliyet düşülmemiş veya brüt kâr iddiası.
  5. Sonuç [ID, KABUL/RED, net, döngü, tıkanıklık] döner; aynı aileden 3 redde
     aile değişir, toplam 5 redde DURULUR ve canlıya GEÇİLMEZ.

HARD RULES: emir YOK, ağ YOK, secret YOK, config yazma YOK, yan etki YOK.
``live_allowed`` hiçbir girdiyle True olamaz. Tüm kararlar deterministiktir.
"""

from __future__ import annotations

import math
from typing import Any

MIN_CYCLES = 30
MAX_REJECTS_PER_FAMILY = 3
MAX_TOTAL_REJECTS = 5

FAMILIES = frozenset({
    "grid_geometry",     # aralık, kademe sayısı, bant genişliği
    "cost_model",        # komisyon, spread, kayma, fee tier
    "signal_quality",    # rejim, gösterge, zaman dilimi uyumu
    "risk_sizing",       # pozisyon büyüklüğü, Kelly, maruziyet
    "data_handling",     # gecikme, tazelik, kaynak doğruluğu
    "execution_timing",  # emir zamanlama, maker/taker, iptal
    "inventory",         # envanter dengesi, skew, kilitli bakiye
    "regime",            # boğa/ayı/yatay geçiş kuralları
})

_ACCEPT = "KABUL"
_REJECT = "RED"
_DECISIONS = frozenset({_ACCEPT, _REJECT})


def protocol() -> dict[str, Any]:
    """5 maddelik protokolü yapılandırılmış biçimde döndür (UI/denetim için)."""
    return {
        "steps": [
            {"n": 1, "actor": "OpenCode", "action": "ham veri ver",
             "detail": "grid config, bakiye, son 50 işlem, backtest CSV, API hatası, veri kaynağı/gecikmesi"},
            {"n": 2, "actor": "Meta", "action": "tek hipotez üret",
             "detail": "1 değişen parametre + beklenen net etki + çürütme koşulu"},
            {"n": 3, "actor": "OpenCode", "action": "paper/backtest doğrula",
             "detail": "fee + kayma düş, gecikmeli veriyi canlı sanma, tüm emirleri logla"},
            {"n": 4, "actor": "OpenCode", "action": "kabul/red kararı",
             "detail": ">=30 döngü, net>0, min emir üstü, log tam, brüt iddia yok"},
            {"n": 5, "actor": "Döngü", "action": "sonucu döner, yeni hipoteze geç",
             "detail": "aynı aileden 3 red -> aile değiştir; toplam 5 red -> DUR, canlı YOK"},
        ],
        "gates": {
            "min_cycles": MIN_CYCLES,
            "net_profit_try_gt": 0.0,
            "costs_required": ("fee_pct", "slippage_pct"),
            "logs_required": True,
            "gross_claim_forbidden": True,
            "max_rejects_per_family": MAX_REJECTS_PER_FAMILY,
            "max_total_rejects": MAX_TOTAL_REJECTS,
        },
        "live_allowed": False,
    }


def new_state() -> dict[str, Any]:
    """Yeni, temiz döngü durumu. Canlı izni hiçbir zaman yoktur."""
    return {
        "rounds": [],
        "rejects_by_family": {f: 0 for f in sorted(FAMILIES)},
        "total_rejects": 0,
        "stopped": False,
        "live_allowed": False,
    }


def _finite(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        out = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return out if math.isfinite(out) else None


def _valid_state(state: Any) -> bool:
    return (isinstance(state, dict)
            and isinstance(state.get("rounds"), list)
            and isinstance(state.get("rejects_by_family"), dict)
            and isinstance(state.get("total_rejects"), int)
            and isinstance(state.get("stopped"), bool)
            and state.get("live_allowed") is False)


def record_hypothesis(
    state: dict[str, Any],
    *,
    hid: str,
    family: str,
    parameter: str,
    expected_net_pct: Any,
    falsifier: str,
) -> dict[str, Any]:
    """Meta hipotezini kaydet. Bozuk girdi RED (durum değişmez)."""
    if not _valid_state(state):
        return {"ok": False, "reasons": ["state:invalid"]}
    if state["stopped"]:
        return {"ok": False, "reasons": ["loop:already_stopped"]}
    reasons: list[str] = []
    hid_s = str(hid or "").strip()
    family_s = str(family or "").strip()
    if not hid_s:
        reasons.append("hypothesis:id_missing")
    if any(isinstance(r, dict) and r.get("id") == hid_s for r in state["rounds"]):
        reasons.append("hypothesis:duplicate_id")
    if family_s not in FAMILIES:
        reasons.append("hypothesis:unknown_family")
    if not str(parameter or "").strip():
        reasons.append("hypothesis:parameter_missing")
    if not str(falsifier or "").strip():
        reasons.append("hypothesis:falsifier_missing")
    exp = _finite(expected_net_pct)
    if exp is None:
        reasons.append("hypothesis:expected_net_invalid")

    if reasons:
        return {"ok": False, "reasons": reasons}

    state["rounds"].append({
        "id": hid_s, "family": family_s, "parameter": str(parameter).strip(),
        "expected_net_pct": exp, "falsifier": str(falsifier).strip(),
        "result": None,
    })
    return {"ok": True, "reasons": [], "round": state["rounds"][-1]}


def _acceptance_checks(result: dict[str, Any]) -> tuple[bool, list[str]]:
    """Meta'nın kabul kurallarını tümüyle uygula (brüt iddia her koşulda red)."""
    reasons: list[str] = []
    cycles = _finite(result.get("cycles"))
    if cycles is None or cycles < MIN_CYCLES:
        reasons.append(f"accept:cycles_below_{MIN_CYCLES}")
    net = _finite(result.get("net_profit_try"))
    if net is None or net <= 0:
        reasons.append("accept:net_not_positive_after_costs")
    fee = _finite(result.get("fee_pct"))
    if fee is None or fee <= 0:
        reasons.append("accept:fee_not_applied")
    slip = _finite(result.get("slippage_pct"))
    if slip is None or slip < 0:
        reasons.append("accept:slippage_not_applied")
    if result.get("logs_complete") is not True:
        reasons.append("accept:logs_incomplete")
    if result.get("gross_claim") is True:
        reasons.append("accept:gross_claim_forbidden")
    order = _finite(result.get("order_size_try"))
    minimum = _finite(result.get("min_order_try"))
    if order is None or minimum is None or order < minimum:
        reasons.append("accept:below_min_order")
    return (not reasons), reasons


def _next_action(state: dict[str, Any], family: str) -> str:
    if state["stopped"] or state["total_rejects"] >= MAX_TOTAL_REJECTS:
        return "STOP"
    if state["rejects_by_family"].get(family, 0) >= MAX_REJECTS_PER_FAMILY:
        return "CHANGE_FAMILY"
    return "NEW_HYPOTHESIS"


def record_result(
    state: dict[str, Any],
    *,
    hid: str,
    decision: str,
    net_profit_try: Any,
    cycles: Any,
    fee_pct: Any,
    slippage_pct: Any,
    logs_complete: Any,
    gross_claim: Any,
    order_size_try: Any,
    min_order_try: Any,
    bottleneck: str = "",
) -> dict[str, Any]:
    """Tur sonucunu kaydet, kabul/red kurallarını uygula, sonraki eylemi döndür."""
    if not _valid_state(state):
        return {"ok": False, "reasons": ["state:invalid"], "next_action": "STOP"}
    if state["stopped"]:
        return {"ok": False, "reasons": ["loop:already_stopped"], "next_action": "STOP"}

    round_obj = next((r for r in state["rounds"] if r.get("id") == str(hid or "").strip()), None)
    if round_obj is None:
        return {"ok": False, "reasons": ["result:unknown_id"], "next_action": "STOP"}
    if round_obj.get("result") is not None:
        return {"ok": False, "reasons": ["result:already_recorded"], "next_action": "STOP"}
    if str(decision or "").strip() not in _DECISIONS:
        return {"ok": False, "reasons": ["result:invalid_decision"], "next_action": "STOP"}

    payload = {
        "net_profit_try": net_profit_try, "cycles": cycles,
        "fee_pct": fee_pct, "slippage_pct": slippage_pct,
        "logs_complete": logs_complete is True,
        "gross_claim": gross_claim is True,
        "order_size_try": order_size_try, "min_order_try": min_order_try,
    }
    asked = str(decision).strip()
    passed, reasons = _acceptance_checks(payload)
    # KABUL isteği kuralları geçemezse otomatik RED'e çevrilir (fail-closed).
    final = _ACCEPT if (asked == _ACCEPT and passed) else _REJECT
    if asked == _ACCEPT and not passed:
        reasons = ["decision:downgraded_to_reject"] + reasons

    payload.update({
        "requested_decision": asked, "decision": final,
        "bottleneck": str(bottleneck or "").strip(), "reasons": reasons,
    })
    round_obj["result"] = payload

    family = str(round_obj.get("family", ""))
    if final == _REJECT:
        state["rejects_by_family"][family] = state["rejects_by_family"].get(family, 0) + 1
        state["total_rejects"] += 1
    state["stopped"] = state["total_rejects"] >= MAX_TOTAL_REJECTS
    #live_allowed hiçbir koşulda değiştirilmez.

    action = _next_action(state, family)
    return {
        "ok": True, "reasons": reasons, "decision": final,
        "next_action": action, "stopped": state["stopped"],
        "total_rejects": state["total_rejects"],
        "family_rejects": state["rejects_by_family"].get(family, 0),
        "live_allowed": False,
    }


def summary(state: dict[str, Any]) -> dict[str, Any]:
    """Denetim için komut özeti: [ID, KARAR, net, döngü, tıkanıklık]."""
    if not _valid_state(state):
        return {"rounds": [], "total_rejects": 0, "stopped": True, "live_allowed": False}
    rows = []
    for r in state["rounds"]:
        res = r.get("result") or {}
        rows.append({
            "id": r.get("id"), "decision": res.get("decision"),
            "net": _finite(res.get("net_profit_try")),
            "cycles": _finite(res.get("cycles")),
            "bottleneck": res.get("bottleneck", ""),
            "reasons": res.get("reasons", []),
        })
    return {
        "rounds": rows,
        "total_rejects": state["total_rejects"],
        "rejects_by_family": {k: v for k, v in state["rejects_by_family"].items() if v},
        "stopped": state["stopped"],
        "live_allowed": False,
    }

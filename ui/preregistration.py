"""ÖN KAYIT + KİLİTLİ HOLDOUT — uyarlamalı overfit'e karşı kontrol (salt okunur).

Meta AI Tur-8 içgörüsü: aynı veriyi tekrar tekrar kullanıp sonuç gördükten sonra
hipotez değiştirmek, DSR/purged-WF'nin göremeyeceği bir **meta-overfit** yaratır.
Bu modül:

  1. Hipotezi, parametreyi ve çürütme koşulunu test ÖNCESİ kilitler.
  2. Test verisinin parmak izini (fingerprint) kaydeder; aynı veri ikinci kez
     kullanılamaz (kilitli holdout).
  3. Test anında şart sapması (spec drift) varsa sonucu geçersiz sayar.
  4. Çürütme koşulunu esnetmeden uygular; GO-ADAYI bile olsa canlı izin YOK.

HARD RULES: emir YOK, ağ YOK, dosya yazma YOK (kayıt caller'da tutulur),
hiçbir yol ``live_allowed`` değerini True yapamaz.
"""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any


def new_registry() -> dict[str, Any]:
    return {"registrations": [], "used_fingerprints": [], "live_allowed": False}


def _digest(obj: Any) -> str:
    payload = json.dumps(obj, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _valid(registry: Any) -> bool:
    return (isinstance(registry, dict)
            and isinstance(registry.get("registrations"), list)
            and isinstance(registry.get("used_fingerprints"), list)
            and registry.get("live_allowed") is False)


def data_fingerprint(
    symbol: str, interval: str, rows: int, first_close: Any, last_close: Any
) -> str | None:
    """Test verisinin kimliği — aynı verinin tekrar kullanılmasını engeller."""
    try:
        first, last = float(first_close), float(last_close)
        n = int(rows)
    except (TypeError, ValueError, OverflowError):
        return None
    if n <= 0 or first <= 0 or last <= 0:
        return None
    return _digest({"symbol": str(symbol), "interval": str(interval),
                    "rows": n, "first": round(first, 8), "last": round(last, 8)})


def preregister(
    registry: dict[str, Any],
    *,
    hid: str,
    hypothesis: str,
    parameter: str,
    expected_net_pct: Any,
    falsifier: str,
    fingerprint: str,
    min_trades: int = 30,
) -> dict[str, Any]:
    """Test öncesi kayıt — aynı veri daha önce kullanıldıysa RED."""
    if not _valid(registry):
        return {"ok": False, "reasons": ["registry:invalid"]}
    reasons: list[str] = []
    hid_s = str(hid or "").strip()
    if not hid_s:
        reasons.append("prereg:id_missing")
    if any(r.get("id") == hid_s for r in registry["registrations"]):
        reasons.append("prereg:duplicate_id")
    if not str(hypothesis or "").strip():
        reasons.append("prereg:hypothesis_missing")
    if not str(parameter or "").strip():
        reasons.append("prereg:parameter_missing")
    if not str(falsifier or "").strip():
        reasons.append("prereg:falsifier_missing")
    try:
        exp = float(expected_net_pct)
    except (TypeError, ValueError, OverflowError):
        exp = None
    if exp is None:
        reasons.append("prereg:expected_invalid")
    if not isinstance(fingerprint, str) or len(fingerprint) < 16:
        reasons.append("prereg:fingerprint_invalid")
    if fingerprint in registry["used_fingerprints"]:
        reasons.append("holdout:data_already_used")
    try:
        min_t = int(min_trades)
    except (TypeError, ValueError):
        min_t = 0
    if min_t < 1:
        reasons.append("prereg:min_trades_invalid")
    if reasons:
        return {"ok": False, "reasons": reasons}

    record = {
        "id": hid_s,
        "hypothesis": str(hypothesis).strip(),
        "parameter": str(parameter).strip(),
        "expected_net_pct": round(exp, 8),
        "falsifier": str(falsifier).strip(),
        "fingerprint": fingerprint,
        "min_trades": min_t,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "locked": True,
        "digest": _digest({"id": hid_s, "parameter": str(parameter).strip(),
                           "expected": round(exp, 8),
                           "falsifier": str(falsifier).strip(),
                           "fingerprint": fingerprint}),
    }
    registry["registrations"].append(record)
    # Kilitli holdout: veri dahaTEST EDILMEDEN once rezerve edilir; baska bir
    # hipotez ayni veriyi kullanamaz (uyarlamali overfit'in kökü burası).
    if fingerprint not in registry["used_fingerprints"]:
        registry["used_fingerprints"].append(fingerprint)
    return {"ok": True, "reasons": [], "digest": record["digest"]}


def check_test(
    registry: dict[str, Any],
    *,
    hid: str,
    fingerprint: str,
    parameter_actual: str,
    expected_actual: Any,
) -> dict[str, Any]:
    """Test öncesi şart doğrulaması — kayıtla sapma varsa test GEÇERSİZ."""
    if not _valid(registry):
        return {"ok": False, "reasons": ["registry:invalid"], "test_valid": False}
    rec = next((r for r in registry["registrations"]
                if r.get("id") == str(hid or "").strip()), None)
    if rec is None:
        return {"ok": False, "reasons": ["prereg:unknown_id"], "test_valid": False}
    reasons: list[str] = []
    if rec.get("fingerprint") != fingerprint:
        reasons.append("holdout:fingerprint_mismatch")
    if rec.get("parameter") != str(parameter_actual or "").strip():
        reasons.append("prereg:spec_drift_parameter")
    try:
        exp = round(float(expected_actual), 8)
    except (TypeError, ValueError, OverflowError):
        exp = None
    if exp is None or exp != rec.get("expected_net_pct"):
        reasons.append("prereg:spec_drift_expected")
    return {"ok": not reasons, "reasons": reasons, "test_valid": not reasons}


def finalize(
    registry: dict[str, Any],
    *,
    hid: str,
    observed_net_pct: Any,
    observed_trades: Any,
    dsr: Any = None,
    pbo: Any = None,
    test_was_valid: bool = False,
) -> dict[str, Any]:
    """Kayıtlı çürütme koşulunu uygula — esneklik YOK, canlı YOK."""
    if not _valid(registry):
        return {"verdict": "NO-GO", "reasons": ["registry:invalid"], "live_allowed": False}
    rec = next((r for r in registry["registrations"]
                if r.get("id") == str(hid or "").strip()), None)
    if rec is None:
        return {"verdict": "NO-GO", "reasons": ["prereg:unknown_id"], "live_allowed": False}
    reasons: list[str] = []
    if not test_was_valid:
        reasons.append("prereg:test_invalid_spec_drift")
    try:
        net = float(observed_net_pct)
        trades = int(observed_trades)
    except (TypeError, ValueError, OverflowError):
        net, trades = None, 0
    if net is None or net <= 0:
        reasons.append("falsifier:net_not_positive")
    if trades < int(rec.get("min_trades", 30)):
        reasons.append("falsifier:trades_below_min")
    for label, value, threshold, op in (
        ("dsr", dsr, 0.95, "min"), ("pbo", pbo, 0.10, "max")
    ):
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            number = None
        if number is None:
            continue  # yoksa ek kontrol yapılmaz; diğer kapılar zorunlu
        if op == "min" and number < threshold:
            reasons.append(f"falsifier:{label}_below_{threshold}")
        if op == "max" and number >= threshold:
            reasons.append(f"falsifier:{label}_above_{threshold}")
    verdict = "GO-ADAYI" if not reasons else "NO-GO"
    if verdict == "NO-GO" and rec["fingerprint"] not in registry["used_fingerprints"]:
        registry["used_fingerprints"].append(rec["fingerprint"])
    return {
        "verdict": verdict, "reasons": reasons,
        "hypothesis": rec.get("hypothesis"), "parameter": rec.get("parameter"),
        "fingerprint_used": rec["fingerprint"],
        "live_allowed": False,
        "note": "GO-ADAYI bile olsa DSR/PBO/WF + insan onayı ayrıca zorunlu",
    }

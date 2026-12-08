"""GECE HIPERPARAMETRE TARAMASI — Freqtrade tarzı, sınırlı ve öneri-only.

Her gece 03:00'te (``ui.autonomous_scheduler``) sınırlı sayıda parametre
kombinasyonunu gerçek fiyat serileri üzerinde değerlendirir ve en iyisini
**öneri** olarak ``users/hyperopt_state.json`` dosyasına yazar.

Güvenlik sınırları:
- Config'e KENDİLİĞİNDEN YAZMAZ; parametre değişikliği insan onayıyla olur.
- Değerlendirme yalnızca ``ui.yukselis_takibi.evaluate`` (kağıt üstü) yolunu
  kullanır; emir YOK, ``live_allowed`` her zaman False.
- Kombinasyon sayısı ve bar miktarı sınırlıdır (yerel makineyi kilitlemez).
"""
from __future__ import annotations

import time
from typing import Any, Callable

from ui import auth, state_store

SEMBOLLER = ("BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT")
BARS = 800

# Sınırlı arama ızgarası: mevcut risk profilleri + küçük komşuluklar.
DEFAULT_COMBOS: tuple[dict[str, Any], ...] = (
    {"ad": "dengeli", "entry_p": 0.56, "down_p": 0.49, "trail_atr": 2.0,
     "slices": 3, "top_k": 3},
    {"ad": "temkinli", "entry_p": 0.60, "down_p": 0.47, "trail_atr": 3.0,
     "slices": 2, "top_k": 2},
    {"ad": "atak", "entry_p": 0.52, "down_p": 0.51, "trail_atr": 1.5,
     "slices": 5, "top_k": 5},
    {"ad": "entry54", "entry_p": 0.54, "down_p": 0.49, "trail_atr": 2.0,
     "slices": 3, "top_k": 3},
    {"ad": "entry58", "entry_p": 0.58, "down_p": 0.49, "trail_atr": 2.0,
     "slices": 3, "top_k": 3},
    {"ad": "trail15", "entry_p": 0.56, "down_p": 0.49, "trail_atr": 1.5,
     "slices": 3, "top_k": 3},
    {"ad": "trail25", "entry_p": 0.56, "down_p": 0.49, "trail_atr": 2.5,
     "slices": 3, "top_k": 3},
    {"ad": "parca4", "entry_p": 0.56, "down_p": 0.49, "trail_atr": 2.0,
     "slices": 4, "top_k": 4},
)

Fetcher = Callable[[str, int], list[list[Any]]]


def _state_path():
    return auth.USERS_DIR / "hyperopt_state.json"


def fetch_series(bars: int = BARS, fetcher: Fetcher | None = None) -> dict[str, list[float]]:
    """Sayfadaki ``_veri`` ile aynı kaynak: genel 1s mumlar × USDTRY kuru."""
    from ui import bnb_public_data, public_klines

    get = fetcher or (lambda s, n: public_klines.fetch(s, "1h", total=n))
    try:
        oran = float(bnb_public_data.usdtry())
    except Exception:
        oran = 0.0
    out: dict[str, list[float]] = {}
    for sembol in SEMBOLLER:
        try:
            satirlar = get(sembol, bars)
            fiyatlar = [float(s[4]) * oran for s in satirlar if float(s[4]) > 0]
            if len(fiyatlar) >= 400:
                out[sembol] = fiyatlar
        except Exception:
            continue
    return out


def _num(value: Any) -> float | None:
    if isinstance(value, dict):
        value = value.get("dsr", value.get("pbo"))
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    return out if out == out and out not in (float("inf"), float("-inf")) else None


def evaluate_variants(series: dict[str, list[float]], *,
                      combos: tuple[dict[str, Any], ...] | None = None,
                      cost_pct: float | None = None) -> list[dict[str, Any]]:
    """Her kombinasyonu kağıt üstünde değerlendirir; net %'ye göre sıralar."""
    from ui import yukselis_takibi

    if cost_pct is None:
        from ui import fee_model

        cost_pct = float(fee_model.from_config().get("round_trip_taker_pct", 0)) * 100.0
    ranked: list[dict[str, Any]] = []
    for combo in combos or DEFAULT_COMBOS:
        params = {k: v for k, v in combo.items() if k != "ad"}
        sonuc: dict[str, Any] = {}
        try:
            sonuc = yukselis_takibi.evaluate(series, cost_pct=cost_pct, **params) or {}
        except Exception as exc:  # noqa: BLE001 - tek kombinasyon çalışmayı durdurmaz
            sonuc = {"ran": False, "reason": f"{type(exc).__name__}"}
        ranked.append({
            "ad": combo.get("ad", "combo"),
            "params": params,
            "ok": bool(sonuc.get("ran", True)),
            "net_pct": _num(sonuc.get("net_pct")),
            "trades": sonuc.get("trades"),
            "dsr": _num((sonuc.get("dsr") or {}).get("dsr")
                        if isinstance(sonuc.get("dsr"), dict) else sonuc.get("dsr")),
            "pbo": _num((sonuc.get("pbo") or {}).get("pbo")
                        if isinstance(sonuc.get("pbo"), dict) else sonuc.get("pbo")),
            "verdict": sonuc.get("verdict", "NO-GO"),
        })
    ranked.sort(key=lambda r: (r["net_pct"] is None, -(r["net_pct"] or 0.0)))
    return ranked


def run_nightly(*, bars: int = BARS, write: bool = True,
                fetcher: Fetcher | None = None) -> dict[str, Any]:
    """Gece taramasını koşar; sonucu öneri olarak yazar (uygulamaz)."""
    series = fetch_series(bars=bars, fetcher=fetcher)
    ranked = evaluate_variants(series) if series else []
    best = ranked[0] if ranked else None
    report = {
        "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "bars": bars,
        "symbols": sorted(series),
        "evaluated": len(ranked),
        "ranked": ranked[:5],
        "best": best,
        "verdict": "ONERI",
        "live_allowed": False,
        "note": "yalnızca öneri; config'e uygulanmadı, insan onayı gerekir",
    }
    if write:
        state_store.atomic_write_json(_state_path(), report)
        try:
            state_store.audit("HYPEROPT_NIGHTLY", {
                "best": (best or {}).get("ad"),
                "net_pct": (best or {}).get("net_pct"),
                "verdict": "ONERI",
            })
        except Exception:
            pass
    return report


def last_report() -> dict[str, Any]:
    data = state_store.read_json(_state_path(), default={})
    return data if isinstance(data, dict) else {}


if __name__ == "__main__":
    import json

    print(json.dumps(run_nightly(), ensure_ascii=False, indent=2)[:2000])

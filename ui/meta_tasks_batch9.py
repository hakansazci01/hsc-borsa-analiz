"""META 9. PARTİ — sürüm koruma, kararlılık, neden kâr yok (salt okunur).

1) Kararlı sürümde izinsiz değişiklik -> uyarı.
2) Kararsız testi otomatik yakalama (tekrarlı çalışma tutarlılığı).
3) "Grid neden kâr etmiyor" raporu: net + HODL + maliyet verisiyle.
4) Günlük sağlık özeti tek satır.
5) v1.1 yapılacaklar — sadece liste, test yazılmadan uygulama YOK.

HARD RULES: emir YOK, ağ YOK, yazma YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

STABLE_TAG = "v1.0-stable-2026-11-24"


def version_guard(current_tag: Any, expected_tag: str = STABLE_TAG,
                  authorized: bool = False) -> dict[str, Any]:
    tag = str(current_tag or "")
    unchanged = tag == expected_tag
    ok = bool(unchanged or authorized)
    return {
        "ok": ok, "unchanged": unchanged, "authorized": bool(authorized),
        "alert": None if ok else f"UYARI: kararlı sürüm {expected_tag} değiştirildi",
        "live_allowed": False,
    }


def flaky_detector(runs: Any) -> dict[str, Any]:
    if not isinstance(runs, (list, tuple)) or len(runs) < 2:
        return {"ok": False, "flaky": None, "reason": "flaky:en_az_2_calisma",
                "live_allowed": False}
    values = [str(x) for x in runs]
    flaky = len(set(values)) > 1
    return {"ok": True, "runs": len(values), "flaky": flaky,
            "distinct": sorted(set(values)),
            "reason": "flaky:sonuçlar_tutarsız" if flaky else "",
            "live_allowed": False}


NO_PROFIT = {
    "net_pct": -0.071,
    "hodl_pct": -18.162,
    "cost_pct": 0.6,
    "trades": 12,
    "dsr": 0.326,
    "reasons": [
        "Maliyet %0,6; grid aralığı %1,5 -> teorik marj %0,9 ama gerçek dolumda kayma var",
        "HODL -%18,16 olsa bile strateji net -%0,071 -> mutlak kâr yok",
        "walk-forward OOS 3 işlem, DSR 0,326 -> kanıt eşiğinin altında",
        "5/5 RED: hiçbir tek değişiklik net>0 ve DSR>=0,5 sağlamadı",
    ],
}


def no_profit_report() -> dict[str, Any]:
    return {"ok": True, **NO_PROFIT, "verdict": "NO-GO", "live_allowed": False}


def health_line(processes: Any, app_ok: Any, edge_go: Any) -> str:
    return (f"SAĞLIK: süreç={processes}/4 · uygulama={'OK' if app_ok else 'YOK'} · "
            f"edge_go={edge_go} · canlı=KAPALI · sonuç=NO-GO")


V11_TODO = [
    "Gerçek dolum verisi biriktir (paper-only), TCA varsayımını güncelle",
    "Adverse-selection modelini grid simülasyonuna ekle",
    "Daha uzun OOS penceresi (en az 200 bar) ile tekrar doğrula",
    "Maker kuyruk dolum olasılığını veriden tahmin et",
    "Yeni hipotez yalnızca yazılı test + ön kayıt ile başlat",
]


def v11_backlog() -> dict[str, Any]:
    return {"ok": True, "version": "v1.1", "items": V11_TODO,
            "applied": False, "live_allowed": False}

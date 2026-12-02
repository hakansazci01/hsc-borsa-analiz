"""GRID DURUM MAKİNESİ — Meta AI tasarımı, OpenCode uygulaması.

Meta'nın 24.11.2026 ortak tasarımı (reports/META_ORTAK_TASARIM_DURUM_MAKINESI.md)
birebir uygulanır. Varsayılan durum DURAKLAT (fail-closed); KAPAT terminaldir
ve yalnızca açık reset() ile çıkılabilir.

HARD RULES: emir YOK, ağ YOK, yazma YOK. Karar yalnızca durum + gerekçe döndürür;
 çağıran emir verme yetkisini ayrıca order_gate'den alır. live_allowed her zaman False.
"""

from __future__ import annotations

import math
import time
from typing import Any

# Meta'nın sayısal eşikleri
BALANCE_FLOOR_TRY = 465.0
BALANCE_RESUME_TRY = 490.0
DRAWDOWN_PAUSE_PCT = 3.2
DRAWDOWN_CLOSE_PCT = 8.0
ADX_PAUSE = 40.0
DELAY_RESUME_MIN = 20.0
DELAY_PAUSE_MIN = 30.0
DELAY_CLOSE_MIN = 120.0
LOSS_WARN = 2
LOSS_PAUSE = 3
LOSS_CLOSE = 5
COOLDOWN_SEC = 4 * 3600
BAND_OUT_CLOSE_SEC = 24 * 3600
MIN_LAYER_TRY = 20.0

RUN, PAUSE, CLOSE = "DEVAM", "DURAKLAT", "KAPAT"
_VALID_STATES = frozenset({RUN, PAUSE, CLOSE})


def new_state() -> dict[str, Any]:
    """Meta: 'Başlangıç DURAKLAT, varsayılan güvenli durum'."""
    return {
        "state": PAUSE, "consecutive_losses": 0,
        "cooldown_until": 0.0, "band_out_since": None,
        # Meta Tur-11 düzeltmesi: DURAKLAT'ta gerçek emir yoktur. DEVAM'a dönüş
        # için "son net > 0" istenirse ve bu değer hiç güncellenmezse sistem
        # Sonsuza kadar kilitlenir. Gölge (paper) döngü neti bu değeri günceller.
        "last_net_positive": False, "shadow_cycles": 0,
        # Meta Tur-12: 1 pozitif gölge gürültüdür, PAUSE<->DEVAM salınımı yapar.
        "shadow_streak": 0, "shadow_window": [],
        "reason": "başlangıç: güvenli durum", "live_allowed": False,
    }


def _finite(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        out = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return out if math.isfinite(out) else None


def record_cycle(state: dict[str, Any], *, net_profit_try: Any) -> dict[str, Any]:
    """Döngüyü fee-dahil net ile kaydet; zarar serisini güncelle (Meta: brüt sayılmaz)."""
    if state.get("state") == CLOSE:
        return {"ok": False, "reason": "terminal durum"}
    net = _finite(net_profit_try)
    if net is None:
        return {"ok": False, "reason": "net değer yok"}
    if net > 0:
        state["consecutive_losses"] = 0
        state["last_net_positive"] = True
    elif net < 0:
        state["last_net_positive"] = False
        state["consecutive_losses"] = int(state.get("consecutive_losses", 0)) + 1
    # soğuma: her zarar döngüsünde Meta'nın "2 zarar -> uyarı + soğuma" kuralı
    if state["consecutive_losses"] >= LOSS_WARN:
        state["cooldown_until"] = time.time() + COOLDOWN_SEC
    return {"ok": True, "consecutive_losses": state["consecutive_losses"],
            "net_try": net, "live_allowed": False}


def record_shadow_cycle(state: dict[str, Any], *, net_pct: Any) -> dict[str, Any]:
    """Meta Tur-11: DURAKLAT'ta GÖLGE paper döngüsü — gerçek emir YOK.

   Tek pozitif gölge neti ``last_net_positive`` yapar; DEVAM'a dönüş kilitlenmez.
   """
    if state.get("state") == CLOSE:
        return {"ok": False, "reason": "terminal durum"}
    net = _finite(net_pct)
    if net is None:
        return {"ok": False, "reason": "gölge net yok"}
    state["shadow_cycles"] = int(state.get("shadow_cycles", 0)) + 1
    positive = bool(net > 0)
    state["last_net_positive"] = positive
    state["shadow_streak"] = (int(state.get("shadow_streak", 0)) + 1) if positive else 0
    window = list(state.get("shadow_window", []))
    window.append(round(net, 8))
    state["shadow_window"] = window[-10:]
    return {"ok": True, "shadow_cycles": state["shadow_cycles"],
            "positive": positive, "shadow_streak": state["shadow_streak"],
            "orders_placed": 0, "live_allowed": False}


def shadow_resume_ready(state: dict[str, Any]) -> bool:
    """Meta Tur-12: 3 ardışık pozitif veya 10 gölge döngüde net > 0."""
    streak = int(state.get("shadow_streak", 0) or 0)
    if streak >= 3:
        return True
    window = list(state.get("shadow_window", []) or [])
    return bool(len(window) >= 10 and sum(window) > 0)


def evaluate(
    state: dict[str, Any],
    *,
    balance_try: Any = None,
    peak_balance_try: Any = None,
    adx_4h: Any = None,
    data_age_min: Any = None,
    in_band: Any = True,
    open_orders_known: bool = True,
    realized_cost_pct: Any = None,
    now: Any = None,
) -> dict[str, Any]:
    """Meta'nın durum geçiş kurallarını uygula. Yan etki: yalnızca state sözlüğü."""
    if not isinstance(state, dict) or state.get("state") not in _VALID_STATES:
        return {"state": CLOSE, "reasons": ["state:invalid"], "live_allowed": False}
    current = state["state"]
    if current == CLOSE:
        return {"state": CLOSE, "reasons": ["terminal:manuel reset gerekli"],
                "live_allowed": False}

    ts = _finite(now)
    ts = ts if ts is not None else time.time()
    bal = _finite(balance_try)
    peak = _finite(peak_balance_try)
    adx = _finite(adx_4h)
    age = _finite(data_age_min)
    losses = int(state.get("consecutive_losses", 0) or 0)
    reasons: list[str] = []

    # drawdown — Meta: %3,2 -> DURAKLAT, %8 -> KAPAT
    dd = 0.0
    if bal is not None and peak is not None and peak > 0:
        dd = max(0.0, (peak - bal) / peak * 100.0)

    # bant dışı süre takibi
    if in_band is False:
        if state.get("band_out_since") is None:
            state["band_out_since"] = ts
    else:
        state["band_out_since"] = None
    band_out_sec = (ts - state["band_out_since"]) if state.get("band_out_since") else 0.0

    # 1) KAPAT koşulları (en üst öncelik — Meta pseudocode)
    if bal is not None and bal < BALANCE_FLOOR_TRY:
        reasons.append(f"close:bakiye<{BALANCE_FLOOR_TRY:.0f}")
    if losses >= LOSS_CLOSE:
        reasons.append(f"close:{LOSS_CLOSE}+zarar")
    if dd > DRAWDOWN_CLOSE_PCT:
        reasons.append(f"close:dd>{DRAWDOWN_CLOSE_PCT}")
    if age is None or age > DELAY_CLOSE_MIN:
        reasons.append(f"close:veri_yok>{DELAY_CLOSE_MIN:.0f}dk")
    if band_out_sec > BAND_OUT_CLOSE_SEC:
        reasons.append("close:band_dışı>24h")
    if open_orders_known is False:
        reasons.append("close:açık_emir_durumu_bilinmiyor")
    # Meta GÖREV3: gerçekleşen maliyet beklenenden >0,2 puan saparsa DURAKLAT
    if realized_cost_pct is not None:
        from ui import cost_deviation_guard as cdg  # lazy import
        cost_check = cdg.check(realized_cost_pct)
        if cost_check["action"] == PAUSE:
            reasons.append("pause:maliyet_sapmasi>0.2")
    if reasons:
        state.update({"state": CLOSE, "reason": "; ".join(reasons),
                      "cancel_all_orders": True})
        return {"state": CLOSE, "reasons": reasons, "cancel_all_orders": True,
                "live_allowed": False}

    # 2) DURAKLAT koşulları
    if age is None:
        reasons.append("pause:veri_yok")
    elif age > DELAY_PAUSE_MIN:
        reasons.append(f"pause:gecikme>{DELAY_PAUSE_MIN:.0f}dk")
    if adx is not None and adx >= ADX_PAUSE:
        reasons.append(f"pause:adx>={ADX_PAUSE:.0f}")
    if in_band is False:
        reasons.append("pause:band_dışı (otomatik recenter YOK)")
    if losses >= LOSS_PAUSE:
        reasons.append(f"pause:{LOSS_PAUSE}+zarar")
    if dd >= DRAWDOWN_PAUSE_PCT:
        reasons.append(f"pause:dd>={DRAWDOWN_PAUSE_PCT}")
    if reasons:
        state.update({"state": PAUSE, "reason": "; ".join(reasons),
                      "cancel_all_orders": False})
        return {"state": PAUSE, "reasons": reasons, "cancel_all_orders": False,
                "live_allowed": False}

    # 3) DEVAM koşulları (Meta: 4h soğuma + gecikme<=20 + ADX<40 + band + son net>0)
    cooldown_ok = ts >= float(state.get("cooldown_until", 0) or 0)
    age_ok = age is not None and age <= DELAY_RESUME_MIN
    adx_ok = adx is not None and adx < ADX_PAUSE
    # Meta Tur-11: gerçek döngü değil GÖLGE neti kullanılır; aksi halde
    # DURAKLAT'ta işlem olmadığı için last_net hiç güncellenmez ve kilitlenme olur.
    resume_ok = (cooldown_ok and age_ok and adx_ok and in_band is True
                 and shadow_resume_ready(state))
    if resume_ok:
        if bal is not None and bal < BALANCE_RESUME_TRY:
            reasons.append("stay:bakiye<490")
        if bal is not None and peak is not None and dd >= DRAWDOWN_PAUSE_PCT:
            reasons.append("stay:dd>=3.2")
        if not reasons:
            state.update({"state": RUN, "reason": "koşullar sağlandı",
                          "cancel_all_orders": False})
            return {"state": RUN, "reasons": [], "cancel_all_orders": False,
                    "live_allowed": False}
        state.update({"state": PAUSE, "reason": "; ".join(reasons)})
        return {"state": PAUSE, "reasons": reasons, "cancel_all_orders": False,
                "live_allowed": False}

    # mevcut DEVAM korunur (yeni engel yok ama resume koşulları da tam değil)
    if current == RUN:
        return {"state": RUN, "reasons": [], "cancel_all_orders": False,
                "live_allowed": False}
    state["reason"] = "soğuma / onay bekleniyor"
    return {"state": PAUSE, "reasons": ["pause:soğuma_veya_onay"],
            "cancel_all_orders": False, "live_allowed": False}


def manual_reset(state: dict[str, Any]) -> dict[str, Any]:
    """Meta: KAPAT terminaldir; yalnızca açık insan onayı ile sıfırlanır."""
    if not isinstance(state, dict):
        return {"ok": False, "reason": "state:invalid"}
    state.update(new_state())
    return {"ok": True, "state": state["state"], "live_allowed": False}

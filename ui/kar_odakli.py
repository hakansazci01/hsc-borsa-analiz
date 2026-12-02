# -*- coding: utf-8 -*-
"""::DEV228 — Birleşik KÂR ODAKLI kağıt katmanı.

Kullanıcı: "altın/döviz/kıymetli eşya/hisse için anlık alıp kâr edince
satma stratejisini sisteme entegre et; boş durma."

Araştırma bulgusu (2026): kâr odaklı botların geliri fiyat tahmininden
değil **spread + maker komisyonu**ndan gelir; P&L =
spread − ters seçim − envanter − komisyon + iade. Menkveld (2013) ve
vaka analizleri gösteriyor ki spread kazancı, elde tutulan envanterin
zararına yeniliyor. Bu yüzden girişte MALİYET TABANI, çıkışta
kâr hedefi / düşüş öngörüsü / zaman sınırı uygulanır.

Bu modül saf simülasyondur: emir YOK, gerçek bakiye etkilenmez,
sonuç her zaman NO-GO.
"""
from __future__ import annotations

from typing import Any

import numpy as np

from ui import bist_maliyet, fee_model, order_gate, scientific

EXIT_MODES = ("kar_hedefi", "dusus_ongorusu", "kar_ve_dusus")


def maliyet(varlik: str) -> float:
    """Varlık sınıfına göre tur maliyeti (yüzde)."""
    if varlik == "BIST":
        return float(bist_maliyet.gidis_donus_maliyeti())
    return float(fee_model.from_config().get("round_trip_taker_pct", 0)) * 100.0


def _sinyal(prices: list[float], window: int) -> np.ndarray:
    """Ortalamaya göre normalize sapma (geri dönüş eğilimi)."""
    p = np.asarray(prices, dtype=float)
    if len(p) < window + 2:
        return np.zeros(len(p))
    s = np.asarray([np.mean(p[max(0, i - window):i]) for i in range(len(p))])
    out = np.zeros(len(p))
    valid = s > 0
    out[valid] = -(p[valid] - s[valid]) / s[valid]
    return out


def simulate(prices: list[float], *, cost_pct: float,
             exit_mode: str = "kar_ve_dusus", target_pct: float = 0.6,
             lam: float = 2.0, window: int = 20,
             max_hold: int = 48,
             threshold_pct: float | None = None) -> dict[str, Any]:
    """Tek varlık için maliyet farkındalıklı al-sat simülasyonu.

    Giriş: sinyal > λ × maliyet (yani beklenen hareket maliyeti aşmalı).
    Çıkış: seçilen moda göre kâr hedefi / düşüş öngörüsü / zaman sınırı.
    """
    if exit_mode not in EXIT_MODES:
        return {"ok": True, "ran": False, "reason": "geçersiz çıkış modu"}
    n = len(prices)
    if n < 120:
        return {"ok": True, "ran": False, "reason": "yetersiz veri"}
    sig = _sinyal(prices, window)
    # Varsayılan: beklenen hareket λ × maliyeti aşmalı. Test/senaryo için
    # maliyetten bağımsız sabit eşik verilebilir.
    esik = (float(threshold_pct) / 100.0 if threshold_pct is not None
            else lam * cost_pct / 100.0)
    closed: list[float] = []
    reasons: list[str] = []
    pos = False
    entry = 0.0
    start = 0
    trade = 0.0
    for i in range(window + 1, n - 1):
        if not pos:
            if sig[i] <= esik:
                continue
            pos, entry, start = True, float(prices[i]), i
            trade = -cost_pct / 100.0  # tur başına BİR maliyet
        # Entry barının kapanışından sonraki bar getirisini biriktir.
        trade += float(prices[i + 1]) / float(prices[i]) - 1.0
        birikim = float(prices[i + 1]) / entry - 1.0
        sure = (i + 1) - start
        kar = birikim * 100.0 >= target_pct
        dusus = sig[i + 1] < 0
        zaman = sure >= max_hold
        # Zaman sınırı HER MODDA geçerli: aksi halde hedefe ulaşmayan
        # pozisyonlar açık kalır ve zarar deftere hiç girmez (survivorship).
        cik = (kar or zaman) if exit_mode == "kar_hedefi" else (
            dusus or zaman) if exit_mode == "dusus_ongorusu" else (
            kar or dusus or zaman)
        if cik:
            closed.append(trade)
            reasons.append("kar_hedefi" if kar else
                           "dusus" if dusus else "zaman")
            pos = False
    # Test bitiminde açık kalan pozisyonu son fiyattan KAPAT: gerçekleşmemiş
    # zararın gizlenmemesi için zorunlu (mark-to-market).
    if pos:
        closed.append(float(prices[-1]) / entry - 1.0 - cost_pct / 100.0)
        reasons.append("test_sonu")
    arr = np.asarray(closed, dtype=float)
    return {"ok": True, "ran": True, "returns": closed,
            "trades": len(closed), "wins": int(np.sum(arr > 0)) if len(arr) else 0,
            "net_pct": round(float(np.sum(arr)) * 100, 6),
            "reasons": reasons}


def evaluate(prices: list[float], *, cost_pct: float,
             exit_mode: str = "kar_ve_dusus", **kwargs: Any) -> dict[str, Any]:
    """Walk-forward + DSR/PBO ile doğrulama; her zaman NO-GO."""
    gate = order_gate.status()
    if not gate.get("paper_only") or gate.get("live_allowed"):
        return {"ok": True, "ran": False, "reason": "emir kapısı açık",
                "verdict": "NO-GO", "go": False, "live_allowed": False}
    full = simulate(prices, cost_pct=cost_pct, exit_mode=exit_mode, **kwargs)
    if not full.get("ran"):
        return {**full, "verdict": "NO-GO", "go": False, "live_allowed": False}
    n = len(prices)
    trials: list[np.ndarray] = []
    for k in range(2, 7):
        alt = prices[:int(n * k / 6)]
        r = simulate(alt, cost_pct=cost_pct, exit_mode=exit_mode, **kwargs)
        if r.get("ran") and len(r["returns"]) >= 2:
            trials.append(np.asarray(r["returns"], dtype=float))
    dsr = scientific.deflated_sharpe(trials) if len(trials) >= 2 else {
        "available": False, "reason": "fold yetersiz"}
    pbo = scientific.pbo_cscv(trials) if len(trials) >= 2 else {
        "available": False, "reason": "fold yetersiz"}
    return {"ok": True, "ran": True, "cost_pct": round(cost_pct, 4),
            "exit_mode": exit_mode, "net_pct": full["net_pct"],
            "trades": full["trades"], "wins": full["wins"],
            "dsr": dsr, "pbo": pbo,
            "verdict": "NO-GO", "go": False, "live_allowed": False}

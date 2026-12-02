# -*- coding: utf-8 -*-
"""::DEV240 — GERÇEK hesap bakiyesiyle parçalı sermaye rotasyon planı.

Kullanıcı senaryosu: "TRY veya BNB boş duruyor; yükselme olasılığı
yüksek coine, hepsini bir yere koymadan parçalı geçelim."

Bu modül:
- Binance TR imzalı HESAP uçundan GERÇEK varlıkları okur (salt okunur),
- gerçek fiyatlarla TRY karşılığını hesaplar,
- gerçek olasılıklarla en yüksek adaylara parçalı hedef dağılım önerir,
- her geçişin maliyetini ve gerekli minimum hareketi açıkça gösterir.

PLAN üretir, EMİR GÖNDERMEZ. Gerçek emir için kullanıcı onaylı yol ayrıdır.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from ui import (binance_tr_bot as bt, bnb_public_data, olasilik_portfoy as op,
                order_gate, public_klines)

ROOT = Path(__file__).resolve().parent.parent

HEDEF_COINLER = ("BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT")
VARLIK_FIYATI = {"BNB": "BNBUSDT"}


def bilanco(fetch_account: Any = None, fetch_price: Any = None) -> dict[str, Any]:
    """Gerçek hesap varlıkları + gerçek fiyatlarla TRY bilançosu."""
    getter = fetch_account or (lambda: bt._request("/open/v1/account/spot",
                                                    signed=True))
    try:
        ok, data = getter()
        assets = ((data.get("data") or {}).get("accountAssets")
                  if ok and isinstance(data, dict) else []) or []
    except Exception:
        assets = []
    usdtry = float(bnb_public_data.usdtry())

    def fiyat(sembol: str) -> float:
        if fetch_price is not None:
            # Enjekte edilen fiyat USD cinsindendir; TRY'ye çevir.
            return float(fetch_price(sembol)) * usdtry
        try:
            satirlar = public_klines.fetch(sembol, "1h", total=2)
            return float(satirlar[-1][4]) * usdtry if satirlar else 0.0
        except Exception:
            return 0.0

    fiyatlar = {s: fiyat(s) for s in VARLIK_FIYATI.values()}
    satirlar: list[dict[str, Any]] = []
    toplam = 0.0
    for a in assets:
        serbest = float(a.get("free") or 0)
        kilitli = float(a.get("locked") or 0)
        if serbest <= 0 and kilitli <= 0:
            continue
        ad = str(a.get("asset"))
        if ad == "TRY":
            birim = 1.0
        elif ad in VARLIK_FIYATI:
            birim = fiyatlar.get(VARLIK_FIYATI[ad], 0.0)
        else:
            birim = 0.0  # fiyatı bilinmeyen varlık TRY'ye çevrilmez
        deger = (serbest + kilitli) * birim
        toplam += deger
        satirlar.append({"varlik": ad, "serbest": serbest,
                         "kilitli": kilitli, "birim_try": round(birim, 4),
                         "deger_try": round(deger, 2)})
    return {"ok": True, "satirlar": satirlar,
            "toplam_try": round(toplam, 2),
            "bilinmeyen_fiyat": [r["varlik"] for r in satirlar
                                 if r["birim_try"] == 0 and r["varlik"] != "TRY"]}


def plan(bilanco_veri: dict[str, Any] | None = None,
         olasiliklar: dict[str, float] | None = None, *,
         slices: int = 3, min_prob: float = 0.56,
         max_share: float = 0.25, cost_pct: float = 0.5) -> dict[str, Any]:
    """Gerçek sermayeyi olasılığa göre parçalı hedefe dağıt."""
    gate = order_gate.status()
    if not gate.get("paper_only") or gate.get("live_allowed"):
        return {"ok": True, "ran": False, "reason": "emir kapısı açık",
                "verdict": "NO-GO", "go": False, "live_allowed": False}
    b = bilanco_veri or bilanco()
    toplam = float(b.get("toplam_try", 0))
    if toplam <= 0:
        return {"ok": True, "ran": False, "reason": "okunabilir bakiye yok",
                "verdict": "NO-GO", "go": False, "live_allowed": False}
    probs = olasiliklar or _olasiliklar()
    adaylar = sorted(((s, p) for s, p in probs.items()
                      if p >= float(min_prob)),
                     key=lambda x: x[1], reverse=True)[:int(slices)]
    if not adaylar:
        return {"ok": True, "ran": False,
                "reason": "eşik üstü olasılık yok — boş durmak doğru",
                "verdict": "NO-GO", "go": False, "live_allowed": False}
    parca = toplam / max(1, int(slices))
    hedefler = []
    for sembol, p in adaylar:
        tutar = min(parca, toplam * float(max_share))
        hedefler.append({"sembol": sembol, "olasilik_pct": round(p * 100, 3),
                         "hedef_try": round(tutar, 2),
                         "pay_pct": round(tutar / toplam * 100, 3),
                         "maliyet_try": round(tutar * float(cost_pct) / 100, 2),
                         "gerekli_hareket_pct": round(float(cost_pct), 4)})
    return {"ok": True, "ran": True, "toplam_try": round(toplam, 2),
            "parca_try": round(parca, 2), "hedefler": hedefler,
            "cost_pct": float(cost_pct), "order_sent": False,
            "verdict": "NO-GO", "go": False, "live_allowed": False}


def _olasiliklar() -> dict[str, float]:
    try:
        seri = {}
        for s in HEDEF_COINLER:
            satirlar = public_klines.fetch(s, "1h", total=400)
            p = [float(r[4]) for r in satirlar if float(r[4]) > 0]
            if len(p) >= 120:
                seri[s] = p
        probs = op.probabilities(seri)
        return {s: float(v[-1]) for s, v in probs.items()}
    except Exception:
        return {}


def backtest(seriler: dict[str, list[float]], *, cost_pct: float = 0.5,
             slices: int = 3, rebalance: int = 24, window: int = 400,
             min_prob: float = 0.56) -> dict[str, Any]:
    """GERÇEK fiyat serileriyle rotasyon politikasını ölç (ileriye bakış yok).

    Başlangıç sermayesi eşit parçalara bölünür; her `rebalance` barda
    yalnızca o ana kadar olan veriyle olasılık hesaplanır, en yüksek
    olasılıklı `slices` coin tutulur. Değişen parçada maliyet bir kez
    düşülür. HODL (ilk varlığı tutmak) ile karşılaştırılır.
    """
    gate = order_gate.status()
    if not gate.get("paper_only") or gate.get("live_allowed"):
        return {"ok": True, "ran": False, "reason": "emir kapısı açık",
                "verdict": "NO-GO", "go": False, "live_allowed": False}
    if len(seriler) < 2:
        return {"ok": True, "ran": False, "reason": "yeterli seri yok",
                "verdict": "NO-GO", "go": False, "live_allowed": False}
    n = min(len(v) for v in seriler.values())
    if n < window + rebalance + 2:
        return {"ok": True, "ran": False, "reason": "yetersiz geçmiş",
                "verdict": "NO-GO", "go": False, "live_allowed": False}
    parca = 1.0 / max(1, int(slices))
    tutulan: dict[str, float] = {}
    nakit = 1.0
    degisim = 0
    for i in range(window, n - 1, int(rebalance)):
        dilim = {s: v[max(0, i - window):i + 1] for s, v in seriler.items()}
        try:
            p = op.probabilities(dilim)
            son = {s: float(x[-1]) for s, x in p.items()}
        except Exception:
            son = {}
        adaylar = sorted((s for s, v in son.items() if v >= float(min_prob)),
                         key=lambda s: son[s], reverse=True)[:int(slices)]
        if not adaylar:
            continue
        hedef = {s: parca for s in adaylar}
        # Çıkan parçaları nakde çevir (maliyet bir kez).
        for s in list(tutulan):
            if s not in hedef:
                nakit += tutulan.pop(s) * (1.0 - float(cost_pct) / 100.0)
                degisim += 1
        # Giren parçaları al (maliyet bir kez).
        for s in hedef:
            if s not in tutulan:
                miktar = min(parca, nakit)
                if miktar > 0:
                    tutulan[s] = miktar * (1.0 - float(cost_pct) / 100.0)
                    nakit -= miktar
                    degisim += 1
        # Aralıktaki fiyat değişimiyle pozisyonları güncelle.
        sonraki = min(i + int(rebalance), n - 1)
        for s, pay in list(tutulan.items()):
            tutulan[s] = pay * float(seriler[s][sonraki]) / float(seriler[s][i])
    bitis = nakit + sum(tutulan.values())
    # HODL karşılaştırması: ilk sembolü (genelde BNB) tutmak.
    ilk = list(seriler)[0]
    hodl = float(seriler[ilk][-1]) / float(seriler[ilk][window])
    return {"ok": True, "ran": True, "net_pct": round((bitis - 1) * 100, 6),
            "hodl_pct": round((hodl - 1) * 100, 6),
            "fark_pct": round((bitis - hodl) * 100, 6),
            "degisim": degisim, "cost_pct": float(cost_pct),
            "order_sent": False, "beats_hodl": bool(bitis > hodl),
            "verdict": "NO-GO", "go": False, "live_allowed": False}


def snapshot() -> dict[str, Any]:
    gate = order_gate.status()
    b = bilanco()
    return {"ok": True, "bilanco": b, "plan": plan(b),
            "paper_only": bool(gate.get("paper_only")),
            "live_allowed": bool(gate.get("live_allowed")),
            "verdict": "NO-GO", "go": False}

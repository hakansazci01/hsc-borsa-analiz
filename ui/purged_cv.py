"""PURGED K-FOLD + CPCV — sızıntısız doğrulama (López de Prado Ch.7).

SORUN: 279 üç-bariyer olayının 1 bağımsız bloğu ve 0.282 benzersizliği var.
Çakışan etiketlerde rastgele K-fold, test etiketinin bilgisini tren setine
sızdırır → backtest gerçeği göstermez.

KURAL:
- Purge: tren örneğinin etiket bitişi (t1) test başlangıcına ERİŞEMEZ.
- Embargo: test bitişinden sonra N bar daha tren dışında kalır.
- CPCV: tüm test grubu kombinasyonları → her gözlem birden çok yolda test olur.

Bu modül yalnızca DOĞRULAMA ALTYAPISIDIR; edge yaratmaz, karar etkilemez.
CANLI İŞLEM YOK.
"""

from __future__ import annotations

import itertools
from bisect import bisect_left
from typing import Any

import numpy as np


def _t1_array(t1: Any, n: int) -> np.ndarray:
    arr = np.asarray([] if t1 is None else t1, dtype=float)
    if len(arr) != n:
        return np.arange(n, dtype=float)
    return arr


def purged_kfold(n: int, t1: Any, *, k: int = 5, embargo: float = 0.01) -> dict[str, Any]:
    """Purged K-Fold: t1 < test_start ve test_end + embargo kuralları."""
    n, k = int(n), int(k)
    if n < 20 or k < 2 or k > n // 5:
        return {"ok": False, "reason": "pkfold:veri_yok", "live_allowed": False}
    ends = _t1_array(t1, n)
    idx = np.arange(n)
    bounds = np.floor(np.linspace(0, n, k + 1)).astype(int)
    emb = max(0, int((n / k) * max(0.0, float(embargo))))
    splits = []
    for i in range(k):
        a, b = int(bounds[i]), int(bounds[i + 1])
        test = idx[a:b]
        before = idx[:a]
        before = before[np.asarray([ends[j] < a for j in before], dtype=bool)]
        after = idx[min(n, b + emb):]
        train = np.concatenate([before, after])
        splits.append({"fold": i + 1, "train": train.tolist(), "test": test.tolist(),
                       "test_start": a, "test_end": b, "embargo": emb,
                       "test_points": test.tolist()})
    chk = validate_splits(splits, ends)
    return {"ok": True, "splits": splits, "n_splits": k, "embargo": emb,
            "leakage_free": chk["leakage_free"], "checks": chk["checked"],
            "live_allowed": False}


def cpcv(n: int, t1: Any, *, n_groups: int = 6, n_test: int = 2,
         embargo: float = 0.01) -> dict[str, Any]:
    """Combinatorial Purged CV: tüm test grubu kombinasyonları."""
    n = int(n)
    ends = _t1_array(t1, n)
    g, t = int(n_groups), int(n_test)
    if n < 30 or g < 3 or t < 1 or t >= g:
        return {"ok": False, "reason": "cpcv:veri_yok", "live_allowed": False}
    idx = np.arange(n)
    groups = [x.tolist() for x in np.array_split(idx, g)]
    splits = []
    for comb in itertools.combinations(range(g), t):
        test = np.array(sorted([j for gi in comb for j in groups[gi]]))
        test_set = set(int(x) for x in test)
        a, b = int(test.min()), int(test.max()) + 1
        emb = max(0, int((n / g) * max(0.0, float(embargo))))
        # embargo: her test gözleminin ardından emb bar tren dışında
        embargoed = set()
        for tv in test_set:
            for j in range(tv, min(n, tv + emb + 1)):
                embargoed.add(j)
        test_sorted = sorted(test_set)
        train = []
        for j in idx:
            j = int(j)
            if j in test_set or j in embargoed:
                continue
            # purge: etiket aralığı [j, t1[j]] bir TEST NOKTASINI kapsıyorsa elenir
            pos = bisect_left(test_sorted, j)
            if pos < len(test_sorted) and test_sorted[pos] <= ends[j]:
                continue
            train.append(j)
        splits.append({"groups": list(comb), "train": train,
                       "test": test.tolist(), "test_start": a, "test_end": b,
                       "embargo": emb, "test_points": test.tolist()})
    chk = validate_splits(splits, ends)
    return {"ok": True, "splits": splits, "n_splits": len(splits),
            "n_paths": len(splits), "n_groups": g, "n_test_groups": t,
            "leakage_free": chk["leakage_free"], "checks": chk["checked"],
            "live_allowed": False}


def validate_splits(splits: Any, t1: Any) -> dict[str, Any]:
    """Her tren örneği için purge + embargo ihlali var mı?"""
    bad = 0
    checked = 0
    arr = np.asarray(t1) if t1 is not None else None
    for s in splits or []:
        pts = sorted(int(x) for x in (s.get("test_points") or []))
        a = pts[0] if pts else int(s.get("test_start", 0))
        emb = int(s.get("embargo", 0) or 0)
        for j in s.get("train", []):
            checked += 1
            j = int(j)
            end = float(arr[j]) if arr is not None else float(j)
            # purge: etiket aralığı bir test noktasını kapsıyorsa sızıntı
            pos = bisect_left(pts, j)
            purge_bad = bool(pts) and pos < len(pts) and pts[pos] <= end
            # embargo: herhangi bir test noktasının emb bar ardındaki örnek
            emb_bad = any(tv <= j < tv + emb for tv in pts) if pts else False
            if purge_bad or emb_bad:
                bad += 1
    return {"ok": True, "leakage_free": bad == 0, "violations": bad,
            "checked": checked, "live_allowed": False}


def audit(n: int, t1: Any, *, embargo: float = 0.01) -> dict[str, Any]:
    """Birleşik doğrulama denetimi — sızıntı varsa sonuç geçersiz, NO-GO."""
    pk = purged_kfold(n, t1, embargo=embargo)
    cp = cpcv(n, t1, embargo=embargo)
    clean = bool(pk.get("leakage_free")) and bool(cp.get("leakage_free"))
    return {
        "ok": True, "go": False, "verdict": "NO-GO",
        "leakage_free": clean,
        "pkfold_splits": pk.get("n_splits") if pk["ok"] else None,
        "cpcv_paths": cp.get("n_paths") if cp["ok"] else None,
        "embargo": embargo,
        "reason": ("purged/CPCV yalnızca doğrulama altyapısıdır; "
                   "sızıntısızlık edge yaratmaz, karar etkilemez"),
        "live_allowed": False,
    }

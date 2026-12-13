"""STRATEJİ KARNESİ — her stratejinin gerçek kapanmış işlemlerinden karne.

Amaç: "bu strateji hâlâ işe yarıyor mu?" sorusunu duygu değil istatistikle
yanıtlamak. Kaynak: kâğıt motorun hash zincirli defteri (SAT satırları).

Her strateji için: işlem sayısı, ortalama net %, %95 güven aralığı,
kazanma oranı, ortalama MAE/MFE ve kademeli karar:
  YETERSIZ (n < MIN_N) · DEVAM (CI alt sınırı > 0)
  DUR (CI üst sınırı < 0) · IZLE (aralık sıfırı içeriyor)

Salt okunur; emir göndermez, kapıyı açmaz.
"""
from __future__ import annotations

import json
import math
import pathlib
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFTER = ROOT / "users" / "olasilik_motor_ledger.jsonl"
MIN_N = 10


def _oku(yol: pathlib.Path | None = None) -> list[dict[str, Any]]:
    try:
        satirlar = pathlib.Path(yol or DEFTER).read_text(
            encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    out: list[dict[str, Any]] = []
    for s in satirlar:
        try:
            r = json.loads(s)
        except ValueError:
            continue
        if isinstance(r, dict) and r.get("side") == "SAT":
            out.append(r)
    return out


def _drift(net: list[float]) -> dict[str, Any] | None:
    """İlk yarı (referans) ile ikinci yarı (güncel) getiri dağılımı kaydı mı?

    En az 20 işlem gerekir; ml_pipeline PSI tabanlı drift tespiti kullanılır.
    Karar seviyesini DEĞİŞTİRMEZ — yalnızca tanısal uyarı üretir.
    """
    if len(net) < 20:
        return None
    yari = len(net) // 2
    try:
        from ui import ml_pipeline

        r = ml_pipeline.drift_check(net[:yari], net[yari:])
        if r.get("ok"):
            return {"psi": r.get("psi"), "drift": bool(r.get("drift")),
                    "action": r.get("action")}
    except Exception:
        pass
    return None


def karne(rows: list[dict[str, Any]], min_n: int = MIN_N) -> dict[str, Any]:
    """SAT satırlarından strateji bazlı istatistik (saf fonksiyon)."""
    gruplar: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        ad = str(r.get("strategy") or "genel")
        gruplar.setdefault(ad, []).append(r)
    cikti: list[dict[str, Any]] = []
    for ad, g in sorted(gruplar.items()):
        net = [float(x.get("net_pct") or 0) for x in g]
        n = len(net)
        ort = sum(net) / n if n else 0.0
        if n > 1:
            sap = math.sqrt(sum((x - ort) ** 2 for x in net) / (n - 1))
            yari = 1.96 * sap / math.sqrt(n)
        else:
            yari = float("inf")
        alt, ust = ort - yari, ort + yari
        kazanan = sum(1 for x in net if x > 0)
        mae = [float(x.get("mae_pct") or 0) for x in g]
        mfe = [float(x.get("mfe_pct") or 0) for x in g]
        if n < int(min_n):
            seviye, neden = "YETERSIZ", f"n={n} < {min_n} örneklem yetersiz"
        elif alt > 0:
            seviye, neden = "DEVAM", "güven aralığı tamamen pozitif"
        elif ust < 0:
            seviye, neden = "DUR", "güven aralığı tamamen negatif"
        else:
            seviye, neden = "IZLE", "güven aralığı sıfırı içeriyor"
        cikti.append({
            "strateji": ad, "n": n,
            "net_ort_pct": round(ort, 4),
            "ci95_alt": round(alt, 4) if math.isfinite(alt) else None,
            "ci95_ust": round(ust, 4) if math.isfinite(ust) else None,
            "kazanma_orani": round(kazanan / n, 4) if n else 0.0,
            "mae_ort_pct": round(sum(mae) / n, 4) if n else 0.0,
            "mfe_ort_pct": round(sum(mfe) / n, 4) if n else 0.0,
            "drift": _drift(net),
            "seviye": seviye, "neden": neden,
        })
    return {"ok": True, "min_n": min_n, "stratejiler": cikti,
            "paper_only": True, "live_allowed": False, "verdict": "NO-GO"}


def ozet(yol: pathlib.Path | None = None) -> dict[str, Any]:
    return karne(_oku(yol))


def izin(karne_sonuc: dict[str, Any], strateji: str) -> dict[str, Any]:
    """Yeni giriş izni: seviye DUR ise HAYIR (kâr odaklı otomatik fren).

    YETERSIZ/IZLE/DEVAM serbest; yalnızca güven aralığı TAMAMEN negatif olan
    strateji durdurulur. Emir göndermez; yalnızca karar verir.
    """
    for s in karne_sonuc.get("stratejiler") or []:
        if str(s.get("strateji")) == str(strateji):
            return {"izin": s.get("seviye") != "DUR", "seviye": s.get("seviye"),
                    "n": s.get("n"), "neden": s.get("neden"),
                    "live_allowed": False, "go": False}
    return {"izin": True, "seviye": "YOK", "n": 0,
            "neden": "bu strateji için kapanmış işlem yok",
            "live_allowed": False, "go": False}

"""1.5 — Aylık performans özeti: son 30 gün kapanan işlemler (salt okunur defter)."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFTER = ROOT / "users" / "olasilik_motor_ledger.jsonl"


def _oku(yol: Path | None = None) -> list[dict[str, Any]]:
    p = yol or DEFTER
    out: list[dict[str, Any]] = []
    try:
        satirlar = p.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    for s in satirlar:
        try:
            r = json.loads(s)
        except ValueError:
            continue
        if isinstance(r, dict):
            out.append(r)
    return out


def ozet(satirlar: list[dict[str, Any]] | None = None, *, simdi: float | None = None,
         gun: int = 30, yol: Path | None = None) -> dict[str, Any]:
    an = time.time() if simdi is None else float(simdi)
    rows = _oku(yol) if satirlar is None else list(satirlar)
    kesim = an - int(gun) * 86400
    kapali: list[dict[str, Any]] = []
    for r in rows:
        if str(r.get("side") or "").upper() not in ("SAT", "SELL"):
            continue
        try:
            ts = float(r.get("ts") or 0)
        except (TypeError, ValueError):
            continue
        if ts < kesim or ts > an + 1:
            continue
        kapali.append(r)
    if not kapali:
        return {"veri_yok": True, "gun": int(gun), "islem": 0, "net_puan": None,
                "kazanma_orani": None, "ortalama_puan": None, "en_iyi": None,
                "en_kotu": None, "ucret_payi": None, "gunluk": []}
    net = [float(r.get("net_pct") or 0.0) for r in kapali]
    brut = [abs(float(r.get("gross_pct") or 0.0)) for r in kapali]
    maliyet = [float(r.get("cost_pct") or 0.0) for r in kapali]
    gunluk_map: dict[str, dict[str, Any]] = {}
    for r, n in zip(kapali, net):
        d = time.strftime("%Y-%m-%d", time.localtime(float(r.get("ts") or 0)))
        g = gunluk_map.setdefault(d, {"gun": d, "islem": 0, "net_puan": 0.0})
        g["islem"] += 1
        g["net_puan"] = round(g["net_puan"] + n, 4)
    return {
        "veri_yok": False, "gun": int(gun), "islem": len(kapali),
        "net_puan": round(sum(net), 4),
        "kazanma_orani": round(sum(1 for n in net if n > 0) / len(net), 4),
        "ortalama_puan": round(sum(net) / len(net), 4),
        "en_iyi": round(max(net), 4), "en_kotu": round(min(net), 4),
        "ucret_payi": round(sum(maliyet) / sum(brut), 4) if sum(brut) > 0 else None,
        "gunluk": [gunluk_map[k] for k in sorted(gunluk_map)],
    }


def markdown(o: dict[str, Any]) -> str:
    if o.get("veri_yok"):
        return "# Aylık performans özeti\n\nSon 30 günde kapanan işlem yok: **veri yok**.\n"
    ucret = "ölçülemedi" if o["ucret_payi"] is None else f"%{o['ucret_payi'] * 100:.1f}"
    satirlar = [
        "# Aylık performans özeti (son 30 gün)", "",
        f"- Kapanan işlem: {o['islem']}",
        f"- Net puan toplamı: {o['net_puan']}",
        f"- Kazanma oranı: %{o['kazanma_orani'] * 100:.1f}",
        f"- Ortalama puan: {o['ortalama_puan']}",
        f"- En iyi / en kötü: {o['en_iyi']} / {o['en_kotu']}",
        f"- Ücret payı: {ucret}", "",
        "| Gün | İşlem | Net puan |", "|---|---|---|",
    ]
    satirlar += [f"| {g['gun']} | {g['islem']} | {g['net_puan']} |" for g in o["gunluk"]]
    return "\n".join(satirlar) + "\n"

"""A.7 — Sistem sağlık metrikleri: son tur süresi, son 100 tur ort/en uzun,
son 24 saat tur sayısı. Veri yoksa "ölçülemedi" (uydurma yok)."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
TUR_DOSYA = ROOT / "users" / "koruma_turlari.jsonl"
KALP_DOSYA = ROOT / "users" / "takilma_kalp.jsonl"
KORUMA = ROOT / "users" / "koruma_surucusu.json"


def _jsonl(yol: Path) -> list[dict[str, Any]]:
    try:
        satirlar = yol.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out: list[dict[str, Any]] = []
    for s in satirlar:
        if not s.strip():
            continue
        try:
            r = json.loads(s)
        except ValueError:
            continue
        if isinstance(r, dict):
            out.append(r)
    return out


def ozet(kayitlar: list[dict[str, Any]] | None = None,
         simdi: float | None = None) -> dict[str, Any]:
    """Kayıtlardan metrikleri hesapla. Her kayıt: ``at`` (epoch) ve
    opsiyonel ``sure_sn``. Süre verisi yoksa süre alanları None (ölçülemedi)."""
    an = time.time() if simdi is None else float(simdi)
    rows = list(kayitlar or [])
    sureler: list[float] = []
    for r in rows:
        try:
            s = r.get("sure_sn")
            if s is not None:
                f = float(s)
                if f >= 0:
                    sureler.append(f)
        except (TypeError, ValueError):
            continue
    son100 = sureler[-100:]
    gun: set[str] = set()
    for r in rows:
        try:
            at = float(r.get("at") or r.get("ts") or 0)
        except (TypeError, ValueError):
            continue
        if at >= an - 86400 and at <= an + 1:
            gun.add(str(r.get("tur") if r.get("tur") is not None else at))
    olculen = bool(sureler)
    return {
        "olculen": olculen,
        "son_tur_suresi": son100[-1] if sureler else None,
        "son_100_ort": round(sum(son100) / len(son100), 3) if son100 else None,
        "son_100_en_uzun": max(son100) if son100 else None,
        "son_24_saat_tur": len(gun),
        "toplam_tur": len(rows),
    }


def canli(simdi: float | None = None) -> dict[str, Any]:
    """Canlı kaynaklar: ``users/koruma_turlari.jsonl`` (süreler) +
    ``users/takilma_kalp.jsonl`` (tur sayısı) + koruma json (son tur no)."""
    an = time.time() if simdi is None else float(simdi)
    sure_rows = _jsonl(TUR_DOSYA)
    kalp_rows = _jsonl(KALP_DOSYA)
    r = ozet(sure_rows, simdi=an)
    if not r["son_24_saat_tur"] and kalp_rows:
        r["son_24_saat_tur"] = ozet(kalp_rows, simdi=an)["son_24_saat_tur"]
    try:
        k = json.loads(KORUMA.read_text(encoding="utf-8"))
        if isinstance(k, dict):
            r["son_tur_no"] = int(k.get("tur") or 0)
            r["son_tur_at"] = k.get("at")
    except (OSError, ValueError, TypeError):
        r["son_tur_no"] = None
        r["son_tur_at"] = None
    return r

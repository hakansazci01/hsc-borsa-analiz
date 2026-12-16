"""3.1 — Güvenli yeniden başlatma: ilk N dakika yalnız izleme modu.
Yeni giriş yok; çıkış/stop normal. Süre sonunda normal. 0 = kapalı."""
from __future__ import annotations

import time
from typing import Any

VARSAYILAN_DK = 15
BASLANGIC = time.time()


def dakika_oku(config: dict[str, Any] | None = None, varsayilan: int = VARSAYILAN_DK) -> int:
    if config is None:
        try:
            import yaml
            from pathlib import Path
            p = Path(__file__).resolve().parent.parent / "config.yaml"
            config = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        except Exception:
            return varsayilan
    try:
        x = int((config.get("risk") or {}).get("resume_observe_minutes", varsayilan))
        return max(0, x)
    except (TypeError, ValueError):
        return varsayilan


def durum(baslangic: float | None = None, simdi: float | None = None,
          config: dict[str, Any] | None = None, dakika: int | None = None) -> dict[str, Any]:
    dk = dakika_oku(config) if dakika is None else max(0, int(dakika))
    an = time.time() if simdi is None else float(simdi)
    bas = BASLANGIC if baslangic is None else float(baslangic)
    gecen = max(0.0, an - bas)
    kalan = max(0.0, dk * 60 - gecen) if dk > 0 else 0.0
    aktif = dk > 0 and kalan > 0
    return {"aktif": aktif, "dakika": dk, "kalan_sn": int(kalan),
            "kalan_dk": int((kalan + 59) // 60) if aktif else 0}


def giris_izinli(baslangic: float | None = None, simdi: float | None = None,
                 config: dict[str, Any] | None = None, dakika: int | None = None) -> bool:
    return not durum(baslangic, simdi, config, dakika)["aktif"]


def cikis_serbest(*_a, **_k) -> bool:
    return True


def panel_metni(d: dict[str, Any]) -> str:
    if d.get("aktif"):
        return f"İzleme modu: {d['kalan_dk']} dk kaldı"
    return "İzleme modu: kapalı (normal)"

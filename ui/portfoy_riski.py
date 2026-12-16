"""Portföy risk sınırı (giriş kapısı için bağımsız modül).

Kurallar `config.yaml -> risk`: ``max_open_positions`` (varsayılan 3),
``max_same_symbol_positions`` (1), ``max_total_position_pct`` (0,40).
Eksik alan güvenli varsayılana düşer; BOZUK alan fail-closed'dur (giriş yok).
Bu modül yalnız GİRİŞ kararı verir; çıkışları etkilemez (çağrı yeri ayrıdır).
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config.yaml"
VARSAYILAN = {"max_open_positions": 3, "max_same_symbol_positions": 1,
              "max_total_position_pct": 0.40}


def _risk_bolumu(settings: Any = None, config_path: Any = None) -> dict:
    if isinstance(settings, dict):
        return settings.get("risk") if isinstance(settings.get("risk"), dict) else settings
    try:
        import yaml

        p = Path(config_path) if config_path is not None else CONFIG
        veri = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        return veri.get("risk") if isinstance(veri, dict) and isinstance(
            veri.get("risk"), dict) else {}
    except Exception:
        return {}


def ayarlar(settings: Any = None, config_path: Any = None) -> dict[str, Any]:
    risk = _risk_bolumu(settings, config_path)
    out: dict[str, Any] = dict(VARSAYILAN)
    gecerli = True
    for ad in ("max_open_positions", "max_same_symbol_positions"):
        if ad not in risk:
            continue
        try:
            x = float(risk[ad])
        except (TypeError, ValueError):
            gecerli = False
            continue
        if not math.isfinite(x) or x < 1:
            gecerli = False
            continue
        out[ad] = int(x)
    if "max_total_position_pct" in risk:
        try:
            y = float(risk["max_total_position_pct"])
        except (TypeError, ValueError):
            y, gecerli = 0.0, False
        if math.isfinite(y) and 0.0 < y <= 1.0:
            out["max_total_position_pct"] = y
        else:
            gecerli = False
    out["gecerli"] = gecerli
    return out


def _sembol(p: Any) -> str:
    return str((p or {}).get("symbol") or (p or {}).get("sembol") or "").upper()


def _nominal(p: Any) -> float:
    if not isinstance(p, dict):
        return 0.0
    try:
        if p.get("notional") is not None:
            return max(0.0, float(p["notional"]))
        return max(0.0, float(p.get("qty") or 0) * float(p.get("entry") or 0))
    except (TypeError, ValueError):
        return 0.0


def kontrol(pozisyonlar: Any, *, yeni_sembol: str, yeni_nominal: float,
            kasa: Any, ayar: dict | None = None) -> dict[str, Any]:
    """Yeni giriş için portföy risk sınırı. ``ok=False`` ise giriş RED."""
    a = ayar if isinstance(ayar, dict) else ayarlar()
    liste = list(pozisyonlar.values()) if isinstance(pozisyonlar, dict) else list(
        pozisyonlar or [])
    try:
        k = float(kasa)
        yeni = float(yeni_nominal)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "sayisal_degil"}
    if not math.isfinite(k) or k <= 0:
        return {"ok": False, "reason": "kasa_bilinmiyor"}
    if not math.isfinite(yeni) or yeni <= 0:
        return {"ok": False, "reason": "nominal_bilinmiyor"}
    if not a.get("gecerli", True):
        return {"ok": False, "reason": "risk_ayari_bozuk (fail-closed)"}
    if len(liste) >= int(a["max_open_positions"]):
        return {"ok": False, "reason": f"azami acik pozisyon ({len(liste)}/{
            a['max_open_positions']})"}
    sym = str(yeni_sembol or "").upper()
    ayni = sum(1 for p in liste if _sembol(p) == sym)
    if ayni >= int(a["max_same_symbol_positions"]):
        return {"ok": False, "reason": (
            f"ayni sembol siniri ({ayni}/{a['max_same_symbol_positions']})")}
    toplam = sum(_nominal(p) for p in liste) + yeni
    oran = toplam / k
    if oran > float(a["max_total_position_pct"]) + 1e-12:
        return {"ok": False, "reason": (f"toplam nominal siniri (%{oran * 100:.1f} > "
                                        f"%{float(a['max_total_position_pct']) * 100:.0f})"),
                "nominal_pct": round(oran, 6)}
    return {"ok": True, "reason": "ok", "acik": len(liste) + 1,
            "nominal_pct": round(oran, 6),
            "kalan_pct": round(max(0.0, float(a["max_total_position_pct"]) - oran), 6)}

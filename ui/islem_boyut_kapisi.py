"""P0-58 — tek işlem boyut kapısı (fail-closed).

Bir ALIM emrinin hem **nominal** (qty×fiyat) hem **stop mesafesindeki zarar**
(qty×(fiyat−stop)) büyüklüğünü kasa yüzdesine çevirip sınırlar. Amaç: stop
mesafesi çok dar/yanlış hesaplandığında aynı "risk" bütçesiyle devasa miktar
alınmasını ve tek işlemde kasanın büyük kısmının kaybedilmesini engellemek.

Kurallar:
- qty, fiyat, kasa sonlu ve pozitif; stop sonlu ve 0 < stop < fiyat.
- Stop mesafesi ``min_stop_pct``'den dar ise emir REDDEDİLİR (geometri güvenilmez).
- Risk oranı ``max_trade_loss_pct`` veya nominal oranı
  ``max_trade_notional_pct`` aşılırsa emir REDDEDİLİR.
- Sayı/stop bilinmiyorsa RED (fail-closed). Config eksik/bozuksa güvenli
  varsayılanlar kullanılır, kapı asla "sınırsız" olmaz.
"""
from __future__ import annotations

import json
import math
import os
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.yaml"
#: Kapı geçiş/ret denetim izi (sır yok; 0600).
DENETIM = ROOT / "users" / "islem_boyut_denetim.jsonl"

VARSAYILAN = {"max_trade_loss_pct": 0.02,
              "max_trade_notional_pct": 0.25,
              "min_stop_pct": 0.001}


def _oran(deger: Any, varsayilan: float) -> float:
    try:
        x = float(deger)
    except (TypeError, ValueError):
        return varsayilan
    return x if math.isfinite(x) and 0.0 < x < 1.0 else varsayilan


def ayarlar(config_path: Path | str | None = None,
            settings: dict[str, Any] | None = None) -> dict[str, float]:
    """config.yaml risk bölümü; eksik/geçersiz alan → güvenli varsayılan."""
    risk: dict[str, Any] = {}
    if isinstance(settings, dict):
        risk = settings.get("risk") if isinstance(settings.get("risk"), dict) else settings
    else:
        try:
            import yaml

            p = Path(config_path) if config_path is not None else CONFIG_PATH
            veri = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
            if isinstance(veri, dict) and isinstance(veri.get("risk"), dict):
                risk = veri["risk"]
        except Exception:
            risk = {}
    return {k: _oran(risk.get(k), v) for k, v in VARSAYILAN.items()}


def kontrol(*, qty: Any, fiyat: Any, stop: Any, kasa: Any,
            ayar: dict[str, Any] | None = None) -> dict[str, Any]:
    """ALIM öncesi boyut kontrolü. ``ok=False`` ise emir GÖNDERİLMEZ."""
    a = ayar if isinstance(ayar, dict) else ayarlar()
    maks_zarar = _oran(a.get("max_trade_loss_pct"), VARSAYILAN["max_trade_loss_pct"])
    maks_nominal = _oran(a.get("max_trade_notional_pct"),
                         VARSAYILAN["max_trade_notional_pct"])
    min_mesafe = _oran(a.get("min_stop_pct"), VARSAYILAN["min_stop_pct"])

    def red(neden: str, **ek: Any) -> dict[str, Any]:
        return {"ok": False, "izin": False, "reason": neden,
                "max_trade_loss_pct": maks_zarar,
                "max_trade_notional_pct": maks_nominal,
                "min_stop_pct": min_mesafe, **ek}

    try:
        q, f, s, k = float(qty), float(fiyat), float(stop), float(kasa)
    except (TypeError, ValueError):
        return red("sayisal_degil")
    if not all(math.isfinite(x) for x in (q, f, s, k)):
        return red("gecersiz_sayi")
    if q <= 0 or f <= 0 or k <= 0:
        return red("pozitif_olmali")
    if s <= 0:
        return red("stop_bilinmiyor")
    if s >= f:
        return red("stop_geometrisi_gecersiz")
    mesafe = (f - s) / f
    if mesafe < min_mesafe:
        return red("stop_mesafesi_cok_dar", stop_mesafe_pct=round(mesafe * 100, 6))
    risk = q * (f - s)
    nominal = q * f
    risk_pct, nominal_pct = risk / k, nominal / k
    ortak = {"risk_tl": round(risk, 6), "risk_pct": round(risk_pct, 8),
             "nominal_tl": round(nominal, 6),
             "nominal_pct": round(nominal_pct, 8),
             "stop_mesafe_pct": round(mesafe * 100, 6)}
    if risk_pct > maks_zarar + 1e-12:
        return red("azami_islem_zarari_asildi", **ortak)
    if nominal_pct > maks_nominal + 1e-12:
        return red("azami_nominal_asildi", **ortak)
    return {"ok": True, "izin": True, "reason": "ok", **ortak,
            "max_trade_loss_pct": maks_zarar,
            "max_trade_notional_pct": maks_nominal,
            "min_stop_pct": min_mesafe}


def _yuvarla(x: Any) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return round(v, 8) if math.isfinite(v) else None


def defter_alani(sonuc: Any, *, qty: Any = None, fiyat: Any = None,
                 stop: Any = None, kasa: Any = None) -> dict[str, Any]:
    """Defter/pozisyon kaydına eklenecek boyut ölçüm alanları (sır yok)."""
    s = sonuc if isinstance(sonuc, dict) else {}
    return {
        "boyut_qty": _yuvarla(qty),
        "boyut_fiyat": _yuvarla(fiyat),
        "boyut_stop": _yuvarla(stop),
        "boyut_kasa_tl": _yuvarla(kasa),
        "boyut_nominal_tl": s.get("nominal_tl"),
        "boyut_stop_risk_tl": s.get("risk_tl"),
        "boyut_stop_risk_pct": s.get("risk_pct"),
        "boyut_nominal_pct": s.get("nominal_pct"),
        "boyut_stop_mesafe_pct": s.get("stop_mesafe_pct"),
        "boyut_esik_max_nominal_pct": s.get("max_trade_notional_pct"),
        "boyut_esik_max_risk_pct": s.get("max_trade_loss_pct"),
        "boyut_esik_min_stop_pct": s.get("min_stop_pct"),
        "boyut_kapidan_gecti": bool(s.get("ok")),
        "boyut_karar": "gecis" if s.get("ok") else "ret",
        "boyut_neden": str(s.get("reason") or ""),
    }


def denetim_yaz(sonuc: Any, *, sembol: Any, qty: Any, fiyat: Any, stop: Any,
                kasa: Any, kaynak: str = "") -> dict[str, Any]:
    """Geçiş/ret kaydını JSONL'e yaz (0600). Yazma hatası akışı durdurmaz."""
    row = {"ts": time.time(), "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "sembol": str(sembol), "kaynak": str(kaynak),
           **defter_alani(sonuc, qty=qty, fiyat=fiyat, stop=stop, kasa=kasa)}
    try:
        DENETIM.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(str(DENETIM), os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    except OSError:
        pass
    return row

"""Panel gerçeklik yardımcıları: sabit sayı yok, tazelik ve hesap türü."""
from __future__ import annotations

import json
import time
from pathlib import Path

try:
    from ui import net_hesabi as _nh
except Exception:
    _nh = None
from typing import Any

ROOT = Path(__file__).resolve().parent.parent


def _load_config() -> dict[str, Any]:
    try:
        import yaml
        p = ROOT / "config.yaml"
        if p.is_file():
            return yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    except Exception:
        pass
    return {}


def net_pct_cum() -> Any:
    """Kümülatif işlem neti (%) — ledger (SAT satırları) tek kaynak."""
    try:
        from ui import equity_egrisi as _eq
        rows = _eq.sat_islemleri()
        if not rows:
            return None
        return float(sum(float(r.get("net_pct") or 0) for r in rows))
    except Exception:
        pass
    return None


def net_pct(baslangic: Any = None, guncel: Any = None) -> Any:
    """Portföy net getirisi (%). Kaynak (başlangıç) yoksa None → '—'."""
    if baslangic is not None or guncel is not None:
        if _nh is not None:
            return _nh.net_pct(baslangic, guncel)
        # fallback
        b = None
        g = None
        try:
            b = float(baslangic) if baslangic is not None else None
        except (TypeError, ValueError):
            b = None
        try:
            g = float(guncel) if guncel is not None else None
        except (TypeError, ValueError):
            g = None
        if b is None or g is None or b == 0:
            return None
        return (g - b) / b * 100.0
    # kaynak yok → None
    return None


def hesap_turu() -> str:
    """Panelde gösterilen hesap türü etiketi (KARAR DEĞİLDİR).

    P0-47: canlı yetki yalnız `ui.otonom_yetki.canli_yetki()` kararından
    okunur; ortam değişkeni burada OKUNMAZ. Yetki kapalıysa ya da durum
    okunamazsa fail-closed olarak PAPER gösterilir.
    """
    try:
        from ui import otonom_yetki

        yetki = otonom_yetki.canli_yetki(audit=False)
        if yetki.get("acik") is True:
            return "CANLI HESAP"
    except Exception:
        pass
    return "PAPER (kâğıt) — gerçek para kullanılmıyor"


def _esik_sn() -> int:
    cfg = _load_config()
    try:
        return int(cfg.get("signal_max_age_sec", 120))
    except (TypeError, ValueError):
        return 120


def veri_yasi_sn() -> Any:
    """Verinin yaşı (saniye) veya None (zaman bilinmiyorsa)."""
    try:
        p = ROOT / "users" / "olasilik_motor_state.json"
        if p.is_file():
            d = json.loads(p.read_text(encoding="utf-8"))
            ts = d.get("updated")
            if ts is not None:
                return max(0.0, time.time() - float(ts))
    except Exception:
        pass
    return None


def bayat_mi(esik_sn: int | None = None) -> tuple[Any, bool]:
    """(yaş_sn, bayat_mı) döner; eşik config.signal_max_age_sec."""
    if esik_sn is None:
        esik_sn = _esik_sn()
    yas = veri_yasi_sn()
    if yas is None:
        return (None, False)
    return (yas, yas > esik_sn)




def _config_initial_capital() -> float:
    try:
        import yaml
        cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8")) or {}
        risk = cfg.get("risk") or {}
        return float(risk.get("initial_capital", 100000.0))
    except Exception:
        return 100000.0



def _paper_kullanici() -> str | None:
    try:
        import streamlit as st
        u = st.session_state.get("user", "")
        if u:
            return str(u)
    except Exception:
        pass
    # fallback: tek paper_engine.json varsa onu kullan
    try:
        cands = list((ROOT / "users").glob("*/paper_engine.json"))
        if len(cands) == 1:
            return cands[0].parent.name
    except Exception:
        pass
    return None


def paper_engine_oku(kullanici: Any = None) -> Any:
    """Paper motorundan (nakit, pozisyon_degeri) oku; yoksa None."""
    try:
        if kullanici is None:
            kullanici = _paper_kullanici()
        if not kullanici:
            return None
        pp = ROOT / "users" / str(kullanici) / "paper_engine.json"
        if not pp.is_file():
            return None
        d = json.loads(pp.read_text(encoding="utf-8"))
        nakit = float(d.get("nakit", 0.0))
        poz = 0.0
        for pos in (d.get("pozisyonlar") or []):
            try:
                poz += float(pos.get("qty", 0.0)) * float(pos.get("entry_price", 0.0))
            except (TypeError, ValueError):
                pass
        return (nakit, poz)
    except Exception:
        return None


def paper_portfoy_degeri(kullanici: Any = None) -> Any:
    r = paper_engine_oku(kullanici)
    if r is None:
        return None
    return r[0] + r[1]


def baslangic_kasa_oku() -> Any:
    try:
        p = ROOT / "users" / "olasilik_motor_state.json"
        if p.is_file():
            d = json.loads(p.read_text(encoding="utf-8"))
            v = d.get("baslangic_kasa")
            if v is not None:
                return float(v)
    except Exception:
        pass
    return None


def baslangic_kasa_kaydet(kasa: Any = None) -> Any:
    """İlk açılışta bir kez baslangic_kasa yazar; varsa değiştirmez."""
    try:
        p = ROOT / "users" / "olasilik_motor_state.json"
        if not p.is_file():
            return None
        d = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(d, dict):
            return None
        if "baslangic_kasa" in d and d.get("baslangic_kasa") is not None:
            return float(d["baslangic_kasa"])
        if kasa is None:
            kasa = _config_initial_capital()
        kasa = float(kasa)
        d["baslangic_kasa"] = kasa
        d["baslangic_tarih"] = time.time()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
        return kasa
    except Exception:
        return None


def baslangic_var_mi() -> bool:
    return baslangic_kasa_oku() is not None


def kapali_islem_sayisi() -> int:
    """Kapalı işlem sayısı — ledger (SAT satırları) tek kaynak."""
    try:
        from ui import equity_egrisi as _eq
        return len(_eq.sat_islemleri())
    except Exception:
        pass
    return 0


def portfoy_getirisi(baslangic: Any = None, guncel: Any = None,
                    kullanici: Any = None) -> Any:
    if guncel is None:
        guncel = paper_portfoy_degeri(kullanici)
    if baslangic is None:
        baslangic = baslangic_kasa_oku()
    if baslangic is None or guncel is None:
        return None
    if _nh is not None:
        return _nh.net_pct(baslangic, guncel)
    try:
        b = float(baslangic); g = float(guncel)
    except (TypeError, ValueError):
        return None
    if b == 0:
        return None
    return (g - b) / b * 100.0

__all__ = ["net_pct", "net_pct_cum", "hesap_turu", "veri_yasi_sn", "bayat_mi",
           "baslangic_kasa_oku", "baslangic_kasa_kaydet", "baslangic_var_mi",
           "kapali_islem_sayisi", "portfoy_getirisi", "paper_engine_oku",
           "paper_portfoy_degeri"]


# Takma adlar (net_hesabi ile uyum)
def net_yuzde(baslangic=None, guncel=None):
    if _nh is not None:
        return _nh.net_yuzde(baslangic, guncel)
    return None

def pnl_pct(baslangic=None, guncel=None):
    return net_yuzde(baslangic, guncel)

def getiri_pct(baslangic=None, guncel=None):
    return net_yuzde(baslangic, guncel)

def net_getiri(baslangic=None, guncel=None):
    return net_yuzde(baslangic, guncel)

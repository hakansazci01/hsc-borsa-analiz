"""B.1 — Güvenlik öz denetimi (salt okunur, sır değeri okunmaz/yazılmaz)."""
from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config.yaml"
KILL = ROOT / "users" / "KILL_SWITCH"
AKTIF = ROOT / "users" / "aktif_parametreler.json"
MASTER_KEY = ROOT / "keys" / "admin_master.key"
SIR_TARA = ROOT / "scripts" / "sir_tara.py"


def _yaml(yol: Path) -> dict[str, Any]:
    try:
        import yaml

        d = yaml.safe_load(yol.read_text(encoding="utf-8")) or {}
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _sir_tarama() -> list[dict[str, Any]]:
    try:
        spec = importlib.util.spec_from_file_location("_hsc_sir_tara", SIR_TARA)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)  # type: ignore[union-attr]
        return list(mod.tara(ROOT))
    except Exception:
        return [{"dosya": "?", "satir": 0, "tur": "tarama_hatasi"}]


def _bulgu(ad: str, durum: str, mesaj: str) -> dict[str, Any]:
    return {"ad": ad, "durum": durum, "mesaj": mesaj}


def denetle(yol: Path | str | None = None,
            siralama_fn: Callable[[], list[dict[str, Any]]] | None = None,
            master_key: Path | str | None = None,
            kill: Path | str | None = None,
            aktif: Path | str | None = None) -> dict[str, Any]:
    kok = Path(yol) if yol is not None else ROOT
    cfg_yolu = kok / "config.yaml" if yol is not None else CONFIG
    veri = _yaml(cfg_yolu)
    out: list[dict[str, Any]] = []

    guvenlik = veri.get("guvenlik") or veri.get("security") or {}
    if not isinstance(guvenlik, dict):
        guvenlik = {}
    aro = guvenlik.get("allow_real_orders", veri.get("allow_real_orders"))
    if aro is False:
        out.append(_bulgu("allow_real_orders", "ok", "false — gerçek emir kapalı"))
    elif aro is True:
        out.append(_bulgu("allow_real_orders", "hata", "true — gerçek emir açık!"))
    else:
        out.append(_bulgu("allow_real_orders", "hata", "okunamadı — fail-closed"))

    ma = veri.get("mobile_actions") if isinstance(veri.get("mobile_actions"), dict) else {}
    if ma:
        acik = [k for k in ("enabled", "order_approval", "kill_switch") if ma.get(k) is True]
        out.append(_bulgu("mobile_actions", "uyari" if acik else "ok",
                          f"açık: {', '.join(acik)}" if acik else "hepsi kapalı"))
    else:
        out.append(_bulgu("mobile_actions", "ok", "bölüm yok — varsayılan kapalı"))

    kilit = Path(kill) if kill is not None else (kok / "users" / "KILL_SWITCH" if yol is not None else KILL)
    out.append(_bulgu("KILL_SWITCH", "ok" if not kilit.exists() else "dikkat",
                      "yok" if not kilit.exists() else "dosya var — acil durdurma etkin olabilir"))
    akt = Path(aktif) if aktif is not None else (kok / "users" / "aktif_parametreler.json" if yol is not None else AKTIF)
    out.append(_bulgu("aktif_parametreler", "ok" if not akt.exists() else "dikkat",
                      "yok" if not akt.exists() else "dosya var — canlı parametre yayını kontrol edin"))

    anahtar = Path(master_key) if master_key is not None else (kok / "keys" / "admin_master.key" if yol is not None else MASTER_KEY)
    if anahtar.exists():
        out.append(_bulgu("admin_master.key", "uyari" if "OneDrive" in str(anahtar) else "ok",
                          "yerinde; OneDrive klasöründe (bulut senkronu riski)" if "OneDrive" in str(anahtar) else "yerinde"))
    else:
        out.append(_bulgu("admin_master.key", "dikkat", "yok — kasa açılamaz"))

    if siralama_fn is None:
        bulgular = _sir_tarama() if yol is None else []
    else:
        bulgular = list(siralama_fn() or [])
    out.append(_bulgu("duz_metin_sir_taramasi", "hata" if bulgular else "ok",
                      f"{len(bulgular)} bulgu" if bulgular else "bulgu yok"))
    kritik = [b for b in out if b["durum"] == "hata"]
    return {"ok": not kritik, "bulgular": out, "sir_bulgulari": bulgular[:50],
            "kritik_sayisi": len(kritik), "live_allowed": False}

"""Takılma uyarısı: koruma sürücüsü turu ilerlemiyorsa açık uyarı.

- Kaynak: ``users/koruma_surucusu.json`` (``tur`` + ``at`` epoch).
- Eşik: 120 sn (``ESIK_SN``); yaş bundan büyükse uyarı.
- Dosya yok/bozuksa FAIL-CLOSED: uyarı var.
- Her kontrol ``users/takilma_kalp.jsonl`` dosyasına kalp atışı satırı yazabilir
  (sır yok: yalnız tur/yaş/uyarı).
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
KORUMA = ROOT / "users" / "koruma_surucusu.json"
KALP = ROOT / "users" / "takilma_kalp.jsonl"
CONFIG = ROOT / "config.yaml"
ESIK_SN = 120.0


def esik_oku(config_path: Path | str | None = None) -> float:
    """config.yaml ``guards.koruma_takilma_esik_sn``; yok/bozuksa 120 sn."""
    try:
        import yaml

        p = Path(config_path) if config_path is not None else CONFIG
        veri = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        ham = ((veri.get("guards") or {}).get("koruma_takilma_esik_sn")
               if isinstance(veri, dict) else None)
        x = float(ham)
        return x if math.isfinite(x) and x > 0 else ESIK_SN
    except Exception:
        return ESIK_SN


def _kalp(sonuc: dict[str, Any], yol: Path, an: float) -> None:
    try:
        yol.parent.mkdir(parents=True, exist_ok=True)
        with yol.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"ts": an,
                                 "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                 "tur": sonuc.get("tur"),
                                 "yas_sn": sonuc.get("yas_sn"),
                                 "uyari": bool(sonuc.get("uyari"))},
                                ensure_ascii=False) + "\n")
    except OSError:
        pass


def durum(koruma: Path | str | None = None, esik_sn: float | None = None,
          simdi: float | None = None, kalp_yaz: bool = False,
          kalp: Path | str | None = None, bildir: bool = False) -> dict[str, Any]:
    """{'uyari','mesaj','tur','yas_sn','esik_sn'} döndür.

    ``esik_sn`` verilmezse config'ten okunur (varsayılan 120 sn).
    """
    yol = Path(koruma) if koruma is not None else KORUMA
    esik = esik_oku() if esik_sn is None else float(esik_sn)
    an = time.time() if simdi is None else float(simdi)
    veri: dict[str, Any] = {}
    try:
        ham = json.loads(yol.read_text(encoding="utf-8"))
        if isinstance(ham, dict):
            veri = ham
    except (OSError, ValueError):
        veri = {}
    tur = int(veri.get("tur") or 0)
    yas: float | None = None
    try:
        at = float(veri.get("at") or 0)
        if at > 0:
            yas = max(0.0, an - at)
    except (TypeError, ValueError):
        yas = None

    if not veri:
        uyari, mesaj = True, ("Koruma sürücüsü durumu yok/okunamıyor — "
                              "OCO yoklaması çalışmıyor olabilir.")
    elif yas is None:
        uyari, mesaj = True, "Koruma turu zamanı okunamadı — takılma olabilir."
    elif yas > esik:
        uyari, mesaj = True, (f"Koruma sürücüsü {yas:.0f} sn ilerlemedi "
                              f"(eşik {esik:.0f} sn) — takılma olabilir.")
    else:
        uyari, mesaj = False, ""
    sonuc = {"uyari": uyari, "mesaj": mesaj, "tur": tur,
             "yas_sn": None if yas is None else round(yas, 1),
             "esik_sn": esik}
    if uyari and bildir:
        try:
            from ui import bildirimler

            kayit = bildirimler.ekle(
                "koruma_surucusu", mesaj, onem="kritik",
                anahtar="koruma_heartbeat", simdi=an,
            )
            sonuc["bildirim_id"] = kayit.get("id")
            sonuc["bildirim_sayi"] = kayit.get("sayi")
        except Exception:
            # Bildirim kanalı yazamazsa alarm yine döner (sessiz yutma yok).
            sonuc["bildirim_hata"] = True
    if kalp_yaz:
        _kalp(sonuc, Path(kalp) if kalp is not None else KALP, an)
    return sonuc


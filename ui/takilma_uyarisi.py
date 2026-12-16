"""Takılma uyarısı: koruma sürücüsü turu ilerlemiyorsa açık uyarı.

- Kaynak: ``users/koruma_surucusu.json`` (``tur`` + ``at`` epoch).
- Eşik: 120 sn (``ESIK_SN``); yaş bundan büyükse uyarı.
- Dosya yok/bozuksa FAIL-CLOSED: uyarı var.
- Her kontrol ``users/takilma_kalp.jsonl`` dosyasına kalp atışı satırı yazabilir
  (sır yok: yalnız tur/yaş/uyarı).
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
KORUMA = ROOT / "users" / "koruma_surucusu.json"
KALP = ROOT / "users" / "takilma_kalp.jsonl"
ESIK_SN = 120.0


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


def durum(koruma: Path | str | None = None, esik_sn: float = ESIK_SN,
          simdi: float | None = None, kalp_yaz: bool = False,
          kalp: Path | str | None = None) -> dict[str, Any]:
    """{'uyari','mesaj','tur','yas_sn','esik_sn'} döndür."""
    yol = Path(koruma) if koruma is not None else KORUMA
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
    elif yas > float(esik_sn):
        uyari, mesaj = True, (f"Koruma sürücüsü {yas:.0f} sn ilerlemedi "
                              f"(eşik {float(esik_sn):.0f} sn) — takılma olabilir.")
    else:
        uyari, mesaj = False, ""
    sonuc = {"uyari": uyari, "mesaj": mesaj, "tur": tur,
             "yas_sn": None if yas is None else round(yas, 1),
             "esik_sn": float(esik_sn)}
    if kalp_yaz:
        _kalp(sonuc, Path(kalp) if kalp is not None else KALP, an)
    return sonuc

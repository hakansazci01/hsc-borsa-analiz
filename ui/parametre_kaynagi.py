"""P0-24 — AKTİF PARAMETRE KAYNAĞI (optimizasyon → canlı karar).

Sorun: `ui/auto_optimize.py:100` `params.save()` dosyaya yazıyordu
(`users/trading_params.json`), canlı karar ise `ui/market_regime.py:41,49`
`params.get()` üzerinden okuyordu — arada sürüm, koşum kimliği, imza ve
**kapı** yoktu. Bu modül tek kaynağı kurar:

    users/aktif_parametreler.json

İçerik: `surum`, `uretildi`, `kosum_id`, `kaynak`, `degerler` (genel + sembol
bazında), `dogrulama` (kapı kriterleri), `imza` (sha256). Parola/anahtar YOK.

Kurallar:
* Yalnız **kapıyı geçen** çıktı yayınlanır: işlem sayısı, DSR, PBO ve OOS
  eşikleri `ui/order_gate.EDGE_THRESHOLDS` ile AYNI (uydurma eşik yok).
* Kaynak yoksa/bozuksa/imza tutmuyorsa okuma **fail-closed**: eski sabit
  değere sessizce dönülmez, `ParametreKaynagiYok` atılır ve log yazılır.
* Her yayın ve geri alma `ui/audit_log`a yazılır (`PARAMETRE_SURUMU`,
  `PARAMETRE_GERI_ALINDI`).
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import time
from pathlib import Path
from typing import Any

from ui import params as _params

_log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent
DOSYA = ROOT / "users" / "aktif_parametreler.json"
SURUM = 1
MAKS_SURUM = 20                 # dönen geçmiş: dosya sınırsız büyümez
#: Canlı kararın okuduğu parametreler (tek liste).
ALANLAR: tuple[str, ...] = ("atr_mult", "grid_step_pct")
KOD_KAYNAK_YOK = "kaynak_yok"
KOD_BOZUK = "kaynak_bozuk"
KOD_IMZA = "imza_gecersiz"
KOD_KAPI = "kapi_gecmedi"
KOD_SINIR = "sinir_disi"


class ParametreKaynagiYok(RuntimeError):
    """Aktif parametre kaynağı güvenilir değil — karar DURUR (fail-closed)."""

    def __init__(self, kod: str, mesaj: str = ""):
        super().__init__(f"{kod}: {mesaj}".strip())
        self.kod = kod
        self.mesaj = mesaj


def _simdi(simdi: float | None = None) -> float:
    if simdi is None:
        return time.time()
    deger = float(simdi)
    if not math.isfinite(deger):
        raise ValueError("simdi gecersiz")
    return deger


def _imza(veri: dict[str, Any]) -> str:
    """Kaydın imzası: `imza` alanı hariç kanonik JSON'un sha256'sı."""
    govde = {k: v for k, v in veri.items() if k != "imza"}
    metin = json.dumps(govde, ensure_ascii=False, sort_keys=True,
                       separators=(",", ":"))
    return hashlib.sha256(metin.encode("utf-8")).hexdigest()


def _oku_ham() -> tuple[dict[str, Any] | None, str]:
    """(veri, kod). Dosya yok → (None, kaynak_yok); bozuk → (None, bozuk)."""
    try:
        if not DOSYA.exists():
            return None, KOD_KAYNAK_YOK
        veri = json.loads(DOSYA.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None, KOD_BOZUK
    if not isinstance(veri, dict) or int(veri.get("surum", 0) or 0) != SURUM:
        return None, KOD_BOZUK
    if not isinstance(veri.get("surumler"), list) or not veri["surumler"]:
        return None, KOD_BOZUK
    aktif = veri["surumler"][-1]
    if not isinstance(aktif, dict) or aktif.get("imza") != _imza(aktif):
        return None, KOD_IMZA
    return veri, "gecerli"


def _yaz(veri: dict[str, Any]) -> bool:
    try:
        DOSYA.parent.mkdir(parents=True, exist_ok=True)
        veri["surumler"] = list(veri["surumler"])[-MAKS_SURUM:]
        gecici = DOSYA.with_suffix(".tmp")
        gecici.write_text(json.dumps(veri, ensure_ascii=False, indent=2),
                          encoding="utf-8")
        os.replace(gecici, DOSYA)
        return True
    except OSError:
        return False


def _denetim(olay: str, kayit: dict[str, Any]) -> None:
    """Sürüm değişimi denetimi — değer/adet yazılmaz, yalnız kimlik."""
    _log.warning("PARAMETRE %s: surum=%s kosum=%s kaynak=%s", olay,
                 kayit.get("no"), kayit.get("kosum_id"), kayit.get("kaynak"))
    try:
        from ui import audit_log

        audit_log.append("system", olay, {
            "decision": "PARAMETER_SOURCE", "gate": olay.lower(),
            "code": olay.lower(), "reason": str(kayit.get("kaynak") or ""),
            "source": "ui.parametre_kaynagi", "symbol": "",
            "idempotency_key": f"param:{olay}:{kayit.get('no')}:{kayit.get('imza')}",
        })
    except Exception:
        return


# ------------------------------------------------------------------ kapı
def kapi(dogrulama: Any) -> dict[str, Any]:
    """P0-9/P0-10 eşikleriyle doğrulama kapısı (DSR/PBO/OOS/işlem sayısı)."""
    from ui import order_gate

    esikler = order_gate.EDGE_THRESHOLDS
    veri = dogrulama if isinstance(dogrulama, dict) else {}
    kriterler: list[dict[str, Any]] = []

    def ekle(ad: str, gecti: bool, deger: Any, esik: Any) -> None:
        kriterler.append({"ad": ad, "gecti": bool(gecti), "deger": deger,
                          "esik": esik})

    def sayi(ad: str) -> float | None:
        try:
            x = float(veri.get(ad))
        except (TypeError, ValueError):
            return None
        return x if math.isfinite(x) else None

    trades = sayi("islem_sayisi")
    ekle("islem sayısı", trades is not None and trades >= esikler["min_trades"],
         trades, esikler["min_trades"])
    dsr = sayi("dsr")
    ekle("DSR", dsr is not None and dsr >= esikler["dsr_min"], dsr,
         esikler["dsr_min"])
    pbo = sayi("pbo")
    ekle("PBO", pbo is not None and pbo < esikler["pbo_max"], pbo,
         esikler["pbo_max"])
    oos = sayi("oos_expectancy")
    ekle("OOS", oos is not None and oos > esikler["oos_expectancy_min"], oos,
         esikler["oos_expectancy_min"])
    ekle("eğitim/doğrulama", bool(veri.get("egitim_dogrulama_ayri")) is True,
         veri.get("egitim_dogrulama_ayri"), True)
    return {"gecti": all(k["gecti"] for k in kriterler), "kriterler": kriterler}


# --------------------------------------------------------------- yayınlama
def yayinla(degerler: Any, *, kosum_id: Any, dogrulama: Any,
            kaynak: str = "optimizasyon", simdi: float | None = None,
            semboller: Any = None) -> dict[str, Any]:
    """Kapıyı geçen parametreleri AKTİF sürüm yap."""
    if not isinstance(degerler, dict) or not degerler:
        return {"ok": False, "reason_code": "degerler_yok", "kriterler": []}
    temiz: dict[str, float] = {}
    for ad, deger in degerler.items():
        try:
            sayi = float(deger)
        except (TypeError, ValueError):
            return {"ok": False, "reason_code": KOD_SINIR,
                    "mesaj": f"{ad} sayısal değil", "kriterler": []}
        if not math.isfinite(sayi):
            return {"ok": False, "reason_code": KOD_SINIR,
                    "mesaj": f"{ad} sonlu değil", "kriterler": []}
        if ad in _params.BOUNDS:
            lo, hi = _params.BOUNDS[ad]
            if not lo <= sayi <= hi:
                return {"ok": False, "reason_code": KOD_SINIR,
                        "mesaj": f"{ad} sınır dışı: {sayi} ∉ [{lo}, {hi}]",
                        "kriterler": []}
        temiz[ad] = sayi
    kontrol = kapi(dogrulama)
    if not kontrol["gecti"]:
        _log.warning("PARAMETRE YAYIN REDDEDİLDİ: kapı geçmedi (kosum=%s)",
                     kosum_id)
        return {"ok": False, "reason_code": KOD_KAPI,
                "mesaj": "Doğrulama kapısı geçmedi (DSR/PBO/OOS/işlem sayısı)",
                "kriterler": kontrol["kriterler"]}

    veri, kod = _oku_ham()
    if veri is None:
        veri = {"surum": SURUM, "surumler": []}
        if kod == KOD_IMZA:
            _log.warning("PARAMETRE KAYNAĞI imza tutmadı; yeni geçmiş başlatıldı")
    no = int((veri["surumler"][-1].get("no", 0) if veri["surumler"] else 0)) + 1
    kayit = {
        "no": no, "uretildi": round(_simdi(simdi), 3),
        "kosum_id": str(kosum_id or "")[:64], "kaynak": str(kaynak)[:40],
        "degerler": {"genel": temiz,
                     "semboller": dict(semboller or {})},
        "dogrulama": dict(dogrulama or {}),
    }
    kayit["imza"] = _imza(kayit)
    veri["surumler"].append(kayit)
    if not _yaz(veri):
        return {"ok": False, "reason_code": "yazilamadi", "kriterler": kontrol["kriterler"]}
    _denetim("PARAMETRE_SURUMU", kayit)
    return {"ok": True, "reason_code": "yayinlandi", "surum": no,
            "imza": kayit["imza"], "kriterler": kontrol["kriterler"]}


# ------------------------------------------------------------------ okuma
def oku() -> dict[str, Any]:
    """Aktif sürümü oku. `ok=False` → canlı karar DURUR."""
    veri, kod = _oku_ham()
    if veri is None:
        return {"ok": False, "reason_code": kod, "surum": 0,
                "degerler": {}, "kriterler": []}
    aktif = veri["surumler"][-1]
    return {"ok": True, "reason_code": "gecerli",
            "surum": int(aktif.get("no", 0) or 0),
            "uretildi": aktif.get("uretildi"), "kosum_id": aktif.get("kosum_id"),
            "kaynak": aktif.get("kaynak"),
            "degerler": dict((aktif.get("degerler") or {}).get("genel") or {}),
            "semboller": dict((aktif.get("degerler") or {}).get("semboller") or {}),
            "dogrulama": dict(aktif.get("dogrulama") or {}),
            "imza": aktif.get("imza"),
            "surum_sayisi": len(veri["surumler"])}


def deger(ad: str, sembol: str | None = None) -> float:
    """Canlı kararın tek okuma noktası. Kaynak yoksa/bozuksa İSTİSNA atar."""
    durum = oku()
    if not durum["ok"]:
        _log.warning("PARAMETRE KAYNAĞI YOK: %s (%s) — karar durduruldu",
                     durum["reason_code"], ad)
        raise ParametreKaynagiYok(durum["reason_code"],
                                  "aktif parametre sürümü yok/bozuk")
    degerler = dict(durum["degerler"])
    if sembol:
        degerler.update(durum["semboller"].get(str(sembol).upper()) or {})
    if ad not in degerler:
        raise ParametreKaynagiYok("alan_yok", f"{ad} aktif sürümde yok")
    try:
        return float(degerler[ad])
    except (TypeError, ValueError) as exc:
        raise ParametreKaynagiYok("alan_bozuk", ad) from exc


def geri_al(*, simdi: float | None = None) -> dict[str, Any]:
    """Önceki sürüme tek çağrıda dön (aktif sürümü at)."""
    veri, kod = _oku_ham()
    if veri is None:
        return {"ok": False, "reason_code": kod}
    if len(veri["surumler"]) < 2:
        return {"ok": False, "reason_code": "geri_alinacak_surum_yok",
                "surum": int(veri["surumler"][-1].get("no", 0) or 0)}
    atilan = veri["surumler"].pop()
    if not _yaz(veri):
        return {"ok": False, "reason_code": "yazilamadi"}
    _denetim("PARAMETRE_GERI_ALINDI", atilan)
    aktif = veri["surumler"][-1]
    return {"ok": True, "reason_code": "geri_alindi",
            "atilan_surum": int(atilan.get("no", 0) or 0),
            "surum": int(aktif.get("no", 0) or 0),
            "degerler": dict((aktif.get("degerler") or {}).get("genel") or {}),
            "geri_alindi": round(_simdi(simdi), 3)}


def status() -> dict[str, Any]:
    """Panel görünümü: aktif sürüm, üretim zamanı, semboller, kapı durumu."""
    durum = oku()
    if not durum["ok"]:
        return {"ok": False, "reason_code": durum["reason_code"],
                "aktif_surum": 0, "kapi_gecti": False, "semboller": [],
                "verdict": "NO-GO", "live_allowed": False}
    kontrol = kapi(durum.get("dogrulama"))
    return {"ok": True, "aktif_surum": durum["surum"],
            "uretildi": durum.get("uretildi"),
            "kosum_id": durum.get("kosum_id"), "kaynak": durum.get("kaynak"),
            "semboller": sorted(durum["semboller"]),
            "parametreler": sorted(durum["degerler"]),
            "kapi_gecti": bool(kontrol["gecti"]),
            "kriterler": kontrol["kriterler"],
            "surum_sayisi": durum["surum_sayisi"],
            "verdict": "NO-GO", "live_allowed": False}

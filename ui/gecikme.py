"""P0-22 — EMİR / API GECİKME ÖLÇÜMÜ.

Ölçülen uçlar (kanıt):

* ``ui/binance_tr_bot.py:163`` `_request` — Binance TR'nin GERÇEK HTTP noktası
  (emir, iptal, bakiye, mum, sorgu hepsi buradan geçer).
* ``borsa_bot/exchanges/binance_tr.py:180`` `_request` — adaptörün doğrudan
  okuma istekleri (klines/account).
* ``ui/order_gateway.py:834`` `send_payload` — emir yolunun TAMAMI
  (guard + niyet defteri + ağ). Bybit emri de bu sarmaldan geçer; bybit.py
  dosyasına dokunulmadı.
* ``backend/app/core/price_crosscheck.py:15`` — FastAPI istemci okuması.

Kayıt: `users/gecikme.jsonl` (dönen tampon, en fazla ``MAKS_KAYIT`` satır).
İçinde yalnız uç adı, süre (ms), sonuç ve zaman damgası vardır — parola,
anahtar, adet/fiyat YOK.

Saat enjekte edilebilir: ``olc(..., saat=)`` süre ölçer, ``kaydet(..., simdi=)``
zaman damgası yazar. Testlerde gerçek bekleme yapılmaz.
"""

from __future__ import annotations

import functools
import json
import logging
import math
import os
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterator

_log = logging.getLogger(__name__)

#: Kalıcı kayıt dosyası (sır değil). Testler sandbox'a yönlendirir.
DOSYA = Path(__file__).resolve().parent.parent / "users" / "gecikme.jsonl"
SURUM = 1
#: Dönen tampon sınırı: dosya bu satır sayısını aşmaz.
MAKS_KAYIT = 200

ESIK_ANAHTARI = "latency_slow_ms"
VARSAYILAN_ESIK_MS = 1500.0
SONUCLAR: tuple[str, ...] = ("basarili", "hata", "zaman_asimi")
_ZAMAN_ASIMI_ISARET = ("timed out", "timeout", "zaman aşımı", "zaman asimi",
                       "etimedout", "read timed out")


def _simdi(simdi: float | None = None) -> float:
    """Zaman damgası (sn) — testler enjekte eder."""
    if simdi is None:
        return time.time()
    deger = float(simdi)
    if not math.isfinite(deger):
        raise ValueError("simdi gecersiz")
    return deger


# --------------------------------------------------------------- eşik (config)
def esik_ayari(cfg: Any = None) -> dict[str, Any]:
    """`latency_slow_ms` ayarı. Yok → 1500 ms; geçersiz → varsayılan + işaret."""
    try:
        if cfg is None:
            from borsa_bot.config import Config

            cfg = Config()
        ham = cfg.get(ESIK_ANAHTARI)
    except Exception as exc:
        return {"ok": False, "deger": VARSAYILAN_ESIK_MS,
                "kaynak": f"config_okunamadi:{type(exc).__name__}"}
    if ham is None:
        return {"ok": True, "deger": VARSAYILAN_ESIK_MS, "kaynak": "varsayilan"}
    try:
        deger = float(ham)
    except (TypeError, ValueError):
        return {"ok": False, "deger": VARSAYILAN_ESIK_MS,
                "kaynak": f"gecersiz:{ham!r}"}
    if not math.isfinite(deger) or deger <= 0:
        return {"ok": False, "deger": VARSAYILAN_ESIK_MS,
                "kaynak": f"gecersiz:{ham!r}"}
    return {"ok": True, "deger": deger, "kaynak": "config"}


def esik_ms(cfg: Any = None) -> float:
    """Etkin yavaş-çağrı eşiği (ms)."""
    return float(esik_ayari(cfg)["deger"])


# --------------------------------------------------------------- durum dosyası
def _satirlar() -> list[str]:
    try:
        if not DOSYA.exists():
            return []
        return [s for s in DOSYA.read_text(encoding="utf-8").splitlines() if s.strip()]
    except OSError:
        return []


def _ekle(kayit: dict[str, Any]) -> bool:
    """Dönen tampona ekle: eski satırlar atılır, dosya sınırlı kalır."""
    try:
        DOSYA.parent.mkdir(parents=True, exist_ok=True)
        satirlar = _satirlar()
        satirlar.append(json.dumps(kayit, ensure_ascii=False))
        satirlar = satirlar[-MAKS_KAYIT:]
        gecici = DOSYA.with_suffix(".tmp")
        gecici.write_text("\n".join(satirlar) + "\n", encoding="utf-8")
        os.replace(gecici, DOSYA)
        return True
    except OSError:
        return False


def _uyari(kayit: dict[str, Any]) -> None:
    """Eşik aşımı: log + append-only denetim (P0-19 üslubu, değer içermez)."""
    _log.warning("YAVAŞ ÇAĞRI: %s %.0f ms > eşik", kayit["uc"], kayit["ms"])
    try:
        from ui import audit_log

        if not Path(str(audit_log.AUDIT_FILE)).is_absolute():
            return
        audit_log.append("system", "LATENCY_SLOW", {
            "decision": "LATENCY_GUARD", "gate": "latency_slow",
            "code": "latency_slow", "reason": kayit["uc"],
            "source": "ui.gecikme", "symbol": "",
            "idempotency_key": f"gecikme:{kayit['uc']}:{int(kayit['at'] * 1000)}",
        })
    except Exception:
        return


def kaydet(uc: str, sure_ms: float, sonuc: str = "basarili", *,
           simdi: float | None = None, esik: float | None = None) -> dict[str, Any]:
    """Tek ölçüm kaydı yaz. Süre ÇAĞIRANDAN gelir (gerçek saat farkı)."""
    an = _simdi(simdi)
    try:
        ms = float(sure_ms)
    except (TypeError, ValueError):
        ms = 0.0
    if not math.isfinite(ms) or ms < 0:
        ms = 0.0
    tur = str(sonuc) if sonuc in SONUCLAR else "hata"
    kayit = {"surum": SURUM, "at": round(an, 3), "uc": str(uc or "")[:80],
             "ms": round(ms, 3), "sonuc": tur}
    _ekle(kayit)
    if ms > (esik_ms() if esik is None else float(esik)):
        _uyari(kayit)
    return kayit


def kayitlar(limit: int | None = None) -> list[dict[str, Any]]:
    """Dosyadaki kayıtlar (eskiden yeniye); bozuk satır atlanır."""
    out: list[dict[str, Any]] = []
    for satir in _satirlar():
        try:
            kayit = json.loads(satir)
        except ValueError:
            continue
        if isinstance(kayit, dict) and "ms" in kayit and "uc" in kayit:
            out.append(kayit)
    return out[-limit:] if limit else out


# ---------------------------------------------------------------- istatistik
def _yuzdelik(degerler: list[float], p: float) -> float:
    """Nearest-rank yüzdelik (p=0.95). Boş liste → 0.0."""
    if not degerler:
        return 0.0
    sirali = sorted(degerler)
    indeks = max(0, math.ceil(p * len(sirali)) - 1)
    return float(sirali[min(indeks, len(sirali) - 1)])


def ozet(limit: int | None = None) -> dict[str, Any]:
    """Uç başına sayı/ortalama/p95/max + en yavaş uç (p95'e göre)."""
    gruplar: dict[str, list[dict[str, Any]]] = {}
    for kayit in kayitlar(limit):
        gruplar.setdefault(str(kayit.get("uc") or ""), []).append(kayit)
    uclar: dict[str, dict[str, Any]] = {}
    for uc, satirlar in gruplar.items():
        sureler = [float(k.get("ms", 0.0) or 0.0) for k in satirlar]
        uclar[uc] = {
            "adet": len(satirlar),
            "ortalama_ms": round(sum(sureler) / len(sureler), 3) if sureler else 0.0,
            "p95_ms": round(_yuzdelik(sureler, 0.95), 3),
            "en_yavas_ms": round(max(sureler), 3) if sureler else 0.0,
            "hata": sum(1 for k in satirlar if k.get("sonuc") == "hata"),
            "zaman_asimi": sum(1 for k in satirlar if k.get("sonuc") == "zaman_asimi"),
        }
    en_yavas = max(uclar, key=lambda u: (uclar[u]["p95_ms"], uclar[u]["en_yavas_ms"]),
                   default="")
    return {"uclar": uclar, "en_yavas_uc": en_yavas,
            "toplam_kayit": sum(u["adet"] for u in uclar.values())}


def status() -> dict[str, Any]:
    """Panel görünümü: eşik, uç özeti, son kayıtlar. Sır/değer içermez."""
    tum = kayitlar()
    return {"esik_ms": esik_ms(), "esik_ayari": esik_ayari(),
            "kayit_sayisi": len(tum), "maks_kayit": MAKS_KAYIT,
            "ozet": ozet(), "son": [
                {"uc": k.get("uc"), "ms": k.get("ms"), "sonuc": k.get("sonuc"),
                 "at": k.get("at")} for k in tum[-5:]],
            "verdict": "NO-GO", "live_allowed": False}


# ------------------------------------------------------------------- ölçüm
class Olcum:
    """Tek çağrının ölçümü — `olc` bağlamı döndürür."""

    def __init__(self, uc: str, baslangic: float) -> None:
        self.uc = uc
        self.baslangic = baslangic
        self.sonuc = "basarili"

    def hata(self, tur: str = "hata") -> None:
        self.sonuc = tur if tur in SONUCLAR else "hata"


def _zaman_asimi_mi(exc: BaseException) -> bool:
    if isinstance(exc, (TimeoutError, socket_timeout())):
        return True
    metin = f"{type(exc).__name__} {exc}".lower()
    return any(isaret in metin for isaret in _ZAMAN_ASIMI_ISARET)


def socket_timeout() -> type[BaseException]:
    """`socket.timeout` (3.12'de `TimeoutError` alias'ı) — import maliyeti yok."""
    import socket

    return socket.timeout


@contextmanager
def olc(uc: str, *, saat: Callable[[], float] | None = None,
        simdi: float | None = None) -> Iterator[Olcum]:
    """Bloğun süresini ölç ve kaydet. İstisna → hata/zaman aşımı."""
    saat_fn = saat or time.perf_counter
    olcum = Olcum(uc, float(saat_fn()))
    try:
        yield olcum
    except BaseException as exc:      # noqa: BLE001 — kaydı her durumda yaz
        sure = (float(saat_fn()) - olcum.baslangic) * 1000.0
        kaydet(uc, sure, "zaman_asimi" if _zaman_asimi_mi(exc) else "hata",
               simdi=simdi)
        raise
    else:
        sure = (float(saat_fn()) - olcum.baslangic) * 1000.0
        kaydet(uc, sure, olcum.sonuc, simdi=simdi)


def olc_cagri(uc: str, fn: Callable[..., Any], *args: Any,
              saat: Callable[[], float] | None = None,
              simdi: float | None = None, **kwargs: Any) -> Any:
    """Fonksiyonu ölçerek çağır (istisna yukarı gider, kayıt yine yazılır)."""
    with olc(uc, saat=saat, simdi=simdi):
        return fn(*args, **kwargs)


def ikili_sonuc(sonuc: Any) -> str:
    """`(ok, veri)` çifti → sonuç türü (metinde zaman aşımı işareti aranır)."""
    if isinstance(sonuc, tuple) and sonuc:
        ok = bool(sonuc[0])
        veri = sonuc[1] if len(sonuc) > 1 else None
    else:
        ok, veri = bool(sonuc), sonuc
    if ok:
        return "basarili"
    metin = str(veri).lower()
    return "zaman_asimi" if any(i in metin for i in _ZAMAN_ASIMI_ISARET) else "hata"


def olculu(ad: str, *, saat: Callable[[], float] | None = None,
           uc_fn: Callable[[tuple[Any, ...], dict[str, Any]], str] | None = None,
           sonuc_fn: Callable[[Any], str] | None = None):
    """Dekoratör: `ad:path` uç adıyla süre ölçer (dönüş değeri değişmez)."""

    def sar(fn: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(fn)
        def ic(*args: Any, **kwargs: Any) -> Any:
            uc = uc_fn(args, kwargs) if uc_fn else f"{ad}:{_ilk_yol(args, kwargs)}"
            with olc(uc, saat=saat) as olcum:
                sonuc = fn(*args, **kwargs)
                if sonuc_fn is not None:
                    tur = sonuc_fn(sonuc)
                    if tur != "basarili":
                        olcum.hata(tur)
                return sonuc

        return ic

    return sar


def _ilk_yol(args: tuple[Any, ...], kwargs: dict[str, Any]) -> str:
    """İlk '/' ile başlayan metin = uç yolu (yoksa '?')."""
    for deger in list(kwargs.values()) + list(args):
        if isinstance(deger, str) and deger.startswith("/"):
            return deger[:60]
    return "?"

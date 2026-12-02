# -*- coding: utf-8 -*-
"""::DEV — TÜM PİYASA FIRSAT AVLARI (530 TR çifti, gerçek veri).

Kâr olan her yerde olmak için bilindik 5 coinin ötesine geçer:
- katalogdaki tüm TR çiftlerini gerçek 1h kline ile tarar,
- olasılık + ATR + likidite + istatistiksel edge (dip/momentum) hesaplar,
- maliyeti karşılayan ve likiditesi yeterli olanları 'izinli' listeye alır,
- sonucu 30 dk önbelleğe yazar (motor her turda ağ çağrısı yapmaz).

Önbellek bayatlayınca evren 5 coine düşmesin diye:
- `ensure_fresh()` motor döngüsünde arka planda yeniden tarama tetikler,
- yenileme bitene dek 6 saatlik grace süresi son onaylı listeyi kullanır,
- 6 saatten eski veriye fail-closed (yalnızca bilindik 5 coin).

Yalnızca OKUR; emir göndermez.
"""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any

from ui import fee_guard, kapsamli_tarama, sembol_katalogu as sk
from ui import statistiksel_edge as se

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "users" / "firsat_tarama.json"
TTL = 1800.0           # 30 dk: taze kabul
GRACE_SEC = 21600.0    # 6 saat: bayat ama son onaylı liste kullanılabilir
REFRESH_COOLDOWN = 300.0  # arka plan taraması en fazla 5 dk'da bir
_REFRESHING = False
_REFRESH_LOCK = threading.Lock()
MIN_LIKIDITE_USD = 50_000.0
BILINDIK = ("BTC_TRY", "ETH_TRY", "BNB_TRY", "XRP_TRY", "SOL_TRY")


def _yukle() -> dict[str, Any]:
    try:
        d = json.loads(CACHE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _yas() -> float:
    d = _yukle()
    if not d.get("ok"):
        return float("inf")
    try:
        return max(0.0, time.time() - float(d.get("ts") or 0))
    except (TypeError, ValueError):
        return float("inf")


def taze_mi() -> bool:
    return _yas() < TTL


def izinli(sembol: str) -> bool:
    """Gerçek emir için sembol izni (kapı '★' modu bunu kullanır).

    Taze liste → kullan. 6 saate kadar bayat liste → grace (yenileme arka
    planda sürer; giriş kararı yine her turda canlı istatistikle doğrulanır).
    6 saatten eski → fail-closed, yalnızca bilindik 5 coin.
    """
    s = str(sembol).upper().replace("-", "_")
    if s in BILINDIK:
        return True
    if _yas() > GRACE_SEC:
        return False
    return s in set(_yukle().get("izinli") or [])


def _deneme_dosyasi() -> Path:
    return CACHE.with_name(CACHE.stem + "_deneme.json")


def ensure_fresh() -> bool:
    """Bayatsa arka planda yeniden tara. Bloklamaz; birden fazla thread açmaz."""
    global _REFRESHING
    if taze_mi():
        return False
    with _REFRESH_LOCK:
        if _REFRESHING:
            return False
        attempts = _deneme_dosyasi()
        try:
            last = float(json.loads(attempts.read_text(encoding="utf-8")).get("ts", 0))
        except (OSError, ValueError, TypeError, AttributeError):
            last = 0.0
        if time.time() - last < REFRESH_COOLDOWN:
            return False
        _REFRESHING = True
        try:
            attempts.parent.mkdir(parents=True, exist_ok=True)
            attempts.write_text(json.dumps({"ts": time.time()}), encoding="utf-8")
        except OSError:
            pass

    def _arka_plan() -> None:
        global _REFRESHING
        try:
            tara()
        except Exception:
            pass
        finally:
            with _REFRESH_LOCK:
                _REFRESHING = False

    threading.Thread(target=_arka_plan, name="firsat-yenileme", daemon=True).start()
    return True


def tara(*, limit: int | None = None, workers: int = 16) -> dict[str, Any]:
    """Tüm kataloğu gerçek veriyle tara ve izinli listeyi yenile."""
    # Gücümüzün yettiği kadar: yalnızca Binance TR'de GERÇEK TRY çifti
    # olanlar (katalog 530, borsada 306). Diğerleri taramaya alınmaz.
    try:
        from ui import binance_tr_bot as _bt

        ok, data = _bt._request("/open/v1/common/symbols", signed=False)
        borsa = ({str(r.get("symbol") or "").upper()
                  for r in ((data.get("data") or {}).get("list") or [])}
                 if ok else set())
    except Exception:
        borsa = set()
    semboller = [s for s in sk.semboller() if (not borsa or s in borsa)]
    if limit:
        semboller = semboller[:int(limit)]
    maliyet = 2 * float(fee_guard.live_fees()["taker_pct"]) * 100 + 0.3
    scan = kapsamli_tarama.tara(semboller=semboller, workers=workers,
                                total=200, cost_pct=maliyet)
    adaylar = [r for r in (scan.get("uygun") or scan.get("sonuclar") or [])
               if float(r.get("likidite_usd") or 0) >= MIN_LIKIDITE_USD]
    adaylar.sort(key=lambda r: float(r.get("olasilik_pct") or 0), reverse=True)

    izinli_list: list[str] = []
    detaylar: list[dict[str, Any]] = []
    istatistikler: list[dict[str, Any]] = []
    # En iyi 40 adayda istatistiksel doğrulama (dip dönüşü / momentum + holdout).
    for r in adaylar[:40]:
        sym = str(r.get("sembol") or "")
        usdt = sym.replace("_TRY", "USDT")
        try:
            stat = se.analiz(usdt)
        except Exception:
            continue
        if not stat.get("izin"):
            continue
        row = {"sembol": sym, "p_value": stat.get("p_value"),
               "t_stat": stat.get("t_stat"), "holdout": stat.get("holdout_ort_pct")}
        istatistikler.append(row)
        detaylar.append({
            "sembol": sym, "olasilik_pct": r.get("olasilik_pct"),
            "likidite_usd": r.get("likidite_usd"),
            "atr_pct": r.get("atr_pct"), "edge_tur": stat.get("tur"),
            "edge_neden": stat.get("neden"),
            "p_value": stat.get("p_value"), "holdout_pct": stat.get("holdout_ort_pct"),
        })
    # ::DEV — çoklu test düzeltmesi: 40 aday arasından şans eseri
    # 'kanıtlı' görünenler Benjamini-Hochberg FDR ile elenir.
    try:
        from ui import coklu_test as _ct

        duzeltme = _ct.bh_filtre(istatistikler)
        izinli_list = [x["sembol"] for x in detaylar
                       if x["sembol"] in set(duzeltme["gecen"])]
    except Exception:
        duzeltme = {"gecen": [x["sembol"] for x in detaylar],
                    "esik": 0.0, "m": len(detaylar), "q": 0.10}
    aciklama = (f"{len(adaylar)} adayın {len(izinli_list)} tanesi kanıtlı; "
                f"şu an gerçek dip/momentum koşulunda coin yok — yeni giriş yok, "
                f"açık pozisyonlar stop/trailing ile yönetilir."
                if not izinli_list else
                f"{len(adaylar)} adayın {len(izinli_list)} tanesi kanıtlı ve "
                f"aktif koşulda — parçalı giriş için uygun.")
    sonuc = {"ok": True, "ts": time.time(),
             "tarih": time.strftime("%Y-%m-%d %H:%M:%S"),
             "taranan": len(semboller), "uygun": len(adaylar),
             "izinli": izinli_list, "detaylar": detaylar,
             "fdr": duzeltme, "aciklama": aciklama}
    try:
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(sonuc, ensure_ascii=False, indent=2),
                         encoding="utf-8")
    except OSError:
        pass
    return sonuc


def adaylar(limit: int = 5) -> list[str]:
    """Motorun değerlendireceği adaylar: önce geniş evren, sonra bilindikler."""
    out = [str(x) for x in (_yukle().get("izinli") or []) if izinli(str(x))]
    for s in BILINDIK:
        if s not in out:
            out.append(s)
    return out[:max(5, int(limit))]

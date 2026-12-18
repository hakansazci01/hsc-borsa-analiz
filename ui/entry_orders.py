"""P0-71 — GİRİŞ EMİRLERİ TEK KAPI (market / limit post-only).

config.yaml ``risk``:
  entry_order_type: market|limit   (config varsayılanı: limit; eksik/geçersizde fail-safe: market)
  entry_limit_timeout_sec: sayı    (limit dolmazsa bekleme süresi; x<=0 → 30)
  entry_limit_fallback: cancel|market (varsayılan/fail-safe: cancel)

- market: bugünkü davranış — ``_order(symbol, side, qty)`` (tip 2 MARKET).
- limit: ``price_limit`` = maker fiyatı (1 tick alt/üst), ``post_only=True``
  (tip 7 POST_ONLY). Süre aşımında emir iptal edilir; ``fallback=market``
  seçiliyse iptal sonrası market emriyle çevrilir. Dolmazsa işlem yok.
- Dönen sözlüğe ``execution`` = "maker"|"taker" ve ``entry_order_type`` eklenir.
"""
from __future__ import annotations

import json
import math
import os
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.yaml"
#: Bekleyen limit girişlerin kalıcı durumu (sır değil) ve denetim izi.
TAKIP_FILE = ROOT / "users" / "limit_giris_takip.json"
DENETIM_FILE = ROOT / "users" / "limit_giris_denetim.jsonl"

ENTRY_TYPES = ("market", "limit")
FALLBACKS = ("cancel", "market")
DEFAULT_TIMEOUT_SEC = 30.0
POLL_SEC = 0.5


def ayarlar(settings: dict[str, Any] | None = None,
            config_path: Path | str | None = None) -> dict[str, Any]:
    """Config'ten giriş emri ayarlarını oku. Eksik/geçersiz → güvenli varsayılan."""
    risk: dict[str, Any] = {}
    if isinstance(settings, dict):
        src = settings.get("risk") if isinstance(settings.get("risk"), dict) else settings
        if isinstance(src, dict):
            risk = src
    else:
        try:
            import yaml
            p = Path(config_path) if config_path is not None else CONFIG_PATH
            data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
            if isinstance(data, dict) and isinstance(data.get("risk"), dict):
                risk = data["risk"]
        except Exception:
            risk = {}
    tip_raw = risk.get("entry_order_type", "market")
    tip = str(tip_raw).strip().lower() if tip_raw is not None else "market"
    if tip not in ENTRY_TYPES:
        tip = "market"
    fb_raw = risk.get("entry_limit_fallback", "cancel")
    fb = str(fb_raw).strip().lower() if fb_raw is not None else "cancel"
    if fb not in FALLBACKS:
        fb = "cancel"
    try:
        tmo = float(risk.get("entry_limit_timeout_sec", DEFAULT_TIMEOUT_SEC))
        if not math.isfinite(tmo) or tmo <= 0:
            tmo = DEFAULT_TIMEOUT_SEC
    except (TypeError, ValueError):
        tmo = DEFAULT_TIMEOUT_SEC
    return {"entry_order_type": tip, "entry_limit_timeout_sec": tmo,
            "entry_limit_fallback": fb}


def _body(res: Any) -> dict[str, Any]:
    if not isinstance(res, dict):
        return {}
    d = res.get("data")
    if isinstance(d, dict):
        inner = d.get("data")
        if isinstance(inner, dict):
            return inner
        return d
    return {}


def _filled_qty(res: Any) -> tuple[float, float | None]:
    b = _body(res)
    try:
        q = float(b.get("executedQty") or b.get("filled_qty") or 0)
    except (TypeError, ValueError):
        q = 0.0
    try:
        px = float(b.get("executedPrice") or b.get("avgPrice") or 0)
    except (TypeError, ValueError):
        px = 0.0
    return q, (px if px > 0 else None)


def _fill_known(res: Any) -> bool:
    """Borsa yanıtında dolum miktarı alanı VAR mı (0 dahil)? """
    b = _body(res)
    return b.get("executedQty") is not None or b.get("filled_qty") is not None


def dolan_miktar(res: Any, istenen: float) -> float:
    """P0-72 — gerçekten dolan miktar.

    Sıra: ``filled_qty`` → borsa yanıtı ``executedQty`` → ``istenen``.
    Alan VAR ve 0 ise 0 döner (pozisyon açılmaz); alan hiç yoksa eski
    davranış korunur (istenen). Negatif/bozuk değer fail-closed: 0.
    """
    if not isinstance(res, dict):
        return float(istenen)
    ham = res.get("filled_qty")
    if ham is None:
        ham = _body(res).get("executedQty")
    if ham is None or ham == "":
        return float(istenen)
    try:
        return max(0.0, float(ham))
    except (TypeError, ValueError):
        return 0.0


def _with_fill(res: Any, **extra: Any) -> dict[str, Any]:
    """Yanıta execution alanlarını ekle; dolum alanı varsa filled_qty'yi taşı."""
    out: dict[str, Any] = {**(res or {}), **extra}
    if _fill_known(res):
        fq, fpx = _filled_qty(res)
        out["filled_qty"] = fq
        if fpx is not None:
            out["executed_price"] = fpx
    return out


def _order_id(res: Any) -> Any:
    b = _body(res)
    return b.get("orderId") or b.get("id")


def _limit_fiyat(symbol: str, side: int, ref: float) -> float:
    from ui import maker_emir
    try:
        return float(maker_emir.fiyat(symbol, "BUY" if int(side) == 0 else "SELL", ref))
    except Exception:
        return 0.0


def _durum(order_id: Any) -> tuple[float, float | None, str]:
    from ui import tr_scalper as t
    try:
        q = t.order_status(order_id)
    except Exception:
        return 0.0, None, ""
    fq, px = _filled_qty(q)
    return fq, px, str(_body(q).get("status") or "")


def giris_emri(symbol: str, side: int, qty: float, *,
               ref_price: float | None = None,
               price_limit: float | None = None,
               post_only: bool = False,
               settings: dict[str, Any] | None = None,
               config_path: Path | str | None = None,
               now_fn: Callable[[], float] = time.time,
               sleep_fn: Callable[[float], None] = time.sleep,
               order_fn: Callable[..., dict[str, Any]] | None = None,
               status_fn: Callable[[Any], dict[str, Any]] | None = None,
               cancel_fn: Callable[[Any], dict[str, Any]] | None = None,
               price_fn: Callable[[str], float] | None = None,
               capraz_fiyat_fn: Callable[[str], float | None] | None = None,
               esik_pct: float | None = None,
               bekle: bool = True,
               on_sonuc: Callable[[dict[str, Any]], None] | None = None,
               arka_plan: bool = True) -> dict[str, Any]:
    """Giriş emri gönder. Tüm market/limit girişleri buradan geçer.

    ``bekle=False`` limit emrinde DÖNMEZ: emir ``LimitGiris`` takibine alınır,
    durum periyodik yoklanır (``arka_plan=True`` ise arka plan iş parçacığı),
    kısmi dolumda dolan miktar kaydedilir ve kalan iptal edilir.
    """
    from ui import tr_scalper as t
    if order_fn is None:
        order_fn = t._order
    if status_fn is None:
        status_fn = t.order_status
    if cancel_fn is None:
        cancel_fn = t.cancel_order
    if price_fn is None:
        price_fn = t.price
    cfg = ayarlar(settings, config_path)

    # A.5 — fiyat kaynağı çapraz doğrulama: eşik üstünde GİRİŞ YOK + uyarı.
    if capraz_fiyat_fn is not None:
        from ui import price_crosscheck as _pc
        _ref0 = float(ref_price or 0) or float(price_fn(symbol) or 0)
        try:
            _ikinci = capraz_fiyat_fn(symbol)
        except Exception:
            _ikinci = None
        _cap = _pc.giris_kapisi(symbol, primary=_ref0 or None,
                                secondary=_ikinci, esik_pct=esik_pct,
                                config_path=config_path)
        if not _cap["giris_ok"]:
            return {"ok": False, "reason": _cap["uyari"], "uyari": _cap["uyari"],
                    "capraz": _cap, "order_sent": False,
                    "execution": "none", "entry_order_type": "none"}

    # Çağıran açıkça limit fiyatı verdiyse (CRASH_BID vb.) davranış korunur.
    if price_limit is not None:
        res = order_fn(symbol, side, qty, price_limit=price_limit, post_only=bool(post_only))
        ex = "maker" if post_only else "taker"
        return _with_fill(res, execution=ex, entry_order_type="limit")

    if cfg["entry_order_type"] != "limit":
        res = order_fn(symbol, side, qty, price_limit=None, post_only=False)
        # P0-72: market yanıtındaki executedQty (gerçek dolum) kaybolmasın.
        return _with_fill(res, execution="taker", entry_order_type="market")

    # LIMIT (post-only = maker)
    ref = float(ref_price or 0) or float(price_fn(symbol) or 0)
    if ref <= 0:
        return {"ok": False, "reason": "limit giriş: referans fiyat yok",
                "execution": "maker", "entry_order_type": "limit"}
    lim = _limit_fiyat(symbol, side, ref)
    if lim <= 0:
        lim = float(ref)
    res = order_fn(symbol, side, qty, price_limit=lim, post_only=True)
    if not (res or {}).get("ok"):
        return {**(res or {}), "execution": "maker", "entry_order_type": "limit",
                "price_limit": lim}

    oid = _order_id(res)
    fq, fpx = _filled_qty(res)
    if fq > 0:
        return {**res, "ok": True, "filled_qty": fq, "executed_price": fpx or lim,
                "execution": "maker", "entry_order_type": "limit", "price_limit": lim}

    timeout = cfg["entry_limit_timeout_sec"]
    if not bekle:
        # P0-71/P0-72 açığı: burada SLEEP YOK. Emir takibe alınır; dolum/iptal
        # arka planda (veya takipler_yokla) işlenir.
        takip = LimitGiris(
            symbol, side, qty, oid, lim,
            fallback=cfg["entry_limit_fallback"], timeout_sec=timeout,
            status_fn=status_fn, cancel_fn=cancel_fn, market_fn=order_fn,
            now_fn=now_fn, on_sonuc=on_sonuc, fiyat_fn=price_fn)
        takip_kaydet(takip)
        if arka_plan:
            arka_plan_baslat()
        return {"ok": True, "pending": True, "order_id": oid, "filled_qty": 0.0,
                "execution": "maker", "entry_order_type": "limit",
                "price_limit": lim, "takip": takip.alanlar()}
    deadline = now_fn() + timeout
    filled = 0.0
    fill_px: float | None = None
    last_res: dict[str, Any] = res
    while oid and now_fn() < deadline:
        sleep_fn(POLL_SEC)
        q = status_fn(oid)
        fq, fpx = _filled_qty(q)
        if fq > 0:
            filled, fill_px, last_res = fq, fpx or lim, q
            break
        st = str(_body(q).get("status") or "").upper()
        if st in ("CANCELED", "CANCELLED", "3", "REJECTED", "EXPIRED", "6"):
            break
    if filled > 0:
        # P0-72: kısmi dolumda kalan emir açık kalmasın; iptal edilemezse yaz.
        kalan = round(float(qty) - float(filled), 8)
        iptal: dict[str, Any] = {"ok": False}
        if kalan > 0 and oid:
            try:
                iptal = cancel_fn(oid) or {}
            except Exception:
                iptal = {"ok": False}
        out = {"ok": True, "data": last_res.get("data", last_res), "order_id": oid,
               "filled_qty": filled, "executed_price": fill_px or lim,
               "execution": "maker", "entry_order_type": "limit", "price_limit": lim}
        if kalan > 0:
            out["remaining_qty"] = kalan
            out["remainder_cancelled"] = bool(iptal.get("ok"))
            if not iptal.get("ok"):
                out["uyari"] = "kalan miktar iptal edilemedi"
        return out

    # Süre aşımı (veya pasif iptal): fallback
    fb = cfg["entry_limit_fallback"]
    c = cancel_fn(oid) if oid else {"ok": False}
    if fb == "market":
        if oid and not (c or {}).get("ok"):
            # İptal doğrulanamadı → çift dolum riski; market'e çevirme (fail-safe).
            return {"ok": False, "reason": "limit_dolmadi_iptal_basarisiz",
                    "order_id": oid, "cancelled": False, "filled_qty": 0,
                    "execution": "maker", "entry_order_type": "limit",
                    "price_limit": lim}
        mres = order_fn(symbol, side, qty, price_limit=None, post_only=False)
        mfq, mfpx = _filled_qty(mres)
        return {**(mres or {}), "execution": "taker", "entry_order_type": "limit",
                "fallback": "market", "converted_from": oid, "price_limit": lim,
                "filled_qty": mfq}
    return {"ok": False, "reason": "limit_dolmadi_iptal",
            "order_id": oid, "cancelled": bool((c or {}).get("ok")),
            "filled_qty": 0, "execution": "maker", "entry_order_type": "limit",
            "price_limit": lim}

# ------------------------------------------------------------------ P0-71/72 takip
#: Terminal durumlar; bunlardan sonra yoklama durur.
TERMINAL = ("doldu", "kismi_iptal", "iptal", "market_fallback", "hata")


def _takip_oku() -> dict[str, Any]:
    try:
        veri = json.loads(TAKIP_FILE.read_text(encoding="utf-8"))
        return veri if isinstance(veri, dict) else {}
    except (OSError, ValueError):
        return {}


def _atomik_json(path: Path, veri: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(veri, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _takip_yaz(oid: Any, alanlar: dict[str, Any]) -> None:
    veri = _takip_oku()
    veri[str(oid)] = alanlar
    _atomik_json(TAKIP_FILE, veri)


def _takip_sil(oid: Any) -> None:
    veri = _takip_oku()
    if veri.pop(str(oid), None) is not None:
        _atomik_json(TAKIP_FILE, veri)


def _denetim(olay: dict[str, Any]) -> None:
    """Denetim izi (sır yok): dar izinle, hata akışı durdurmaz."""
    try:
        DENETIM_FILE.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(str(DENETIM_FILE), os.O_CREAT | os.O_APPEND | os.O_WRONLY,
                     0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"ts": time.time(),
                                 "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                 **olay}, ensure_ascii=False,
                                sort_keys=True) + "\n")
    except OSError:
        pass


class LimitGiris:
    """Bekleyen limit girişin durum makinesi (uyku YOK, tek ``poll`` = tek yoklama).

    Durumlar: ``acik`` → ``doldu`` | ``kismi_iptal`` | ``iptal`` |
    ``market_fallback`` | ``hata``. Kısmi dolumda kalan miktar iptal edilir.
    """

    def __init__(self, sembol: str, yon: int, qty: float, oid: Any,
                 lim: float, *, fallback: str = "cancel",
                 timeout_sec: float = DEFAULT_TIMEOUT_SEC,
                 status_fn: Callable[[Any], dict[str, Any]],
                 cancel_fn: Callable[[Any], dict[str, Any]],
                 market_fn: Callable[..., dict[str, Any]],
                 now_fn: Callable[[], float] = time.time,
                 on_sonuc: Callable[[dict[str, Any]], None] | None = None,
                 fiyat_fn: Callable[[str], float] | None = None,
                 state: dict[str, Any] | None = None) -> None:
        s = state or {}
        self.sembol = str(sembol)
        self.yon = int(yon)
        self.qty = float(qty)
        self.oid = oid
        self.lim = float(lim)
        self.fallback = fallback if fallback in FALLBACKS else "cancel"
        self.timeout_sec = float(timeout_sec)
        self.status_fn = status_fn
        self.cancel_fn = cancel_fn
        self.market_fn = market_fn
        self.now_fn = now_fn
        self.on_sonuc = on_sonuc
        self.fiyat_fn = fiyat_fn
        self.baslangic = float(s.get("baslangic") or now_fn())
        self.filled = float(s.get("filled") or 0.0)
        self.durum = str(s.get("durum") or "acik")
        self.iptal_denendi = bool(s.get("iptal_denendi"))
        self.sonuc: dict[str, Any] | None = s.get("sonuc") or None
        self.denetim: list[dict[str, Any]] = list(s.get("denetim") or [])

    def bitis_mi(self) -> bool:
        return self.durum in TERMINAL

    def alanlar(self) -> dict[str, Any]:
        return {"sembol": self.sembol, "yon": self.yon, "qty": self.qty,
                "order_id": self.oid, "limit": self.lim,
                "fallback": self.fallback, "timeout_sec": self.timeout_sec,
                "baslangic": self.baslangic, "filled": self.filled,
                "kalan": round(max(0.0, self.qty - self.filled), 12),
                "durum": self.durum, "iptal_denendi": self.iptal_denendi,
                "sonuc": self.sonuc, "denetim": self.denetim[-10:],
                "at": time.strftime("%Y-%m-%dT%H:%M:%S")}

    def _kaydet(self) -> None:
        try:
            _takip_yaz(self.oid, self.alanlar())
        except Exception:
            pass

    def _iz(self, olay: str, **ek: Any) -> None:
        row = {"order_id": self.oid, "sembol": self.sembol, "olay": olay, **ek}
        self.denetim.append(row)
        _denetim(row)

    def _iptal(self) -> dict[str, Any]:
        if self.iptal_denendi:
            return {"ok": False, "reason": "daha_once_denendi"}
        self.iptal_denendi = True
        try:
            return self.cancel_fn(self.oid) or {}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "reason": f"hata:{type(exc).__name__}"}

    def _bitir(self, durum: str, **ek: Any) -> dict[str, Any]:
        self.durum = durum
        kalan = round(max(0.0, self.qty - self.filled), 12)
        sonuc = {"ok": durum in ("doldu", "kismi_iptal", "market_fallback"),
                 "durum": durum, "order_id": self.oid, "sembol": self.sembol,
                 "filled_qty": self.filled, "requested_qty": self.qty,
                 "remaining_qty": kalan,
                 "execution": "maker", "entry_order_type": "limit",
                 "price_limit": self.lim, **ek}
        self.sonuc = sonuc
        self._iz(durum, filled=self.filled, kalan=kalan,
                 reason=str(ek.get("reason") or "")[:120])
        self._kaydet()
        if self.on_sonuc is not None:
            try:
                self.on_sonuc(sonuc)
            except Exception as exc:  # noqa: BLE001 - geri çağrı hatası yutulmaz, izlenir
                self._iz("callback_hata", hata=type(exc).__name__)
        return sonuc

    def poll(self) -> dict[str, Any]:
        """Tek yoklama (uyku yok). Terminal durumda aynı sonucu döndürür."""
        if self.bitis_mi():
            return self.sonuc or self.alanlar()
        try:
            q = self.status_fn(self.oid) or {}
        except Exception as exc:  # noqa: BLE001
            q = {"ok": False, "reason": f"hata:{type(exc).__name__}"}
        if not q.get("ok"):
            iptal = self._iptal()
            return self._bitir("hata", reason=str(q.get("reason") or
                                                  "durum_okunamadi")[:120],
                               iptal=iptal)
        govde = _body(q)
        durum_ham = str(govde.get("status") or "").upper()
        fq = dolan_miktar(q, 0.0)
        if durum_ham in ("FILLED", "2") and fq <= 0:
            # Dolu diyor ama dolum alanı yok → tanınmayan yanıt, fail-closed.
            iptal = self._iptal()
            return self._bitir("hata", reason="dolum_alani_yok", iptal=iptal)
        if fq > 0:
            self.filled = fq
            kalan = round(self.qty - fq, 12)
            if kalan > 0:
                iptal = self._iptal()
                return self._bitir("kismi_iptal", iptal=iptal)
            return self._bitir("doldu")
        if durum_ham in ("CANCELED", "CANCELLED", "REJECTED", "EXPIRED",
                         "3", "5", "6"):
            return self._bitir("iptal", reason=f"borsa:{durum_ham}")
        if self.now_fn() - self.baslangic >= self.timeout_sec:
            if self.fallback == "market":
                iptal = self._iptal()
                if not iptal.get("ok"):
                    return self._bitir("hata", reason="iptal_edilemedi_market_yok")
                try:
                    mr = self.market_fn(self.sembol, self.yon, self.qty) or {}
                except Exception as exc:  # noqa: BLE001
                    mr = {"ok": False, "reason": f"hata:{type(exc).__name__}"}
                self.filled = dolan_miktar(mr, 0.0)
                return self._bitir("market_fallback" if mr.get("ok") else "hata",
                                   market=mr, reason=str(mr.get("reason") or "")[:120])
            iptal = self._iptal()
            return self._bitir("iptal", reason="zaman_asimi", iptal=iptal)
        self.durum = "acik"
        self._kaydet()
        return self.alanlar()


#: Bu süreçteki canlı takipler (order_id → LimitGiris).
_TAKIPLER: dict[str, LimitGiris] = {}
_ARKA_PLAN: threading.Thread | None = None
_ARKA_DUR = threading.Event()


def takip_kaydet(t: LimitGiris) -> None:
    _TAKIPLER[str(t.oid)] = t


def takip_listesi() -> list[dict[str, Any]]:
    """Panel için: açık takipler + diskte kalanlar."""
    canli = {k: v.alanlar() for k, v in _TAKIPLER.items()}
    for k, v in _takip_oku().items():
        canli.setdefault(k, v)
    return sorted(canli.values(), key=lambda x: float(x.get("baslangic") or 0))


def takip_ozeti(simdi: float | None = None) -> list[dict[str, Any]]:
    """Panel/mobil için sade görünüm: miktar, kalan, yaş (sn), durum."""
    an = time.time() if simdi is None else float(simdi)
    out: list[dict[str, Any]] = []
    for s in takip_listesi():
        bas = float(s.get("baslangic") or an)
        out.append({"sembol": s.get("sembol"), "istenen": s.get("qty"),
                    "dolan": s.get("filled"), "kalan": s.get("kalan"),
                    "yas_sn": round(max(0.0, an - bas), 1),
                    "durum": s.get("durum"), "order_id": s.get("order_id")})
    return out


def takipler_yokla() -> list[dict[str, Any]]:
    """Tüm canlı takipleri bir kez yokla; bitenleri kayıttan düşür."""
    out: list[dict[str, Any]] = []
    for k, t in list(_TAKIPLER.items()):
        r = t.poll()
        out.append(r)
        if t.bitis_mi():
            _TAKIPLER.pop(k, None)
    return out


def takipler_yukle(*, status_fn: Callable[[Any], dict[str, Any]],
                   cancel_fn: Callable[[Any], dict[str, Any]],
                   market_fn: Callable[..., dict[str, Any]],
                   on_sonuc: Callable[[dict[str, Any]], None] | None = None,
                   now_fn: Callable[[], float] = time.time) -> int:
    """Diskte kalan yarım takipleri sürece geri yükle (yeniden başlatma)."""
    n = 0
    for oid, s in _takip_oku().items():
        if not isinstance(s, dict) or s.get("durum") in TERMINAL:
            continue
        t = LimitGiris(s.get("sembol") or "", int(s.get("yon") or 0),
                       float(s.get("qty") or 0), s.get("order_id") or oid,
                       float(s.get("limit") or 0),
                       fallback=str(s.get("fallback") or "cancel"),
                       timeout_sec=float(s.get("timeout_sec") or DEFAULT_TIMEOUT_SEC),
                       status_fn=status_fn, cancel_fn=cancel_fn,
                       market_fn=market_fn, now_fn=now_fn,
                       on_sonuc=on_sonuc, state=s)
        takip_kaydet(t)
        n += 1
    return n


def arka_plan_baslat(aralik: float = POLL_SEC) -> None:
    """Daemon yoklama döngüsü (tek örnek). Testler bunu çağırmaz."""
    global _ARKA_PLAN
    if _ARKA_PLAN is not None and _ARKA_PLAN.is_alive():
        return

    def _dongu() -> None:
        while not _ARKA_DUR.is_set():
            try:
                takipler_yokla()
            except Exception:  # noqa: BLE001 - döngü asla ölmez
                pass
            _ARKA_DUR.wait(float(aralik))

    _ARKA_PLAN = threading.Thread(target=_dongu, daemon=True,
                                 name="limit-giris-takip")
    _ARKA_PLAN.start()

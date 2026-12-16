"""P0-71 — GİRİŞ EMİRLERİ TEK KAPI (market / limit post-only).

config.yaml ``risk``:
  entry_order_type: market|limit   (varsayılan/fail-safe: market)
  entry_limit_timeout_sec: sayı    (limit dolmazsa bekleme süresi; x<=0 → 30)
  entry_limit_fallback: cancel|market (varsayılan/fail-safe: cancel)

- market: bugünkü davranış — ``_order(symbol, side, qty)`` (tip 2 MARKET).
- limit: ``price_limit`` = maker fiyatı (1 tick alt/üst), ``post_only=True``
  (tip 7 POST_ONLY). Süre aşımında emir iptal edilir; ``fallback=market``
  seçiliyse iptal sonrası market emriyle çevrilir. Dolmazsa işlem yok.
- Dönen sözlüğe ``execution`` = "maker"|"taker" ve ``entry_order_type`` eklenir.
"""
from __future__ import annotations

import math
import time
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.yaml"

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
               price_fn: Callable[[str], float] | None = None) -> dict[str, Any]:
    """Giriş emri gönder. Tüm market/limit girişleri buradan geçer."""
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

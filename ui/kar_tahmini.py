"""::DEV — GÜN SONU KÂR TAHMİNİ (gerçek defter + gerçek komisyon + olasılık).

Tahmin UYDURMAZ:
- gerçekleşen Kar/Zarar: users/kullanici_emirler.jsonl dolum kayıtları,
- açık pozisyon Kar/Zarar: gerçek pozisyonlar × canlı Binance TR fiyatı,
- beklenti: gerçek kapanmış işlemlerin maliyet sonrası ortalaması,
- maliyet: Binance TR canlı maker/taker oranları,
- kalan emir: kullanıcının otonom onay kotası.

Sonuç TAHMİNDİR, garanti değildir; güven aralığı ve örneklem büyüklüğü
birlikte gösterilir. Negatif çıkmaya zorlanmaz — veri ne diyorsa o yazılır.
"""
from __future__ import annotations

import contextlib
import json
import math
import time
from pathlib import Path
from typing import Any

import numpy as np

from ui import fee_guard, sembol_katalogu, tr_scalper
from ui import kullanici_emir as ke

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "users" / "kullanici_emirler.jsonl"


def _rows() -> list[dict[str, Any]]:
    try:
        return [json.loads(x) for x in
                LEDGER.read_text(encoding="utf-8").splitlines() if x.strip()]
    except (OSError, ValueError):
        return []


def _dolum(row: dict[str, Any]) -> dict[str, Any] | None:
    res = row.get("result") if isinstance(row.get("result"), dict) else {}
    if not res.get("ok"):
        return None
    data = res.get("data") if isinstance(res.get("data"), dict) else {}
    body = data.get("data") if isinstance(data.get("data"), dict) else {}
    px = float(body.get("executedPrice") or 0)
    qty = float(body.get("executedQty") or 0)
    side = str(row.get("side") or "")
    # Satış kayıtları bazen doğrudan net/entry/exit taşır (tr_scalper._record_sell).
    if side == "SELL" and px <= 0 and res.get("exit") not in (None, 0):
        px = float(res.get("exit") or 0)
        qty = float(row.get("qty") or 0)
    if side == "BUY" and px <= 0 and res.get("entry") not in (None, 0):
        px = float(res.get("entry") or 0)
        qty = float(row.get("qty") or 0)
    if px <= 0 or qty <= 0 or side not in ("BUY", "SELL"):
        return None
    return {"symbol": str(row.get("symbol") or ""), "side": side,
            "px": px, "qty": qty,
            "notional": px * qty,
            "ts": float(row.get("ts") or 0),
            "date": str(row.get("date") or ""),
            "user": str(row.get("user") or "")}


def canli_fiyat(symbol: str) -> float:
    px = 0.0
    with contextlib.suppress(Exception):
        px = float(tr_scalper.price(symbol) or 0)
    if px <= 0:
        with contextlib.suppress(Exception):
            px = float(sembol_katalogu.guncel_fiyat(symbol).get("fiyat") or 0)
    return px


def _islem_gecmisi() -> tuple[list[dict[str, Any]], dict[str, float]]:
    """Dolumlardan ortalama maliyetli gerçekleşen Kar/Zarar + açık ortalama maliyet."""
    ucret = float(fee_guard.live_fees()["taker_pct"])
    acik: dict[str, dict[str, float]] = {}
    kapali: list[dict[str, Any]] = []
    for row in _rows():
        if str(row.get("kind")) != "ORDER":
            continue
        d = _dolum(row)
        if d is None:
            continue
        sym, side = d["symbol"], d["side"]
        fee = d["notional"] * ucret
        if side == "BUY":
            p = acik.setdefault(sym, {"qty": 0.0, "cost": 0.0})
            p["qty"] += d["qty"]
            p["cost"] += d["notional"] + fee
        else:
            p = acik.get(sym)
            if not p or p["qty"] <= 0:
                continue
            sat_qty = min(d["qty"], p["qty"])
            avg = p["cost"] / p["qty"]
            maliyet = avg * sat_qty
            net = d["notional"] - fee - maliyet
            net_pct = (net / maliyet * 100.0) if maliyet > 0 else 0.0
            kapali.append({**d, "net_try": net, "net_pct": net_pct})
            p["qty"] -= sat_qty
            p["cost"] -= maliyet
            if p["qty"] <= 1e-12:
                acik.pop(sym, None)
    return kapali, {s: {"qty": v["qty"], "avg": (v["cost"] / v["qty"])}
                    for s, v in acik.items() if v["qty"] > 0}


_CACHE: dict[str, Any] = {"at": 0.0, "data": None}


def tahmin(user: str = "hakancabuk") -> dict[str, Any]:
    now = time.time()
    cached = _CACHE.get("data")
    if cached is not None and now - float(_CACHE.get("at", 0)) < 60.0:
        return cached
    bugun = time.strftime("%Y-%m-%d")
    kapali, acik_maliyet = _islem_gecmisi()
    bugun_kapali = [r for r in kapali if str(r["date"]).startswith(bugun)]
    gerceklesen = round(float(sum(r["net_try"] for r in bugun_kapali)), 2)

    # Açık pozisyonların gerçek anlık Kar/Zarar'si (gerçek kayıt + canlı fiyat)
    poz = ke.real_positions(user)
    acik_kz = 0.0
    detay: list[dict[str, Any]] = []
    for sym, p in poz.items():
        px = canli_fiyat(sym)
        if px <= 0:
            continue
        qty = float(p.get("qty") or 0)
        maliyet = acik_maliyet.get(sym, {}).get("avg", float(p.get("entry") or px))
        kz = (px - maliyet) * qty
        acik_kz += kz
        detay.append({"sembol": sym, "adet": round(qty, 6),
                      "giris": round(maliyet, 4), "suan": round(px, 4),
                      "kz_try": round(kz, 2)})

    nets = [float(r["net_pct"]) for r in kapali]
    n = len(nets)
    ort = float(np.mean(nets)) if n else 0.0
    # Projeksiyon merkezi MEDYAN kullanır: tek bir küçük-maliyetli satışın
    # ürettiği uç yüzde, ortalamayı şişirip sahte kâr projeksiyonu yapıyordu.
    medyan = float(np.median(nets)) if n else 0.0
    ss = float(np.std(nets, ddof=1)) if n > 1 else 0.0
    se = ss / math.sqrt(n) if n > 1 else 0.0
    kazanan = sum(1 for x in nets if x > 0)

    # Kalan otonom kotası ve günün kalan tur sayısı (5 dk/tur)
    st = ke.auto_status(user)
    kalan_emir = int(st.get("kalan_emir") or 0)
    kalan_try = float(st.get("kalan_try") or 0)
    simdi = time.localtime()
    kalan_saat = max(0.0, (24 - simdi.tm_hour - simdi.tm_min / 60.0))
    turlar = max(0, int(kalan_saat * 12))
    beklenen_emir = min(kalan_emir, turlar)
    emir_basi = (kalan_try / max(1, kalan_emir)) if kalan_emir else 0.0

    # Merkezi kapı kapalıyken (NO-GO) kota dosyası tek başına emir yetkisi
    # değildir (P0-12 tek yetki kararı): gün içi yeni emir projeksiyona GİRMEZ.
    kapi_acik = False
    try:
        from ui import order_gate as _og

        kapi_acik = bool(_og.canli_yetki(audit=False).get("acik"))
    except Exception:
        kapi_acik = False
    if not kapi_acik:
        beklenen_emir = 0

    # Projeksiyon: maliyet sonrası MEDYAN × kalan sermaye (kapı kapalıysa 0)
    merkez = medyan / 100.0 * emir_basi * beklenen_emir
    alt = (medyan - 1.96 * se) / 100.0 * emir_basi * beklenen_emir
    ust = (medyan + 1.96 * se) / 100.0 * emir_basi * beklenen_emir

    toplam = gerceklesen + acik_kz
    sonuc = {
        "ok": True, "tarih": bugun, "saat": time.strftime("%H:%M"),
        "user": user,
        "gerceklesen_try": gerceklesen,
        "acik_kz_try": round(acik_kz, 2),
        "toplam_try": round(toplam, 2),
        "bakiye_try": round(float(tr_scalper.available_try() or 0), 2),
        "islem_sayisi": n,
        "kazanma_orani": round(kazanan / n, 4) if n else 0.0,
        "ort_net_pct": round(ort, 4),
        "medyan_net_pct": round(medyan, 4),
        "kapi_acik": kapi_acik,
        "guven_alt": round(alt, 2),
        "guven_ust": round(ust, 2),
        "beklenen_emir": beklenen_emir,
        "emir_basi_try": round(emir_basi, 2),
        "tahmin_alt": round(toplam + alt, 2),
        "tahmin_merkez": round(toplam + merkez, 2),
        "tahmin_ust": round(toplam + ust, 2),
        "guven": "DÜŞÜK" if n < 30 else ("ORTA" if n < 100 else "YÜKSEK"),
        "aciklar": detay,
        "komisyon": fee_guard.live_fees(),
        "not": "Gerçek dolum kayıtlarından hesaplanan TAHMİNDİR; garanti değildir.",
    }
    _CACHE["at"] = now
    _CACHE["data"] = sonuc
    return sonuc

# -*- coding: utf-8 -*-
"""::DEV — GERÇEK VARLIKLAR / ALIM-SATIM DEFTERİ (Windows + Android tek kaynak).

Borsadaki gerçek bakiyeler, gerçek dolum kayıtları ve canlı fiyatları tek bir
şemada birleştirir:
- Ne aldık / ne sattık (zaman, adet, gerçek dolum fiyatı)
- Varlığın ALINMIŞ değeri (maliyet) ve ŞU ANKİ Türk Lirası değeri
- Gerçekleşen K/Z ve komisyon (canlı maker/taker oranlarıyla)
- Açık pozisyonun anlık K/Z'si

Yalnızca OKUR/hesaplar; emir göndermez. fail-closed: veri yoksa boş döner.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from ui import binance_tr_bot as _bt
from ui import fee_guard, kullanici_emir as _ke, sembol_katalogu as _kat

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "users" / "kullanici_emirler.jsonl"
KOMISYON_TURU = "taker"  # gerçek dolumlarımızın çoğu taker (ölçüldü)


def _fiyat(sembol: str) -> float:
    try:
        return float(_kat.guncel_fiyat(sembol).get("fiyat") or 0)
    except Exception:
        return 0.0


def _kayitlar() -> list[dict[str, Any]]:
    try:
        return [json.loads(x) for x in
                LEDGER.read_text(encoding="utf-8").splitlines() if x.strip()]
    except (OSError, ValueError):
        return []


def _dolum(row: dict[str, Any]) -> dict[str, Any] | None:
    if str(row.get("kind")) != "ORDER":
        return None
    res = row.get("result") if isinstance(row.get("result"), dict) else {}
    if not res.get("ok"):
        return None
    data = res.get("data") if isinstance(res.get("data"), dict) else {}
    body = data.get("data") if isinstance(data.get("data"), dict) else {}
    px = float(body.get("executedPrice") or 0)
    qty = float(body.get("executedQty") or 0)
    side = str(row.get("side") or "")
    if side == "SELL" and px <= 0 and res.get("exit") not in (None, 0):
        px, qty = float(res.get("exit") or 0), float(row.get("qty") or 0)
    if side == "BUY" and px <= 0 and res.get("entry") not in (None, 0):
        px, qty = float(res.get("entry") or 0), float(row.get("qty") or 0)
    if px <= 0 or qty <= 0 or side not in ("BUY", "SELL"):
        return None
    maker = bool(body.get("isMaker"))
    return {"symbol": str(row.get("symbol") or ""), "side": side,
            "px": px, "qty": qty, "notional": px * qty,
            "ts": float(row.get("ts") or 0),
            "saat": time.strftime("%d.%m %H:%M", time.localtime(float(row.get("ts") or 0))),
            "order_id": str(body.get("orderId") or "—"),
            "maker": maker,
            "user": str(row.get("user") or "")}


def snapshot() -> dict[str, Any]:
    """Windows Streamlit ve Android için aynı JSON şeması."""
    ucret = fee_guard.live_fees()
    taker = float(ucret["taker_pct"])
    maker = float(ucret["maker_pct"])

    islemler: list[dict[str, Any]] = []
    maliyet: dict[str, dict[str, float]] = {}
    gerceklesen = 0.0
    odenen_komisyon = 0.0
    for row in _kayitlar():
        d = _dolum(row)
        if d is None:
            continue
        f = d["notional"] * (maker if d["maker"] else taker)
        odenen_komisyon += f
        islemler.append({
            "saat": d["saat"], "sembol": d["symbol"],
            "islem": "AL" if d["side"] == "BUY" else "SAT",
            "adet": round(d["qty"], 8), "dolum_fiyati": round(d["px"], 4),
            "tutar_try": round(d["notional"], 2),
            "komisyon_try": round(f, 4),
            "komisyon_turu": "maker" if d["maker"] else "taker",
            "emir_no": d["order_id"],
            "net_try": round(-f if d["side"] == "BUY" else d["notional"] - f, 2),
        })
        p = maliyet.setdefault(d["symbol"], {"qty": 0.0, "cost": 0.0})
        if d["side"] == "BUY":
            p["qty"] += d["qty"]
            p["cost"] += d["notional"] + f
        else:
            if p["qty"] > 0:
                sat = min(d["qty"], p["qty"])
                avg = p["cost"] / p["qty"]
                maliyet_uzeri = avg * sat
                gerceklesen += d["notional"] - f - maliyet_uzeri
                p["qty"] -= sat
                p["cost"] -= maliyet_uzeri

    # Borsadaki GERÇEK bakiyeler → varlık kartları
    varliklar: list[dict[str, Any]] = []
    try:
        ok, acc = _bt._request("/open/v1/account/spot", signed=True)
        sql = ((acc.get("data") or {}).get("accountAssets") or []) if ok else []
        nakit = 0.0
        for b in sql:
            if str(b.get("asset")) == "TRY":
                nakit = float(b.get("free") or 0)
    except Exception:
        sql, nakit = [], 0.0
    for a in sql:
        asset = str(a.get("asset") or "")
        if asset in ("TRY", "BNB"):
            continue
        try:
            adet = float(a.get("free") or 0) + float(a.get("locked") or 0)
        except (TypeError, ValueError):
            continue
        if adet <= 0:
            continue  # borsa 383 varlık döndürür; önce bakiye filtresi (AĞ tasarrufu)
        sym = asset + "_TRY"
        suan = _fiyat(sym)
        if suan <= 0:
            continue
        bilgi = maliyet.get(sym, {})
        alis_degeri = bilgi.get("cost", 0.0)
        # Maliyet defterinde yoksa gerçek alış kaydından ortalama al.
        if alis_degeri <= 0 and sym in [x["sembol"] for x in islemler if x["islem"] == "AL"]:
            alis = [x for x in islemler if x["sembol"] == sym and x["islem"] == "AL"]
            aq = sum(x["adet"] for x in alis)
            alis_degeri = (sum(x["dolum_fiyati"] * x["adet"] for x in alis) / aq * adet) if aq else 0.0
        deger = adet * suan
        varliklar.append({
            "sembol": sym, "adet": round(adet, 8),
            "alis_degeri_try": round(alis_degeri, 2),
            "anlik_degeri_try": round(deger, 2),
            "birim_alis": round(alis_degeri / adet, 4) if adet else 0.0,
            "birim_suan": round(suan, 4),
            "kz_try": round(deger - alis_degeri, 2),
            "kz_yuzde": round((deger / alis_degeri - 1) * 100, 3) if alis_degeri else 0.0,
        })

    return {
        "ok": True, "zaman": time.strftime("%d.%m.%Y %H:%M:%S"),
        "varliklar": sorted(varliklar, key=lambda x: x["anlik_degeri_try"], reverse=True),
        "islemler": list(reversed(islemler))[:40],
        "ozet": {
            "nakit_try": round(nakit, 2),
            "varlik_degeri_try": round(sum(v["anlik_degeri_try"] for v in varliklar), 2),
            "alis_maliyeti_try": round(sum(v["alis_degeri_try"] for v in varliklar), 2),
            "acik_kz_try": round(sum(v["kz_try"] for v in varliklar), 2),
            "gerceklesen_kz_try": round(gerceklesen, 2),
            "odenen_komisyon_try": round(odenen_komisyon, 2),
            "maker": maker, "taker": taker,
            "komisyon_kaynagi": ucret.get("source", "—"),
        },
    }

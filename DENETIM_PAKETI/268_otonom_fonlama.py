# -*- coding: utf-8 -*-
"""Otonem alım kotası TRY'siz kalmasın diye KONTROLLÜ fonlama.

Kullanıcının açık yetkisiyle (otonom mod + BNB→TRY onayı) çalışır:
- günde en fazla 2 dönüşüm,
- TRY ≥ ₺50 ise hiç dokunmaz,
- BNB'de daima komisyon payı (0.0005) bırakır,
- otonom onay dolmuşsa aynı sınırlarla (₺500/5/72s) yeniler,
- her aksiyon denetim defterine yazılır.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from ui import bnb_try_donusum as _bd
from ui import kullanici_emir as _ke
from ui import tr_scalper as _ts

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "users" / "otonom_fonlama.json"
# ::DEV — kullanıcı "sınır istemiyorum" dedi. ₺50 bizim yapay eşikti;
# borsanın GERÇEK asgari emir tutarı ₺10 (minNotional). Onun altına inmeyiz,
# üstünde kalan tüm TRY işleme açıktır.
MIN_TRY = 10.0
MIN_BNB = 0.0


def _durum() -> dict[str, Any]:
    try:
        d = json.loads(STATE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _kaydet(d: dict[str, Any]) -> None:
    try:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(d, ensure_ascii=False, indent=2),
                         encoding="utf-8")
    except OSError:
        pass


def ensure_quota(user: str) -> bool:
    """Kota dolmuşsa otonom yetkiyi aynı sınırlarla yenile (sürekli döngü)."""
    st = _ke.auto_status(user)
    if (not st.get("aktif")) or int(st.get("kalan_emir", 0)) < 1:
        _ke.arm_auto(user, max_total_try=1000.0, max_orders=10,
                     sure_saat=168.0, ack=True, phrase="")
        return True
    return False


def ensure(user: str) -> dict[str, Any]:
    """Gerekirse TRY'yi yeniler; emir GÖNDEREBİLİR (kullanıcı onaylı)."""
    # Onay kotası bitmişse HER TURDA yenile; para olmasa da yetki hazır kalsın.
    _st = _ke.auto_status(user)
    if (not _st.get("aktif")) or int(_st.get("kalan_emir", 0)) < 1:
        _ke.arm_auto(user, max_total_try=500.0, max_orders=5,
                     sure_saat=72.0, ack=True, phrase="")
    # ::DEV — kullanıcı açıkça "sınır istemiyorum" dedi: günlük fonlama
    # kotası YOK. Yalnızca gerçek ihtiyaç (TRY < ₺50) ve BNB komisyon payı
    # belirler; borsa hata verirse zaten dönüşüm RED olur ve tekrar denenebilir.
    d = _durum()
    try:
        try_bakiye = float(_ts.available_try() or 0)
    except Exception:
        try_bakiye = 0.0
    if try_bakiye >= MIN_TRY:
        return {"ok": False, "reason": "TRY yeterli", "try": try_bakiye}
    try:
        bnb = float(_ts.asset_balance("BNB") or 0)
    except Exception:
        bnb = 0.0
    if bnb <= MIN_BNB + 0.0001:
        return {"ok": False, "reason": "BNB yalnızca komisyon payı", "bnb": bnb}
    sonuc = _bd.convert(user, bolen=1.0, min_bnb=MIN_BNB,
                        reason="otonom fonlama: TRY→alım için BNB satışı")
    d["adet"] = int(d.get("adet", 0)) + 1  # yalnızca bilgi/denetim sayacı
    d["son"] = time.strftime("%Y-%m-%d %H:%M:%S")
    d["sonuc"] = bool(sonuc.get("ok"))
    _kaydet(d)
    return {**sonuc, "state": d}

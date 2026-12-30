"""::DEV — KÂR ODAKLI ROTASYON (göreli edge).

Kullanıcın istediği döngü: al → yükselişte tut → düşüş olasılığında sat →
başka bir kâr odaklı coine geç. Burada "yeni para" ile "rotasyon" ayrılır:

- Yeni para: mutlak net edge kanıtı gerekir (net_edge).
- Rotasyon: satılan coin'den daha yüksek olasılıklı bir coine geçmek
  görece edge'dir; 10 işlem kanıtı beklenmez, ama komisyon farkı kadar
  olasılık artışı şarttır.

Ayrıca borsadaki gerçek varlıkları rotasyon takibine alır (BNB hariç),
böylece "aldığımız diğer varlıklar" da aynı mantıkla yönetilir.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from ui import binance_tr_bot as _bt
from ui import kullanici_emir as _ke
from ui import sembol_katalogu as _kat

ROOT = Path(__file__).resolve().parent.parent
KREDI = ROOT / "users" / "rotasyon_kredi.json"
GUNLUK = ROOT / "users" / "rotasyon_gunluk.json"
MAX_YAS = 7200.0       # 2 saat — eski kredi geçersiz
MIN_IYILESME = 0.01    # %1 olasılık artışı ≥ tur komisyonu (%0.4)
MAX_SWITCH_GUNLUK = 3  # belge §8.2 — günde en fazla 3 rotasyon (komisyon erimesi)
_LOG_KEY: tuple = ()   # aynı kredi için fırsatı TEK kez logla (gürültü/churn yok)


def record_sell(symbol: str, probability: float) -> None:
    d = {"symbol": str(symbol), "p": float(probability), "ts": time.time()}
    try:
        KREDI.parent.mkdir(parents=True, exist_ok=True)
        KREDI.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


def _kredi() -> dict[str, Any] | None:
    try:
        d = json.loads(KREDI.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def _gunluk() -> dict[str, Any]:
    try:
        d = json.loads(GUNLUK.read_text(encoding="utf-8"))
        if isinstance(d, dict) and d.get("gun") == time.strftime("%Y-%m-%d"):
            return d
    except (OSError, ValueError):
        pass
    return {"gun": time.strftime("%Y-%m-%d"), "n": 0}


def gunluk_switch_sayisi() -> int:
    try:
        return max(0, int(_gunluk().get("n", 0)))
    except (TypeError, ValueError):
        return 0


def switch_izinli() -> tuple[bool, str]:
    """Günlük rotasyon kotası var mı? (izin, gerekçe)."""
    n = gunluk_switch_sayisi()
    if n >= MAX_SWITCH_GUNLUK:
        return False, (f"günlük rotasyon limiti doldu ({n}/{MAX_SWITCH_GUNLUK}) "
                       "— komisyon kısır döngüsü engellendi")
    return True, ""


def record_switch() -> None:
    """Başarılı rotasyon alımından sonra günlük sayacı artır."""
    d = _gunluk()
    try:
        d["n"] = gunluk_switch_sayisi() + 1
        d["gun"] = time.strftime("%Y-%m-%d")
        GUNLUK.parent.mkdir(parents=True, exist_ok=True)
        GUNLUK.write_text(json.dumps(d), encoding="utf-8")
    except OSError:
        pass


def consume() -> None:
    global _LOG_KEY
    _LOG_KEY = ()
    KREDI.unlink(missing_ok=True)


def rotation_ok(candidate: str, probability: float) -> tuple[bool, str]:
    """Satış sonrası rotasyon hakkı var mı? (izin, gerekçe)."""
    izin, neden = switch_izinli()
    if not izin:
        return False, neden
    k = _kredi()
    if not k:
        return False, ""
    age = time.time() - float(k.get("ts", 0))
    if age > MAX_YAS:
        consume()
        return False, ""
    eski_p = float(k.get("p", 0))
    p = float(probability)
    if str(k.get("symbol")) == str(candidate):
        return False, f"{candidate} az önce satıldı — aynı coine dönülmez"
    # ::DEV — kullanıcı taktiği: avantaj çıkış+ giriş maliyeti ve belirsizlik
    # marjını aşmalı; yoksa komisyona yiyip durmayız.
    from ui import kar_odakli_strateji as _kos

    uygun, neden = _kos.rotasyon_gerekli(eski_p, p)
    if not uygun:
        return False, f"rotasyon için olasılık {eski_p:.3f} → {p:.3f}: {neden}"
    global _LOG_KEY
    anahtar = (str(k.get("symbol")), float(k.get("ts", 0)))
    gerekce = (f"rotasyon: {k.get('symbol')} (p={eski_p:.3f}) → "
               f"{candidate} (p={p:.3f})")
    if anahtar == _LOG_KEY:
        return True, ""   # izin korunur, aynı fırsat tekrar loglanmaz
    _LOG_KEY = anahtar
    return True, gerekce


def _fiyat(symbol: str) -> float:
    try:
        return float(_kat.guncel_fiyat(symbol).get("fiyat") or 0)
    except Exception:
        return 0.0


def _ortalama_maliyet(symbol: str) -> float:
    from ui import order_gateway as _gw

    # Yol literali yalnızca tek emir kapısında (P0 kuralı).
    ok, data = _bt._request(_gw.TRADES_PATH,
                            {"symbol": symbol, "limit": 50}, signed=True)
    if not ok or not isinstance(data, dict) or data.get("code") not in (0, None):
        return 0.0
    rows = (((data.get("data") or {}).get("list")) or [])
    alis = [r for r in rows if str(r.get("isBuyer")) in ("1", "True", "true")]
    qty = sum(float(r.get("qty") or 0) for r in alis)
    if qty <= 0:
        return 0.0
    return sum(float(r.get("price") or 0) * float(r.get("qty") or 0)
               for r in alis) / qty


def sync_holdings(user: str) -> int:
    """Borsadaki gerçek varlıkları rotasyon takibine al (BNB/TRY/toz hariç)."""
    try:
        ok, acc = _bt._request("/open/v1/account/spot", signed=True)
        if not ok or not isinstance(acc, dict) or acc.get("code") not in (0, None):
            return 0
        varliklar = (acc.get("data") or {}).get("accountAssets") or []
    except Exception:
        return 0
    takip = _ke.real_positions()
    eklenen = 0
    for a in varliklar:
        asset = str(a.get("asset") or "")
        if asset in ("TRY", "BNB"):
            continue  # BNB komisyon rezervi, TRY nakit
        symbol = asset + "_TRY"
        if symbol not in _ke.OTONOM_SEMBOLLER:
            continue
        try:
            qty = float(a.get("free") or 0) + float(a.get("locked") or 0)
        except (TypeError, ValueError):
            continue
        px = _fiyat(symbol)
        if qty <= 0 or px <= 0 or qty * px < 10.0:
            continue  # borsa asgari emir tutarı altındaki toz
        # ::DEV — STEP ALTI TOZ: miktar adımın altındaysa borsa emri reddeder
        # (ör. BTC 9.94e-06 < step 1e-05 → satılamaz). toz_temizle siler,
        # burası geri ekleyince her turda ekle/sil döngüsü + bayat entry
        # oluşuyordu. Satılamayan varlık takip/tavana alınmaz.
        try:
            from ui import tr_scalper as _ts_toz

            _adim = float(_ts_toz._filters(symbol).get("step") or 0)
            if _adim > 0 and qty < _adim:
                continue
        except Exception:
            pass
        if symbol in takip and float(takip[symbol].get("qty", 0)) > 0:
            continue  # zaten izleniyor
        maliyet = _ortalama_maliyet(symbol) or px
        takip[symbol] = {"user": user, "qty": qty, "entry": maliyet,
                         "peak": max(maliyet, px), "ts": time.time(),
                         "at": time.strftime("%Y-%m-%d %H:%M:%S")}
        eklenen += 1
    if eklenen:
        _ke._save_real_pos(takip)
    return eklenen

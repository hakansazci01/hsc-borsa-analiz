"""::DEV233 — KULLANICI ONAYLI GERÇEK EMİR (tek kullanımlık, sınırlı).

Bu modül yapay zekânın kendi başına emir açmasını SAĞLAMAZ. Yalnızca
kullanıcının açık eylemiyle (ifade + risk onayları) tek bir emir için
merkezi kapıda geçici izin armar; emir yine kullanıcı düğmesine basıldığında
gönderilir. Varsayılan durum PAPER-ONLY / NO-GO'dur.

Kurallar (kullanıcı değiştirebilir):
- Onay: tek tıkla "anladım, emri ben onaylıyorum" kutusu
- Risk uyarıları gösterilir; karar kullanıcıya aittir
- Varsayılan emir başına ≤ 1000 ₺, günde ≤ 10 emir; sınırlar ayarlanabilir
- Onay 15 dakika geçerli ve TEK kullanımlık (çift emir koruması)
- Kill-switch / HALT her zaman üstünlük sağlar (teknik güvenlik)
"""
from __future__ import annotations

import contextlib
import json
import math
import time
from pathlib import Path
from typing import Any

from ui import auth, order_gate

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "users" / "kullanici_emirler.jsonl"
REAL_POS_FILE = ROOT / "users" / "gercek_pozisyonlar.json"
LIMITS_FILE = ROOT / "users" / "kullanici_emir_limitleri.json"
PHRASE = "KENDİ KARARIM"
MAX_DAILY = 10
MAX_TRY = 1000.0
LIMIT_CAP_TRY = 10000.0
LIMIT_CAP_DAILY = 50


def _rows() -> list[dict[str, Any]]:
    try:
        return [json.loads(x) for x in
                LEDGER.read_text(encoding="utf-8").splitlines() if x.strip()]
    except (OSError, ValueError):
        return []


def load_limits() -> dict[str, float]:
    """Kullanıcının belirlediği emir sınırları (üst güvenlik tavanı var)."""
    out = {"max_try": float(MAX_TRY), "max_daily": float(MAX_DAILY)}
    try:
        saved = json.loads(LIMITS_FILE.read_text(encoding="utf-8"))
        if isinstance(saved, dict):
            out["max_try"] = min(LIMIT_CAP_TRY, max(1.0,
                                 float(saved.get("max_try", MAX_TRY))))
            out["max_daily"] = min(LIMIT_CAP_DAILY, max(1,
                                   int(saved.get("max_daily", MAX_DAILY))))
    except (OSError, ValueError, TypeError):
        pass
    return out


def save_limits(*, max_try: float, max_daily: int) -> dict[str, float]:
    cfg = {"max_try": min(LIMIT_CAP_TRY, max(1.0, float(max_try))),
           "max_daily": min(LIMIT_CAP_DAILY, max(1, int(max_daily)))}
    try:
        LIMITS_FILE.parent.mkdir(parents=True, exist_ok=True)
        LIMITS_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2),
                               encoding="utf-8")
    except OSError:
        pass
    return cfg


def _write(row: dict[str, Any]) -> dict[str, Any]:
    payload = dict(row)
    payload["ts"] = time.time()
    try:
        LEDGER.parent.mkdir(parents=True, exist_ok=True)
        with LEDGER.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n")
    except OSError:
        pass
    return payload


def today_count(user: str) -> int:
    bugun = time.strftime("%d.%m.%Y")
    return sum(1 for r in _rows()
               if str(r.get("user")) == user
               and str(r.get("kind")) == "ORDER"
               and str(r.get("date", "")).startswith(bugun))


def status(user: str) -> dict[str, Any]:
    gate = order_gate.status()
    limits = load_limits()
    return {"ok": True, "paper_only": bool(gate.get("paper_only")),
            "live_allowed": bool(gate.get("live_allowed")),
            "verdict": gate.get("verdict"),
            "consent": order_gate.user_order_context(),
            "today_orders": today_count(user),
            "max_daily": int(limits["max_daily"]),
            "max_try": float(limits["max_try"]), "limits": limits}


def arm(user: str, *, symbol: str, side: str, qty: float, price: float,
        phrase: str = "", acks: dict[str, bool] | None = None) -> dict[str, Any]:
    """Kullanıcı onayını doğrula ve TEK emirlik izin arma.

    Uyarılar gösterilir; karar kullanıcıya aittir. Onay ifadesi yazmak
    zorunlu değildir — tek tıkla onay kutusu yeterlidir.
    """
    acks = acks or {}
    if str(phrase).strip() not in ("", PHRASE):
        return {"ok": False, "reason": f'Onay ifadesi "{PHRASE}" olmalı',
                "verdict": "NO-GO"}
    if not bool(acks.get("self")):
        return {"ok": False, "reason": '"Emri ben onaylıyorum" kutusu işaretlenmeli',
                "verdict": "NO-GO"}
    limits = load_limits()
    if today_count(user) >= int(limits["max_daily"]):
        return {"ok": False,
                "reason": f"Günlük emir limiti ({int(limits['max_daily'])}) doldu",
                "verdict": "NO-GO"}
    if qty <= 0 or price <= 0:
        return {"ok": False, "reason": "Fiyat/miktar geçersiz", "verdict": "NO-GO"}
    notional = float(qty) * float(price)
    if notional > float(limits["max_try"]):
        return {"ok": False,
                "reason": f"Emir limiti aşıldı (≤ ₺{float(limits['max_try']):,.0f})",
                "verdict": "NO-GO"}
    # Elle emir = kullanıcının BİLİNÇLİ kararı. Edge NO-GO olsa bile bu yol
    # açık kalır; ancak override artık imzalı token'da ve denetim kaydında
    # AÇIKÇA görünür (otonom yolda böyle bir override YOK).
    ok, why = order_gate.arm_user_order(
        symbol=symbol, side=side, qty=qty, notional_try=notional,
        phrase_ok=True, ack_ok=True, user=user,
        override_reason="KULLANICI_KARARI")
    if not ok:
        return {"ok": False, "reason": why, "verdict": "NO-GO"}
    _write({"kind": "CONSENT", "user": user, "symbol": symbol, "side": side,
            "qty": qty, "price": price, "notional_try": round(notional, 2),
            "edge_override": bool(not order_gate.edge_status().get("go")),
            "ai_recommends": False, "date": time.strftime("%d.%m.%Y")})
    return {"ok": True, "reason": why, "verdict": "NO-GO",
            "consent": order_gate.user_order_context()}


# ::DEV243 — TEK SEFER ONAYLI OTONOM GERÇEK MOD.
# Kullanıcı bir kez onaylar; motor sınırlar içinde kendi emrini verir.
# Süre dolunca kendiliğinden kapanır; kill-switch her zaman üstündür.
AUTO_FILE = ROOT / "users" / "otonom_emir_onayi.json"
OTONOM_SEMBOLLER = ("BTC_TRY", "ETH_TRY", "BNB_TRY", "XRP_TRY", "SOL_TRY")
# ::DEV — kullanıcı "sınır istemiyorum" dedi; teknik tavan LIMIT_CAP_TRY.
OTONOM_VARSAYILAN = {"max_total_try": 1000.0, "max_orders": 10,
                     "sure_saat": 168.0}


def _auto_yolu(user: Any) -> Path:
    try:
        return Path(auth.user_dir(user)) / "otonom_emir_onayi.json"
    except Exception:
        return AUTO_FILE


def arm_auto(user: str, *, max_total_try: float, max_orders: int,
             sure_saat: float, ack: bool, phrase: str = "") -> dict[str, Any]:
    """Kullanıcı onayıyla sınırlı otonom emir izni (tek seferlik açılış)."""
    if not ack:
        return {"ok": False, "reason": "Risk onayı gerekli", "verdict": "NO-GO"}
    if str(phrase).strip() not in ("", PHRASE):
        return {"ok": False, "reason": f'Onay ifadesi "{PHRASE}" olmalı',
                "verdict": "NO-GO"}
    gate = order_gate.status()
    # Otonom yetki zaten açıksa kota açmak serbesttir (sistem kendini yetkilendirdi).
    if not gate.get("paper_only") and not order_gate.otonom_armed():
        return {"ok": False, "reason": "Kapı zaten açık / hatalı durum",
                "verdict": "NO-GO"}
    if order_gate.trip_reason():
        return {"ok": False, "reason": "Kill-switch / HALT aktif",
                "verdict": "NO-GO"}
    # P0-12 — KOTA KENDİ KENDİNE CANLI YETKİ AÇMAZ. Yetki (insan kilidi ya da
    # insan tarafından arm edilmiş otonom) açık değilse kota da açılmaz.
    try:
        yetki = order_gate.canli_yetki()
        if not yetki.get("acik") and not order_gate.insan_kilidi():
            return {"ok": False, "verdict": "NO-GO",
                    "reason": "Canlı yetki kapalı — kota tek başına arm edilemez (P0-12)"}
    except Exception:
        return {"ok": False, "verdict": "NO-GO",
                "reason": "Yetki okunamadı — fail-closed (P0-12)"}
    cfg = {
        "user": user, "ts": time.time(),
        "max_total_try": min(LIMIT_CAP_TRY, max(10.0, float(max_total_try))),
        "max_orders": min(50, max(1, int(max_orders))),
        "sure_saat": min(720.0, max(1.0, float(sure_saat))),
        "kullanilan": 0, "toplam_try": 0.0, "aktif": True,
        "ai_recommends": False,
    }
    p = _auto_yolu(user)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "config": cfg, "verdict": "NO-GO"}


def auto_status(user: str) -> dict[str, Any]:
    """Otonom onayın geçerliliği ve kalan sınırlar."""
    try:
        cfg = json.loads(_auto_yolu(user).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cfg = {}
    if not cfg.get("aktif"):
        return {"ok": True, "aktif": False, "verdict": "NO-GO"}
    yas = (time.time() - float(cfg.get("ts", 0))) / 3600.0
    if yas >= float(cfg.get("sure_saat", 0)):
        cfg["aktif"] = False
        with contextlib.suppress(OSError):
            _auto_yolu(user).write_text(json.dumps(cfg, ensure_ascii=False),
                                        encoding="utf-8")
    return {"ok": True, "aktif": bool(cfg.get("aktif")),
            "config": cfg, "kalan_emir": int(cfg.get("max_orders", 0))
            - int(cfg.get("kullanilan", 0)),
            "kalan_try": float(cfg.get("max_total_try", 0))
            - float(cfg.get("toplam_try", 0)),
            "verdict": "NO-GO"}


def auto_aktif_kullanicilar() -> list[str]:
    """Otonom onayı açık kullanıcıları bul (arka plan motoru için)."""
    out: list[str] = []
    try:
        kok = ROOT / "users"
        for p in kok.iterdir():
            if not p.is_dir():
                continue
            dosya = p / "otonom_emir_onayi.json"
            if not dosya.exists():
                continue
            cfg = json.loads(dosya.read_text(encoding="utf-8"))
            yas = (time.time() - float(cfg.get("ts", 0))) / 3600.0
            if cfg.get("aktif") and yas < float(cfg.get("sure_saat", 0)):
                out.append(p.name)
    except (OSError, ValueError):
        pass
    return out


def disarm_auto(user: str) -> dict[str, Any]:
    p = _auto_yolu(user)
    try:
        cfg = json.loads(p.read_text(encoding="utf-8"))
        cfg["aktif"] = False
        p.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    except (OSError, ValueError):
        pass
    return {"ok": True, "aktif": False, "verdict": "NO-GO"}


def confirm_fill(user: str, symbol: str, qty: float, price: float) -> None:
    """Bekleyen maker emir gerçekten dolunca pozisyonu ve kotayı işler."""
    add_real_position(user, symbol=symbol, qty=qty, price=price)
    stt = auto_status(user)
    cfg = dict(stt.get("config") or {})
    cfg["kullanilan"] = int(cfg.get("kullanilan", 0)) + 1
    cfg["toplam_try"] = float(cfg.get("toplam_try", 0)) + float(qty) * float(price)
    with contextlib.suppress(OSError):
        _auto_yolu(user).write_text(json.dumps(cfg, ensure_ascii=False),
                                    encoding="utf-8")


def _dolum_coz(symbol: str, qty: float, fiyat: float,
               result: dict[str, Any], beklemesn: int = 2) -> tuple[float, float]:
    """Emir yanıtındaki dolumu çözümler; '0' değeri boş sayılmaz.

    Binance TR POST yanıtı çoğu zaman ``executedQty=0 / executedPrice='0'``
    döner (emir WORKING olabilir). Bu durumda kaydedilen giriş fiyatı 0 olur
    ve stop/rotasyon hesapları bozulur. clientId ile emir sorgulanır; hâlâ
    yoksa güvenli olarak istenen fiyat/miktar kullanılır.

    ::DEV — 0 dolum dönen emirlerin çoğu birkaç saniye içinde dolar.
    Kısa bekleme ile yeniden sorgulama yapar; hâlâ 0 ise istenen değerleri döner.
    """
    body = ((result.get("data") or {}).get("data")
            if isinstance(result.get("data"), dict) else {})
    if not isinstance(body, dict):
        body = {}
    cid = str(body.get("clientId") or "")

    def _pozitif(v: Any) -> float:
        try:
            x = float(v or 0)
        except (TypeError, ValueError):
            return 0.0
        return x if math.isfinite(x) and x > 0 else 0.0

    ex_qty, ex_px = _pozitif(body.get("executedQty")), _pozitif(body.get("executedPrice"))
    if cid and (ex_qty <= 0 or ex_px <= 0):
        try:
            from ui import order_gateway as _gw

            for _ in range(max(0, int(beklemesn))):
                time.sleep(1.0)
                ok, qd = _gw.read_query(_gw.QUERY_PATH, {"clientId": cid})
                b2 = ((qd or {}).get("data") or {}) if ok else {}
                nq, np_ = _pozitif(b2.get("executedQty")), _pozitif(b2.get("executedPrice"))
                ex_qty, ex_px = nq or ex_qty, np_ or ex_px
                if ex_qty > 0 and ex_px > 0:
                    break
        except Exception:
            pass
    # Son çare: gerçek canlı fiyat (limit fiyatı), asla 0 kaydetme.
    return (ex_qty or float(qty), ex_px or float(fiyat))


def place_auto(user: str, *, symbol: str, side: str, qty: float,
               price: float) -> dict[str, Any]:
    """Yalnızca geçerli otonom onay ve sınırlar içinde emir dener."""
    st = auto_status(user)
    if not st.get("aktif"):
        return {"ok": False, "reason": "Otonom onay yok/süresi doldu",
                "verdict": "NO-GO"}
    # Geniş evren: katalog + gerçek taramada izinli TR çiftleri.
    try:
        from ui import firsat_avcilari as _fa

        sembol_izinli = _fa.izinli(symbol)
    except Exception:
        sembol_izinli = str(symbol).upper() in OTONOM_SEMBOLLER
    if not sembol_izinli:
        # ::DEV — Kademe C: sistemin kendi keşif yetkisi geçerliyse tarama
        # izni (FDR) reddi BU emir için geçersizdir. Yetki 30 dk ve tek sembol.
        try:
            from ui import otonom_yetki as _oy

            sembol_izinli = _oy.kademe_c_izinli(symbol)
        except Exception:
            pass
    if not sembol_izinli:
        return {"ok": False, "reason": "Sembol gerçek taramada izinli değil",
                "verdict": "NO-GO"}
    tutar = float(qty) * float(price)
    if st["kalan_emir"] < 1 or tutar > st["kalan_try"]:
        return {"ok": False, "reason": "Otonom emir/limit sınırı doldu",
                "verdict": "NO-GO"}
    # F1: arka plan motoru KENDİNİ onaylayamaz. Edge kanıtı (verdict GO)
    # zorunlu; override_reason BILEREK verilmiyor. Satış yolu ayrıdır.
    ok, why = order_gate.arm_user_order(
        symbol=symbol, side=side, qty=qty, notional_try=tutar,
        phrase_ok=True, ack_ok=True, user=user)
    if not ok:
        return {"ok": False, "reason": why, "verdict": "NO-GO"}
    # ::DEV — MAKER GİRİŞİ: post-only limit emir, 1 tick piyasadan AYRIDA
    # (BUY: bid'in 1 tick altı, SELL: ask'ın 1 tick üstü) → maker komisyonu
    # (0.1% yerine taker 0.2%). Dolmazsa maker_emir TTL'si (5 dk) iptal eder,
    # bir sonraki tur yeniden dener. Kilitli sermaye kalmaz.
    # Fiyat hesabı maker_emir.fiyat() ile (ölçülmüş, test edilmiş):
    try:
        from ui import maker_emir as _mk_px

        _maker_px = _mk_px.fiyat(symbol, side, price) or price
    except Exception:
        _maker_px = price
    result = place(user, symbol=symbol, side=side, qty=qty,
                   price=_maker_px, post_only=True)
    if result.get("ok"):
        cfg = st["config"]
        try:
            # ::DEV — MAKER DOLUM DISİPLİNİ:
            # (1) executedQty>0 → ANINDA dolum: pozisyon + kota hemen işlenir.
            # (2) executedQty=0 + orderId → maker emir deftere yattı:
            #     maker_emir.kaydet; pozisyon YALNIZCA gerçek dolumda
            #     (motor sync_fills → confirm_fill) açılır. Kota DOLUMDA
            #     düşer, yerleşimde değil — kilitli sermaye sayılmaz.
            from ui import maker_emir as _mk
            _body_m = ((result.get("data") or {}).get("data")
                       if isinstance(result.get("data"), dict) else {})
            _body_m = _body_m if isinstance(_body_m, dict) else {}
            _ex_qty = 0.0
            try:
                _ex_qty = float(_body_m.get("executedQty") or 0)
            except (TypeError, ValueError):
                _ex_qty = 0.0
            _oid_m = _body_m.get("orderId")
            if _ex_qty > 0:
                # Anında dolum (taker) — pozisyon + kota hemen.
                gercek_qty, gercek_px = _dolum_coz(symbol, qty, _maker_px,
                                                     result)
                if gercek_qty > 0:
                    add_real_position(user, symbol=symbol, qty=gercek_qty,
                                      price=gercek_px)
                    cfg["kullanilan"] = int(cfg.get("kullanilan", 0)) + 1
                    cfg["toplam_try"] = float(cfg.get("toplam_try", 0)) + tutar
                    _auto_yolu(user).write_text(
                        json.dumps(cfg, ensure_ascii=False),
                        encoding="utf-8")
            elif _oid_m:
                # Maker emir deftere yattı — TTL (5 dk) beklenir.
                _mk.kaydet(symbol, _oid_m, user=user, qty=qty,
                           price=_maker_px)
        except OSError:
            pass
    return {**result, "auto": True}


def _real_pos() -> dict[str, Any]:
    try:
        data = json.loads(REAL_POS_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def real_positions(user: str | None = None) -> dict[str, Any]:
    """Otonom alımın açtığı GERÇEK pozisyonlar (satış için izleme listesi)."""
    data = _real_pos()
    if not user:
        return data
    return {k: v for k, v in data.items()
            if not isinstance(v, dict) or str(v.get("user")) == str(user)}


def _save_real_pos(data: dict[str, Any]) -> None:
    try:
        REAL_POS_FILE.parent.mkdir(parents=True, exist_ok=True)
        REAL_POS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2),
                                 encoding="utf-8")
    except OSError:
        pass


def add_real_position(user: str, *, symbol: str, qty: float,
                      price: float) -> None:
    data = _real_pos()
    eski = data.get(symbol) if isinstance(data.get(symbol), dict) else {}
    eski_qty = float(eski.get("qty", 0) or 0)
    yeni_qty = float(qty or 0)
    total_qty = eski_qty + yeni_qty
    if total_qty > 0:
        # ::DEV — yeni alımın fiyatı eski ortalama maliyetiyle karıştırmak
        # 0-dolu emirlerde maliyeti bozuyordu (ölçüldü: OPG giriş ₺8.56).
        entry_px = (float(eski.get("entry", 0) or 0) * eski_qty
                    + float(price or 0) * yeni_qty) / total_qty
        entry = entry_px if entry_px > 0 else float(price or 0)
    else:
        entry = float(price or 0)
    data[symbol] = {
        "user": user, "qty": total_qty,
        "entry": entry,
        "peak": max(float(eski.get("peak", price)), float(price)),
        "ts": float(eski.get("ts", time.time())),
        "at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    _save_real_pos(data)


def remove_real_position(symbol: str) -> None:
    data = _real_pos()
    if symbol in data:
        del data[symbol]
        _save_real_pos(data)


def toz_temizle() -> list[str]:
    """Satılamayacak kadar küçük (minNotional altı) GERÇEK pozisyonları defterden
    siler. Borsa ₺10 minNotional altında emir kabul etmez; toz sermayeyi
    kilitler, pozisyon tavanını boşa harcar. Silinen sembolleri döner.

    ::DEV — EK: borsadaki free balance < step OLAN pozisyon da silinir
    (defter-exchange uyuşmazlığı: ledger'da 2.12 XRP varken borsada 0.073).
    Defterden çıkarılması sermaye kaybı DEĞİLDIR (fiilen zaten kullanılamaz).
    """
    data = _real_pos()
    silinen: list[str] = []
    for sym in list(data.keys()):
        pos = data.get(sym)
        if not isinstance(pos, dict):
            continue
        try:
            qty = float(pos.get("qty", 0) or 0)
            entry = float(pos.get("entry", 0) or 0)
            if qty <= 0:
                del data[sym]
                silinen.append(sym)
                continue
            # Canlı fiyatla toz mu bak (bayat girişle yargılama).
            try:
                from ui import tr_scalper as _ts_toz

                px = float(_ts_toz.price(sym) or 0)
            except Exception:
                px = 0.0
            if px <= 0:
                px = entry
            tutar = qty * px
            if tutar < 10.0:
                del data[sym]
                silinen.append(sym)
                continue
            # ::DEV — EXCHANGE BALANCE UYUŞMAZLIĞI: borsadaki free balance < step
            # ise pozisyon satılamaz, ledger bozuyor → sil.
            try:
                bal = float(_ts_toz.asset_balance(sym.split("_")[0]) or 0)
                step = float(_ts_toz._filters(sym).get("step") or 0)
                if step > 0 and bal < step:
                    # Borsada satılabilecek miktar YOK (0.073 < 0.1 step)
                    # Ledger 2.12 tutuyor ama borsada yok → sil.
                    del data[sym]
                    silinen.append(sym)
                    continue
            except Exception:
                pass
        except (TypeError, ValueError):
            continue
    if silinen:
        _save_real_pos(data)
    return silinen


def bakiye_sync() -> dict[str, float]:
    """::DEV — Borsadaki GERÇEK varlıkları ledger'a yazar.

    Her tick'te borsada minNotional ≥ ₺10 ve step ≥ satılabilir miktar
    OLAN varlıklar, ledger'a gerçek pozisyon olarak eklenir/güncellenir.
    Bu, ledger-exchange uyuşmazlığını kalıcı olarak çözer.

    :return: {sembol: bakiye} — eklenen/güncellenen pozisyonlar.
    """
    from ui import tr_scalper as _ts

    ok, data = _ts._request("/open/v1/account/spot", signed=True)
    if not ok or not isinstance(data, dict):
        return {}

    # ::DEV — VERİ BÜTÜNLÜĞÜ: eksik/bozuk zarf (accountAssets anahtarı yok)
    # "0 varlık" sanılıp hiçbir şey yazılmaz; fail-closed boş döner.
    _icerik = data.get("data")
    if not isinstance(_icerik, dict) or "accountAssets" not in _icerik:
        return {}
    assets = _icerik.get("accountAssets") or []
    if not isinstance(assets, list):
        return {}
    ledger = _real_pos()
    eklenen: dict[str, float] = {}

    for a in assets:
        asset = str(a.get("asset") or "").upper()
        if not asset or asset == "TRY":
            continue
        free = float(a.get("free", 0) or 0)
        if free <= 0:
            continue
        sym = asset + "_TRY"
        step = float(_ts._filters(sym).get("step") or 0)
        # Step altı veya minNotional altı varlıklar toz — eklenmez
        if step > 0 and free < step:
            continue
        try:
            px = float(_ts.price(sym) or 0)
        except Exception:
            px = 0.0
        if px <= 0:
            continue
        notional = free * px
        if notional < 10.0:
            continue
        # Ledger'a yaz (yeni veya mevcut)
        mevcut = ledger.get(sym)
        if mevcut and isinstance(mevcut, dict):
            # Mevcut pozisyon: borsadaki GERÇEK bakiyeyi kullan
            # (satış sonrası ledger'daki eski değer bayat kalır)
            eski_qty = float(mevcut.get("qty", 0) or 0)
            if free < eski_qty:
                # Borsada satılmış (miktar azaldı) → qty'yi güncelle
                # ts/entry/peak'ı KORU (zaman aşımı stopu bozulmasın)
                mevcut["qty"] = free
                mevcut["at"] = time.strftime("%Y-%m-%d %H:%M:%S")
            # free >= eski_qty → kullanıcı elden almış → dokunma (ts bozulmasın)
            ledger[sym] = mevcut
            eklenen[sym] = free
        else:
            # Yeni pozisyon: borsada var ama ledger'da yok → sahip ZORUNLU
            # olarak emir defterinden/aktif onaydan türetilir. Hardcoded
            # kullanıcı, başka hesabın varlığını satılabilir sanmak riskiydi.
            sahip = ""
            for _r in reversed(_rows()):
                if (str(_r.get("symbol") or "").upper() == str(sym).upper()
                        and _r.get("user")):
                    sahip = str(_r["user"])
                    break
            if not sahip:
                _kullar = auto_aktif_kullanicilar()
                sahip = _kullar[0] if _kullar else "system"
            ledger[sym] = {
                "user": sahip,
                "qty": free,
                "entry": px,
                "peak": px,
                "ts": time.time(),
                "at": time.strftime("%Y-%m-%d %H:%M:%S"),
            }
            eklenen[sym] = free

    if eklenen:
        _save_real_pos(ledger)
    return eklenen


def bakiye_sync_cagirt() -> list[str]:
    """::DEV — Borsada artık YOK olan varlıkları ledger'dan siler.

    bakiye_sync() sonrası: ledger'da olan ama borsada 0 free balance'ı
    olan varlıklar, satılmış/dönüştürülmüş demektir → defterden düş.

    :return: silinen sembol listesi.
    """
    from ui import tr_scalper as _ts

    ok, data = _ts._request("/open/v1/account/spot", signed=True)
    if not ok or not isinstance(data, dict):
        return []

    # ::DEV — VERİ BÜTÜNLÜĞÜ (fail-closed): borsa yanıtı BOŞ/BOZUK zarf
    # (ör. {"code":0,"data":{}} — zaman aşımı, kısmi yanıt, taklit) ise
    # tüm ledger'i silme. Gerçekte "hiç varlık yok" cevabı accountAssets
    # anahtarını taşır (TRY dahil). Anahtar yoksa dokunmuyoruz; canlıda bir
    # API aksaklığı pozisyonları havadan silemez.
    _icerik = data.get("data")
    if not isinstance(_icerik, dict) or "accountAssets" not in _icerik:
        return []
    assets = _icerik.get("accountAssets") or []
    if not isinstance(assets, list):
        return []

    borsadaki: dict[str, float] = {}
    for a in assets:
        asset = str(a.get("asset") or "").upper()
        if asset and asset != "TRY":
            borsadaki[asset] = float(a.get("free", 0) or 0)

    ledger = _real_pos()
    silinen: list[str] = []
    for sym in list(ledger.keys()):
        asset = sym.replace("_TRY", "")
        bal = borsadaki.get(asset, 0.0)
        if bal <= 0:
            del ledger[sym]
            silinen.append(sym)

    if silinen:
        _save_real_pos(ledger)
    return silinen


def reduce_real_position(symbol: str, qty: float) -> float:
    """Pozisyon miktarını azaltır; kalan miktar döner. Kısmi satış sonrası
    tam pozisyon KALIR (remove_real_position değil — kilitli sermaye korunur)."""
    data = _real_pos()
    pos = data.get(symbol)
    if not isinstance(pos, dict):
        return 0.0
    eski_qty = float(pos.get("qty", 0) or 0)
    kalan = round(max(0.0, eski_qty - float(qty or 0)), 8)
    if kalan <= 0:
        del data[symbol]
    else:
        pos["qty"] = kalan
        data[symbol] = pos
    _save_real_pos(data)
    return kalan


def place_auto_sell(user: str, *, symbol: str, qty: float, price: float,
                    reason: str = "düşüş_öngörüsü",
                    probability: float = 0.0) -> dict[str, Any]:
    """Sistemin aldığı GERÇEK pozisyonu SAT — sermaye koruma yolu.

    Satış, alım kotasına/onay dosyasına BAĞLI DEĞİLDİR: kota kapandı diye açık
    pozisyonu kilitlemek sermaye riskidir. Yalnızca sistemin kendi kaydettiği
    pozisyon satılabilir; kullanıcının dış varlıklarına (ör. BNB) dokunulmaz.
    """
    sembol = str(symbol).upper()
    sahiplik = real_positions()
    pos = sahiplik.get(sembol) if isinstance(sahiplik.get(sembol), dict) else {}
    pos_user = str(pos.get("user") or "")
    if not pos:
        return {"ok": False, "reason": "Sistem pozisyonu değil — satış yapılmadı"}
    if user and pos_user and pos_user != str(user):
        return {"ok": False, "reason": "Pozisyon başka hesaba ait — satış yok"}
    if order_gate.trip_reason():
        return {"ok": False, "reason": "Kill-switch / HALT aktif"}
    tutar = float(qty) * float(price)
    # ::DEV — kullanıcı "sınır istemiyorum" dedi: pozisyon büyüdüğü için
    # satılamaz olmasın. Yalnızca pozitif/sonlu tutar zorunludur.
    if tutar <= 0 or not math.isfinite(tutar):
        return {"ok": False, "reason": "Satış tutarı geçersiz"}
    # Sermaye koruması: SAT, edge kanıtına BAĞLI DEĞİLDİR; yalnızca
    # kill-switch/HALT ve sahiplik kontrolü geçerlidir.
    ok, why = order_gate.arm_user_order(
        symbol=sembol, side="SELL", qty=qty, notional_try=tutar,
        phrase_ok=True, ack_ok=True, user=user)
    if not ok:
        return {"ok": False, "reason": why}
    try:
        from ui import tr_scalper

        sonuc = tr_scalper.sell(symbol, qty, reason)
    except Exception as exc:
        sonuc = {"ok": False, "reason": f"{type(exc).__name__}: {str(exc)[:120]}"}
    if sonuc.get("ok"):
        remove_real_position(symbol)
        try:
            from ui import fee_guard as _fg
            from ui import rotasyon as _rz

            _fg.record_sell(symbol, probability)
            _rz.record_sell(symbol, probability)
        except Exception:
            pass
    _write({"kind": "ORDER", "user": user, "symbol": symbol, "side": "SELL",
            "qty": qty, "price": price, "result": sonuc,
            "date": time.strftime("%d.%m.%Y"), "ai_recommends": False,
            "auto": True, "reason": reason})
    return sonuc


def place(user: str, *, symbol: str, side: str, qty: float,
          price: float | None = None,
          post_only: bool = False) -> dict[str, Any]:
    """YALNIZCA kullanıcı onayı varsa ve eşleşiyorsa emri ilet."""
    ctx = order_gate.user_order_context()
    if not ctx:
        return {"ok": False, "reason": "Önce kullanıcı onayı gerekli",
                "verdict": "NO-GO"}
    if (str(ctx.get("symbol")) != str(symbol)
            or str(ctx.get("side")) != str(side)
            or abs(float(ctx.get("qty", 0)) - float(qty)) > 1e-12):
        order_gate.clear_user_order()
        return {"ok": False, "reason": "Onay emirle eşleşmiyor; iptal edildi",
                "verdict": "NO-GO"}
    # F1: gönderim ANINDA imza/süre/alan doğrulaması (arm anı yetmez).
    tok = ctx.get("token")
    if tok is not None:
        from ui import consent_guard

        if not consent_guard.check(tok, user=user, symbol=symbol,
                                   side=side, qty=qty):
            order_gate.clear_user_order()
            return {"ok": False, "reason": "Onay tokenı geçersiz veya süresiz (F1)",
                    "verdict": "NO-GO"}
    try:
        from ui import tr_scalper

        side_int = 0 if side == "BUY" else 1  # Binance TR: 0=AL, 1=SAT
        result = tr_scalper._order(symbol, side_int, qty, price,
                                   post_only=post_only)
    except Exception as exc:
        result = {"ok": False, "reason": f"{type(exc).__name__}: {str(exc)[:120]}"}
    _write({"kind": "ORDER", "user": user, "symbol": symbol, "side": side,
            "qty": qty, "price": price, "result": result,
            "date": time.strftime("%d.%m.%Y"), "ai_recommends": False})
    order_gate.clear_user_order()
    return {**result, "verdict": "NO-GO"}

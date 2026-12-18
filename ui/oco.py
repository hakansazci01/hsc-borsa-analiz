"""P0-17 — OCO / BRACKET KORUMASI: giriş sonrası stop+hedef TEK çağrıda.

İki mod vardır ve mod AÇIKÇA kaydedilir:

``borsa``
    Borsa OCO'yu destekliyorsa (Binance TR: sipariş yolunun ``/oco`` eki,
    alanlar ``price``/``stopPrice``/``stopLimitPrice``) gerçek OCO emri
    KURULUR: iki bacak borsadadır, biri dolunca diğerini BORSA iptal eder,
    süreç çökse bile koruma borsada kalır.

``yerel``
    Borsa OCO'yu desteklemiyorsa (Bybit spot: tek API çağrısında OCO
    belgelenmemiş) ya da sistem paper-only ise bracket yerel defterde tutulur;
    ``kontrol()`` fiyatı izler ve stop tetiklenince ``order_gateway`` üzerinden
    piyasa emriyle kapatır. **Süreç çökerse koruma KAYBOLUR** — bu uyarı
    ``status()["surec_cokerse"]`` ve her ``kur`` olayında görünür.

Yatırımcı koruması (emirden ÖNCE, ağa çıkmadan):
    alımda  ``stop < giriş < hedef``, satışta ``hedef < giriş < stop``;
    ``qty > 0`` ve mevcut pozisyonu AŞMAZ. Geçersiz bracket AĞA ÇIKMAZ,
    ``bracket_gecersiz`` + gerekçe döner.

Tüm emirler ``ui.order_gateway`` üzerinden geçer (P0-15 kural motoru + P0-16
niyet defteri). Bracket bacakları risk AZALTAN emirlerdir (SELL/kapatma):
``kapatma=True`` ile gönderilir — lot/tick formatı ve fat-finger yine uygulanır.
"""

from __future__ import annotations

import hashlib
import json
import math
import time
from pathlib import Path
from typing import Any, Callable, Mapping

from ui import order_gateway as _gateway
from ui.tr_scalper import price_with_age

ROOT = Path(__file__).resolve().parent.parent
BRACKETS = ROOT / "users" / "oco_brackets.jsonl"
#: P0-51 — koruma sürücüsünün son tur raporu (OCO yoklama sonucu burada).
KORUMA_STATE = ROOT / "users" / "koruma_surucusu.json"

MOD_BORSA = "borsa"
MOD_YEREL = "yerel"
#: Binance TR OCO ucu — TEK kaynak ``order_gateway`` (P0-1: emir yolu tek dosyada).
OCO_PATH = _gateway.OCO_PATH

REASON_CODES: tuple[str, ...] = (
    "bracket_gecersiz",      # doğrulama reddi — emir ÇIKMADI
    "bracket_zaten_var",     # idempotent: aynı bracket ikinci kez kurulmaz
    "bracket_kuruldu",
    "oco_reddedildi",        # borsa/gateway OCO'yu reddetti
    "bracket_tetiklendi",    # stop/hedef tetiklendi
    "bracket_iptal",
    "bracket_yok",
    "bracket_olusturulamadi",
    # P0-51 — dolan bacağın karşısındaki bacak iptal edilemedi (fail-closed).
    "diger_bacak_iptal_basarisiz",
)

DURUMLAR: tuple[str, ...] = ("acik", "iptal", "tetiklendi")


# ------------------------------------------------------------------ defter I/O
def _path(path: str | Path | None) -> Path:
    return Path(path) if path is not None else Path(BRACKETS)


def _yaz(olay: Mapping[str, Any], path: str | Path | None = None) -> dict[str, Any]:
    """Append-only olay günlüğü. Yazılamazsa FAIL-CLOSED çağırana bildirilir."""
    yol = _path(path)
    try:
        yol.parent.mkdir(parents=True, exist_ok=True)
        with yol.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(dict(olay), ensure_ascii=False,
                                sort_keys=True) + "\n")
    except OSError as exc:
        return {"ok": False,
                "reason": f"bracket_defteri_yazilamadi: {type(exc).__name__}: {exc}"}
    return {"ok": True, "reason": ""}


def kayitlar(path: str | Path | None = None, *,
             strict: bool = False) -> list[dict[str, Any]]:
    """Defterdeki tüm olaylar; bozuk satır atlanır (fail-closed değil, sessiz).

    ``strict=True`` (P0-51): dosya okunamazsa ya da bozuk satır varsa hata
    YUTULMAZ; çağıran (koruma sürücüsü) fail-closed kararı verir.
    """
    out: list[dict[str, Any]] = []
    try:
        with _path(path).open(encoding="utf-8") as fh:
            for satir in fh:
                satir = satir.strip()
                if not satir:
                    continue
                try:
                    row = json.loads(satir)
                except json.JSONDecodeError:
                    if strict:
                        raise ValueError("oco_defteri_bozuk_satir")
                    continue
                if isinstance(row, dict):
                    out.append(row)
    except FileNotFoundError:
        return []
    except OSError:
        if strict:
            raise
        return []
    return out


def acik_bracketler(symbol: str | None = None,
                    path: str | Path | None = None, *,
                    strict: bool = False) -> dict[str, dict[str, Any]]:
    """Anahtar → son durumu ``acik`` olan bracket'ler (deterministik, sıralı)."""
    durum: dict[str, dict[str, Any]] = {}
    for row in kayitlar(path, strict=strict):
        anahtar = str(row.get("anahtar") or "")
        if not anahtar:
            continue
        tip = str(row.get("tip") or "")
        if tip == "kur":
            durum[anahtar] = {**row, "durum": "acik"}
        elif anahtar in durum:
            if tip == "iptal":
                durum[anahtar] = {**durum[anahtar], "durum": "iptal"}
            elif tip == "tetiklendi":
                durum[anahtar] = {**durum[anahtar], "durum": "tetiklendi"}
            elif tip == "kur":
                pass
    hedef = str(symbol or "").upper()
    return {k: v for k, v in durum.items()
            if v.get("durum") == "acik"
            and (not hedef or str(v.get("symbol") or "").upper() == hedef)}


# ------------------------------------------------------------------ yardımcılar
def _f(value: Any) -> float | None:
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _qstr(value: float) -> str:
    return f"{float(value):.8f}".rstrip("0").rstrip(".")


def _pstr(value: float) -> str:
    return f"{float(value):.8f}".rstrip("0").rstrip(".")


def _ret(kod: str, gerekce: str = "", **ek: Any) -> dict[str, Any]:
    return {"ok": False, "reason_code": kod, "gerekce": gerekce, **ek}


def _yon_normalle(yon: Any) -> str | None:
    y = str(yon or "").strip().upper()
    if y in ("BUY", "AL", "0"):
        return "BUY"
    if y in ("SELL", "SAT", "1"):
        return "SELL"
    return None


def dogrula(giris: Any, stop: Any, hedef: Any, qty: Any, *, yon: Any = "BUY",
            mevcut_qty: Any = None) -> dict[str, Any]:
    """Bracket'i AĞA ÇIKMADAN doğrula (yatırımcı koruması).

    Kurallar:
      - giriş/stop/hedef/qty sonlu ve pozitif,
      - alımda ``stop < giriş < hedef``; satışta ``hedef < giriş < stop``
        (stop HEDEFTEN ÖNCE tetiklenmeli — ters kurulum reddedilir),
      - ``qty > 0`` ve verilmişse ``qty <= mevcut pozisyon``.
    """
    y = _yon_normalle(yon)
    if y is None:
        return _ret("bracket_gecersiz", "yon_gecersiz")
    g, s, h, q = _f(giris), _f(stop), _f(hedef), _f(qty)
    if None in (g, s, h, q):
        return _ret("bracket_gecersiz", "sayisal_deger_gecersiz")
    if q <= 0:
        return _ret("bracket_gecersiz", "qty_pozitif_degil")
    if g <= 0 or s <= 0 or h <= 0:
        return _ret("bracket_gecersiz", "fiyat_pozitif_degil")
    if y == "BUY":
        if not (s < g < h):
            return _ret("bracket_gecersiz",
                        f"stop_hedef_yonu_ters (alımda stop<giriş<hedef beklenir: "
                        f"{s} < {g} < {h})")
    else:
        if not (h < g < s):
            return _ret("bracket_gecersiz",
                        f"stop_hedef_yonu_ters (satışta hedef<giriş<stop beklenir: "
                        f"{h} < {g} < {s})")
    if mevcut_qty is not None:
        m = _f(mevcut_qty)
        if m is None or m <= 0:
            return _ret("bracket_gecersiz", "pozisyon_yok")
        if q > m + 1e-9:
            return _ret("bracket_gecersiz",
                        f"qty_pozisyonu_asiyor (bracket {q} > pozisyon {m})")
    return {"ok": True, "reason_code": "gecerli", "gerekce": "",
            "yon": y, "degerler": {"giris": g, "stop": s, "hedef": h, "qty": q,
                                   "mevcut_qty": None if mevcut_qty is None
                                   else _f(mevcut_qty)}}


def bracket_anahtari(symbol: Any, yon: Any, qty: Any, stop: Any,
                     hedef: Any) -> str:
    """Determinist anahtar: aynı bracket (sembol/yön/adet/stop/hedef) tek kez kurulur."""
    basis = "|".join(str(x) for x in (
        str(symbol or "").upper(), str(yon or "").upper(),
        f"{float(qty):.8f}", f"{float(stop):.8f}", f"{float(hedef):.8f}"))
    return hashlib.sha256(basis.encode("utf-8")).hexdigest()[:32]


def destekliyor(exchange: Any = None, *, oco: bool | None = None) -> bool:
    """Borsa OCO'yu destekliyor mu? (adaptör destek matrisi: features['oco'])"""
    if oco is not None:
        return bool(oco)
    try:
        features = exchange.exchange_info.features or {}
        return bool(features.get("oco"))
    except Exception:
        return False


def _canli_yetki() -> bool:
    """Gerçek emir çıkabiliyor mu? Paper modda OCO yolu DENENMEZ (yerel mod)."""
    try:
        from ui import order_gate

        return bool(order_gate.allow_real_orders()) and bool(
            order_gate.canli_bayraklar().get("gateway"))
    except Exception:
        return False


def mod_sec(*, exchange: Any = None, oco: bool | None = None) -> tuple[str, dict[str, Any]]:
    """(mod, gerekçe) — 'borsa' yalnız OCO VAR ve gerçek emir çıkabiliyorsa."""
    destek = destekliyor(exchange, oco=oco)
    if not destek:
        return MOD_YEREL, {"neden": "oco_desteklenmiyor"}
    if not _canli_yetki():
        return MOD_YEREL, {"neden": "paper_only"}
    return MOD_BORSA, {"neden": "oco_destekli"}


def _bacaklar(data: Any) -> list[dict[str, Any]]:
    """OCO yanıtından bacakları çıkar — savunmacı ayrıştırma (borsa sürümü serbest)."""
    govde: Any = data
    if isinstance(data, dict):
        if isinstance(data.get("data"), dict):
            govde = data["data"]
        elif isinstance(data.get("raw_response"), dict):
            govde = data["raw_response"]
    if not isinstance(govde, dict):
        return []
    bacaklar: list[dict[str, Any]] = []
    siparisler = govde.get("orders")
    if isinstance(siparisler, list):
        for i, o in enumerate(siparisler):
            if not isinstance(o, dict):
                continue
            bacaklar.append({
                "taraf": "stop" if i == 1 else "hedef",
                "order_id": o.get("orderId"),
                "client_order_id": o.get("clientOrderId") or o.get("clientId"),
                "fiyat": o.get("price"),
                "stop": o.get("stopPrice"),
            })
    for taraf, anahtar in (("hedef", "orderId"), ("stop", "stopOrderId")):
        oid = govde.get(anahtar)
        if oid is not None and not any(b.get("order_id") == oid for b in bacaklar):
            bacaklar.append({"taraf": taraf, "order_id": oid,
                             "client_order_id": govde.get(anahtar + "_ci"),
                             "fiyat": govde.get("price"),
                             "stop": govde.get("stopPrice")})
    return bacaklar


def _order_list_id(data: Any) -> Any:
    govde: Any = data
    if isinstance(data, dict):
        govde = data.get("data") if isinstance(data.get("data"), dict) else data
    if isinstance(govde, dict):
        return govde.get("orderListId")
    return None


def _varsayilan_request() -> Callable[..., Any]:
    from ui import order_gateway as gw

    return gw._tr_venue_request_approved


def _varsayilan_cancel(reason: str) -> Callable[..., Any]:
    from ui import order_gateway as gw

    def _iptal(order_id: Any = None, client_order_id: Any = None) -> dict[str, Any]:
        return gw.cancel(order_id, client_order_id=client_order_id, reason=reason)

    return _iptal


# ------------------------------------------------------------------ 1) kurulum
def bracket_kur(symbol: str, giris: Any, stop: Any, hedef: Any, qty: Any, *,
                yon: Any = "BUY", exchange: Any = None, oco: bool | None = None,
                mevcut_qty: Any = None, filters: dict[str, Any] | None = None,
                request_fn: Callable[..., Any] | None = None,
                bar_time: Any = None, state_path: str | Path | None = None,
                defter_path: str | Path | None = None) -> dict[str, Any]:
    """Giriş sonrası bracket (stop + hedef) kur — tek kez, doğrulanmış.

    Dönüş: ``ok, mod, reason_code, anahtar, bacaklar, uyari``.
    Geçersiz bracket ``bracket_gecersiz`` + ``gerekce`` ile ve AĞA ÇIKMADAN döner.
    """
    kontrol = dogrula(giris, stop, hedef, qty, yon=yon, mevcut_qty=mevcut_qty)
    if not kontrol["ok"]:
        gerekce = str(kontrol.get("gerekce") or "")
        _yaz({"tip": "ret", "reason_code": "bracket_gecersiz",
              "gerekce": gerekce, "symbol": str(symbol or ""),
              "at": time.strftime("%Y-%m-%dT%H:%M:%S")}, state_path)
        return {**kontrol, "mod": None, "anahtar": None, "bacaklar": [],
                "uyari": ""}

    deger = kontrol["degerler"]
    anahtar = bracket_anahtari(symbol, kontrol["yon"], deger["qty"],
                               deger["stop"], deger["hedef"])
    mevcut = acik_bracketler(symbol, state_path).get(anahtar)
    if mevcut is not None:
        return {"ok": False, "duplicate": True, "reason_code": "bracket_zaten_var",
                "mod": mevcut.get("mod"), "anahtar": anahtar,
                "bacaklar": list(mevcut.get("bacaklar") or []),
                "gerekce": "", "uyari": "", "degerler": deger}

    mod, mod_neden = mod_sec(exchange=exchange, oco=oco)
    simdi = time.strftime("%Y-%m-%dT%H:%M:%S")

    if mod == MOD_BORSA:
        # P0-20 — bacaklar sözleşme hattından geçer; geçmezse AĞA ÇIKMAZ.
        from borsa_bot import signals as _sig
        from ui import sinyal_sozlesmesi as _ss

        try:
            _sinyal = _sig.sinyal_olustur(
                None, symbol=str(symbol), side="SELL", qty=deger["qty"],
                price=deger["hedef"], strategy="oco_bracket",
                reason="oco.bracket_kur",
                meta={"stop": deger["stop"], "giris": deger["giris"],
                      "kaynak": "oco.bracket_kur"})
        except _ss.SozlesmeIhlali as _exc:
            _ss.denetime_yaz({**_exc.as_dict(), "symbol": str(symbol)},
                             kaynak="oco.bracket_kur")
            _yaz({"tip": "ret", "reason_code": _exc.kod, "gerekce": _exc.alan,
                  "symbol": str(symbol), "at": simdi}, state_path)
            return {"ok": False, "reason_code": _exc.kod, "gerekce": _exc.alan,
                    "mod": None, "anahtar": anahtar, "bacaklar": [],
                    "uyari": "", "degerler": deger, "alan": _exc.alan}
        _kapi = _ss.uretim_hatti(_sinyal, kaynak="oco.bracket_kur")
        if not _kapi["ok"]:
            _yaz({"tip": "ret", "reason_code": _kapi["reason_code"],
                  "gerekce": _kapi["alan"], "symbol": str(symbol),
                  "at": simdi}, state_path)
            return {"ok": False, "reason_code": _kapi["reason_code"],
                    "gerekce": _kapi["alan"], "mod": None, "anahtar": anahtar,
                    "bacaklar": [], "uyari": "", "degerler": deger,
                    "alan": _kapi["alan"]}
        payload = {
            "symbol": str(symbol).upper(),
            "side": 1,                       # bacaklar SELL (pozisyon kapatma)
            "quantity": _qstr(deger["qty"]),
            "price": _pstr(deger["hedef"]),
            "stopPrice": _pstr(deger["stop"]),
            "stopLimitPrice": _pstr(deger["stop"]),
            # Niyet defteri (P0-16) zaman kovası çağırandan gelir.
            "bar_time": bar_time,
        }
        from ui import order_gateway as gw

        _ref, _age = price_with_age(symbol)
        if _ref <= 0:
            _ref, _age = float(deger["giris"]), 3600.0
        ok, data = gw.send_payload(
            payload, path=OCO_PATH,
            request_fn=request_fn or _varsayilan_request(),
            strategy="oco_bracket", symbol=str(symbol), kapatma=True,
            # koruma=True: pozisyon açıldıktan sonra stop/hedef için insan
            # ifadesi beklenmez (canlı+armed kilidi yine zorunlu).
            koruma=True,
            filters=filters, reference_price=_ref,
            reference_age_sec=_age,
        )
        if not ok:
            kod = ""
            if isinstance(data, dict):
                kod = str(data.get("msg") or data.get("code") or "")
            _yaz({"tip": "hata", "anahtar": anahtar, "symbol": str(symbol),
                  "mod": MOD_BORSA, "reason_code": "oco_reddedildi",
                  "detay": kod[:120], "at": simdi}, state_path)
            return {"ok": False, "reason_code": "oco_reddedildi",
                    "gerekce": kod[:200], "mod": MOD_BORSA, "anahtar": anahtar,
                    "bacaklar": [], "borsa": data, "uyari": "",
                    "degerler": deger}
        bacaklar = _bacaklar(data)
        kayit = {"tip": "kur", "anahtar": anahtar, "symbol": str(symbol),
                 "mod": MOD_BORSA, "yon": kontrol["yon"], "qty": deger["qty"],
                 "giris": deger["giris"], "stop": deger["stop"],
                 "hedef": deger["hedef"], "bacaklar": bacaklar,
                 "order_list_id": _order_list_id(data),
                 "borsa": "OCO: bir bacak dolunca diğeri BORSA tarafında iptal",
                 "at": simdi}
        if not _yaz(kayit, state_path).get("ok"):
            return {"ok": False, "reason_code": "bracket_olusturulamadi",
                    "gerekce": "defter_yazilamadi", "mod": MOD_BORSA,
                    "anahtar": anahtar, "bacaklar": bacaklar, "uyari": "",
                    "degerler": deger}
        return {"ok": True, "mod": MOD_BORSA, "reason_code": "bracket_kuruldu",
                "anahtar": anahtar, "bacaklar": bacaklar,
                "order_list_id": kayit["order_list_id"], "uyari": "",
                "gerekce": "", "degerler": deger}

    # ---- yerel koruma: emir ÇIKMAZ, süreç izler (çökerse koruma kaybolur)
    uyari = ("yerel koruma: süreç çökerse/kapanırsa stop-hedef KAYBOLUR — "
             "bu bracket borsada değil, yerel defterde tutuluyor")
    kayit = {"tip": "kur", "anahtar": anahtar, "symbol": str(symbol),
             "mod": MOD_YEREL, "yon": kontrol["yon"], "qty": deger["qty"],
             "giris": deger["giris"], "stop": deger["stop"],
             "hedef": deger["hedef"],
             "neden": mod_neden.get("neden"),
             "bacaklar": [
                 {"taraf": "stop", "order_id": None, "fiyat": deger["stop"]},
                 {"taraf": "hedef", "order_id": None, "fiyat": deger["hedef"]},
             ],
             "uyari": uyari, "at": simdi}
    if not _yaz(kayit, state_path).get("ok"):
        return {"ok": False, "reason_code": "bracket_olusturulamadi",
                "gerekce": "defter_yazilamadi", "mod": MOD_YEREL,
                "anahtar": anahtar, "bacaklar": [], "uyari": uyari,
                "degerler": deger}
    return {"ok": True, "mod": MOD_YEREL, "reason_code": "bracket_kuruldu",
            "anahtar": anahtar, "bacaklar": kayit["bacaklar"], "uyari": uyari,
            "gerekce": "", "degerler": deger}


# ------------------------------------------------------------------ 2) iptal
def bracket_iptal(anahtar: str | None = None, *, symbol: str | None = None,
                  reason: str = "manual",
                  cancel_fn: Callable[..., Any] | None = None,
                  state_path: str | Path | None = None) -> dict[str, Any]:
    """Bracket'i iptal et. Borsa modunda HER İKİ BACAK da iptal edilir.

    İptal risk AZALTIR: ``order_gateway.cancel`` minimal kapısından geçer
    (kill-switch/HALT iptali engellemez).
    """
    acik = acik_bracketler(None if anahtar else symbol, state_path)
    hedefler = ([acik[anahtar]] if anahtar and anahtar in acik
                else ([] if anahtar else list(acik.values())))
    if not hedefler:
        return {"ok": True, "reason_code": "bracket_yok", "iptal_edilen": 0,
                "mod": None, "bacaklar": []}

    iptal = cancel_fn or _varsayilan_cancel(reason)
    simdi = time.strftime("%Y-%m-%dT%H:%M:%S")
    toplam = 0
    basarisiz: list[Any] = []
    modlar: set[str] = set()
    for kayit in hedefler:
        mod = str(kayit.get("mod") or MOD_YEREL)
        modlar.add(mod)
        bacaklar = list(kayit.get("bacaklar") or [])
        for bacak in bacaklar:
            if mod != MOD_BORSA:
                continue                     # yerel bacak: emir yok, sadece defter
            oid = bacak.get("order_id")
            cid = bacak.get("client_order_id")
            if oid in (None, "") and not cid:
                continue
            try:
                sonuc = iptal(oid, cid) or {}
            except Exception as exc:
                sonuc = {"ok": False, "reason_code": type(exc).__name__}
            if sonuc.get("ok"):
                toplam += 1
            else:
                basarisiz.append({"order_id": oid,
                                  "reason_code": sonuc.get("reason_code")})
        _yaz({"tip": "iptal", "anahtar": kayit.get("anahtar"),
              "symbol": kayit.get("symbol"), "mod": mod, "reason": str(reason),
              "at": simdi}, state_path)
    ok = not basarisiz
    return {"ok": ok,
            "reason_code": "bracket_iptal" if ok else "bracket_iptal_basarisiz",
            "iptal_edilen": toplam, "basarisiz": basarisiz,
            "mod": next(iter(modlar)) if len(modlar) == 1 else MOD_BORSA,
            "modlar": sorted(modlar)}


def bacak_doldu(anahtar: str, *, taraf: str = "hedef",
                cancel_fn: Callable[..., Any] | None = None,
                state_path: str | Path | None = None) -> dict[str, Any]:
    """Bir bacak doldu → DİĞER bacak iptal (OCO'nun tek-iptal-eder kuralı).

    Borsa OCO bunu kendisi yapar; bu fonksiyon (a) borsa OCO yanıtı takip
    edilirken emniyet kemeri, (b) yerel modda tetik sonrası temizliktir.
    """
    kayit = acik_bracketler(None, state_path).get(str(anahtar))
    if kayit is None:
        return {"ok": False, "reason_code": "bracket_yok", "bacaklar": []}
    iptal = cancel_fn or _varsayilan_cancel("oco_diger_bacak")
    digerler = [b for b in (kayit.get("bacaklar") or [])
                if str(b.get("taraf")) != str(taraf)]
    iptaller = 0
    basarisiz: list[dict[str, Any]] = []
    for bacak in digerler:
        oid = bacak.get("order_id")
        cid = bacak.get("client_order_id")
        if oid in (None, "") and not cid:
            continue
        try:
            sonuc = iptal(oid, cid) or {}
        except Exception as exc:
            sonuc = {"ok": False, "reason_code": type(exc).__name__}
        if sonuc.get("ok"):
            iptaller += 1
        else:
            basarisiz.append({"order_id": oid,
                              "reason_code": str(sonuc.get("reason_code")
                                                  or "cancel_failed")})
    if basarisiz:
        # P0-51 FAIL-CLOSED — diğer bacak iptal edilemedi: "tetiklendi"
        # YAZILMAZ; bracket AÇIK kalır (sonraki turda yeniden denenir) ve
        # koruma sürücüsü bunu hata sayarak yeni pozisyonu kapatır.
        return {"ok": False, "reason_code": "diger_bacak_iptal_basarisiz",
                "dolan": str(taraf), "diger_bacak_iptal": iptaller,
                "basarisiz": basarisiz, "mod": kayit.get("mod")}
    _yaz({"tip": "tetiklendi", "anahtar": anahtar,
          "symbol": kayit.get("symbol"), "mod": kayit.get("mod"),
          "dolan": str(taraf), "diger_bacak_iptal": iptaller,
          "at": time.strftime("%Y-%m-%dT%H:%M:%S")}, state_path)
    return {"ok": True, "reason_code": "bracket_tetiklendi",
            "dolan": str(taraf), "diger_bacak_iptal": iptaller,
            "mod": kayit.get("mod")}


# ------------------------------------------------------------------ 3) izleme
def _yerel_kapat(symbol: str, qty: float, fiyat: float, reason: str, *,
                 request_fn: Callable[..., Any] | None = None,
                 filters: dict[str, Any] | None = None) -> dict[str, Any]:
    """Stop tetiklendi → PİYASA emriyle kapat (kapatma=True; kill/HALT muaf)."""
    from ui import order_gateway as gw

    # P0-20 — kapatma yolu da sözleşme doğrulamasından geçer (ağa çıkmadan).
    from borsa_bot import signals as _sig
    from ui import sinyal_sozlesmesi as _ss

    try:
        _sinyal = _sig.sinyal_olustur(
            None, symbol=str(symbol), side="SELL", qty=float(qty),
            price=(float(fiyat) if fiyat else None),
            strategy="oco_yerel_kapat", reason=str(reason),
            meta={"kaynak": "oco._yerel_kapat"})
    except _ss.SozlesmeIhlali as _exc:
        _ss.denetime_yaz({**_exc.as_dict(), "symbol": str(symbol)},
                         kaynak="oco._yerel_kapat")
        return {"ok": False, "data": None, "reason_code": _exc.kod,
                "alan": _exc.alan}
    _kapi = _ss.uretim_hatti(_sinyal, kaynak="oco._yerel_kapat")
    if not _kapi["ok"]:
        return {"ok": False, "data": None, "reason_code": _kapi["reason_code"],
                "alan": _kapi["alan"]}
    payload = _ss.emir_yuku(_kapi["sinyal"], tip=2)
    _ref, _age = price_with_age(symbol)
    if _ref <= 0:
        _ref, _age = float(fiyat), 3600.0
    ok, data = gw.send_payload(
        payload, path=gw.ORDER_PATH,
        request_fn=request_fn or _varsayilan_request(),
        strategy="oco_yerel_kapat", symbol=str(symbol), kapatma=True,
        koruma=True, filters=filters, reference_price=_ref,
        reference_age_sec=_age)
    if isinstance(data, dict):
        return {"ok": bool(ok), "data": data,
                "reason_code": str(data.get("msg") or "")}
    return {"ok": bool(ok), "data": data, "reason_code": ""}


def kontrol(symbol: str, fiyat: Any, *,
            kapat_fn: Callable[..., Any] | None = None,
            request_fn: Callable[..., Any] | None = None,
            state_path: str | Path | None = None) -> dict[str, Any]:
    """Yerel bracketleri fiyata göre izle; tetiklenen stop/hedefte kapat.

    Yalnız ``yerel`` moddaki bracketler izlenir — borsa OCO'sunda kararı borsa
    verir. Kapatma başarısızsa bracket AÇIK kalır (sonraki turda yeniden denenir).
    """
    pf = _f(fiyat)
    tetiklenen: list[dict[str, Any]] = []
    kapatilan = 0
    hata = 0
    if pf is None or pf <= 0:
        return {"ok": False, "reason_code": "fiyat_gecersiz",
                "tetiklenen": [], "kapatilan": 0, "hata": 0}
    for anahtar, kayit in list(acik_bracketler(symbol, state_path).items()):
        if str(kayit.get("mod") or "") != MOD_YEREL:
            continue
        stop = _f(kayit.get("stop"))
        hedef = _f(kayit.get("hedef"))
        qty = _f(kayit.get("qty"))
        yon = _yon_normalle(kayit.get("yon")) or "BUY"
        if None in (stop, hedef, qty) or qty <= 0:
            continue
        neden = ""
        if yon == "BUY":
            if pf <= stop:
                neden = "stop"
            elif pf >= hedef:
                neden = "hedef"
        else:
            if pf >= stop:
                neden = "stop"
            elif pf <= hedef:
                neden = "hedef"
        if not neden:
            continue
        kapat = kapat_fn or (lambda s, q, f, r: _yerel_kapat(
            s, q, f, r, request_fn=request_fn))
        try:
            sonuc = kapat(str(kayit.get("symbol") or symbol), qty, pf,
                          f"oco_{neden}") or {}
        except Exception as exc:
            sonuc = {"ok": False, "reason_code": type(exc).__name__}
        if sonuc.get("ok"):
            kapatilan += 1
            tetiklenen.append({"anahtar": anahtar, "neden": neden,
                               "kapatildi": True})
            _yaz({"tip": "tetiklendi", "anahtar": anahtar,
                  "symbol": kayit.get("symbol"), "mod": MOD_YEREL,
                  "dolan": neden, "kapatildi": True,
                  "at": time.strftime("%Y-%m-%dT%H:%M:%S")}, state_path)
        else:
            hata += 1
            tetiklenen.append({"anahtar": anahtar, "neden": neden,
                               "kapatildi": False,
                               "reason_code": sonuc.get("reason_code")})
            # Tetiklendi YAZILMAZ: bracket açık kalır, sonraki turda tekrar denenir.
    return {"ok": hata == 0, "reason_code": "bracket_tetiklendi" if tetiklenen
            else "yok", "tetiklenen": tetiklenen, "kapatilan": kapatilan,
            "hata": hata}


def yeni_pozisyon_kapisi(*, path: str | Path | None = None,
                         koruma_path: str | Path | None = None) -> tuple[bool, str]:
    """P0-51 — OCO durumu belirsizse YENİ POZİSYON açılmaz (fail-closed).

    * OCO bracket defteri okunamaz/bozuksa → ``oco_durumu_okunamadi``.
    * Koruma sürücüsü durum dosyası okunamıyor/bozuksa → ``oco_yoklamasi_belirsiz``.
    * Son turda OCO yoklaması ``ok: false`` yazdıysa (dolum sorgusu ya da
      diğer bacak iptali başarısız) → o turun reason_code'u.
    * Durum dosyası hiç yoksa engelleme yok (sürücü hiç çalışmamış olabilir).
    """
    try:
        kayitlar(path, strict=True)
    except Exception:
        return False, "oco_durumu_okunamadi"
    kp = Path(koruma_path) if koruma_path is not None else Path(KORUMA_STATE)
    if not kp.exists():
        return True, ""
    try:
        veri = json.loads(kp.read_text(encoding="utf-8"))
    except Exception:
        return False, "oco_yoklamasi_belirsiz"
    if not isinstance(veri, dict):
        return False, "oco_yoklamasi_belirsiz"
    oco_r = veri.get("oco")
    if isinstance(oco_r, dict) and oco_r.get("ok") is False:
        return False, str(oco_r.get("reason_code") or "oco_yoklamasi_hata")
    return True, ""


# ------------------------------------------------------------------ 4) durum
def status(state_path: str | Path | None = None) -> dict[str, Any]:
    """Açık bracketler + çökme riski görünürlüğü (panel/denetim için)."""
    acik = acik_bracketler(None, state_path)
    yerel = [v for v in acik.values() if str(v.get("mod")) == MOD_YEREL]
    borsa = [v for v in acik.values() if str(v.get("mod")) == MOD_BORSA]
    uyari = ""
    if yerel:
        uyari = ("yerel koruma aktif: süreç çökerse/kapanırsa "
                 f"{len(yerel)} bracket'in stop-hedefi KAYBOLUR")
    return {
        "acik": len(acik),
        "borsa": len(borsa),
        "yerel": len(yerel),
        "surec_cokerse": "koruma kaybolur (yerel mod)" if yerel
                         else ("borsada kalır (OCO)" if borsa else "—"),
        "uyari": uyari,
        "bracketler": [
            {"anahtar": k, "symbol": v.get("symbol"), "mod": v.get("mod"),
             "stop": v.get("stop"), "hedef": v.get("hedef"), "qty": v.get("qty"),
             "bacak_sayisi": len(v.get("bacaklar") or [])}
            for k, v in acik.items()
        ],
        "reason_codes": list(REASON_CODES),
    }


if __name__ == "__main__":
    print(json.dumps(status(), ensure_ascii=False, indent=2))

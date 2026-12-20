"""P0-16 — KALICI EMİR NİYETİ DEFTERİ: aynı niyet en fazla bir gerçek emir.

Yazma yolu (tek): ``gonder()`` — ``ui/order_gateway.send_payload`` ve
``ui/order_gateway.submit`` yalnız buradan ağa çıkar. İkinci kontrol yok.

Defter: ``users/pending_orders.jsonl`` — append-only olay günlüğü
(P0-14 ``pending_trades.jsonl`` desenine uyar). Her satır bir olaydır;
bir niyetin GÜNCEL durumu o anahtarın son olayıdır.

Durum makinesi::

    gonderiliyor ──> gonderildi ──> dolduruldu
          │              │
          │              └──> iptal
          └──> bilinmiyor ──(mutabakat)──> dolduruldu / gonderildi / iptal
    herhangi ──> reddedildi
    iptal / dolduruldu / reddedildi  → TEKRAR GÖNDERİLMEZ

Niyet anahtarı deterministiktir: ``symbol|side|qty|price|strategy|bucket``
SHA-256 (bucket = çağıranın verdiği bar zamanı ya da 1 dakikalık pencere).
Aynı anahtar ikinci kez gelirse AĞA ÇIKILMAZ; mevcut kaydın durumu döner
(``duplicate: True``).

Bilinmeyen sonuç (timeout, 5xx, bağlantı hatası) → durum ``bilinmiyor``,
client order id saklanır ve KÖRLEMESİNE yeniden gönderim yok: önce
``mutabakat()`` borsaya sorar; dolarsa ``dolduruldu``, açıksa ``gonderildi``,
hiç yoksa ve bekleme süresi geçtiyse AYNI client order id ile TEK yeniden
gönderim hakkı doğar (borsa reddederse ``duplicate``).

Borsa alanları (gerçek adlar): Binance TR → ``newClientOrderId``;
Bybit → ``orderLinkId``. Değer anahtarın ilk 32 hex karakteridir
(Binance TR 32 karakter sınırı, yalnız harf/rakam).

Kısmi dolum: doldurulan kısım ayrı niyet SAYILMAZ; aynı anahtarın
``kalan`` miktarı küçülür (``kismi_dolum``). Yeniden gönderim yalnız kalan
miktarla yapılır → çift sayım yok.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Mapping

ROOT = Path(__file__).resolve().parent.parent
PENDING_ORDERS = ROOT / "users" / "pending_orders.jsonl"

DURUMLAR: tuple[str, ...] = (
    "gonderiliyor", "gonderildi", "bilinmiyor", "dolduruldu", "iptal",
    "reddedildi",
    # F16 — exchange `duplicate` (-2010/-1007/already exists/duplicate) ayrı
    # durum; `ok=true`/gonderildi ile KARIŞTIRILMAZ, `duplicate_intent` iletilir.
    "duplicate",
)
#: Bu durumdaki niyet bir daha gönderilmez.
KAPALI = frozenset({"gonderildi", "dolduruldu", "iptal", "reddedildi", "duplicate"})
#: Yeniden gönderime (aynı client order id) yalnız bu durumdan çıkılabilir.
YENIDEN_DENENEBILIR = frozenset({"bilinmiyor"})

#: Binance TR "Duplicate order sent" ailesi — yeni emir çıkmadı, eskisi duruyor.
DUPLICATE_ISARETLERI = ("duplicate", "-1007", "-2010", "already exists")


def _path(path: str | Path | None) -> Path:
    return Path(path) if path is not None else Path(PENDING_ORDERS)


def _yaz(olay: Mapping[str, Any], path: str | Path | None) -> dict[str, Any]:
    """Tek yazma noktası; başarısızsa açıkça False (fail-closed karar verir)."""
    yol = _path(path)
    try:
        yol.parent.mkdir(parents=True, exist_ok=True)
        with yol.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(dict(olay), ensure_ascii=False, sort_keys=True) + "\n")
            # F17 — atomic append + flush + fsync; harden readback; no
            # blind retry; preserve reservation.
            fh.flush()
            os.fsync(fh.fileno())
    except OSError as exc:
        return {"ok": False, "reason": f"defter_yazilamadi: {type(exc).__name__}: {exc}"}
    return {"ok": True, "reason": ""}


def kayitlar(path: str | Path | None = None) -> list[dict[str, Any]]:
    yol = _path(path)
    try:
        satirlar = yol.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out: list[dict[str, Any]] = []
    for satir in satirlar:
        if not satir.strip():
            continue
        try:
            olay = json.loads(satir)
        except ValueError:
            continue
        if isinstance(olay, dict) and olay.get("key"):
            out.append(olay)
    return out


def durumlar(path: str | Path | None = None) -> dict[str, dict[str, Any]]:
    """Anahtar → son olay (güncel durum)."""
    son: dict[str, dict[str, Any]] = {}
    for olay in kayitlar(path):
        son[str(olay["key"])] = olay
    return son


def durum(key: str, path: str | Path | None = None) -> dict[str, Any] | None:
    return durumlar(path).get(str(key))


def niyet_anahtari(symbol: Any, side: Any, qty: Any, price: Any,
                   strategy: Any = "", bucket: Any = "") -> str:
    """Deterministik niyet kimliği — retry/çökme sonrası AYNI kalır."""
    basis = "|".join(str(x) for x in (str(symbol).upper(), str(side).upper(),
                                      qty, price, strategy, bucket))
    return hashlib.sha256(basis.encode("utf-8")).hexdigest()[:32]


def zaman_bucket(bar_time: Any = None, *, simdi: float | None = None) -> str:
    """Karar zamanı penceresi: bar zamanı varsa o, yoksa 1 dakikalık kova."""
    if bar_time not in (None, ""):
        return str(bar_time)
    return str(int((simdi if simdi is not None else time.time()) // 60))


def client_order_id(key: str) -> str:
    return str(key)[:32]


CID_DESENI = re.compile(r"^[A-Za-z0-9_-]{1,32}$")


def gecerli_client_order_id(cid: Any) -> bool:
    return bool(CID_DESENI.fullmatch(str(cid or "")))


def rezerve(key: str, *, symbol: Any = "", side: Any = "", qty: Any = None,
            price: Any = None, strategy: Any = "", path: str | Path | None = None,
            ttl_s: float = 90.0, simdi: float | None = None,
            venue: str = "", cid: str | None = None) -> dict[str, Any]:
    """Niyeti deftere al. Aynı anahtar veya aynı client order id varsa YENİ EMİR YOK."""
    an = float(simdi if simdi is not None else time.time())
    mevcut = durum(key, path)
    if mevcut is not None:
        eski = str(mevcut.get("state"))
        deneme = int(mevcut.get("attempt", 1) or 1)
        yas = an - float(mevcut.get("ts", an) or an)
        hak = bool(mevcut.get("resend_hakki"))
        eski_cid = str(mevcut.get("client_order_id") or client_order_id(key))
        if eski in YENIDEN_DENENEBILIR and (hak or yas >= ttl_s):
            # Tek yeniden gönderim hakkı (AYNI client order id).
            yaz = _yaz({"key": key, "state": "gonderiliyor", "ts": an,
                        "at": _damga(), "attempt": deneme + 1,
                        "resend": True, "symbol": str(symbol) or mevcut.get("symbol"),
                        "side": str(side) or mevcut.get("side"), "qty": qty,
                        "client_order_id": eski_cid,
                        "venue": str(venue) or str(mevcut.get("venue") or "")}, path)
            if not yaz["ok"]:
                return {"ok": False, "duplicate": False, "state": None,
                        "reason": yaz["reason"], "client_order_id": eski_cid}
            return {"ok": True, "duplicate": False, "state": "gonderiliyor",
                    "client_order_id": eski_cid, "kalan": mevcut.get("kalan", qty),
                    "attempt": deneme + 1, "reason": "yeniden_gonderim"}
        return {"ok": True, "duplicate": True, "state": eski,
                "client_order_id": eski_cid,
                "kalan": mevcut.get("kalan", qty),
                "reason": f"duplicate_intent:{eski}"}
    istenen = str(cid or "").strip()
    if istenen and not gecerli_client_order_id(istenen):
        return {"ok": False, "duplicate": False, "state": None,
                "reason": "gecersiz_client_order_id", "client_order_id": istenen}
    yeni_cid = istenen or client_order_id(key)
    # Aynı client order id başka bir niyet için kullanılamaz (çakışma).
    for diger_key, kayit in durumlar(path).items():
        if str(diger_key) == str(key):
            continue
        if str(kayit.get("client_order_id") or "") == yeni_cid:
            return {"ok": True, "duplicate": True,
                    "state": str(kayit.get("state")),
                    "client_order_id": yeni_cid,
                    "kalan": kayit.get("kalan", qty),
                    "reason": f"client_order_id_cakismasi:{diger_key}"}
    yaz = _yaz({"key": key, "state": "gonderiliyor", "ts": an, "at": _damga(),
                "attempt": 1, "symbol": str(symbol), "side": str(side),
                "qty": qty, "price": price, "strategy": str(strategy),
                "client_order_id": yeni_cid, "venue": str(venue)}, path)
    if not yaz["ok"]:
        return {"ok": False, "duplicate": False, "state": None,
                "reason": yaz["reason"], "client_order_id": yeni_cid}
    return {"ok": True, "duplicate": False, "state": "gonderiliyor",
            "client_order_id": yeni_cid, "attempt": 1, "reason": ""}


def guncelle(key: str, state: str, *, path: str | Path | None = None,
             **detay: Any) -> dict[str, Any]:
    """Durum geçişi (append-only). Bilinmeyen durum reddedilir."""
    if str(state) not in DURUMLAR:
        return {"ok": False, "reason": f"gecersiz_durum:{state}"}
    olay = {"key": str(key), "state": str(state), "ts": time.time(),
            "at": _damga()}
    olay.update({k: v for k, v in detay.items() if v is not None})
    return _yaz(olay, path)


def kismi_dolum(key: str, *, dolan: float, kalan: float,
                path: str | Path | None = None,
                state: str = "gonderildi") -> dict[str, Any]:
    """Kısmi dolum: dolan kısım sayılır, kalan aynı niyette küçülür."""
    return guncelle(key, state, path=path, filled_qty=float(dolan),
                    kalan=float(kalan), partial=True)


def kalan(key: str, path: str | Path | None = None) -> float | None:
    kayit = durum(key, path) or {}
    deger = kayit.get("kalan")
    try:
        return float(deger) if deger is not None else None
    except (TypeError, ValueError):
        return None


def _damga() -> str:
    return datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%S")


def _bilinmiyor_mu(sonuc: Any) -> bool:
    metin = json.dumps(sonuc, ensure_ascii=False, default=str).lower() if not isinstance(sonuc, str) else sonuc.lower()
    # F15 — Türkish `BELİRSİZ` için Unicode `\u0307` + I/İ + BELİRSİZ
    # safe normalize. Shipped `_request` actual output `HTTP 5xx: ... BELİRSİZ`.
    metin = metin.replace("\u0307", "")
    metin = metin.replace("i̇", "i").replace("İ", "i").replace("ı", "i")
    return any(x in metin for x in ("belirsiz", "beli̇rsi̇z", "belİrsiz",
                                    "baglanti hatasi", "bağlantı hatası",
                                    "baglantı", "bağlantı", "timeout",
                                    "timed out", "sonuc_bilinmiyor"))


def _duplicate_mu(sonuc: Any) -> bool:
    metin = json.dumps(sonuc, ensure_ascii=False, default=str).lower() if not isinstance(sonuc, str) else sonuc.lower()
    return any(x in metin for x in DUPLICATE_ISARETLERI)


def siniflandir(ok: bool, sonuc: Any) -> str:
    """Ağ/borsa yanıtı → defter durumu."""
    if ok and isinstance(sonuc, dict):
        kod = sonuc.get("code")
        if kod in (0, None):
            return "gonderildi"
        # code != 0 → hata gövdesi
    if _duplicate_mu(sonuc):
        return "duplicate"
    if _bilinmiyor_mu(sonuc):
        return "bilinmiyor"
    return "reddedildi"


def gonder(*, payload: Mapping[str, Any], sym: str, taraf: str, qty: Any,
           price: Any, strategy: str, request_fn: Callable[..., Any],
           path: str, bar_time: Any = None, defter_path: str | Path | None = None,
           ttl_s: float = 90.0, client_order_id: str | None = None) -> tuple[bool, Any]:
    """TEK gönderim noktası: defter → borsa → durum. Retry YOK.

    İstemci emir kimliği tek doğruluktur: çağıranın verdiği kimlik
    (``client_order_id`` ya da gövdedeki ``newClientOrderId``/``orderLinkId``)
    deftere yazılır, borsaya aynen gider ve yeniden denemede DEĞİŞMEZ.
    Aynı kimlik başka niyet için kullanılamaz (çakışma → ağa çıkılmaz).

    Dönüş biçimi ``(ok, sonuc)`` — çağıranların mevcut sözleşmesi korunur;
    sözlük yanıtlara ``client_order_id``/``duplicate``/``unknown`` eklenir.
    """
    anahtar = niyet_anahtari(sym, taraf, qty, price, strategy,
                             zaman_bucket(bar_time))
    istenen = str(client_order_id or "").strip()
    if not istenen and isinstance(payload, Mapping):
        istenen = str(payload.get("newClientOrderId")
                      or payload.get("orderLinkId")
                      or payload.get("client_order_id") or "").strip()
    _p = str(path or "").lower()
    _bybit_yolu = "bybit" in _p or "/v5/order" in _p
    venue = "bybit" if _bybit_yolu else "binance_tr"
    rez = rezerve(anahtar, symbol=sym, side=taraf, qty=qty, price=price,
                  strategy=strategy, path=defter_path, ttl_s=ttl_s, venue=venue,
                  cid=istenen or None)
    cid = str(rez.get("client_order_id") or istenen or client_order_id(anahtar))
    if not rez.get("ok"):
        reason = str(rez.get("reason") or "")
        if reason == "gecersiz_client_order_id":
            return False, {"code": -1, "msg": "gecersiz_client_order_id",
                           "reason_code": "gecersiz_client_order_id",
                           "sent": False, "reason": reason,
                           "intent_key": anahtar, "client_order_id": cid}
        # FAIL-CLOSED: defter yazılamıyorsa emir çıkmaz.
        return False, {"code": -1, "msg": "idempotency_defteri_yazilamadi",
                       "sent": False, "reason": reason,
                       "intent_key": anahtar, "client_order_id": cid}
    if rez.get("duplicate"):
        neden = str(rez.get("reason") or "")
        cakisma = neden.startswith("client_order_id_cakismasi")
        kod = "client_order_id_cakismasi" if cakisma else "duplicate_intent"
        return False, {"code": -1, "msg": kod, "reason_code": kod,
                       "sent": False, "duplicate": True,
                       "state": rez.get("state"), "reason": neden,
                       "intent_key": anahtar, "client_order_id": cid,
                       "kalan": rez.get("kalan")}

    # Borsa alan adı: Binance TR → newClientOrderId, Bybit → orderLinkId.
    # P0-49 — Bybit yolunda istemci kimliği HER ZAMAN defterin deterministik
    # orderLinkId'sidir: borsa aynı niyeti ikinci kez reddeder, mutabakat aynı
    # kimlikle sorar, TTL sonrası tek resend AYNI kimliği taşır. Bybit
    # gövdesine Binance alanı sızmaz (P0-6).
    yuk = dict(payload)
    if _bybit_yolu:
        yuk["orderLinkId"] = cid
    else:
        yuk["newClientOrderId"] = cid

    try:
        ok, sonuc = request_fn(path, yuk, signed=True, method="POST")
    except Exception as exc:  # timeout / bağlantı koptu → BİLİNMİYOR
        guncelle(anahtar, "bilinmiyor", path=defter_path,
                 hata=type(exc).__name__, client_order_id=cid,
                 symbol=sym, side=taraf, qty=qty, price=price,
                 strategy=strategy, venue=venue)
        return False, {"code": -1, "msg": "sonuc_bilinmiyor", "sent": True,
                       "unknown": True, "intent_key": anahtar,
                       "client_order_id": cid, "hata": type(exc).__name__}

    state = siniflandir(bool(ok), sonuc)
    # P0-49 — mutabakat için symbol/venue/boyut her durum olayında taşınır.
    detay = {"client_order_id": cid, "symbol": sym, "side": taraf, "qty": qty,
             "price": price, "strategy": strategy, "venue": venue}
    if isinstance(sonuc, dict):
        govde = (sonuc.get("data") or {}) if isinstance(sonuc.get("data"), dict) else {}
        if not govde and isinstance(sonuc.get("result"), dict):
            govde = sonuc["result"]      # Bybit v5 zarfı: result{orderId}
        oid = govde.get("orderId") or govde.get("id") or sonuc.get("orderId")
        if oid is not None:
            detay["order_id"] = oid
    guncelle(anahtar, state, path=defter_path, **detay)

    if isinstance(sonuc, dict):
        sonuc = {**sonuc, "intent_key": anahtar, "client_order_id": cid,
                 "defter_state": state,
                 "duplicate": False, "unknown": False}
    if state == "duplicate":
        # F16 — exchange duplicate ayrı `duplicate_intent`; no new order.
        if isinstance(sonuc, dict):
            sonuc = {**sonuc, "intent_key": anahtar, "client_order_id": cid,
                     "defter_state": "duplicate", "duplicate": True}
            sonuc.setdefault("reason_code", "duplicate_intent")
            sonuc.setdefault("msg", "duplicate_intent (borsa): emir zaten kayıtlı")
        else:
            sonuc = {"msg": str(sonuc), "reason_code": "duplicate_intent",
                     "duplicate": True, "intent_key": anahtar,
                     "client_order_id": cid, "defter_state": "duplicate"}
        return False, sonuc
    if state == "bilinmiyor":
        # Bilinmeyen sonuçta körlemesine resend YOK; çağıran mutabakat ister.
        # F15 — plain string 5xx `BELİRSİZ` sonuç: `client_order_id` korunur,
        # `mutabakat` (bilinmiyor) `QUERY_PATH`/`DETAIL_PATH` ile sorabilir.
        if isinstance(sonuc, dict):
            sonuc = {**sonuc, "intent_key": anahtar, "client_order_id": cid,
                     "defter_state": "bilinmiyor", "unknown": True}
            sonuc.setdefault("msg", "sonuc_bilinmiyor")
        else:
            sonuc = {"msg": str(sonuc), "sent": True, "unknown": True,
                     "intent_key": anahtar, "client_order_id": cid,
                     "defter_state": "bilinmiyor",
                     "hata": str(sonuc)[:300]}
        return False, sonuc
    if state == "reddedildi":
        return False, sonuc
    return True, sonuc


def mutabakat(sorgu: Callable[[str, str], Mapping[str, Any]], *,
              path: str | Path | None = None, simdi: float | None = None,
              ttl_s: float = 90.0) -> dict[str, Any]:
    """``bilinmiyor`` niyetleri borsaya sor; gerekirse tek resend hakkı ver.

    ``sorgu(key, client_order_id)`` şunu döndürmeli:
      ``{"durum": "dolduruldu"|"acik"|"yok"|"hata", ...}``.
    """
    an = float(simdi if simdi is not None else time.time())
    bekleyen = {k: v for k, v in durumlar(path).items()
                if str(v.get("state")) == "bilinmiyor"}
    resend: list[dict[str, Any]] = []
    cozulen = 0
    hata = 0
    for key, kayit in bekleyen.items():
        try:
            cevap = sorgu(key, str(kayit.get("client_order_id") or "")) or {}
        except Exception:
            hata += 1
            continue
        durum = str(cevap.get("durum") or "hata")
        if durum == "dolduruldu":
            guncelle(key, "dolduruldu", path=path, client_order_id=kayit.get("client_order_id"),
                     filled_qty=cevap.get("filled_qty"), order_id=cevap.get("order_id"))
            cozulen += 1
        elif durum == "acik":
            guncelle(key, "gonderildi", path=path, client_order_id=kayit.get("client_order_id"),
                     order_id=cevap.get("order_id"), open=True)
            cozulen += 1
        elif durum == "yok":
            yas = an - float(kayit.get("ts", an) or an)
            if yas >= ttl_s:
                # Yeniden gönderim HAKKI yazılır; emir burada ÇIKMAZ.
                # Hak tek kullanımlıktır: bir sonraki rezerve onu tüketir.
                deneme = int(kayit.get("attempt", 1) or 1) + 1
                yaz = guncelle(key, "bilinmiyor", path=path,
                               client_order_id=kayit.get("client_order_id"),
                               resend_hakki=True, attempt=deneme,
                               symbol=kayit.get("symbol"), side=kayit.get("side"),
                               qty=kayit.get("kalan", kayit.get("qty")),
                               price=kayit.get("price"),
                               strategy=kayit.get("strategy"),
                               venue=kayit.get("venue"))
                if yaz.get("ok"):
                    resend.append({"key": key,
                                   "client_order_id": kayit.get("client_order_id"),
                                   "qty": kayit.get("kalan", kayit.get("qty")),
                                   "attempt": deneme})
        else:
            hata += 1
    return {"ok": hata == 0, "cozulen": cozulen, "resend": resend,
            "bekleyen": len(bekleyen) - cozulen, "hata": hata}


def ozet(path: str | Path | None = None) -> dict[str, Any]:
    """Defter özeti — panel/denetim için (sayı üretmez, defteri okur).

    Idempotentlik kanıtı: niyet sayısı, client order id tekilliği, yeniden
    gönderim sayısı ve durum dağılımı. Sır/anahtar değeri içermez.
    """
    son = durumlar(path)
    sayim = {d: 0 for d in DURUMLAR}
    cid_sayim: dict[str, int] = {}
    yeniden = 0
    denemeler = 0
    for kayit in son.values():
        d = str(kayit.get("state"))
        if d in sayim:
            sayim[d] += 1
        cid = str(kayit.get("client_order_id") or "")
        if cid:
            cid_sayim[cid] = cid_sayim.get(cid, 0) + 1
        try:
            deneme = int(kayit.get("attempt", 1) or 1)
        except (TypeError, ValueError):
            deneme = 1
        denemeler += deneme
        if deneme > 1:
            yeniden += 1
    cakisan = sum(1 for n in cid_sayim.values() if n > 1)
    return {"ok": True, "niyet": len(son), "durumlar": sayim,
            "bilinmiyor": [k for k, v in son.items()
                           if str(v.get("state")) == "bilinmiyor"],
            "client_order_id_tekil": len(cid_sayim),
            "client_order_id_cakismasi": cakisan,
            "yeniden_gonderim": yeniden, "denemeler": denemeler}

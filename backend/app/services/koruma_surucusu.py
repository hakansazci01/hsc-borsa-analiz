"""P0-27 — SÜREÇTEN BAĞIMSIZ KORUMA SÜRÜCÜSÜ (sunucu tarafı).

Sorun: `ui.oco.kontrol`, `ui.oco.bacak_doldu`, `ui.oco.status` çağrıları
panel/tarayıcı döngüsünden tetikleniyordu. Panel kapandığında ya da süreç
çöktüğünde koruma izlemesi duruyordu.

Çözüm: bu modül kendi sürecinde DURMADAN çalışan bir tur döngüsüdür:

  * `baslat()` ilk turda bir kez BORSA ile yerel bracket defterini mutabakat
    eder; sonra `aralik_sn` aralığıyla turları tekrarlar (varsayılan: süresiz).
  * Uyuşmazlıkta BORSA doğru kabul edilir: yerel kayıt düzeltilir, fark
    `ui.audit_log` defterine yazılır.
  * `koruma_ile_ac()` pozisyonu açar, stop-hedefi BORSAYA gönderir; borsa
    bracket'i reddederse pozisyon PİYASA emriyle kapatılır (fail-closed).

Borsa okuma yolu: repoda doğrulanmış tek emir okuma ucu yoktur
(`order_gateway` yalnız POST gönderir). Uç UYDURULMAZ; çağıran okuma
fonksiyonlarını verir:

  * `borsa_acik_emirler(symbol) -> set[order_id] | None`
  * `bacak_sorgu(order_id) -> {"durum": "dolduruldu"|"acik"|"yok"|"hata"}`

Okuma fonksiyonu verilmezse sürücü bunu raporda `borsa_okunamadi` yazar ve
yerel kayda DOKUNMAZ (fail-safe: bilinmeyen durumda yerel kayıt bozulmaz).

Fiyat: `tur()` açık bracket'i olan her sembol için yerel son fiyatı
(`users/btc_asistan_state*.json`) okur ve `oco.kontrol` ile izler. Fiyat
`FIYAT_MAX_YAS_SN` saniyeden eskiyse BAYAT sayılır ve izleme atlanır.

Kullanım (ayrı süreç, durmadan):
    PYTHONPATH="backend;." python -m app.services.koruma_surucusu --surekli
    PYTHONPATH="backend;." python -m app.services.koruma_surucusu --tek-tur
    PYTHONPATH="backend;." python -m app.services.koruma_surucusu --durum
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import os
import sys
import time
from pathlib import Path
from typing import Any, Callable

_log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[3]
#: Sürücünün son tur raporu — "sürücü yaşıyor mu" sorusunun tek kanıtı.
STATE = ROOT / "users" / "koruma_surucusu.json"
#: TEK ÖRNEK kilidi: iki sürücü aynı bracket'i iki kez kapatmasın, iki kez
#: durum yazmasın. Çökmüş sürücünün kilidi PID ölü olduğu için devralınır.
LOCK = ROOT / "users" / "KORUMA_SURUCUSU.lock"

KOD_BORSA_OKUNAMADI = "borsa_okunamadi"
KOD_UYUMLU = "uyumlu"
KOD_DUZELTILDI = "duzeltildi"
KOD_DOLDU = "doldu"

#: Yerel fiyat kaynağı — panel süreçlerinin yazdığı son fiyat dosyaları.
#: Sürücü bu dosyalardan TAZE fiyat okur: ağ yok, emir yok.
FIYAT_DIZIN = ROOT / "users"
FIYAT_DOSYA_DESENI = "btc_asistan_state*.json"
#: Bu yaştan eski fiyat BAYAT sayılır; sürücü o sembolü fiyatsız izler.
FIYAT_MAX_YAS_SN = 300.0

#: Bacak sorgusunun "emir borsada duruyor" sayılan durumları.
_ACIK_DURUMLAR = ("acik", "yeni", "kismi_doldu", "partial")
#: Bacak sorgusunun "bilinmiyor, yerel kayda dokunma" sayılan durumları.
_BILINMEYEN_DURUMLAR = ("hata", "bilinmiyor", "unknown", "")


def _simdi() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


# ------------------------------------------------------- yerel fiyat kaynağı
def fiyat_oku(symbol: str, *, dizin: Any = None,
              simdi: float | None = None) -> dict[str, Any]:
    """Sembolün TAZE yerel fiyatını oku (ağ yok, emir yok, sır yok).

    Kaynak: ``users/btc_asistan_state*.json`` (``price`` + ``symbol`` +
    ``updated_at``). Yaşı ``FIYAT_MAX_YAS_SN`` üstündeyse dosya BAYAT sayılır
    ve fiyat dönmez — bayat fiyatla stop tetiklenmesin.

    Dönüş: ``ok, fiyat, yas_sn, dosya, symbol, reason_code``.
    """
    hedef = str(symbol or "").upper().strip()
    if not hedef:
        return {"ok": False, "fiyat": None, "yas_sn": None, "dosya": "",
                "symbol": "", "reason_code": "sembol_yok"}
    kok = Path(dizin) if dizin is not None else FIYAT_DIZIN
    an = float(simdi if simdi is not None else time.time())
    en_iyi: dict[str, Any] | None = None
    try:
        dosyalar = sorted(kok.glob(FIYAT_DOSYA_DESENI))
    except OSError:
        dosyalar = []
    for dosya in dosyalar:
        try:
            veri = json.loads(dosya.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(veri, dict):
            continue
        if str(veri.get("symbol") or "").upper().strip() != hedef:
            continue
        try:
            fiyat = float(veri.get("price"))
        except (TypeError, ValueError):
            continue
        if not math.isfinite(fiyat) or fiyat <= 0:
            continue
        yas: float | None
        try:
            yas = round(an - time.mktime(time.strptime(
                str(veri.get("updated_at") or ""), "%Y-%m-%dT%H:%M:%S")), 1)
        except (TypeError, ValueError, OverflowError):
            yas = None
        if yas is not None and yas > FIYAT_MAX_YAS_SN:
            continue                       # BAYAT: bu dosyayla izleme yapılmaz
        aday = {"ok": True, "fiyat": fiyat, "yas_sn": yas,
                "dosya": dosya.name, "symbol": hedef, "reason_code": ""}
        if en_iyi is None or (yas is not None and (
                en_iyi["yas_sn"] is None
                or yas < float(en_iyi["yas_sn"]))):
            en_iyi = aday
    if en_iyi is None:
        return {"ok": False, "fiyat": None, "yas_sn": None, "dosya": "",
                "symbol": hedef, "reason_code": "taze_fiyat_yok"}
    return en_iyi


# ------------------------------------------------------------------ denetim
def _denetim(olay: str, veri: dict[str, Any]) -> bool:
    """Uyuşmazlık/karar izi — `ui.audit_log` (panel denetim defteri)."""
    try:
        from ui import audit_log

        return bool(audit_log.append("system", olay, {
            "decision": "KORUMA",
            "gate": olay.lower(),
            "code": olay.lower(),
            "reason": str(veri.get("neden") or veri.get("sebep") or "")[:120],
            "source": "app.services.koruma_surucusu",
            "symbol": str(veri.get("symbol") or ""),
            "idempotency_key": "koruma:" + str(veri.get("anahtar") or olay),
            **{k: v for k, v in veri.items()
               if k not in ("neden", "sebep", "symbol", "anahtar")},
        }))
    except Exception:                  # denetim yazılamazsa tur DURMAZ
        return False


# ------------------------------------------------------------------ durum I/O
def _durum_yaz(veri: dict[str, Any]) -> bool:
    """Durum dosyasını atomik yaz: geçici dosya + fsync + os.replace.

    Yarıda kalan yazma/çökme eski geçerli raporu bozmaz; okuyucu asla
    yarım JSON görmez. Hata olursa yutulmaz, loglanır.
    """
    tmp: Path | None = None
    try:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        tmp = STATE.with_name(f"{STATE.name}.tmp.{os.getpid()}.{time.time_ns()}")
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(veri, ensure_ascii=False, indent=2))
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, STATE)
        return True
    except OSError as exc:
        _log.warning("DURUM YAZILAMADI: %s: %s", type(exc).__name__, exc)
        try:
            if tmp is not None and tmp.exists():
                tmp.unlink()
        except OSError:
            pass
        return False


def durum() -> dict[str, Any]:
    """Son tur raporu (yoksa/bozuksa güvenli varsayılan `durum_yok`)."""
    try:
        ham = STATE.read_text(encoding="utf-8")
        veri = json.loads(ham)
    except (OSError, ValueError) as exc:
        # Bozuk/NUL/eksik dosya sürücüyü çökertmez; olay kayda geçer.
        _log.warning("DURUM OKUNAMADI/BOZUK (%s): %s — güvenli varsayılan",
                     type(exc).__name__, exc)
        return {"ok": False, "reason_code": "durum_yok", "tur": 0}
    if not isinstance(veri, dict):
        _log.warning("DURUM GEÇERSİZ TİP: %s — güvenli varsayılan",
                     type(veri).__name__)
        return {"ok": False, "reason_code": "durum_yok", "tur": 0}
    return veri


# ------------------------------------------------------------------ mutabakat
def toparla(*, sembol: str | None = None,
            borsa_acik_emirler: Callable[[str], set[str] | None] | None = None,
            bacak_sorgu: Callable[[str], dict[str, Any]] | None = None,
            cancel_fn: Callable[..., Any] | None = None,
            state_path: Any = None) -> dict[str, Any]:
    """Borsa ile yerel bracket kaydını karşılaştır; BORSA doğrudur.

    Her açık `borsa` modlu bracket için: dolan bacak → tetiklendi yazılır;
    emir borsada duruyorsa dokunulmaz; borsada yoksa yerel kayıt iptal edilir
    ve `KORUMA_UYUMSUZ` denetime yazılır. Borsa okunamazsa yerel kayda
    DOKUNULMAZ (`borsa_okunamadi`).
    """
    from ui import oco

    acik = oco.acik_bracketler(sembol, state_path)
    rapor: dict[str, Any] = {"ok": True, "bracket": len(acik),
                             "uyumlu": 0, "duzeltilen": 0, "dolan": 0,
                             "borsa_okunamadi": 0, "korumasiz": 0,
                             "ayrinti": []}

    def _okunamadi(anahtar: str, sym: str, neden: str) -> None:
        rapor["borsa_okunamadi"] += 1
        rapor["ayrinti"].append({"anahtar": anahtar, "symbol": sym,
                                 "karar": KOD_BORSA_OKUNAMADI,
                                 "neden": neden})

    for anahtar, kayit in acik.items():
        sym = str(kayit.get("symbol") or "")
        if str(kayit.get("mod") or "") != oco.MOD_BORSA:
            continue               # yerel mod borsada emir tutmaz
        bacaklar = [b for b in (kayit.get("bacaklar") or [])
                    if b.get("order_id") not in (None, "")]
        if not bacaklar:
            continue

        # 1) Bacak bazlı sorgu varsa onu kullan (en kesin bilgi).
        if bacak_sorgu is not None:
            durumlar: list[str] = []
            for bacak in bacaklar:
                try:
                    cevap = bacak_sorgu(str(bacak["order_id"])) or {}
                except Exception:
                    cevap = {"durum": "hata"}
                durumlar.append(str((cevap or {}).get("durum")
                                    or "bilinmiyor").strip().lower())
            if "dolduruldu" in durumlar:
                taraf = str(bacaklar[durumlar.index("dolduruldu")]
                            .get("taraf") or "hedef")
                sonuc = oco.bacak_doldu(anahtar, taraf=taraf,
                                        cancel_fn=cancel_fn,
                                        state_path=state_path) or {}
                if not sonuc.get("ok"):
                    # P0-51 — diğer bacak iptal edilemedi: çözüldü sayma;
                    # bracket açık kalır, oco_yokla hatayı rapora yazar.
                    _okunamadi(anahtar, sym,
                               str(sonuc.get("reason_code")
                                   or "diger_bacak_iptal_basarisiz"))
                    continue
                rapor["dolan"] += 1
                rapor["ayrinti"].append({"anahtar": anahtar, "symbol": sym,
                                         "karar": KOD_DOLDU, "taraf": taraf})
                _denetim("KORUMA_BACAK_DOLDU", {
                    "anahtar": anahtar, "symbol": sym, "neden": taraf,
                    "at": _simdi()})
                continue
            if any(d in _ACIK_DURUMLAR for d in durumlar):
                rapor["uyumlu"] += 1
                rapor["ayrinti"].append({"anahtar": anahtar, "symbol": sym,
                                         "karar": KOD_UYUMLU})
                continue
            if any(d in _BILINMEYEN_DURUMLAR for d in durumlar):
                _okunamadi(anahtar, sym, "bacak_durumu_bilinmiyor")
                continue
            # Kalan tek hal: tüm bacaklar "yok" → borsa listesiyle teyit et.

        # 2) Borsa açık emir listesi.
        borsa: set[str] | None = None
        if borsa_acik_emirler is not None:
            try:
                borsa = borsa_acik_emirler(sym)
            except Exception:
                borsa = None
        if borsa is None:
            _okunamadi(anahtar, sym, "borsa_acik_emirler_yok")
            continue
        yerel = {str(b.get("order_id")) for b in bacaklar}
        if yerel & {str(x) for x in borsa}:
            rapor["uyumlu"] += 1
            rapor["ayrinti"].append({"anahtar": anahtar, "symbol": sym,
                                     "karar": KOD_UYUMLU})
            continue

        # 3) Borsada yok, dolmadı → BORSA doğru: yerel kaydı düzelt.
        #    İptal AĞA ÇIKMAZ: borsada iptal edilecek emir yok.
        oco.bracket_iptal(anahtar, reason="borsa_toparlama",
                          cancel_fn=lambda *a, **k: {"ok": True},
                          state_path=state_path)
        rapor["duzeltilen"] += 1
        rapor["korumasiz"] += 1     # pozisyon korumasız kalmış olabilir
        rapor["ayrinti"].append({"anahtar": anahtar, "symbol": sym,
                                 "karar": KOD_DUZELTILDI,
                                 "korumasiz_olabilir": True})
        _denetim("KORUMA_UYUMSUZ", {
            "anahtar": anahtar, "symbol": sym,
            "neden": "borsada acik emir yok, yerel kayit acikti",
            "yerel": sorted(yerel), "borsa": sorted(str(x) for x in borsa),
            "at": _simdi()})
    return rapor


# ------------------------------------------- P0-49: varsayılan emir sorgusu
#: Aynı anahtar için uyarıyı bir kez yaz (30 sn'lik döngüde log spam yok).
_UYARI_ANAHTARLARI: set[str] = set()


def _uyar_bir_kez(anahtar: str, mesaj: str) -> None:
    if anahtar in _UYARI_ANAHTARLARI:
        return
    _UYARI_ANAHTARLARI.add(anahtar)
    _log.warning(mesaj)
    try:
        from ui import autonomous_ops as ops

        ops._log(mesaj)
    except Exception:
        pass


def _venue_bul(kayit: dict[str, Any]) -> str:
    """Niyet kaydından borsa: önce açık `venue`, yoksa sembol biçimi."""
    v = str(kayit.get("venue") or "").strip().lower()
    if v in ("bybit", "binance_tr"):
        return v
    sym = str(kayit.get("symbol") or "").upper()
    if sym.endswith("_TRY"):
        return "binance_tr"
    if sym.endswith("USDT"):
        return "bybit"
    return ""


def _bybit_exchange():
    """Bybit sorgu istemcisi (lazy; anahtarlar yalnız istek anında okunur)."""
    from borsa_bot.config import Config
    from borsa_bot.exchanges.bybit import BybitExchange

    return BybitExchange(Config())


def _binance_tr_configured() -> bool:
    from ui import binance_tr_bot as b

    return bool(b.configured())


def _sorgu_bybit(sym: str, cid: str) -> dict[str, Any]:
    """Bybit v5: orderLinkId ile önce açık emirler, sonra emir geçmişi."""
    ex = _bybit_exchange()
    if not ex._configured():
        return {"durum": "hata", "reason": "bybit_anahtari_yok"}
    params = {"category": ex.CATEGORY, "symbol": ex._symbol(sym),
              "orderLinkId": cid}
    for yol in (ex.REALTIME_PATH, ex.ORDER_HISTORY_PATH):
        ok, veri = ex._request(yol, dict(params), signed=True, method="GET")
        # Sorgu hatası "yok" SAYILMAZ (fail-closed: resend hakkı doğmaz).
        if not ok or not isinstance(veri, dict):
            return {"durum": "hata"}
        if veri.get("retCode") not in (0, None):
            return {"durum": "hata"}
        rows = [r for r in ((veri.get("result") or {}).get("list") or [])
                if isinstance(r, dict)]
        if not rows:
            continue
        row = rows[0]
        durum = str(row.get("orderStatus") or "").strip().lower()
        try:
            dolan = float(row.get("cumExecQty") or 0)
        except (TypeError, ValueError):
            dolan = 0.0
        oid = row.get("orderId")
        if durum in ("filled", "fille"):
            return {"durum": "dolduruldu", "filled_qty": dolan, "order_id": oid}
        if durum in ("new", "partiallyfilled", "untriggered", "created",
                     "active"):
            return {"durum": "acik", "order_id": oid, "filled_qty": dolan}
        if durum in ("cancelled", "canceled", "rejected", "deactivated",
                     "partiallyfilledcanceled"):
            if dolan > 0:
                return {"durum": "dolduruldu", "filled_qty": dolan,
                        "order_id": oid}
            return {"durum": "yok"}   # emir yok, dolum yok → TTL sonrası tek resend
        return {"durum": "hata"}
    return {"durum": "yok"}            # iki sorgu da OK, kayıt yok


def _sorgu_binance_tr(cid: str) -> dict[str, Any]:
    """Binance TR: clientId ile emir sorgusu (QUERY_PATH)."""
    from ui import order_gateway as gw

    if not _binance_tr_configured():
        return {"durum": "hata", "reason": "binance_tr_anahtari_yok"}
    ok, veri = gw.read_query(gw.QUERY_PATH, {"clientId": cid})
    if not ok or not isinstance(veri, dict):
        return {"durum": "hata"}
    if veri.get("code") not in (0, None):
        return {"durum": "hata"}
    ic = veri.get("data")
    if not isinstance(ic, dict) or not (ic.get("orderId") or ic.get("id")):
        return {"durum": "yok"}
    try:
        dolan = float(ic.get("executedQty") or ic.get("cumQty") or 0)
    except (TypeError, ValueError):
        dolan = 0.0
    durum = str(ic.get("status") or ic.get("orderStatus") or "").strip().lower()
    oid = ic.get("orderId") or ic.get("id")
    if durum in ("filled", "fille"):
        return {"durum": "dolduruldu", "filled_qty": dolan, "order_id": oid}
    if durum in ("new", "partially_filled", "partiallyfilled", "open",
                 "pending_new"):
        return {"durum": "acik", "order_id": oid, "filled_qty": dolan}
    if durum in ("canceled", "cancelled", "expired", "rejected"):
        if dolan > 0:
            return {"durum": "dolduruldu", "filled_qty": dolan, "order_id": oid}
        return {"durum": "yok"}
    if dolan > 0:
        return {"durum": "acik", "order_id": oid, "filled_qty": dolan}
    return {"durum": "hata"}          # tanınmayan durum: bilinmiyor kalır


def varsayilan_emir_sorgu(key: str, cid: str) -> dict[str, Any]:
    """P0-49 — ``bilinmiyor`` niyeti doğru borsaya sorar (mutabakat callback'i).

    Kayıt defterden okunur (venue/symbol). Sorgu yapılamazsa ``hata`` döner:
    belirsizlik ``yok`` SAYILMAZ, TTL sonrası resend hakkı DOĞMAZ (fail-closed).
    """
    if not cid:
        return {"durum": "hata"}
    try:
        from ui import emir_defteri as ed

        kayit = ed.durum(key) or {}
    except Exception:
        return {"durum": "hata"}
    venue = _venue_bul(kayit)
    if venue == "bybit":
        try:
            return _sorgu_bybit(str(kayit.get("symbol") or ""), cid)
        except Exception as exc:
            _log.warning("EMİR MUTABAKATI HATA (bybit): %s", type(exc).__name__)
            return {"durum": "hata"}
    if venue == "binance_tr":
        try:
            return _sorgu_binance_tr(cid)
        except Exception as exc:
            _log.warning("EMİR MUTABAKATI HATA (binance_tr): %s",
                         type(exc).__name__)
            return {"durum": "hata"}
    _uyar_bir_kez(f"venue:{key}",
                  f"MUTABAKAT ÇALIŞMIYOR: niyet {str(key)[:8]} için borsa "
                  "kimliği yok — bilinmiyor durumda kalır")
    return {"durum": "hata"}


# ------------------------------------------- P0-51: OCO bacak dolum yoklaması
def _log_uyari(mesaj: str) -> None:
    """Uyarıyı standart loga ve operasyon loguna yaz (sessiz hata yok)."""
    _log.warning(mesaj)
    try:
        from ui import autonomous_ops as ops

        ops._log(mesaj)
    except Exception:
        pass


def varsayilan_bacak_sorgu(order_id: Any) -> dict[str, Any]:
    """P0-51 — borsa OCO bacağının durumunu Binance TR emir detayından oku.

    Sorgu başarısız/boşsa ``hata`` döner; ``yok`` DEMEZ (fail-closed: bu
    belirsizlikte tetikleme ve yeni pozisyon kararı verilmez).
    """
    oid = str(order_id or "").strip()
    if not oid:
        return {"durum": "hata", "reason_code": "order_id_yok"}
    try:
        from ui import order_gateway as gw

        if not _binance_tr_configured():
            return {"durum": "hata", "reason_code": "binance_tr_anahtari_yok"}
        ok, veri = gw.read_query(gw.DETAIL_PATH, {"orderId": oid})
    except Exception as exc:
        return {"durum": "hata", "reason_code": type(exc).__name__}
    if not ok or not isinstance(veri, dict):
        return {"durum": "hata"}
    if veri.get("code") not in (0, None):
        return {"durum": "hata"}
    ic = veri.get("data") if isinstance(veri.get("data"), dict) else {}
    if not ic or not (ic.get("orderId") or ic.get("id")):
        return {"durum": "hata", "reason_code": "emir_detayi_yok"}
    try:
        dolan = float(ic.get("executedQty") or ic.get("cumQty") or 0)
    except (TypeError, ValueError):
        dolan = 0.0
    durum = str(ic.get("status") or ic.get("orderStatus") or "").strip().lower()
    if durum in ("filled", "fille"):
        return {"durum": "dolduruldu", "filled_qty": dolan,
                "order_id": ic.get("orderId") or ic.get("id") or oid}
    if durum in ("new", "partially_filled", "partiallyfilled", "open",
                 "pending_new"):
        return {"durum": "acik", "filled_qty": dolan}
    if durum in ("canceled", "cancelled", "expired", "rejected",
                 "deactivated"):
        return {"durum": "iptal", "filled_qty": dolan}
    return {"durum": "hata", "filled_qty": dolan}


def oco_yokla(*, state_path: Any = None, symbol: str | None = None,
              bacak_sorgu: Callable[[str], dict[str, Any]] | None = None,
              cancel_fn: Callable[..., Any] | None = None) -> dict[str, Any]:
    """P0-51 — açık OCO bracketlerini yokla; dolan bacak → diğer bacak iptal.

    Yerel mod (Bybit spot) borsada emir tutmaz: fiyatla `oco.kontrol` izler,
    süreç çökerse koruma kaybolur; bu her turda `uyari` olarak görünür.
    Borsa modunda bacak durumu okunamazsa ya da diğer bacak iptal edilemezse
    ``ok: False`` + ``hata`` artar; bracket açık kalır, sonraki turda yeniden
    denenir ve yeni pozisyon kapısı (`oco.yeni_pozisyon_kapisi`) bunu görür.
    """
    from ui import oco

    rapor: dict[str, Any] = {"ok": True, "acik": 0, "borsa": 0, "yerel": 0,
                             "dolan": [], "iptal": [], "hata": 0,
                             "uyari": []}
    try:
        acik = oco.acik_bracketler(symbol, state_path, strict=True)
    except Exception as exc:
        mesaj = ("OCO YOKLAMASI ÇALIŞMIYOR: OCO durumu okunamadı "
                 f"({type(exc).__name__}) — yeni pozisyon açılamaz")
        _log_uyari(mesaj)
        rapor.update({"ok": False, "hata": 1,
                      "reason_code": "oco_durumu_okunamadi",
                      "uyari": [mesaj]})
        return rapor
    rapor["acik"] = len(acik)
    for anahtar, kayit in acik.items():
        mod = str(kayit.get("mod") or oco.MOD_YEREL)
        if mod == oco.MOD_YEREL:
            rapor["yerel"] += 1
            _uyar_bir_kez(
                f"oco_yerel:{anahtar}",
                f"YEREL OCO KORUMASI: {str(anahtar)[:8]} borsada değil — "
                "süreç çökerse stop-hedef KAYBOLUR")
            rapor["uyari"].append("yerel koruma: süreç çökerse stop-hedef kaybolur")
            continue
        rapor["borsa"] += 1
        if bacak_sorgu is None:
            # Sorgu bağlı değilse sessizce geçme.
            if not rapor.get("atlandi"):
                _log_uyari("OCO BACAK YOKLAMASI ÇALIŞMIYOR: bacak_sorgu verilmedi")
            rapor["atlandi"] = "bacak_sorgu yok"
            continue
        bacaklar = [b for b in (kayit.get("bacaklar") or [])
                    if isinstance(b, dict)]
        if not bacaklar:
            rapor["hata"] += 1
            rapor["ok"] = False
            rapor.setdefault("reason_code", "oco_bacak_kimligi_yok")
            mesaj = (f"OCO {str(anahtar)[:8]}: bacak kimliği yok — "
                     "dolum yoklanamıyor")
            rapor["uyari"].append(mesaj)
            _log_uyari(mesaj)
            continue
        dolan_taraf = ""
        hata_var = False
        for bacak in bacaklar:
            oid = bacak.get("order_id")
            if oid in (None, ""):
                hata_var = True
                rapor["hata"] += 1
                rapor["ok"] = False
                rapor.setdefault("reason_code", "oco_bacak_kimligi_yok")
                mesaj = (f"OCO {str(anahtar)[:8]} {bacak.get('taraf')}: "
                         "order_id yok — durum okunamadı")
                rapor["uyari"].append(mesaj)
                _log_uyari(mesaj)
                continue
            try:
                cevap = bacak_sorgu(str(oid)) or {}
            except Exception as exc:
                cevap = {"durum": "hata", "reason_code": type(exc).__name__}
            durum = str(cevap.get("durum") or "hata").strip().lower()
            if durum == "dolduruldu":
                dolan_taraf = str(bacak.get("taraf") or "hedef")
                break
            if durum in ("acik", "yeni", "kismi_doldu", "partial"):
                continue
            hata_var = True
            rapor["hata"] += 1
            rapor["ok"] = False
            rapor.setdefault(
                "reason_code",
                "oco_bacak_durumu_belirsiz" if durum in ("hata", "bilinmiyor", "")
                else "oco_bacak_iptal")
            mesaj = (f"OCO {str(anahtar)[:8]} {bacak.get('taraf')}: "
                     f"bacak durumu={durum} — tetikleme yok")
            rapor["uyari"].append(mesaj)
            _log_uyari(mesaj)
        if dolan_taraf:
            try:
                sonuc = oco.bacak_doldu(anahtar, taraf=dolan_taraf,
                                        cancel_fn=cancel_fn,
                                        state_path=state_path) or {}
            except Exception as exc:
                sonuc = {"ok": False, "reason_code": type(exc).__name__}
            if sonuc.get("ok"):
                rapor["dolan"].append({"anahtar": anahtar, "dolan": dolan_taraf,
                                       "diger_bacak_iptal":
                                           sonuc.get("diger_bacak_iptal", 0)})
                rapor["iptal"].append({"anahtar": anahtar, "dolan": dolan_taraf,
                                       "iptal": sonuc.get("diger_bacak_iptal", 0)})
            else:
                rapor["hata"] += 1
                rapor["ok"] = False
                rapor["reason_code"] = str(sonuc.get("reason_code")
                                           or "diger_bacak_iptal_basarisiz")
                mesaj = (f"OCO {str(anahtar)[:8]} {dolan_taraf} doldu ama "
                         f"diğer bacak iptal edilemedi ({rapor['reason_code']}) — "
                         "bracket AÇIK, yeni pozisyon kapalı")
                rapor["uyari"].append(mesaj)
                _log_uyari(mesaj)
        elif hata_var:
            continue
    return rapor


# ------------------------------------------------------------------ tek tur
def tek_tur(*, sembol: str | None = None, fiyat: Any = None,
            borsa_acik_emirler: Callable[[str], set[str] | None] | None = None,
            bacak_sorgu: Callable[[str], dict[str, Any]] | None = None,
            emir_sorgu: Callable[[str, str], dict[str, Any]] | None = None,
            cancel_fn: Callable[..., Any] | None = None,
            kontrol_fn: Callable[..., Any] | None = None,
            state_path: Any = None, simdi: float | None = None) -> dict[str, Any]:
    """Bir koruma turu: mutabakat + yerel izleme + niyet defteri eşleşmesi."""
    onceki = durum()
    tur = int(onceki.get("tur") or 0) + 1
    an = float(simdi if simdi is not None else time.time())
    rapor: dict[str, Any] = {"ok": True, "tur": tur, "at": round(an, 3),
                             "baslangic": tur == 1}

    # P0-51 — OCO bacak dolum yoklaması ÖNCE: dolan bacak → diğer bacak iptal.
    # Toparlama bundan sonra kalan açık bracket'leri borsa ile eşitler.
    try:
        rapor["oco"] = oco_yokla(state_path=state_path, symbol=sembol,
                                 bacak_sorgu=bacak_sorgu, cancel_fn=cancel_fn)
    except Exception as exc:
        rapor["oco"] = {"ok": False, "hata": 1,
                        "reason_code": type(exc).__name__,
                        "uyari": [f"OCO yoklaması istisna: {type(exc).__name__}"]}
        _log.warning("OCO YOKLAMASI HATA: %s", type(exc).__name__)

    rapor["toparlama"] = toparla(sembol=sembol,
                                 borsa_acik_emirler=borsa_acik_emirler,
                                 bacak_sorgu=bacak_sorgu, cancel_fn=cancel_fn,
                                 state_path=state_path)

    if fiyat is not None and sembol:
        try:
            from ui import oco

            rapor["yerel_izleme"] = (kontrol_fn or oco.kontrol)(
                sembol, fiyat, state_path=state_path)
        except Exception as exc:
            rapor["yerel_izleme"] = {"ok": False,
                                     "reason_code": type(exc).__name__}

    if emir_sorgu is not None:
        try:
            from ui import emir_defteri

            rapor["mutabakat"] = emir_defteri.mutabakat(emir_sorgu,
                                                        path=state_path)
        except Exception as exc:
            rapor["mutabakat"] = {"ok": False,
                                  "reason_code": type(exc).__name__}
    else:
        # P0-49 — sorgu bağlanmamışsa mutabakatın ÇALIŞMADIĞI açıkça logsun.
        _log.warning("MUTABAKAT ÇALIŞMIYOR: emir_sorgu verilmedi — "
                     "bilinmiyor emirler borsaya sorulmuyor")
        rapor["mutabakat"] = {"ok": True, "atlandi": "emir_sorgu yok"}

    rapor["ok"] = (bool(rapor["toparlama"].get("ok"))
                   and bool(rapor.get("mutabakat", {}).get("ok", True))
                   and bool(rapor.get("oco", {}).get("ok", True)))
    _durum_yaz(rapor)
    return rapor


# --------------------------------------------------- sembol sembol tek tur
def _birlestir(turlar: list[dict[str, Any]]) -> dict[str, Any]:
    """Sembol turlarının `toparlama` sayaçlarını TEK raporda birleştir."""
    birlesik: dict[str, Any] = {"ok": True, "bracket": 0, "uyumlu": 0,
                                "duzeltilen": 0, "dolan": 0,
                                "borsa_okunamadi": 0, "korumasiz": 0,
                                "ayrinti": []}
    for tur_rapor in turlar:
        parca = tur_rapor.get("toparlama") or {}
        for anahtar in ("bracket", "uyumlu", "duzeltilen", "dolan",
                        "borsa_okunamadi", "korumasiz"):
            try:
                birlesik[anahtar] += int(parca.get(anahtar) or 0)
            except (TypeError, ValueError):
                continue
        birlesik["ayrinti"].extend(list(parca.get("ayrinti") or []))
        if not parca.get("ok", True):
            birlesik["ok"] = False
    return birlesik


def _birlestir_oco(turlar: list[dict[str, Any]]) -> dict[str, Any]:
    """Sembol turlarının `oco` sayaç/uyarılarını TEK raporda birleştir."""
    birlesik: dict[str, Any] = {"ok": True, "acik": 0, "borsa": 0,
                                "yerel": 0, "dolan": [], "iptal": [],
                                "hata": 0, "uyari": []}
    for tur_rapor in turlar:
        o = tur_rapor.get("oco") or {}
        for anahtar in ("acik", "borsa", "yerel", "hata"):
            try:
                birlesik[anahtar] += int(o.get(anahtar) or 0)
            except (TypeError, ValueError):
                continue
        for anahtar in ("dolan", "iptal", "uyari"):
            birlesik[anahtar].extend(list(o.get(anahtar) or []))
        if o.get("ok") is False:
            birlesik["ok"] = False
            if not birlesik.get("reason_code"):
                birlesik["reason_code"] = str(o.get("reason_code") or "oco_hata")
        if o.get("atlandi"):
            birlesik["atlandi"] = o["atlandi"]
    return birlesik


def tur(*, state_path: Any = None, simdi: float | None = None,
        fiyat_oku_fn: Callable[..., dict[str, Any]] | None = None,
        sembol: str | None = None, **kw: Any) -> dict[str, Any]:
    """Bir sürücü turu: AÇIK BRACKET'İ OLAN HER SEMBOLÜ ayrı ayrı izle.

    Fiyat yerel dosyadan okunur (`fiyat_oku`). Taze fiyat yoksa o sembol
    fiyatsız taranır: `yerel_izleme` atlanır, yerel kayda DOKUNULMAZ.
    Tek sembol/boş defter durumunda davranış `tek_tur` ile aynıdır.
    """
    from ui import oco

    kw.pop("fiyat", None)                  # fiyatı bu fonksiyon belirler
    # P0-49 — sürücü turunda ``bilinmiyor`` niyetler varsayılan sorguyla çözülür.
    kw.setdefault("emir_sorgu", varsayilan_emir_sorgu)
    # P0-51 — OCO bacak dolum yoklaması varsayılan emir detayı sorgusuyla yapılır.
    kw.setdefault("bacak_sorgu", varsayilan_bacak_sorgu)
    try:
        acik = oco.acik_bracketler(sembol, state_path)
    except Exception:
        acik = {}
    semboller = sorted({str(k.get("symbol") or "").upper().strip()
                        for k in acik.values()} - {""})
    if not semboller:
        rapor = tek_tur(sembol=sembol, state_path=state_path, simdi=simdi, **kw)
        rapor["semboller"] = []
        rapor["fiyat_kaynagi"] = []
        _durum_yaz(rapor)               # izleme kapsamı raporda GÖRÜNSÜN
        return rapor

    oku = fiyat_oku_fn or fiyat_oku
    turlar: list[dict[str, Any]] = []
    kaynaklar: list[dict[str, Any]] = []
    for sym in semboller:
        try:
            try:
                okuma = oku(sym, simdi=simdi)
            except TypeError:              # dışarıdan verilen basit okuyucu
                okuma = oku(sym)
        except Exception as exc:
            okuma = {"ok": False, "fiyat": None,
                     "reason_code": type(exc).__name__}
        if not isinstance(okuma, dict):
            okuma = {"ok": False, "fiyat": None, "reason_code": "fiyat_yok"}
        okuma = {**okuma, "symbol": sym}
        fiyat = okuma.get("fiyat") if okuma.get("ok") else None
        turlar.append(tek_tur(sembol=sym, fiyat=fiyat, state_path=state_path,
                              simdi=simdi, **kw))
        kaynaklar.append(okuma)

    rapor = dict(turlar[-1])
    rapor["semboller"] = semboller
    rapor["fiyat_kaynagi"] = kaynaklar
    rapor["turlar"] = turlar
    rapor["toparlama"] = _birlestir(turlar)
    rapor["oco"] = _birlestir_oco(turlar)
    rapor["ok"] = all(bool(t.get("ok")) for t in turlar)
    _durum_yaz(rapor)
    return rapor


# ------------------------------------------------------------------ döngü
def baslat(*, aralik_sn: float = 30.0,
           tek_tur_sn: int | None = None,
           dur: Callable[[], bool] | None = None,
           **kw: Any) -> dict[str, Any]:
    """Sürücü döngüsü: BAŞLANGIÇTA BİR KEZ toparla, sonra aralıkla tekrar et.

    `tek_tur_sn=None` → dur() True dönene kadar durmadan çalışır (sunucu
    varsayılanı). İlk tur her zaman bir mutabakat turudur: çökme sonrası
    borsa ile yerel kayıt ilk turda eşitlenir.
    """
    # P0-49 — periyodik sürücü mutabakatı VARSAYILAN sorguyla yapar.
    kw.setdefault("emir_sorgu", varsayilan_emir_sorgu)
    ilk = _guvenli(lambda: tek_tur(**kw))
    son = ilk
    sayi = 1
    # Alt sınır YALNIZ sonsuz sunucu modunda (dur yok) uygulanır: çağıran dur()
    # veriyorsa tur aralığının sorumluluğu çağırandadır (testler 0 kullanır).
    bekleme = max(float(aralik_sn), ARALIK_MIN_SN if dur is None else 0.0)
    while dur is None or not dur():
        if tek_tur_sn is not None and sayi >= int(tek_tur_sn):
            break
        # dur() döngü başında sorulur; bekleme bu sürede kesilmez (aralık
        # çağıranda). Süreç öldürülürse zaten tur ortasında kalmaz.
        _bekle(bekleme)
        son = _guvenli(lambda: tek_tur(**kw))
        sayi += 1
    return {"ok": True, "tur_sayisi": sayi, "ilk": ilk, "son": son,
            "durdu": True}


# ------------------------------------------------------ tek örnek kilidi
def _pid_canli(pid: int) -> bool:
    """PID gerçekten yaşıyor mu? psutil yoksa temkinli davran (yaşıyor)."""
    try:
        import psutil
    except Exception:
        return True
    try:
        proc = psutil.Process(pid)
        return bool(proc.is_running()) and proc.status() != psutil.STATUS_ZOMBIE
    except Exception:
        return False


def _kilit_pid() -> int:
    try:
        return int(LOCK.read_text(encoding="utf-8").strip() or 0)
    except (OSError, ValueError):
        return 0


def kilit_al() -> bool:
    """Tek örnek kilidini al. Başka CANLI sürücü varsa False döner."""
    try:
        LOCK.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        eski = _kilit_pid()
        if eski and _pid_canli(eski):
            return False          # kilit zaten CANLI bir sürücüde (kendimizde de)
        try:
            LOCK.unlink()          # ölü sürücünün bayat kilidi
            fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except OSError:
            return False
    except OSError:
        return True                # kilit yazılamıyorsa çalışmayı engelleme
    try:
        os.write(fd, str(os.getpid()).encode("utf-8"))
    finally:
        os.close(fd)
    return True


def kilit_birak() -> None:
    """Kendi kilidimizi sil (temiz çıkış)."""
    if _kilit_pid() == os.getpid():
        try:
            LOCK.unlink()
        except OSError:
            return


# ---------------------------------------- dayanıklı döngü (durmadan çalışma)
#: Tur aralığının ALT SINIRI. 0/negatif aralık CPU yakan boş döngü olurdu.
ARALIK_MIN_SN = 5.0
#: Hata üst üste gelirse bekleme bu tavana kadar büyür (borsaya yük yok).
BEKLEME_TAVAN_SN = 300.0


def _guvenli(fn: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    """Fonksiyonu çalıştır; istisna olursa hata raporu dön (döngü DURMAZ)."""
    try:
        return fn()
    except Exception as exc:
        return {"ok": False, "reason_code": type(exc).__name__, "tur": 0}


def guvenli_tur(**kw: Any) -> dict[str, Any]:
    """`tur()` çağır; istisna olsa bile sürücü DURMAZ, hata raporu döner.

    Gerekçe: bozuk kayıt/okuma hatası sürücüyü çökertirse watchdog onu
    yeniden başlatır → başlat-düş kısır döngüsü. Burada istisna yutulur,
    durum dosyasına `ok:false` + hata tipi yazılır, döngü devam eder.
    """
    try:
        return tur(**kw)
    except Exception as exc:
        an = float(kw.get("simdi") or time.time())
        rapor: dict[str, Any] = {
            "ok": False, "tur": int(durum().get("tur") or 0),
            "at": round(an, 3), "reason_code": type(exc).__name__,
            "toparlama": {"ok": False, "ayrinti": []},
            "mutabakat": {"ok": False, "reason_code": type(exc).__name__},
            "oco": {"ok": False, "hata": 1, "reason_code": type(exc).__name__,
                    "uyari": ["OCO yoklaması çalışmadı: tur istisnası"]},
            "semboller": [], "fiyat_kaynagi": [],
        }
        _durum_yaz(rapor)
        return rapor


def _bekleme_sn(aralik: float, hata_seri: int) -> float:
    """Sıradaki bekleme: normal aralık, hata varsa üstel geri çekilme."""
    taban = max(float(aralik), ARALIK_MIN_SN)
    if hata_seri <= 0:
        return taban
    return min(taban * (2 ** min(int(hata_seri), 6)), BEKLEME_TAVAN_SN)


def _bekle(sn: float, dur: Callable[[], bool] | None = None) -> None:
    """Kesilebilir bekleme; `dur()` True olur olmaz döner."""
    bitis = time.monotonic() + max(float(sn), 0.0)
    while time.monotonic() < bitis:
        if dur is not None and dur():
            return
        time.sleep(min(0.1, max(bitis - time.monotonic(), 0.0)))


# --------------------------------------------------- giriş + stop (fail-closed)
def koruma_ile_ac(*, giris_fn: Callable[[], dict[str, Any]],
                  bracket_fn: Callable[[], dict[str, Any]],
                  kapat_fn: Callable[[str], dict[str, Any]],
                  simdi: float | None = None) -> dict[str, Any]:
    """Pozisyonu aç, stop-hedefi BORSAYA gönder; reddedilirse pozisyonu KAPAT.

    Gerekçe: borsa OCO/bracket'i reddediyorsa pozisyon korumasız kalır.
    Fail-closed seçildi: korumasız pozisyon tutulmaz, hemen piyasa emriyle
    kapatılır ve olay denetime `KORUMA_YOK_KAPATILDI` olarak yazılır.
    """
    giris = giris_fn() or {}
    if not giris.get("ok"):
        return {"ok": False, "reason_code": "giris_basarisiz", "giris": giris}
    bracket = bracket_fn() or {}
    if bracket.get("ok"):
        return {"ok": True, "reason_code": "stop_borsada", "giris": giris,
                "bracket": bracket}
    neden = str(bracket.get("reason_code") or "bracket_olusturulamadi")
    try:
        kapatma = kapat_fn(neden) or {}
    except Exception as exc:
        kapatma = {"ok": False, "reason_code": type(exc).__name__}
    kapandi = bool(kapatma.get("ok"))
    _denetim("KORUMA_YOK_KAPATILDI", {
        "anahtar": str(giris.get("symbol") or "") or "giris",
        "symbol": str(giris.get("symbol") or ""),
        "neden": f"bracket_red: {neden}",
        "kapatildi": kapandi,
        "at": round(float(simdi if simdi is not None else time.time()), 3)})
    return {"ok": False,
            "reason_code": ("stop_reddedildi_kapatildi" if kapandi
                            else "stop_reddedildi_kapatilamadi"),
            "giris": giris, "bracket": bracket, "kapatma": kapatma}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="P0-27 koruma sürücüsü")
    ap.add_argument("--tek-tur", action="store_true",
                    help="tek tur koş ve çık (ilk tur = mutabakat)")
    ap.add_argument("--surekli", action="store_true",
                    help="durmadan çalış (sunucu/varsayılan mod)")
    ap.add_argument("--durum", action="store_true",
                    help="son tur raporunu yazdır")
    ap.add_argument("--aralik", type=float, default=30.0,
                    help="turlar arası saniye (varsayılan 30)")
    ap.add_argument("--tur", type=int, default=None,
                    help="en fazla tur sayısı (verilmezse süresiz)")
    ns = ap.parse_args(argv)
    if ns.durum:
        print(json.dumps(durum(), ensure_ascii=False, indent=2)[:4000])
        return 0
    if ns.tek_tur:
        print(json.dumps(tur(), ensure_ascii=False, indent=2)[:4000])
        return 0
    # --tur verilmezse DURMADAN çalışır; her turda tek satır ilerleme yazılır.
    def _ilerleme(rapor: dict[str, Any]) -> None:
        print(json.dumps({"tur": rapor.get("tur"),
                          "semboller": rapor.get("semboller"),
                          "toparlama": rapor.get("toparlama"),
                          "mutabakat": rapor.get("mutabakat"),
                          "oco": rapor.get("oco"),
                          "ok": rapor.get("ok")}, ensure_ascii=False),
              flush=True)

    if not kilit_al():
        print(json.dumps({"ok": False,
                          "reason_code": "baska_surucu_calisiyor"},
                         ensure_ascii=False), flush=True)
        return 0
    ilk = guvenli_tur()
    son = ilk
    hata_seri = 0
    _ilerleme(ilk)
    while ns.tur is None or int(son.get("tur") or 0) < ns.tur:
        hata_seri = 0 if son.get("ok") else hata_seri + 1
        _bekle(_bekleme_sn(ns.aralik, hata_seri))
        son = guvenli_tur()
        _ilerleme(son)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

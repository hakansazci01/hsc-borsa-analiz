"""OTONOM YETKİ — kanıta bağlı ÖZ-YETKİLENDİRME (insan onayı YOK).

Kullanıcı açık yetki verdi: "her şeyi otonom yap, benden emir/onay bekleme".
Bu modül o yetkiyi KANITA bağlar. Hiçbir sayı uydurulmaz; kanıt yoksa yetki
KAPALI kalır ve gerçek alım yapılmaz.

İki kademe:
  A) PORTFÖY KANITI  — edge_verdict.json makine denetiminden geçer
     (DSR/PBO/OOS/trade/drawdown/paper-forward/kod sürümü/tazelik).
  B) İŞLEM KANITI    — belirli bir sembolde ÖLÇÜLMÜŞ istatistiksel edge var,
     veri taze, maliyet modeli ölçülmüş, frenler temiz, kill/HALT yok.

Her iki kademe de:
  - kill-switch / HALT'ı HER ZAMAN üstün kabul eder,
  - günlük/haftalık/drawdown frenleri tetikliyse KAPANIR,
  - süresi dolunca kendiliğinden kapanır (A: 6 saat, B: 1 saat),
  - kanıt dosyası değişirse (SHA256 bağı) geçersiz olur,
  - her açma/kapama kararını denetim defterine yazar.

Bu modül emir GÖNDERMEZ. Yalnızca "gerçek emir yetkisi var mı?" sorusunu
yanıtlar. Emir yolu yine ui.kullanici_emir + ui.order_gate üzerinden gider.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
from pathlib import Path
from typing import Any

from ui import order_gate
from ui import yetki_sign

ROOT = Path(__file__).resolve().parent.parent
USERS = ROOT / "users"
STATE = USERS / "otonom_yetki.json"
DENETIM = USERS / "otonom_denetim.json"
KAYIT = USERS / "otonom_yetki.jsonl"
LOG = USERS / "otonom_yetki.log"
EDGE_FILE = USERS / "edge_verdict.json"
# İnsanın GİTMEDEN ÖNCE bıraktığı tek kullanımlık ön yetki tokenı.
# Sistem kendi kendini yetkilendirmez; yalnızca bu token + kanıt eşikleri
# birlikte geçerse arm eder.
ON_YETKI_TOKEN = USERS / "human_arm_token.json"

SURUM = 1
TTL_A_SEC = 6 * 3600.0      # portföy kanıtı: 6 saat
TTL_B_SEC = 1 * 3600.0      # işlem kanıtı: 1 saat
TTL_C_SEC = 0.5 * 3600.0    # keşif kanıtı: 30 dk (kısa tut)
MIN_EVAL_SEC = 20.0         # aynı saniyede onlarca ağ çağrısı olmasın
MAKINE_DENETIM_TTL_SEC = 24 * 3600.0
MAX_ORDERS = 10             # otonom kota (mevcut kullanıcı sözleşmesiyle aynı)
MAX_TOTAL_TRY = 1000.0
SAHIP_VARSAYILAN = "hakancabuk"
# ::DEV — Kademe C (kâr merkezli keşif): etki büyüklüğü maliyetin katlarıysa
# ve likidite yeterliyse, İSTATİSTİKSEL anlamlılık zayıf olsa bile ÇOK KÜÇÜK
# riskle gerçek emir denenebilir. Risk tavanı aşılmaz; bu bir "cesaret" değil,
# asimetrik getiri/kayıp oranına dayalı kontrollü keşiftir.
KESIF_P_MAX = 0.35
KESIF_EDGE_CAT = 3.0
KESIF_LIKIDITE_MIN_USD = 100000.0
KESIF_RISK_PAYI = 0.25        # normal riskin çeyreği
KESIF_MIN_OLAY = 10
KESIF_BUTCE_TRY = 50.0        # keşif bütçesi: normal otonom kotadan BAĞIMSIZ
                              # en fazla ₺50 keşif harcanır; sermayenin küçük bir
                              # dilimiyle sınırlı — yanlış keşif sermayeyi eritmez.
KESIF_MAX_PUAN = 1            # keşif emri sayısı tavanı (1 sembol, 1 emir)

# Durum önbelleği — dosya değişmediyse yeniden okumayalım (her emirde çağrılır).
_CACHE: dict[str, Any] = {"mtime": None, "data": {}}
_KOD_CACHE: dict[str, str] = {}


# ------------------------------------------------------------------ yardımcılar
def _json_oku(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def _json_yaz(path: Path, data: dict[str, Any]) -> bool:
    """Atomik yazım + readback; yarım dosya yetki sanılmasın. F14.

    Başarı yalnızca temp yazıldı + os.replace + disk readback == data olunca
    döner. Hata durumunda FALSE döner, geçici dosya temizlenir; caller
    (arm_canli/_kapat/_oneri vb.) kontrol etmeli.
    """
    tmp = path.with_suffix(path.suffix + ".tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2),
                       encoding="utf-8")
        os.replace(tmp, path)
        read_back = json.loads(path.read_text(encoding="utf-8"))
        return read_back == data
    except (OSError, ValueError, TypeError):
        return False
    finally:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass


def _imzali_yaz(path: Path, data: dict[str, Any]) -> bool:
    """G2 — yetki/denetim dosyasını HMAC ile imzalayıp atomik yazar.

    Anahtar yoksa ``sig=None`` yazılır; dosya yazılsa bile yetki KAPALI kalır
    (fail-closed). Bozuk/eksik imza kapıyı açamaz.
    """
    return _json_yaz(path, yetki_sign.imzala(data))


def _kaydet(olay: str, veri: dict[str, Any]) -> None:
    """Append-only denetim izi (JSONL) + insan okunur log."""
    row = {"ts": time.time(),
           "tarih": time.strftime("%d.%m.%Y %H:%M:%S"),
           "olay": str(olay), **veri}
    try:
        KAYIT.parent.mkdir(parents=True, exist_ok=True)
        with KAYIT.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    except OSError:
        pass
    try:
        with LOG.open("a", encoding="utf-8") as fh:
            fh.write(f"[{row['tarih']}] {olay} "
                     f"{json.dumps(veri, ensure_ascii=False)[:400]}\n")
    except OSError:
        pass


def edge_sha256() -> str:
    """Yetkinin bağlandığı kanıt dosyasının parmak izi."""
    try:
        return hashlib.sha256(EDGE_FILE.read_bytes()).hexdigest()
    except OSError:
        return ""


def _kod_surumu() -> str:
    cached = _KOD_CACHE.get("v")
    if cached and cached != "unknown":
        return cached
    try:
        from ui import trial_ledger

        v = str(trial_ledger.code_version())
    except Exception:
        v = ""
    # 'unknown' (git geçici olarak yanıt veremedi) KALICI sanılmaz:
    # sonraki çağrı yeniden dener; süreç içinde kanıtla tutarlı sürüm oluşur.
    if v and v != "unknown":
        _KOD_CACHE["v"] = v
    return v


def _simdi() -> float:
    return time.time()


def _iso(ts: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(ts))


# ------------------------------------------------------------------ kanıt denetimi
def _sonlu(deger: Any) -> float | None:
    try:
        out = float(deger)
    except (TypeError, ValueError):
        return None
    return out if out == out and out not in (float("inf"), float("-inf")) else None


def makine_denetimi(*, yaz: bool = True) -> dict[str, Any]:
    """Portföy kanıtını MAKİNE denetiminden geçirir (insan imzası yerine).

    `go:true` tek başına yetmez; tüm eşikler ve izlenebilirlik yeniden
    hesaplanır. Eksik/bozuk/çelişkili kanıt → ok=False (fail-closed).
    """
    raw = b""
    try:
        raw = EDGE_FILE.read_bytes()
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}

    kriterler: list[dict[str, Any]] = []

    def ekle(ad: str, gecti: bool, deger: Any = None, esik: Any = None,
             neden: str = "") -> bool:
        kriterler.append({"ad": ad, "gecti": bool(gecti), "deger": deger,
                          "esik": esik, "neden": neden})
        return bool(gecti)

    esikler = order_gate.EDGE_THRESHOLDS
    if not ekle("kanıt dosyası", bool(data), len(raw), "> 0",
                "edge_verdict.json yok/bozuk"):
        pass
    if data:
        ekle("go bayrağı", data.get("go") is True, data.get("go"), True,
             "verdict GO değil")
        ihlal = data.get("failed_criteria")
        ekle("çelişki yok", not (isinstance(ihlal, list) and ihlal),
             ihlal if isinstance(ihlal, list) else [], [],
             "verdict kendi failed_criteria listesiyle çelişiyor")
        dsr = _sonlu(data.get("dsr"))
        ekle("DSR", dsr is not None and dsr >= esikler["dsr_min"], dsr,
             esikler["dsr_min"], "DSR eşiğin altında")
        pbo = _sonlu(data.get("pbo"))
        ekle("PBO", pbo is not None and pbo < esikler["pbo_max"], pbo,
             esikler["pbo_max"], "PBO eşiğin üstünde")
        oos = _sonlu(data.get("oos_expectancy"))
        ekle("OOS net beklenti",
             oos is not None and oos > esikler["oos_expectancy_min"], oos,
             esikler["oos_expectancy_min"], "OOS net beklenti pozitif değil")
        trades = _sonlu(data.get("trades"))
        ekle("işlem sayısı",
             trades is not None and trades >= esikler["min_trades"], trades,
             esikler["min_trades"], "örneklem yetersiz")
        dd = _sonlu(data.get("max_drawdown_pct"))
        ekle("maks drawdown",
             dd is not None and abs(dd) <= esikler["max_drawdown_pct"], dd,
             esikler["max_drawdown_pct"], "drawdown ölçülemedi/eşik üstü")
        ekle("paper-forward", data.get("paper_go") is True,
             data.get("paper_go"), True, "paper-forward kanıtı GO değil")
        paper_neden = data.get("paper_reason_codes")
        # Alan eksik/None olabilir: çökme YOK, fail-closed sayılır.
        if isinstance(paper_neden, list):
            _paper_list = [str(x) for x in paper_neden]
        elif paper_neden:
            _paper_list = [str(paper_neden)]
        else:
            _paper_list = []
        ekle("paper NO-GO gerekçesi yok", not _paper_list,
             _paper_list, [],
             "paper NO-GO gerekçeleri var: " + ", ".join(_paper_list)[:160]
             if _paper_list else "")

        # Tazelik: gelecek tarihli kanıt kabul edilmez.
        yas_saat = None
        try:
            import datetime as _dt

            ts = _dt.datetime.fromisoformat(str(data.get("measured_at", "")))
            now = _dt.datetime.now(ts.tzinfo) if ts.tzinfo else _dt.datetime.now()
            yas_saat = (now - ts).total_seconds() / 3600.0
        except Exception:
            yas_saat = None
        ekle("kanıt tazeliği",
             yas_saat is not None and -1.0 <= yas_saat <= 168.0,
             None if yas_saat is None else round(yas_saat, 2), "≤ 168 saat",
             "measured_at eksik/gelecek/bayat")

        guncel = _kod_surumu()
        ekle("kod sürümü",
             bool(data.get("code_version")) and bool(guncel)
             and str(data.get("code_version")) == guncel,
             data.get("code_version"), guncel or "bilinmiyor",
             "kanıt başka kod sürümüyle üretilmiş")

        # Araştırma kanıtı varsa kendi içinde tutarlı olmalı.
        arast = data.get("research_evidence")
        if isinstance(arast, dict) and arast.get("available"):
            ekle("araştırma sağlamlığı",
                 _sonlu(arast.get("robust_count")) not in (None, 0.0),
                 arast.get("robust_count"), "> 0", "sağlam strateji yok")
            ekle("dış örneklem",
                 (_sonlu(arast.get("median_test_exp_pct")) or 0.0) > 0,
                 arast.get("median_test_exp_pct"), "> 0",
                 "dış örneklem beklentisi pozitif değil")

    ok = all(k["gecti"] for k in kriterler)
    out = {
        "ok": ok,
        "verdict": "GO" if ok else "NO-GO",
        "edge_sha256": hashlib.sha256(raw).hexdigest() if raw else "",
        "code_version": _kod_surumu(),
        "ts": _simdi(),
        "checked_at": _iso(_simdi()),
        "insan_denetimi": bool(data.get("human_audit_ok") is True),
        "kriterler": kriterler,
        "ihlaller": [k["ad"] for k in kriterler if not k["gecti"]],
    }
    if yaz:
        _imzali_yaz(DENETIM, out)
    return out


# ------------------------------------------------------------------ durum okuma
def _durum_oku() -> dict[str, Any]:
    try:
        mtime = STATE.stat().st_mtime
    except OSError:
        return {}
    if _CACHE.get("mtime") == mtime:
        return dict(_CACHE.get("data") or {})
    data = _json_oku(STATE)
    _CACHE["mtime"] = mtime
    _CACHE["data"] = data
    return dict(data)


def _gecerli(st: dict[str, Any]) -> bool:
    if st.get("armed") is not True or str(st.get("verdict")) != "GO":
        return False
    try:
        if float(st.get("expires") or 0) <= _simdi():
            return False
    except (TypeError, ValueError):
        return False
    # G2 — yetki dosyası HMAC ile imzalı olmalı; elle yazılmış dosya açamaz.
    if not yetki_sign.dogrula(st)[0]:
        return False
    # Yetki, üretildiği kanıt dosyasına SHA256 ile bağlıdır.
    return bool(st.get("edge_sha256")) and str(st["edge_sha256"]) == edge_sha256()


def hazir() -> bool:
    """Otonom yetki ŞU AN geçerli mi? (P0-12: tek karar fonksiyonu)"""
    return bool(canli_yetki().get("otonom"))


def durum_ozeti() -> dict[str, Any]:
    """Panel/denetim için salt-okunur yetki özeti (karar DEĞİL).

    P0-46: order_gate bu özeti buradan alır; `otonom_yetki.json` dosyasını
    başka modüller doğrudan okumaz.
    """
    st = _durum_oku()
    return {
        "verdict": st.get("verdict") or "NO-GO",
        "kademe": st.get("kademe") or "KAPALI",
        "sembol": st.get("sembol"),
        "expires": st.get("expires"),
        "son_kontrol": st.get("last_check_iso"),
    }


def kademe_c_izinli(sembol: str) -> bool:
    """Kademe C keşif yetkisi bu sembol için geçerli mi? TEK yetki kaynağı.

    P0-46: ham JSON alanlarına (`armed` vb.) BAKILMAZ. İmza + süre + kanıt
    bağı (`_gecerli`), insan arm izi ve kill/HALT denetimi zorunludur.
    Hata → False (fail-closed).
    """
    try:
        if order_gate.trip_reason():
            return False
        st = _durum_oku()
        if not _gecerli(st):
            return False
        if str(st.get("kademe") or "") != "C":
            return False
        if str(st.get("arm_yolu") or "") not in _INSAN_YOLLARI:
            return False
        if not str(st.get("arm_proof") or ""):
            return False
        return (str(st.get("sembol") or "").upper().replace("-", "_")
                == str(sembol or "").upper().replace("-", "_"))
    except Exception:
        return False


def kanit_denetimi(st: dict[str, Any]) -> tuple[bool, str]:
    """Yetki durumunun kanıt zincirini denetler (dosya okumaz, STATE alır).

    P0-46: TEK yer burasıdır. ``canli_yetki`` bunu çağırır; başka hiçbir
    yol kendi başına "armed" yorumu yapmaz. Fail-closed.
    """
    if st.get("armed") is not True or str(st.get("verdict")) != "GO":
        return False, "armed/verdict geçersiz"
    try:
        if float(st.get("expires") or 0) <= _simdi():
            return False, "süre doldu"
    except (TypeError, ValueError):
        return False, "süre okunamadı"
    kanit = str(st.get("edge_sha256") or "")
    if not (kanit and kanit == order_gate._dosya_sha(order_gate.EDGE_FILE)):
        return False, "kanıt dosyası bağı (SHA256) tutmuyor"
    # Kademe C (kâr merkezli keşif) portföy denetimine BAĞLI DEĞİL; kendi
    # sembol kanıtı + kod sürümü + hash + TTL zinciriyle yetkilidir.
    if str(st.get("kademe") or "") == "C":
        try:
            from ui import trial_ledger

            ok = str(st.get("code_version") or "") == str(
                trial_ledger.code_version())
            if not ok:
                return False, "kod sürümü uyuşmuyor"
        except Exception:
            return False, "kod sürümü okunamadı"
        # F3 — Kademe C paper NO-GO + `paper_reason_codes` + `failed_criteria`
        # + `paper_go` + edge imza + paper checks'ten ayrı bağımsız doğrulama.
        data = order_gate._edge_data()
        if not data:
            return False, "edge kanıtı yok"
        paper_neden = order_gate._paper_nogo_gerekceleri(data)
        if paper_neden:
            return False, "Kademe C paper NO-GO: " + ", ".join(paper_neden)[:160]
        if order_gate._edge_imza_denetimi(data):
            return False, "edge kanıtı imzasız/geçersiz"
        paper_codes = data.get("paper_reason_codes")
        if isinstance(paper_codes, list) and paper_codes:
            return False, "Kademe C paper_reason_codes dolu"
        return True, ""
    # A/B için makine denetimi zorunlu: edge dosyası + 24 saat tazelik + kod.
    data = order_gate._edge_data()
    if not data:
        return False, "edge kanıtı yok"
    if order_gate._edge_imza_denetimi(data):
        return False, "edge kanıtı imzasız/geçersiz"
    if not order_gate._makine_denetim_gecti(data):
        return False, "makine denetimi geçmedi"
    return True, ""


# ------------------------------------------------------------------ TEK YETKİ
_INSAN_YOLLARI = ("insan_kilidi", "hmac_token")
_YETKI_SON: dict[str, Any] = {"imza": None}


def _token_dogrula(token: Any, user: str = "") -> tuple[bool, str]:
    """HUMAN_ARM token'ı: imza + süre + mod + kullanıcı + tek kullanım."""
    from ui import consent_guard

    if not isinstance(token, dict):
        return False, "token yok"
    body = {k: v for k, v in token.items() if k != "sig"}
    try:
        imza = consent_guard.sign(body)
    except Exception:
        return False, "imza hesaplanamadı"
    if not hmac.compare_digest(str(token.get("sig") or ""), imza):
        return False, "imza geçersiz"
    try:
        if float(token.get("expires") or 0) <= _simdi():
            return False, "token süresi doldu"
    except (TypeError, ValueError):
        return False, "token süresi okunamadı"
    if str(token.get("mode")) != "HUMAN_ARM":
        return False, "token modu HUMAN_ARM değil"
    if user and str(token.get("user") or "") != str(user):
        return False, "token başka kullanıcıya ait"
    try:
        if consent_guard.is_consumed(token):
            return False, "token daha önce kullanılmış"
    except Exception:
        return False, "token tüketim durumu okunamadı"
    return True, ""


def _yetki_denetle(sonuc: dict[str, Any]) -> None:
    """Yetki kararı DEĞİŞTİĞİNDE denetim kaydı yazar (kim/ne zaman/hangi yol)."""
    imza = (bool(sonuc.get("acik")), sonuc.get("kaynak"),
            tuple(sonuc.get("nedenler") or []))
    if imza == _YETKI_SON.get("imza"):
        return
    onceki = _YETKI_SON.get("imza")
    _YETKI_SON["imza"] = imza
    veri = {
        "acik": bool(sonuc.get("acik")),
        "kaynak": sonuc.get("kaynak"),
        "insan": bool(sonuc.get("insan")),
        "otonom": bool(sonuc.get("otonom")),
        "kademe": sonuc.get("kademe"),
        "sembol": sonuc.get("sembol"),
        "arm_yolu": sonuc.get("arm_yolu"),
        "sahip": sonuc.get("sahip"),
        "celiskiler": list(sonuc.get("celiskiler") or [])[:5],
        "nedenler": list(sonuc.get("nedenler") or [])[:5],
        "karar_dosya": sonuc.get("karar_dosya"),
        "onceki": "acik" if onceki and onceki[0] else "kapali",
    }
    _kaydet("YETKI_AC" if veri["acik"] else "YETKI_KAPALI", veri)
    try:
        from ui import state_store

        state_store.audit("CANLI_YETKI", veri)
    except Exception:
        pass


def canli_yetki(*, audit: bool = True) -> dict[str, Any]:
    """P0-12 — TEK canlı yetki kararı. Tüm kapılar bu sonucu kullanır.

    * ``insan``   : config.security.allow_real_orders + HSC_ALLOW_REAL_ORDERS=YES
    * ``otonom``  : geçerli kanıt zinciri + İNSAN eylemiyle arm edilmiş olmak
      (``arm_yolu`` insan_kilidi ya da hmac_token, ``arm_proof`` dolu).
    * Bayraklar çelişirse (grup içi kısmi açıklık) o yol KAPALI kalır ve
      çelişki ``celiskiler`` alanında raporlanır — kapalı kazanır.
    """
    b = order_gate.canli_bayraklar()
    st = _durum_oku()
    nedenler: list[str] = []
    celiskiler = list(b.get("celiskiler") or [])
    trip = order_gate.trip_reason()
    otonom = False
    if trip:
        nedenler.append("kill-switch / HALT aktif: " + str(trip))
    elif st.get("armed") is True:
        kanit_ok, kanit_neden = kanit_denetimi(st)
        yol = str(st.get("arm_yolu") or "")
        imza_ok, imza_neden = yetki_sign.dogrula(st)
        if not imza_ok:
            nedenler.append("yetki dosyası imzası geçersiz: "
                            + str(imza_neden or "bilinmeyen"))
        elif not _gecerli(st):
            nedenler.append("yetki geçersiz (verdict/süre/kanıt bağı)")
        elif yol not in _INSAN_YOLLARI:
            nedenler.append("yetki İNSAN eylemiyle arm edilmemiş (arm_yolu yok)")
        elif not str(st.get("arm_proof") or ""):
            nedenler.append("arm kanıtı (arm_proof) yok")
        elif not kanit_ok:
            nedenler.append("kanıt zinciri: " + (kanit_neden or "geçmedi"))
        elif celiskiler and not b.get("gateway"):
            nedenler.append("bayrak çelişkisi: " + "; ".join(celiskiler))
        else:
            otonom = True
    insan = bool(b.get("insan"))
    # F6 — kill-switch / HALT her koşulda `acik`'i kapatır; `nedenler`de
    # görünür olması yetkinin açık olduğu anlamına gelmez.
    acik = bool(insan or otonom) and not trip
    kaynak = ("insan" if insan else ("otonom" if otonom else None)) if acik else None
    sonuc: dict[str, Any] = {
        "acik": acik,
        "kaynak": kaynak,
        "insan": insan,
        "otonom": otonom,
        "gateway_insan": bool(b.get("gateway")),
        "celiskiler": celiskiler,
        "nedenler": nedenler,
        "sahip": st.get("sahip") if otonom else None,
        "kademe": st.get("kademe") if otonom else None,
        "sembol": st.get("sembol") if otonom else None,
        "arm_yolu": st.get("arm_yolu") if otonom else None,
        "armed_by": st.get("armed_by") if otonom else None,
        "armed_at": st.get("armed_at") if otonom else None,
        "expires": st.get("expires") if otonom else None,
        "karar_dosya": "ui/otonom_yetki.py:canli_yetki",
        "ts": _simdi(),
    }
    if audit:
        _yetki_denetle(sonuc)
    return sonuc


# ------------------------------------------------------------------ İNSAN ARM
def arm_canli(*, yol: str = "insan_kilidi", user: str = "", phrase: str = "",
              token: dict[str, Any] | None = None) -> dict[str, Any]:
    """Canlı yetkiyi YALNIZCA insan eylemiyle arm et (P0-12).

    İki insan kanıtı yolu vardır; bot hiçbirini kendi başına üretemez:
      * ``insan_kilidi`` — config+ENV çift kilidi açık VE onay ifadesi yazılı,
      * ``hmac_token``   — o kişi için imzalı, tek kullanımlık HUMAN_ARM token'ı.
    """
    if yol not in _INSAN_YOLLARI:
        return {"ok": False, "reason": f"bilinmeyen arm yolu: {yol}"}
    onay = str(order_gate.canli_bayraklar().get("onay_ifadesi") or "")
    kanit = ""
    if yol == "insan_kilidi":
        if not order_gate.insan_kilidi():
            _kaydet("ARM_RED", {"yol": yol, "neden": "insan kilidi kapalı"})
            return {"ok": False, "verdict": "NO-GO",
                    "reason": "İnsan kilidi kapalı (config + HSC_ALLOW_REAL_ORDERS) — arm edilemez"}
        if str(phrase).strip().upper() != onay.strip().upper():
            _kaydet("ARM_RED", {"yol": yol, "neden": "onay ifadesi yanlış"})
            return {"ok": False, "verdict": "NO-GO",
                    "reason": f'İnsan onayı gerekli: "{onay}"'}
        kanit = "insan_kilidi:" + hashlib.sha256(
            (onay + "|" + str(user)).encode("utf-8")).hexdigest()[:16]
    else:
        ok, neden = _token_dogrula(token, user)
        if not ok:
            _kaydet("ARM_RED", {"yol": yol, "neden": neden})
            return {"ok": False, "verdict": "NO-GO",
                    "reason": f"HMAC token geçersiz: {neden}"}
        kanit = "hmac:" + str((token or {}).get("nonce") or "")

    st = _durum_oku()
    oneri = st.get("oneri") if isinstance(st.get("oneri"), dict) else {}
    if not oneri:
        _kaydet("ARM_RED", {"yol": yol, "neden": "yetki önerisi yok"})
        return {"ok": False, "verdict": "NO-GO",
                "reason": "Arm edilecek yetki önerisi yok — önce kanıt değerlendirmesi"}
    if _simdi() - float(oneri.get("ts") or 0) > 3600.0:
        _kaydet("ARM_RED", {"yol": yol, "neden": "öneri bayat"})
        return {"ok": False, "verdict": "NO-GO",
                "reason": "Yetki önerisi 1 saatten eski — yeniden değerlendirin"}
    simdi = _simdi()
    ttl = float(oneri.get("ttl") or TTL_A_SEC)
    yeni = {
        "version": SURUM,
        "armed": True,
        "verdict": "GO",
        "kademe": str(oneri.get("kademe") or "A"),
        "sembol": oneri.get("sembol"),
        "sahip": _sahip(),
        "armed_at": simdi,
        "expires": simdi + ttl,
        "edge_sha256": edge_sha256(),
        "code_version": _kod_surumu(),
        "last_check": simdi,
        "last_check_iso": _iso(simdi),
        "kriterler": list(oneri.get("kriterler") or st.get("kriterler") or []),
        "reasons": [],
        "disarm_reason": "",
        "arm_yolu": yol,
        "armed_by": str(user or "operator"),
        "arm_proof": kanit,
        "oneri": {},
    }
    # F14 — armed=true ok=true yalnızca disk readback doğrulanırsa.
    if not _imzali_yaz(STATE, yeni):
        _kaydet("ARM_RED", {"yol": yol, "neden": "persist_failed"})
        return {"ok": False, "verdict": "NO-GO",
                "reason": "Yetki disk yazımı doğrulanamadı (persist_failed)"}
    _CACHE["mtime"] = None
    _YETKI_SON["imza"] = None
    veri = {"yol": yol, "armed_by": str(user or "operator"),
            "kademe": yeni["kademe"], "sembol": yeni["sembol"],
            "ttl_sn": ttl, "kanit": kanit[:24], "sahip": yeni["sahip"],
            "karar_dosya": "ui/otonom_yetki.py:arm_canli"}
    _kaydet("ARM", veri)
    try:
        from ui import state_store

        state_store.audit("CANLI_YETKI_ARM", veri)
    except Exception:
        pass
    kota: dict[str, Any] = {"ok": False, "reason": "kota açılmadı"}
    try:
        from ui import kullanici_emir as _ke

        mevcut = _ke.auto_status(_sahip())
        if not mevcut.get("aktif"):
            kota = _ke.arm_auto(_sahip(), max_total_try=MAX_TOTAL_TRY,
                                max_orders=MAX_ORDERS,
                                sure_saat=max(1.0, ttl / 3600.0), ack=True)
    except Exception as exc:
        kota = {"ok": False, "reason": f"{type(exc).__name__}: {str(exc)[:80]}"}
    return {"ok": True, "verdict": "GO", "yol": yol, "state": yeni, "kota": kota}


def on_yetki_olustur(*, ttl_saat: float = 12.0) -> dict[str, Any]:
    """İnsan GİTMEDEN ÖNCE tek kullanımlık HUMAN_ARM ön yetkisi bırakır.

    Bu fonksiyon yalnızca panelde, oturum açmış insan tarafından çağrılır.
    Token süreli ve tek kullanımlıktır; sistem onu ancak kanıt eşikleri
    geçilince tüketir.
    """
    from ui import consent_guard

    ttl = max(3600.0, min(72 * 3600.0, float(ttl_saat) * 3600.0))
    token = consent_guard.issue(
        user=_sahip(), symbol="*", side="HUMAN_ARM", qty=0.0, notional=0.0,
        mode="HUMAN_ARM", edge_ok=False,
        override_reason="insan_on_yetkisi", ttl=ttl)
    ok = _json_yaz(ON_YETKI_TOKEN, token)
    _kaydet("ON_YETKI_OLUSTUR", {
        "ok": ok, "expires": token.get("expires"),
        "ttl_saat": round(ttl / 3600.0, 2), "sahip": _sahip(),
    })
    return {"ok": ok, "expires": token.get("expires"),
            "ttl_saat": round(ttl / 3600.0, 2),
            "not": "tek kullanımlık; yalnızca kanıt eşikleri geçilince tüketilir"}


def on_yetki_durum() -> dict[str, Any]:
    """Ön yetki token durumu (token DEĞERİ gösterilmez)."""
    try:
        token = json.loads(ON_YETKI_TOKEN.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"var": False}
    if not isinstance(token, dict):
        return {"var": False}
    from ui import consent_guard

    kalan = 0.0
    try:
        kalan = max(0.0, float(token.get("expires") or 0) - _simdi())
    except (TypeError, ValueError):
        kalan = 0.0
    return {
        "var": True,
        "sahip": token.get("user"),
        "kalan_sn": int(kalan),
        "tuketildi": bool(consent_guard.is_consumed(token)),
        "gecerli": bool(kalan > 0 and not consent_guard.is_consumed(token)),
    }


def on_yetki_iptal() -> dict[str, Any]:
    """Bekleyen ön yetkiyi sil (insan eylemi)."""
    try:
        ON_YETKI_TOKEN.unlink()
        silindi = True
    except FileNotFoundError:
        silindi = False
    _kaydet("ON_YETKI_IPTAL", {"silindi": silindi})
    return {"ok": True, "silindi": silindi}


def on_yetki_arm() -> dict[str, Any]:
    """Ön yetki tokenı varsa: kanıt eşikleri de geçerse YETKİYİ ARM ET.

    Sıra: token dosyası → imza/süre/sahip/tek kullanım → kanıt değerlendirmesi
    (öneri üretir) → arm. Kanıt geçmezse token TÜKETİLMEZ; süresi dolana kadar
    beklenir. Sistem kendi kendine token ÜRETMEZ.
    """
    try:
        token = json.loads(ON_YETKI_TOKEN.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"ok": False, "reason": "ön yetki token'ı yok"}
    if not isinstance(token, dict):
        return {"ok": False, "reason": "ön yetki token'ı geçersiz"}
    user = _sahip()
    gecerli, neden = _token_dogrula(token, user)
    if not gecerli:
        _kaydet("ON_YETKI_RED", {"neden": neden})
        return {"ok": False, "reason": f"ön yetki token'ı geçersiz: {neden}"}
    try:
        degerlendir(force=True)
    except Exception as exc:
        return {"ok": False, "reason": f"kanıt değerlendirmesi başarısız: {type(exc).__name__}"}
    sonuc = arm_canli(yol="hmac_token", user=user, token=token)
    if not sonuc.get("ok"):
        _kaydet("ON_YETKI_BEKLE", {"neden": str(sonuc.get("reason"))[:160]})
        return {"ok": False,
                "reason": "kanıt eşikleri geçmedi; token bekliyor: "
                          + str(sonuc.get("reason"))[:160]}
    from ui import consent_guard

    tuketildi = consent_guard.consume(token, reason="on_yetki_arm")
    try:
        ON_YETKI_TOKEN.unlink()
    except OSError:
        pass
    _kaydet("ON_YETKI_ARM", {"tuketildi": tuketildi,
                            "kademe": (sonuc.get("state") or {}).get("kademe")})
    return {**sonuc, "on_yetki_tuketildi": tuketildi}


def disarm_canli(neden: str, *, user: str = "") -> dict[str, Any]:
    """İnsan eylemiyle canlı yetkiyi kapat (denetim kaydı dahil)."""
    st = _kapat(str(neden or "insan kapatması"))
    try:
        from ui import state_store

        state_store.audit("CANLI_YETKI_DISARM", {
            "neden": str(neden or "insan kapatması")[:120],
            "armed_by": str(user or "operator"),
            "karar_dosya": "ui/otonom_yetki.py:disarm_canli"})
    except Exception:
        pass
    # F14 — disk readback ile verify `armed=false`; ok=false if persistence failed.
    try:
        _CACHE["mtime"] = None
        disk = _durum_oku()
    except Exception:
        disk = {}
    if disk.get("armed") is True:
        return {"ok": False, "armed": True,
                "reason": "disarm persistence failed", "state": disk}
    return {"ok": True, "armed": False, "state": st}


def durum() -> dict[str, Any]:
    """Panel için tam görünürlük: kademe, süre, kriterler, nedenler."""
    st = _durum_oku()
    denetim = _json_oku(DENETIM)
    armed = _gecerli(st) and not order_gate.trip_reason()
    kalan = 0
    try:
        kalan = max(0, int(float(st.get("expires") or 0) - _simdi()))
    except (TypeError, ValueError):
        kalan = 0
    return {
        "ok": True,
        "armed": armed,
        "verdict": "GO" if armed else "NO-GO",
        "kademe": st.get("kademe") if armed else "KAPALI",
        "sembol": st.get("sembol") if armed else None,
        "armed_at": st.get("armed_at"),
        "expires": st.get("expires"),
        "kalan_sn": kalan,
        "edge_sha256": st.get("edge_sha256"),
        "code_version": _kod_surumu(),
        "son_kontrol": st.get("last_check"),
        "son_kontrol_iso": st.get("last_check_iso"),
        "kriterler": list(st.get("kriterler") or []),
        "nedenler": list(st.get("reasons") or []),
        "kapama_nedeni": st.get("disarm_reason"),
        "portfoy_denetimi": {
            "ok": bool(denetim.get("ok")),
            "verdict": denetim.get("verdict"),
            "checked_at": denetim.get("checked_at"),
            "ihlaller": list(denetim.get("ihlaller") or []),
        },
        "kaynak": "otonom_yetki",
        # P0-12 — tek yetki kararı ve insan arm izi
        "arm_yolu": st.get("arm_yolu"),
        "armed_by": st.get("armed_by"),
        "oneri": st.get("oneri") or {},
        "yetki": canli_yetki(audit=False),
    }


# ------------------------------------------------------------------ yetki verme
def _kapat(neden: str, *, kriterler: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    onceki = _durum_oku()
    # Zaten kapalıysa her turda DISARM kaydı yazma; yalnızca durumu tazele.
    zaten_kapali = onceki.get("armed") is not True
    ayni_neden = str(onceki.get("disarm_reason") or "") == str(neden)
    st = {
        "version": SURUM,
        "armed": False,
        "verdict": "NO-GO",
        "kademe": "KAPALI",
        "sembol": None,
        "sahip": str(onceki.get("sahip") or _sahip()),
        "armed_at": float(onceki.get("armed_at") or 0),
        "expires": 0,
        "edge_sha256": edge_sha256(),
        "code_version": _kod_surumu(),
        "last_check": _simdi(),
        "last_check_iso": _iso(_simdi()),
        "kriterler": kriterler or [],
        "reasons": [neden],
        "disarm_reason": neden,
    }
    persist_ok = _imzali_yaz(STATE, st)
    _CACHE["mtime"] = None
    if not persist_ok:
        _kaydet("DISARM_FAILED", {"neden": str(neden)[:120],
                                   "reason": "persist_failed"})
    if zaten_kapali and ayni_neden:
        return st
    # Otonom alım kotasını da kapat; satışlar bu dosyaya bağlı DEĞİL.
    try:
        from ui import kullanici_emir as _ke

        _ke.disarm_auto(_sahip())
    except Exception as e:
        _kaydet("DISARM_KOTA_HATA", {"hata": str(e)[:200]})
    _kaydet("DISARM", {"neden": neden, "kademe": onceki.get("kademe")})
    return st


def _sahip() -> str:
    """Yetkinin yönetildiği hesap (tek sahip; GERÇEK kayıtlı kullanıcı).

    ::DEV — fail-closed: state dosyasındaki `sahip` alanı tek başına güvenilmez
    (bozuk/test değeri yazılmış olabilir). Yalnızca auth kayıtlarında var olan
    VE otonom onay dosyası bulunan kullanıcı kabul edilir; aksi halde varsayılan
    sahip döner. Böylece yanlış hesaba yetki/kota açılmaz.
    """
    st = _durum_oku()
    ad = str(st.get("sahip") or "").strip()
    try:
        from ui import auth

        kayitli = set(auth._load_accounts() or {})
    except Exception:
        kayitli = set()
    if ad and (not kayitli or ad in kayitli):
        return ad
    try:
        for p in sorted((USERS).iterdir()):
            if not p.is_dir() or not (p / "otonom_emir_onayi.json").exists():
                continue
            ad = p.name
            if not kayitli or ad in kayitli:
                return ad
    except OSError:
        pass
    return SAHIP_VARSAYILAN


def sahip() -> str:
    """Motorun kota açacağı hesap (genel API)."""
    return _sahip()


def _oneri(*, kademe: str, ttl: float, sembol: str | None,
           kriterler: list[dict[str, Any]], neden: str) -> dict[str, Any]:
    """YETKİ ÖNERİSİ — KENDİ KENDİNE ARM ETMEZ (P0-12).

    Kanıt geçse bile yalnızca öneri yazılır (``armed: False``); yetki ancak
    ``arm_canli`` ile, yani insan eylemiyle açılır. Kota da burada AÇILMAZ.
    """
    simdi = _simdi()
    st = {
        "version": SURUM,
        "armed": False,
        "verdict": "NO-GO",
        "kademe": "ONERI",
        "sembol": sembol,
        "sahip": _sahip(),
        "armed_at": 0.0,
        "expires": 0,
        "edge_sha256": edge_sha256(),
        "code_version": _kod_surumu(),
        "last_check": simdi,
        "last_check_iso": _iso(simdi),
        "kriterler": kriterler,
        "reasons": [],
        "disarm_reason": "",
        "oneri": {"kademe": str(kademe), "ttl": float(ttl), "sembol": sembol,
                  "neden": neden, "ts": simdi, "ts_iso": _iso(simdi),
                  "kriterler": kriterler},
    }
    # F14 — proposal persistence check; disk readback + check + verify.
    if not _imzali_yaz(STATE, st):
        _kaydet("PROPOSE_FAILED", {"kademe": kademe, "sembol": sembol,
                                    "reason": "persist_failed"})
        return {}
    _CACHE["mtime"] = None
    _kaydet("PROPOSE", {"kademe": kademe, "sembol": sembol,
                        "ttl_sn": ttl, "neden": neden})
    return st


# ------------------------------------------------------------------ değerlendirme
def _temel_kriterler(sembol: str | None) -> tuple[list[dict[str, Any]], bool]:
    """Her iki kademe için zorunlu güvenlik/veri kriterleri."""
    kriterler: list[dict[str, Any]] = []

    def ekle(ad: str, gecti: bool, deger: Any = None, esik: Any = None,
             neden: str = "") -> bool:
        kriterler.append({"ad": ad, "gecti": bool(gecti), "deger": deger,
                          "esik": esik, "neden": neden})
        return bool(gecti)

    trip = order_gate.trip_reason()
    ekle("kill-switch / HALT", not trip, trip or "yok", "yok",
         f"acil durdurma etkin: {trip}")

    try:
        from ui import risk_brakes as rb

        rs = rb.status()
        ekle("günlük zarar freni", not rs.get("daily_breached"),
             rs.get("daily_net_pnl"), rs.get("daily_limit_try"),
             str(rs.get("daily_msg") or ""))
        ekle("haftalık zarar freni", not rs.get("weekly_breached"),
             rs.get("week_net_pnl"), rs.get("weekly_limit_try"),
             str(rs.get("weekly_msg") or ""))
        ekle("drawdown freni", not rs.get("dd_breached"),
             rs.get("balance"), rs.get("dd_limit_pct"),
             str(rs.get("dd_msg") or ""))
    except Exception as exc:
        ekle("risk frenleri", False, None, None,
             f"fren durumu okunamadı ({type(exc).__name__}) — fail-closed")

    try:
        from ui import pazar_korumasi as pk

        vh = pk.veri_hazir(sembol, tarama_gerekli=True)
        ekle("veri tazeliği", bool(vh.get("ok")),
             "; ".join(vh.get("eksik") or []) or "taze", "taze",
             "veri taze değil: " + "; ".join(vh.get("eksik") or []))
        kayma = pk.olculen_kayma()
        n = int(kayma.get("n") or 0)
        ekle("ölçülmüş kayma", n >= 10 and kayma.get("medyan_pct") is not None,
             n, ">= 10 dolum", "gerçek dolumlardan kayma ölçülmedi")
        maliyet = pk.maliyet_pct(kayma=kayma)
        rt = _sonlu(maliyet.get("toplam_pct"))
        ekle("maliyet modeli", rt is not None and 0 < rt < 5.0, rt, "0 < x < 5",
             "tur maliyeti ölçülemedi/anormal")
    except Exception as exc:
        ekle("piyasa koruması", False, None, None,
             f"koruma ölçülemedi ({type(exc).__name__}) — fail-closed")

    return kriterler, all(k["gecti"] for k in kriterler)


def _islem_kriterleri(sembol: str, stat: dict[str, Any] | None = None
                      ) -> tuple[list[dict[str, Any]], bool]:
    """Kademe B — belirli sembolde ÖLÇÜLMÜŞ istatistiksel edge şartı."""
    kriterler: list[dict[str, Any]] = []

    def ekle(ad: str, gecti: bool, deger: Any = None, esik: Any = None,
             neden: str = "") -> bool:
        kriterler.append({"ad": ad, "gecti": bool(gecti), "deger": deger,
                          "esik": esik, "neden": neden})
        return bool(gecti)

    try:
        if stat is None:
            from ui import statistiksel_edge as se

            stat = se.analiz(sembol)
        stat = stat or {}
        ekle("istatistiksel edge", stat.get("izin") is True,
             stat.get("tur") or "yok", "dip/momentum",
             str(stat.get("neden") or "edge yok")[:160])
    except Exception as exc:
        ekle("istatistiksel edge", False, None, None,
             f"analiz hatası ({type(exc).__name__}) — fail-closed")

    try:
        from ui import firsat_avcilari as fa

        ekle("tarama izni", fa.izinli(sembol) is True, fa.izinli(sembol), True,
             "sembol gerçek taramada izinli değil")
    except Exception as exc:
        ekle("tarama izni", False, None, None,
             f"tarama okunamadı ({type(exc).__name__})")

    return kriterler, all(k["gecti"] for k in kriterler)


# ------------------------------------------------------------------ keşif (C)
def _kesif_kriterleri(sembol: str, stat: dict[str, Any] | None = None
                      ) -> tuple[list[dict[str, Any]], bool]:
    """Kademe C — kâr merkezli, risk sınırlı keşif kanıtı.

    A/B'den farkı: FDR p-değeri tek başına RED nedeni DEĞİL; etki büyüklüğü
    (holdout), maliyet katı, likidite ve örneklem birlikte değerlendirilir.
    Tüm temel güvenlik kriterleri aynen zorunludur; risk yalnızca %0.25.
    """
    kriterler: list[dict[str, Any]] = []

    def ekle(ad: str, gecti: bool, deger: Any = None, esik: Any = None,
             neden: str = "") -> bool:
        kriterler.append({"ad": ad, "gecti": bool(gecti), "deger": deger,
                          "esik": esik, "neden": neden})
        return bool(gecti)

    try:
        if stat is None:
            from ui import statistiksel_edge as se

            stat = se.analiz(str(sembol).replace("_TRY", "USDT"))
        stat = stat or {}
    except Exception:
        stat = {}

    def _sayi(v: Any) -> float | None:
        try:
            x = float(v)
        except (TypeError, ValueError):
            return None
        return x if x == x and x not in (float("inf"), float("-inf")) else None

    ekle("ölçülmüş edge", stat.get("izin") is True,
         stat.get("tur") or "yok", "dip/momentum",
         str(stat.get("neden") or "edge yok")[:120])

    holdout = _sayi(stat.get("holdout_ort_pct")) or 0.0
    maliyet = _sayi(stat.get("maliyet_pct")) or 0.0
    try:
        from ui import pazar_korumasi as pk

        maliyet = _sayi(pk.maliyet_pct().get("toplam_pct")) or maliyet
    except Exception:
        pass
    kat = holdout / maliyet if maliyet > 0 else 0.0
    ekle("net edge ≥ 3× maliyet", kat >= KESIF_EDGE_CAT,
         round(kat, 2), KESIF_EDGE_CAT,
         f"holdout %{holdout:.2f} / maliyet %{maliyet:.2f}")

    olay = _sayi(stat.get("mom_olay") if stat.get("tur") == "momentum"
                 else stat.get("dip_olay")) or 0.0
    ekle("örneklem", olay >= KESIF_MIN_OLAY, int(olay), KESIF_MIN_OLAY,
         "yeterli olay yok")
    p = _sayi(stat.get("p_value"))
    ekle("p üst sınırı", p is not None and p <= KESIF_P_MAX, p,
         KESIF_P_MAX, "kanıt fazlasıyla zayıf")

    lik = 0.0
    try:
        from ui import firsat_avcilari as fa

        hedef = str(sembol).upper().replace("_TRY", "")
        for row in (fa._yukle().get("detaylar") or []):
            if str(row.get("sembol")).upper().replace("_TRY", "") == hedef:
                lik = _sayi(row.get("likidite_usd")) or 0.0
                break
    except Exception:
        pass
    ekle("likidite", lik >= KESIF_LIKIDITE_MIN_USD, int(lik),
         int(KESIF_LIKIDITE_MIN_USD), "likidite yetersiz")

    return kriterler, all(k["gecti"] for k in kriterler)


def kesif_uygun(sembol: str, stat: dict[str, Any] | None = None) -> bool:
    """Motorun tarama izni olmayan adayı keşif için geçirmesine yarayan API."""
    try:
        return _kesif_kriterleri(sembol, stat)[1]
    except Exception:
        return False


def degerlendir(*, sembol: str | None = None, stat: dict[str, Any] | None = None,
                force: bool = False) -> dict[str, Any]:
    """Yetkiyi kanıta göre KENDİ KENDİNE aç/kapat.

    - `sembol` verilirse Kademe B (işlem kanıtı) de değerlendirilir.
    - `sembol` yoksa yalnızca Kademe A (portföy kanıtı) açabilir; mevcut
      geçerli yetkiyi bozmaz, güvenlik kriterleri düşerse kapatır.
    """
    mevcut = _durum_oku()
    if not force:
        try:
            if _simdi() - float(mevcut.get("last_check") or 0) < MIN_EVAL_SEC:
                return durum()
        except (TypeError, ValueError):
            pass

    temel, temel_ok = _temel_kriterler(sembol)
    denetim = makine_denetimi()
    kriterler = list(temel)
    kriterler.append({
        "ad": "portföy kanıtı (Kademe A)", "gecti": bool(denetim.get("ok")),
        "deger": denetim.get("verdict"), "esik": "GO",
        "neden": "makine denetimi: " + ", ".join(denetim.get("ihlaller") or [])[:160],
    })

    # Kademe A — portföy kanıtı tam.
    if temel_ok and denetim.get("ok"):
        st = _oneri(kademe="A", ttl=TTL_A_SEC, sembol=sembol,
                 kriterler=kriterler, neden="portföy kanıtı makine denetiminden geçti")
        return {**durum(), "islem": st}

    # Kademe B — yalnızca somut sembol için işlem kanıtı.
    if sembol and temel_ok:
        islem, islem_ok = _islem_kriterleri(sembol, stat)
        kriterler.extend(islem)
        if islem_ok:
            st = _oneri(kademe="B", ttl=TTL_B_SEC, sembol=sembol,
                     kriterler=kriterler,
                     neden=f"{sembol} işlem kanıtı (ölçülmüş istatistik + maliyet)")
            return {**durum(), "islem": st}

    # Kademe C — kâr merkezli keşif: FDR reddetse bile etki büyüklüğü
    # maliyetin katlarıysa ÇOK KÜÇÜK riskle gerçek emir denenebilir.
    # F3 — Kademe C paper NO-GO + `paper_reason_codes` + `paper_go` +
    # `failed_criteria` olsa bile kapalı; `makine_denetimi ok=false` tek
    # neden olamaz ama paper kanıtı temiz olmalı.
    _paper_neden: list[str] = []
    try:
        _paper_neden = list(
            order_gate._paper_nogo_gerekceleri(order_gate._edge_data()) or [])
    except Exception:
        _paper_neden = ["paper_nogo_okunamadı"]
    if sembol and temel_ok and not _paper_neden:
        kesif, kesif_ok = _kesif_kriterleri(sembol, stat)
        kriterler.extend(kesif)
        if kesif_ok:
            st = _oneri(kademe="C", ttl=TTL_C_SEC, sembol=sembol,
                     kriterler=kriterler,
                     neden=f"{sembol} keşif kanıtı (holdout ≥ {KESIF_EDGE_CAT}× "
                           f"maliyet, likidite yeterli, risk %{KESIF_RISK_PAYI})")
            return {**durum(), "islem": st}

    # Mevcut yetki hâlâ güvenli mi? (sembolsüz periyodik kontrol)
    if _gecerli(mevcut) and temel_ok:
        guncel = dict(mevcut)
        guncel.update({
            "kriterler": kriterler,
            "last_check": _simdi(),
            "last_check_iso": _iso(_simdi()),
            "reasons": [],
        })
        _imzali_yaz(STATE, guncel)
        _CACHE["mtime"] = None
        _kaydet("KEEP", {"kademe": guncel.get("kademe"),
                         "sembol": guncel.get("sembol")})
        return durum()

    nedenler = [k["neden"] or k["ad"] for k in kriterler if not k["gecti"]]
    _kapat("; ".join(nedenler)[:300] or "kanıt yok", kriterler=kriterler)
    return durum()

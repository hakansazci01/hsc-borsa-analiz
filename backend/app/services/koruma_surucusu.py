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
    try:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(veri, ensure_ascii=False, indent=2),
                         encoding="utf-8")
        return True
    except OSError:
        return False


def durum() -> dict[str, Any]:
    """Son tur raporu (yoksa `durum_yok`)."""
    try:
        veri = json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"ok": False, "reason_code": "durum_yok", "tur": 0}
    return veri if isinstance(veri, dict) else {"ok": False,
                                                "reason_code": "durum_yok",
                                                "tur": 0}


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
                oco.bacak_doldu(anahtar, taraf=taraf, cancel_fn=cancel_fn,
                                state_path=state_path)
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
        rapor["mutabakat"] = {"ok": True, "atlandi": "emir_sorgu yok"}

    rapor["ok"] = bool(rapor["toparlama"].get("ok")) and bool(
        rapor.get("mutabakat", {}).get("ok", True))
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

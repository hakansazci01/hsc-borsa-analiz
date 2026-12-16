"""P0-21/P0-54 — BİRLEŞİK PAROLA DENEME KİLİDİ (brute-force koruması).

Gerçek giriş noktaları (kanıt):

* ``streamlit_app.py:206`` — panel giriş formu → ``ui.auth.login``
* ``ui/mobile_session.py:106`` — mobil oturum → ``ui.auth.login``
* ``ui/auth.py:95`` — parolayı doğrulayan TEK yer (PBKDF2 + ``compare_digest``)
* ``backend/app/services/install_bridge.py:205`` — FastAPI hizmeti; önce kendi
  DB kilidine bakar, sonra ``ui.auth.login`` çağırır (``:217``)

P0-54 — TEK SAYAÇ: giriş denemeleri (``alan="giris"``) ile yedek parola
denemeleri (``alan="yedek"``, ``ui.backup_recovery``) aynı ortak sayaç ve
aynı politikayı paylaşır. Böylece OneDrive klasöründeki sırlar için kaba
kuvvet denemeleri tek yerden sayılır; giriş ve yedek arasında geçiş yapmak
limiti atlatmaz.

Politika (artan bekleme)::

    5 başarısız  →  60 sn
    10 başarısız → 300 sn
    20 başarısız → 900 sn
    Süreç geneli 30 başarısız → tüm kullanıcılar için 300 sn

Durum dosyası ``users/parola_sayaci.json``: içinde **parola, tuz, hash YOK**;
yalnız kullanıcı adı, sayaç ve zaman damgası. Yazım dosya kilidi + atomik
(tmp + replace) ile yapılır; eski ``users/giris_kilidi.json`` dosyası geriye
uyum için okunmaya devam eder (yeni dosya yoksa). Dosya bozuksa kilit
**fail-closed** davranır (sayaç silinerek koruma atlatılamaz).
"""

from __future__ import annotations

import contextlib
import json
import logging
import math
import os
import time
from pathlib import Path
from typing import Any

_log = logging.getLogger(__name__)

#: Kalıcı durum (sır değil). Testler bu sabiti sandbox'a yönlendirir.
STATE_FILE = Path(__file__).resolve().parent.parent / "users" / "parola_sayaci.json"
#: P0-54 — eski dosya biçimi: yeni dosya yoksa buradan okunur (geriye uyum).
LEGACY_STATE_FILE = Path(__file__).resolve().parent.parent / "users" / "giris_kilidi.json"
SURUM = 1

#: P0-54 — ortak sayaç alanları: giriş ve yedek parolası aynı sayacı paylaşır.
ALAN_GIRIS = "giris"
ALAN_YEDEK = "yedek"
#: Dosyada kullanıcı adlarıyla çakışmayan ortak deneme kaydının anahtarı.
_ORTAK = "__ortak__"
#: Dosya kilidi bekleme süresi (sn) — eşzamanlı yazımda kısa kuyruk.
KILIT_BEKLE_SN = 5.0
#: Bu yaştan eski kilitten kalmış .lock dosyası temizlenir (çökme sonrası).
KILIT_BAYAT_SN = 30.0
#: (başarısız deneme, kilit süresi sn) — artan bekleme merdiveni.
POLITIKA: tuple[tuple[int, float], ...] = ((5, 60.0), (10, 300.0), (20, 900.0))
#: Süreç geneli eşik/kilit (tüm kullanıcılar toplamı).
SUREC_ESIK = 30
SUREC_KILIT_SN = 300.0
#: Bu süreden eski kullanıcı kayıtları dosyadan atılır (sır yok, sadece boyut).
KAYIT_TUTMA_SN = 86_400.0
#: Kilitli denemenin denetim kodu (telefonda/logda aranır).
KOD_KILITLI = "giris_kilitli"
KOD_BASARISIZ = "giris_denemesi_basarisiz"
KOD_OKUNAMADI = "kilit_durumu_okunamadi"


def _simdi(simdi: float | None = None) -> float:
    """Zaman enjeksiyonu: testler gerçek bekleme yapmaz."""
    if simdi is None:
        return time.time()
    deger = float(simdi)
    if not math.isfinite(deger):
        raise ValueError("simdi gecersiz")
    return deger


def _ad(kullanici: str) -> str:
    return str(kullanici or "").strip().lower()


def kilit_suresi(fails: int) -> float:
    """Deneme sayısına göre kilit süresi (sn); eşik altı → 0."""
    sure = 0.0
    for esik, sn in POLITIKA:
        if int(fails) >= int(esik):
            sure = float(sn)
    return sure


def _bos_durum() -> dict[str, Any]:
    return {"surum": SURUM, "kullanicilar": {},
            "surec": {"fails": 0, "locked_until": 0.0, "son": 0.0}}


def _oku_tek(yol: Path) -> tuple[dict[str, Any], bool]:
    """Tek dosyayı doğrula. Yok → boş/ok değil (çağıran karar verir)."""
    try:
        ham = json.loads(yol.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return _bos_durum(), False
    if not isinstance(ham, dict) or int(ham.get("surum", 0) or 0) != SURUM:
        return _bos_durum(), False
    kullanicilar = ham.get("kullanicilar")
    surec = ham.get("surec")
    if not isinstance(kullanicilar, dict) or not isinstance(surec, dict):
        return _bos_durum(), False
    if any(not isinstance(k, dict) for k in kullanicilar.values()):
        return _bos_durum(), False
    try:
        surec_n = {"fails": int(surec.get("fails", 0) or 0),
                   "locked_until": float(surec.get("locked_until", 0.0) or 0.0),
                   "son": float(surec.get("son", 0.0) or 0.0)}
    except (TypeError, ValueError):
        return _bos_durum(), False
    return {"surum": SURUM, "kullanicilar": kullanicilar,
            "surec": surec_n}, True


def _oku() -> tuple[dict[str, Any], bool]:
    """(durum, ok). Yeni dosya varsa o; yoksa eski dosya; ikisi de yoksa boş/ok."""
    if STATE_FILE.exists():
        return _oku_tek(STATE_FILE)
    try:
        if LEGACY_STATE_FILE != STATE_FILE and LEGACY_STATE_FILE.exists():
            return _oku_tek(LEGACY_STATE_FILE)
    except OSError:
        return _bos_durum(), False
    return _bos_durum(), True


@contextlib.contextmanager
def _dosya_kilidi():
    """Süreçler arası kısa dosya kilidi (O_CREAT|O_EXCL + bayat temizleme)."""
    kilit_yolu = STATE_FILE.with_suffix(".lock")
    fd: int | None = None
    try:
        kilit_yolu.parent.mkdir(parents=True, exist_ok=True)
        bitis = time.monotonic() + KILIT_BEKLE_SN
        while True:
            try:
                fd = os.open(str(kilit_yolu),
                             os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                break
            except FileExistsError:
                try:
                    if time.time() - kilit_yolu.stat().st_mtime > KILIT_BAYAT_SN:
                        kilit_yolu.unlink()
                        continue
                except OSError:
                    pass
                if time.monotonic() >= bitis:
                    yield False
                    return
                time.sleep(0.01)
            except OSError:
                yield False
                return
        yield True
    finally:
        if fd is not None:
            with contextlib.suppress(OSError):
                os.close(fd)
            with contextlib.suppress(OSError):
                kilit_yolu.unlink()


def _yaz(durum: dict[str, Any]) -> bool:
    """Atomik yazım (tmp + replace). Parola/tuz/hash YAZILMAZ."""
    try:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        gecici = STATE_FILE.with_suffix(".tmp")
        gecici.write_text(json.dumps(durum, ensure_ascii=False, indent=2),
                          encoding="utf-8")
        os.replace(gecici, STATE_FILE)
        return True
    except OSError:
        return False


def _denetim(kod: str, kullanici: str, *, kalan_sn: float = 0.0,
             fails: int = 0, kaynak: str = ALAN_GIRIS) -> None:
    """Denetim kaydı — parola YOK, yalnız kod/sayaç/zaman (P0-19 üslubu)."""
    _log.warning("GİRİŞ RED: %s (kullanici=%s, fails=%s, kalan=%.0fsn, kaynak=%s)",
                 kod, kullanici, fails, kalan_sn, kaynak)
    try:
        from ui import audit_log

        if not Path(str(audit_log.AUDIT_FILE)).is_absolute():
            return      # canlı users/ hedefi: dosya açma (log yukarıda)
        audit_log.append("system", "LOGIN_GUARD_DECISION", {
            "decision": "LOGIN_GUARD", "gate": kod, "code": kod,
            "reason": "parola", "symbol": kullanici,
            "source": "ui.giris_kilidi", "kaynak": kaynak,
            "idempotency_key": f"giris:{kod}:{kullanici}:{int(time.time())}",
        })
    except Exception:
        return


def _ortak_kayit(veri: dict[str, Any]) -> dict[str, Any]:
    kayit = veri.get("kullanicilar", {}).get(_ORTAK)
    return dict(kayit) if isinstance(kayit, dict) else {}


def durum(kullanici: str, *, simdi: float | None = None,
          alan: str = ALAN_GIRIS) -> dict[str, Any]:
    """Kilit durumu. ``ok=False`` → bu istek REDDEDİLİR (doğru parola dahil).

    Girişte sayı = kullanıcı denemeleri + ortak yedek parola denemeleri;
    yedekte sayı = ortak yedek denemeleri + en çok zorlanan kullanıcı.
    Böylece iki alan aynı 5/10/20 merdivenini ve aynı kilidi paylaşır.
    """
    an = _simdi(simdi)
    veri, okundu = _oku()
    ad = _ad(kullanici)
    if not okundu:
        return {"ok": False, "reason_code": KOD_OKUNAMADI, "alan": "kilit_durumu",
                "kalan_sn": 0.0, "fails": 0, "kullanici": ad}
    ortak = _ortak_kayit(veri)
    ortak_fails = int(ortak.get("fails", 0) or 0)
    kullanicilar = veri["kullanicilar"]
    if alan == ALAN_YEDEK:
        kayit = ortak
        login_max = max(
            [int(k.get("fails", 0) or 0) for ad2, k in kullanicilar.items()
             if ad2 != _ORTAK and isinstance(k, dict)] + [0])
        fails = ortak_fails + login_max
    else:
        kayit = kullanicilar.get(ad) or {}
        fails = int(kayit.get("fails", 0) or 0) + ortak_fails
    kilitler = [float(veri["surec"].get("locked_until", 0.0) or 0.0),
                float(ortak.get("locked_until", 0.0) or 0.0)]
    if alan != ALAN_YEDEK:
        kilitler.append(float(kayit.get("locked_until", 0.0) or 0.0))
    kilit = max(kilitler)
    kalan = max(0.0, kilit - an)
    if kalan > 0:
        return {"ok": False, "reason_code": KOD_KILITLI, "alan": "kilit",
                "kalan_sn": kalan, "fails": fails, "kullanici": ad}
    return {"ok": True, "reason_code": "gecerli", "alan": "",
            "kalan_sn": 0.0, "fails": fails, "kullanici": ad}


def kontrol(kullanici: str, *, simdi: float | None = None,
            alan: str = ALAN_GIRIS) -> dict[str, Any]:
    """Giriş/yedek parola öncesi kilit kontrolü; kilitliyse denetime yaz."""
    sonuc = durum(kullanici, simdi=simdi, alan=alan)
    if not sonuc["ok"]:
        _denetim(str(sonuc["reason_code"]), sonuc["kullanici"] or alan,
                 kalan_sn=float(sonuc["kalan_sn"]), fails=int(sonuc["fails"]),
                 kaynak=alan)
    return sonuc


def kilit_mesaji(sonuc: dict[str, Any]) -> str:
    """Kullanıcıya gösterilecek metin (kullanıcı varlığını sızdırmaz)."""
    kalan = float(sonuc.get("kalan_sn") or 0.0)
    if kalan > 0:
        return (f"Çok fazla başarısız deneme. {int(math.ceil(kalan))} saniye "
                "sonra tekrar deneyin.")
    return "Giriş geçici olarak kilitli. Daha sonra tekrar deneyin."


def _tazele(veri: dict[str, Any], an: float) -> None:
    """Eski kullanıcı kayıtlarını at (sayaç zaten sıfır kilitsiz olanlar)."""
    eski = [ad for ad, kayit in veri["kullanicilar"].items()
            if not isinstance(kayit, dict) or (
                float(kayit.get("locked_until", 0.0) or 0.0) <= an and
                an - float(kayit.get("son", 0.0) or 0.0) > KAYIT_TUTMA_SN)]
    for ad in eski:
        veri["kullanicilar"].pop(ad, None)


def basarisiz(kullanici: str, *, simdi: float | None = None,
              alan: str = ALAN_GIRIS) -> dict[str, Any]:
    """Başarısız denemeyi say; eşik aşıldıysa kilitle. Denetime yaz.

    Giriş ve yedek parolası aynı ortak sayaç/limiti paylaşır: yedek denemesi
    ortak kaydı artırır; giriş denemesi kullanıcı kaydını artırır ve ortak
    yedek sayacıyla birleşik hesaplanır. Her iki durumda kilit iki alana da
    yazılır; böylece alan değiştirmek limiti atlatmaz.
    """
    an = _simdi(simdi)
    ad = _ad(kullanici)
    with _dosya_kilidi() as kilit_ok:
        if not kilit_ok:
            _denetim(KOD_OKUNAMADI, ad or alan, kaynak=alan)
            return {"ok": False, "reason_code": KOD_OKUNAMADI,
                    "alan": "parola", "kalan_sn": 0.0, "fails": 0,
                    "kullanici": ad or alan}
        veri, okundu = _oku()
        if not okundu:
            # Durum bozuksa sayaç güvenilmez: kilidi TAZE kur (atlatma engellenir).
            veri = _bos_durum()

        ortak = _ortak_kayit(veri)
        ortak_fails = int(ortak.get("fails", 0) or 0)
        kullanicilar = veri["kullanicilar"]
        if alan == ALAN_GIRIS:
            kayit = dict(kullanicilar.get(ad) or {})
            kullanici_fails = int(kayit.get("fails", 0) or 0) + 1
            fails = kullanici_fails + ortak_fails
        else:
            ortak_fails += 1
            kayit = {}
            kullanici_fails = 0
            login_max = max(
                [int(k.get("fails", 0) or 0) for ad2, k in kullanicilar.items()
                 if ad2 != _ORTAK and isinstance(k, dict)] + [0])
            fails = ortak_fails + login_max
        sure = kilit_suresi(fails)
        yeni_kilit = (an + sure) if sure > 0 else 0.0

        ortak_eski_kilit = float(ortak.get("locked_until", 0.0) or 0.0)
        ortak.update({"fails": ortak_fails, "son": an,
                      "locked_until": max(ortak_eski_kilit, yeni_kilit)})
        kullanicilar[_ORTAK] = ortak
        if alan == ALAN_GIRIS:
            kullanici_eski_kilit = float(kayit.get("locked_until", 0.0) or 0.0)
            kayit.update({"fails": kullanici_fails, "son": an,
                          "locked_until": max(kullanici_eski_kilit, yeni_kilit)})
            kullanicilar[ad] = kayit

        surec = dict(veri["surec"])
        surec["fails"] = int(surec.get("fails", 0) or 0) + 1
        surec["son"] = an
        if int(surec["fails"]) >= SUREC_ESIK:
            surec["locked_until"] = an + SUREC_KILIT_SN
        veri["surec"] = surec

        _tazele(veri, an)
        _yaz(veri)
    _denetim(KOD_BASARISIZ, ad or alan, kalan_sn=sure, fails=fails, kaynak=alan)
    if sure > 0:
        _denetim(KOD_KILITLI, ad or alan, kalan_sn=sure, fails=fails, kaynak=alan)
    return {"ok": False, "reason_code": KOD_BASARISIZ, "alan": "parola",
            "kalan_sn": sure, "fails": fails, "kullanici": ad or alan}


def basarili(kullanici: str, *, simdi: float | None = None,
             alan: str = ALAN_GIRIS) -> dict[str, Any]:
    """Doğru parola: ortak sayacı ve girişte kullanıcı sayacını sıfırla."""
    an = _simdi(simdi)
    ad = _ad(kullanici)
    with _dosya_kilidi() as kilit_ok:
        if not kilit_ok:
            return {"ok": False, "reason_code": KOD_OKUNAMADI,
                    "alan": "parola", "kalan_sn": 0.0, "fails": 0,
                    "kullanici": ad or alan}
        veri, okundu = _oku()
        if not okundu:
            return {"ok": True, "reason_code": "gecerli", "alan": "",
                    "kalan_sn": 0.0, "fails": 0, "kullanici": ""}
        degisti = False
        if alan == ALAN_GIRIS and ad in veri["kullanicilar"]:
            veri["kullanicilar"].pop(ad, None)
            degisti = True
        if _ORTAK in veri["kullanicilar"]:
            veri["kullanicilar"].pop(_ORTAK, None)
            degisti = True
        if degisti:
            _tazele(veri, an)
            _yaz(veri)
    return {"ok": True, "reason_code": "gecerli", "alan": "",
            "kalan_sn": 0.0, "fails": 0, "kullanici": ad}


# ------------------------------------------- P0-54: yedek parolası sarmalayıcıları
def yedek_kontrol(*, simdi: float | None = None) -> dict[str, Any]:
    """Yedek parolası öncesi aynı ortak sayaç/limit kontrolü."""
    return kontrol("", simdi=simdi, alan=ALAN_YEDEK)


def yedek_basarisiz(*, simdi: float | None = None) -> dict[str, Any]:
    """Yanlış yedek parolası: ortak sayacı artır (kalıcı, dosya kilitli)."""
    return basarisiz("", simdi=simdi, alan=ALAN_YEDEK)


def yedek_basarili(*, simdi: float | None = None) -> dict[str, Any]:
    """Doğru yedek parolası: ortak sayacı sıfırla."""
    return basarili("", simdi=simdi, alan=ALAN_YEDEK)


def status() -> dict[str, Any]:
    """Panel/denetim görünümü — parola/tuz/hash içermez."""
    veri, okundu = _oku()
    ortak = _ortak_kayit(veri)
    kullanici_sayisi = len([k for k in veri["kullanicilar"] if k != _ORTAK])
    return {"surum": SURUM, "okundu": okundu,
            "politika": [{"esik": esik, "sure_sn": sn} for esik, sn in POLITIKA],
            "surec_esik": SUREC_ESIK, "surec_kilit_sn": SUREC_KILIT_SN,
            "surec_fails": int(veri["surec"].get("fails", 0) or 0),
            "ortak_fails": int(ortak.get("fails", 0) or 0),
            "kullanici_sayisi": kullanici_sayisi}

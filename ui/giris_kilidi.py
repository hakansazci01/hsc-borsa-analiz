"""P0-21 — GİRİŞ DENEME KİLİDİ (brute-force koruması).

Gerçek giriş noktaları (kanıt):

* ``streamlit_app.py:206`` — panel giriş formu → ``ui.auth.login``
* ``ui/mobile_session.py:106`` — mobil oturum → ``ui.auth.login``
* ``ui/auth.py:95`` — parolayı doğrulayan TEK yer (PBKDF2 + ``compare_digest``)
* ``backend/app/services/install_bridge.py:205`` — FastAPI hizmeti; önce kendi
  DB kilidine bakar, sonra ``ui.auth.login`` çağırır (``:217``)

Bu modül ``ui.auth.login`` içinden çağrılır: sayaç/kilit tek yerde tutulur,
panel ve mobil yol aynı kilidi görür.

Politika (artan bekleme)::

    5 başarısız  →  60 sn
    10 başarısız → 300 sn
    20 başarısız → 900 sn
    Süreç geneli 30 başarısız → tüm kullanıcılar için 300 sn

Durum dosyası ``users/giris_kilidi.json``: içinde **parola, tuz, hash YOK**;
yalnız kullanıcı adı, sayaç ve zaman damgası. Yazım atomiktir; dosya bozuksa
kilit **fail-closed** davranır (sayaç silinerek koruma atlatılamaz).
"""

from __future__ import annotations

import json
import logging
import math
import os
import time
from pathlib import Path
from typing import Any

_log = logging.getLogger(__name__)

#: Kalıcı durum (sır değil). Testler bu sabiti sandbox'a yönlendirir.
STATE_FILE = Path(__file__).resolve().parent.parent / "users" / "giris_kilidi.json"
SURUM = 1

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


def _oku() -> tuple[dict[str, Any], bool]:
    """(durum, ok). Dosya yok → boş/ok. Bozuk/okunamaz → ok=False (fail-closed)."""
    try:
        if not STATE_FILE.exists():
            return _bos_durum(), True
        ham = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return _bos_durum(), False
    if not isinstance(ham, dict) or int(ham.get("surum", 0) or 0) != SURUM:
        return _bos_durum(), False
    kullanicilar = ham.get("kullanicilar")
    surec = ham.get("surec")
    if not isinstance(kullanicilar, dict) or not isinstance(surec, dict):
        return _bos_durum(), False
    return {"surum": SURUM, "kullanicilar": kullanicilar,
            "surec": {"fails": int(surec.get("fails", 0) or 0),
                      "locked_until": float(surec.get("locked_until", 0.0) or 0.0),
                      "son": float(surec.get("son", 0.0) or 0.0)}}, True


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
             fails: int = 0) -> None:
    """Denetim kaydı — parola YOK, yalnız kod/sayaç/zaman (P0-19 üslubu)."""
    _log.warning("GİRİŞ RED: %s (kullanici=%s, fails=%s, kalan=%.0fsn)",
                 kod, kullanici, fails, kalan_sn)
    try:
        from ui import audit_log

        if not Path(str(audit_log.AUDIT_FILE)).is_absolute():
            return      # canlı users/ hedefi: dosya açma (log yukarıda)
        audit_log.append("system", "LOGIN_GUARD_DECISION", {
            "decision": "LOGIN_GUARD", "gate": kod, "code": kod,
            "reason": "parola", "symbol": kullanici,
            "source": "ui.giris_kilidi",
            "idempotency_key": f"giris:{kod}:{kullanici}:{int(time.time())}",
        })
    except Exception:
        return


def durum(kullanici: str, *, simdi: float | None = None) -> dict[str, Any]:
    """Kilit durumu. ``ok=False`` → bu istek REDDEDİLİR (doğru parola dahil)."""
    an = _simdi(simdi)
    veri, okundu = _oku()
    ad = str(kullanici or "").strip().lower()
    if not okundu:
        return {"ok": False, "reason_code": KOD_OKUNAMADI, "alan": "kilit_durumu",
                "kalan_sn": 0.0, "fails": 0, "kullanici": ad}
    kayit = veri["kullanicilar"].get(ad) or {}
    kullanici_kilit = float(kayit.get("locked_until", 0.0) or 0.0)
    surec_kilit = float(veri["surec"].get("locked_until", 0.0) or 0.0)
    kilit = max(kullanici_kilit, surec_kilit)
    kalan = max(0.0, kilit - an)
    if kalan > 0:
        return {"ok": False, "reason_code": KOD_KILITLI, "alan": "kilit",
                "kalan_sn": kalan, "fails": int(kayit.get("fails", 0) or 0),
                "kullanici": ad}
    return {"ok": True, "reason_code": "gecerli", "alan": "",
            "kalan_sn": 0.0, "fails": int(kayit.get("fails", 0) or 0),
            "kullanici": ad}


def kontrol(kullanici: str, *, simdi: float | None = None) -> dict[str, Any]:
    """Giriş öncesi kilit kontrolü; kilitliyse denetime yaz."""
    sonuc = durum(kullanici, simdi=simdi)
    if not sonuc["ok"]:
        _denetim(str(sonuc["reason_code"]), sonuc["kullanici"],
                 kalan_sn=float(sonuc["kalan_sn"]), fails=int(sonuc["fails"]))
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


def basarisiz(kullanici: str, *, simdi: float | None = None) -> dict[str, Any]:
    """Başarısız denemeyi say; eşik aşıldıysa kilitle. Denetime yaz."""
    an = _simdi(simdi)
    veri, okundu = _oku()
    if not okundu:
        # Durum bozuksa sayaç güvenilmez: kilidi TAZE kur (atlatma engellenir).
        veri = _bos_durum()
    ad = str(kullanici or "").strip().lower()
    kayit = dict(veri["kullanicilar"].get(ad) or {})
    fails = int(kayit.get("fails", 0) or 0) + 1
    sure = kilit_suresi(fails)
    kayit.update({"fails": fails, "son": an,
                  "locked_until": (an + sure) if sure > 0 else 0.0})
    veri["kullanicilar"][ad] = kayit

    surec = dict(veri["surec"])
    surec["fails"] = int(surec.get("fails", 0) or 0) + 1
    surec["son"] = an
    if int(surec["fails"]) >= SUREC_ESIK:
        surec["locked_until"] = an + SUREC_KILIT_SN
    veri["surec"] = surec

    _tazele(veri, an)
    _yaz(veri)
    _denetim(KOD_BASARISIZ, ad, kalan_sn=sure, fails=fails)
    if sure > 0:
        _denetim(KOD_KILITLI, ad, kalan_sn=sure, fails=fails)
    return {"ok": False, "reason_code": KOD_BASARISIZ, "alan": "parola",
            "kalan_sn": sure, "fails": fails, "kullanici": ad}


def basarili(kullanici: str, *, simdi: float | None = None) -> dict[str, Any]:
    """Başarılı giriş: kullanıcı sayacını sıfırla (süreç sayacı korunur)."""
    an = _simdi(simdi)
    veri, okundu = _oku()
    if not okundu:
        return {"ok": True, "reason_code": "gecerli", "alan": "",
                "kalan_sn": 0.0, "fails": 0, "kullanici": ""}
    ad = str(kullanici or "").strip().lower()
    if ad in veri["kullanicilar"]:
        veri["kullanicilar"].pop(ad, None)
        _tazele(veri, an)
        _yaz(veri)
    return {"ok": True, "reason_code": "gecerli", "alan": "",
            "kalan_sn": 0.0, "fails": 0, "kullanici": ad}


def status() -> dict[str, Any]:
    """Panel/denetim görünümü — parola/tuz/hash içermez."""
    veri, okundu = _oku()
    return {"surum": SURUM, "okundu": okundu,
            "politika": [{"esik": esik, "sure_sn": sn} for esik, sn in POLITIKA],
            "surec_esik": SUREC_ESIK, "surec_kilit_sn": SUREC_KILIT_SN,
            "surec_fails": int(veri["surec"].get("fails", 0) or 0),
            "kullanici_sayisi": len(veri["kullanicilar"])}

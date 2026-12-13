"""ÜLKE BAZLI VERGİ GÖRÜNÜMÜ + YEREL SAAT (uluslararası).

- Her ülke için para birimi, varsayılan lot yöntemi, saat dilimi ve kısa not.
- Lot raporu ``tax_lot_export`` ile hesaplanır (FIFO/LIFO/HIFO).
- Saat gösterimi ``locale_format`` + zoneinfo ile kullanıcı ülkesine çevrilir.

ÖNEMLİ: Bu modül **vergi tavsiyesi vermez**; yalnızca kayıtlı işlemlerden
bilgilendirici bir özet üretir. Resmî beyan için uzman gerekir.
Emir göndermez, kapıyı açmaz (NO-GO).
"""
from __future__ import annotations

import datetime as _dt
from typing import Any

from ui import locale_format as lf

#: ülke -> {ad, para, yontem, dilim, kdv_notu}
ULKELER: dict[str, dict[str, Any]] = {
    "TR": {"ad": "Türkiye", "para": "TRY", "yontem": "FIFO",
           "dilim": "Europe/Istanbul",
           "not": "Kripto varlık kazançları için gelir vergisi bildirim yükümlülüğü olabilir."},
    "US": {"ad": "United States", "para": "USD", "yontem": "FIFO",
           "dilim": "America/New_York",
           "not": "IRS: varlık satışları sermaye kazancı; FIFO varsayılan, specific-ID seçilebilir."},
    "DE": {"ad": "Deutschland", "para": "EUR", "yontem": "FIFO",
           "dilim": "Europe/Berlin",
           "not": "Almanya: 1 yıldan kısa elde tutulan kripto kazançları vergiye tabidir (muafiyet tutarı vardır)."},
    "GB": {"ad": "United Kingdom", "para": "EUR", "yontem": "FIFO",
           "dilim": "Europe/London",
           "not": "HMRC: hisse havuzu (share pooling) kuralları; yıllık istisna tutarı."},
    "AE": {"ad": "United Arab Emirates", "para": "USD", "yontem": "FIFO",
           "dilim": "Asia/Dubai",
           "not": "BAE: kişisel gelir vergisi yok; kurumsal/kripto düzenlemeleri değişebilir."},
}

VARSAYILAN = "TR"


def ulkeler() -> list[dict[str, Any]]:
    return [{"kod": k, **v} for k, v in ULKELER.items()]


def profil(ulke: str | None = None) -> dict[str, Any]:
    k = str(ulke or VARSAYILAN).upper()
    v = ULKELER.get(k, ULKELER[VARSAYILAN])
    return {"ulke": k if k in ULKELER else VARSAYILAN, **v,
            "vergi_tavsiyesi_degil": True, "live_allowed": False, "go": False}


def yerel_saat(ulke: str | None = None,
               an: _dt.datetime | None = None) -> dict[str, Any]:
    """Ülkenin saat diliminde şu an (veya verilen an)."""
    p = profil(ulke)
    an = an or _dt.datetime.now(_dt.timezone.utc)
    if an.tzinfo is None:
        an = an.replace(tzinfo=_dt.timezone.utc)
    try:
        from zoneinfo import ZoneInfo

        yerel = an.astimezone(ZoneInfo(p["dilim"]))
    except Exception:
        yerel = an
    return {"ulke": p["ulke"], "dilim": p["dilim"],
            "saat": yerel.strftime("%H:%M"), "tarih": yerel.strftime("%Y-%m-%d"),
            "gosterim": lf.tarih(an, saat=True, dilim=p["dilim"]),
            "utc": an.astimezone(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "live_allowed": False}


def lot_raporu(islemler: list[dict[str, Any]], *, ulke: str | None = None,
               yontem: str | None = None) -> dict[str, Any]:
    """Ülkenin varsayılan (veya verilen) yöntemiyle maliyet bazı raporu."""
    from ui import tax_lot_export

    p = profil(ulke)
    sonuc = tax_lot_export.cost_basis(list(islemler or []),
                                     method=(yontem or p["yontem"]))
    kazanc = sonuc.get("total_gain") if sonuc.get("ok") else None
    return {**sonuc, "ulke": p["ulke"], "ulke_adi": p["ad"],
            "para_birimi": p["para"], "yontem_kullanilan": yontem or p["yontem"],
            "kazanc_gosterim": (lf.para(kazanc, p["para"], dil_=None)
                                if kazanc is not None else "—"),
            "saat": yerel_saat(p["ulke"]),
            "not": p["not"], "vergi_tavsiyesi_degil": True,
            "verdict": "NO-GO", "live_allowed": False}


def analiz() -> dict[str, Any]:
    return {"ulke_sayisi": len(ULKELER), "ulkeler": ulkeler(),
            "vergi_tavsiyesi_degil": True,
            "verdict": "NO-GO", "live_allowed": False}


__all__ = ["ULKELER", "VARSAYILAN", "ulkeler", "profil", "yerel_saat",
           "lot_raporu", "analiz"]

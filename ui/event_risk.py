"""
Olay riski koruması — makro takvimden gelen yüksek önemli olaylar için
savunma amaçlı pencere. Olaylar asla AL/SAT sinyali üretmez; yalnızca yeni
girişi engelleyen bir risk filtresidir.

Kaynak: borsapy EconomicCalendar (bkz. ui/economic_calendar.py). Saatler
Türkiye saatine (TRT) göre yorumlanır; şüpheli/eksik veride "manuel kontrol"
önerilir, sessizce "olay yok" denmez.

P0-11 — KAPI BAĞLANTISI:
``blackout()`` emir kapısının (``ui/order_gateway.guard_order``) kullandığı
veri katmanıdır:

* Pencere içinde (±``WINDOW_MIN`` dk) **yeni GİRİŞ** emri ``event_blackout``
  ile reddedilir. Risk AZALTAN işlemler (SATIŞ / pozisyon kapatma-azaltma) ve
  iptal bu kontrolden muaftır.
* Takvim OKUNAMAZSA (istisna/ağ hatası) sessizce "geçti" DENMEZ: durum
  ``event_data_unavailable`` olur ve yeni giriş **fail-closed** engellenir.
* Takvim okundu ama boşsa (gerçekten olay yok) durum ``none`` → giriş serbest.
"""

from __future__ import annotations

import re
from datetime import datetime, time, timedelta
from typing import Any

import streamlit as st

from ui.economic_calendar import today_events_checked

WINDOW_MIN = 15
_HIGH = {"high", "3", "yüksek", "yuksek"}
_TR = {"TÜRKİYE", "TURKEY", "TR", "TÜRKIYE"}

# Kapı gerekçe kodları (ui/order_gateway.REASON_CODES ile aynı)
CODE_BLACKOUT = "event_blackout"
CODE_UNAVAILABLE = "event_data_unavailable"


def _yuksek_olaylar(events: list[dict[str, Any]], now: datetime) -> list[dict[str, Any]]:
    """Yüksek önemli TR olaylarını (varsa) mutlak zamanla çıkarır."""
    high: list[dict[str, Any]] = []
    for event in events or ():
        importance = str(event.get("Importance", "")).strip().lower()
        country = str(event.get("Country", "")).strip().upper()
        if importance not in _HIGH or (country and country not in _TR):
            continue
        match = re.search(r"(\d{1,2}):(\d{2})", str(event.get("Time", "")))
        if not match:
            high.append({"event": str(event.get("Event", "olay")), "time": "",
                         "exact": False})
            continue
        hour, minute = int(match.group(1)), int(match.group(2))
        if hour > 23 or minute > 59:
            continue
        # Gece yarısı geçişi: "00:32" bugün 23:32 için YARIN demektir.
        # Olayı yalnızca now.date()'e sabitlemek, sonraki olayı kaybettiriyordu.
        # Aday günlerden zamana EN YAKIN olanı seç (dün / bugün / yarın).
        adaylar = [
            datetime.combine(now.date() + timedelta(days=g),
                             time(hour, minute), tzinfo=now.tzinfo)
            for g in (-1, 0, 1)
        ]
        moment = min(adaylar, key=lambda m: abs((m - now).total_seconds()))
        high.append({"event": str(event.get("Event", "olay")),
                     "time": f"{hour:02d}:{minute:02d}", "exact": True,
                     "moment": moment})
    return high


def blackout(*, simdi: datetime | None = None,
             olaylar: list[dict[str, Any]] | None = None,
             hata: str | None = None,
             pencere_dk: int = WINDOW_MIN) -> dict[str, Any]:
    """Olay blackout durumu — emir kapısı ve paneller için TEK veri kaynağı.

    Dönen önemli alanlar: ``durum`` (active/upcoming/none/unavailable),
    ``aktif``, ``yeni_giris_engelli``, ``kod``, ``mesaj``, ``olay``,
    ``kalan_dk``, ``sonraki``, ``veri`` (ok/bos/okunamadi).
    """
    if olaylar is None and hata is None:
        olaylar, hata = today_events_checked()
    now = simdi or datetime.now().astimezone()
    if now.tzinfo is None:
        now = now.astimezone()
    events = list(olaylar or [])
    high = _yuksek_olaylar(events, now)

    if hata:
        veri = "okunamadi"
    elif events:
        veri = "ok"
    else:
        veri = "bos"

    # Pencere içindeki (en yakın) olay
    aktif: dict[str, Any] | None = None
    aktif_fark: float | None = None
    for item in high:
        if not item.get("exact"):
            continue
        fark = (item["moment"] - now).total_seconds() / 60.0
        if abs(fark) <= pencere_dk:
            if aktif_fark is None or abs(fark) < abs(aktif_fark):
                aktif, aktif_fark = item, fark
    # Sonraki (gelecekteki) olay
    sonraki: dict[str, Any] | None = None
    for item in high:
        if not item.get("exact"):
            continue
        fark = (item["moment"] - now).total_seconds() / 60.0
        if fark > 0 and (sonraki is None or fark < sonraki["kalan_dk"]):
            sonraki = {"event": item["event"], "time": item["time"],
                       "kalan_dk": round(fark, 1),
                       "moment": item["moment"].isoformat()}

    sonuc: dict[str, Any] = {
        "pencere_dk": int(pencere_dk),
        "veri": veri,
        "hata": hata,
        "olaylar": high,
        "aktif": aktif is not None,
        "olay": None,
        "kalan_dk": None,
        "pencere_kalan_dk": None,
        "sonraki": sonraki,
        "kod": None,
        "yeni_giris_engelli": False,
        "kaynak": "ui.economic_calendar.today_events_checked",
    }

    if veri == "okunamadi":
        sonuc.update({
            "durum": "unavailable",
            "yeni_giris_engelli": True,
            "kod": CODE_UNAVAILABLE,
            "mesaj": ("Olay takvimi okunamadı (" + str(hata) + ") — yeni giriş "
                      "fail-closed engellendi (risk azaltan işlemler serbest)."),
        })
        return sonuc

    if aktif is not None:
        kalan = round(aktif_fark or 0.0, 1)
        bitis = round(pencere_dk - abs(kalan), 1)
        sonuc.update({
            "durum": "active",
            "olay": {"event": aktif["event"], "time": aktif["time"]},
            "kalan_dk": kalan,
            "pencere_kalan_dk": bitis,
            "yeni_giris_engelli": True,
            "kod": CODE_BLACKOUT,
            "mesaj": (f"Olay blackout: {aktif['event']} {aktif['time']} "
                      f"(olaya {kalan:+.0f} dk, ±{pencere_dk} dk pencere, "
                      f"kapanışa {bitis:.0f} dk) — yeni giriş engelli, "
                      "risk azaltan işlem serbest."),
        })
        return sonuc

    sonuc["durum"] = "upcoming" if high else "none"
    parcalar = []
    if sonraki:
        parcalar.append(f"Sonraki yüksek önemli olay: {sonraki['event']} "
                        f"{sonraki['time']} ({sonraki['kalan_dk']:.0f} dk sonra)")
    if veri == "bos":
        parcalar.append("Takvim okundu, bugün yüksek önemli TR olayı yok.")
    else:
        parcalar.append("Aktif blackout penceresi yok.")
    sonuc["mesaj"] = " · ".join(parcalar)
    return sonuc


@st.cache_data(ttl="30m", show_spinner=False)
def assess() -> dict[str, Any]:
    """Panel yardımcısı — blackout() çıktısını eski anahtarlarla birlikte verir."""
    b = blackout()
    if b["veri"] == "okunamadi":
        note = "Ekonomik takvime ulaşılamadı; yeni girişler fail-closed engelli " \
               "— olay riskini manuel kontrol edin."
    elif b["durum"] == "active":
        note = b["mesaj"]
    elif b["olaylar"]:
        note = "Bugün yüksek önemli TR olayı var: " + ", ".join(
            f"{i['event']} {i.get('time') or '(saat belirsiz)'}"
            for i in b["olaylar"][:3])
    else:
        note = "Bugün yüksek önemli TR olayı görünmüyor; takvim gecikmeli olabilir."
    return {**b, "level": ("active" if b["durum"] == "active"
                           else "unknown" if b["veri"] == "okunamadi"
                           else "upcoming" if b["olaylar"] else "none"),
            "note": note, "high": b["olaylar"]}


def render(flag: dict[str, Any]) -> None:
    level = flag.get("level", "unknown")
    if level == "active":
        st.warning(flag["note"], icon=":material/event:", title="Olay riski aktif")
    elif level == "unknown":
        st.caption("⚠ " + flag["note"])
    elif flag.get("high"):
        st.caption("📅 " + flag["note"])
    # P0-11 — sonraki olay zamanı/adı ve pencere durumu (panel görünürlüğü)
    sonraki = flag.get("sonraki") or {}
    if sonraki:
        st.caption(f"⏱ Sonraki blackout: {sonraki.get('event')} "
                   f"{sonraki.get('time')} · {sonraki.get('kalan_dk')} dk sonra "
                   f"(±{flag.get('pencere_dk', WINDOW_MIN)} dk pencere)")
    if flag.get("yeni_giris_engelli"):
        st.caption("🚫 Yeni girişler engelli — pozisyon kapatma/azaltma serbest.")

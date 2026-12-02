# -*- coding: utf-8 -*-
"""MOBİL SADE GÖRÜNÜM — 34 kontrolü mobilde okunur özet.

Meta ::HATIRLAT24: APK mobilde kullanılıyor; 34 kontrol mobilde karmaşaya
dönüşürse kullanıcı NO-GO'yu okuyamaz. Bu modül tek ekranlık sade görünüm sağlar.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

CAPTIONS = {
    "edge": ("EDGE YOK", "HAC · PBO · Holm · meta-labeling · bozunum · CPCV"),
    "maliyet": ("MALİYET ÖLDÜRÜCÜ", "60 bp → 225 bp · sıfır ücrette bile kayıp"),
    "risk": ("RİSK YÖNETİLEBİLİR", "VaR %2,3 · CVaR %3,8 · Kelly −0,10"),
    "mekanizma": ("TRENDDE ENVANTER", "grid −₺275 · kaybın %47'si trendde"),
    "sistem": ("SİSTEM HAZIR", "34/34 NO-GO · heartbeat · yedek · güvenlik"),
}


def compact_cards() -> dict[str, Any]:
    """Beş kartlık mobil özet verisi."""
    cards = []
    for key, (title, detail) in CAPTIONS.items():
        cards.append({"key": key, "title": title, "detail": detail,
                      "verdict": "NO-GO", "live_allowed": False})
    return {"ok": True, "cards": cards, "total": len(cards), "live_allowed": False}


def headline() -> str:
    return "🔒 CANLI KAPALI · NO-GO · 34/34 KONTROL AYNI FİKİRDE"


def audit() -> dict[str, Any]:
    c = compact_cards()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "cards": c["total"], "live_allowed": False}


def render() -> None:
    """Streamlit mobil sade görünüm (yalnızca açıkça çağrılırsa)."""
    import streamlit as st

    st.error("### CANLI İŞLEM KAPALI — gerçek emir gönderilmez", icon=":material/lock:")
    st.markdown(f"#### {headline()}")
    for card in compact_cards()["cards"]:
        with st.container(border=True):
            st.markdown(f"**{card['title']}** — `{card['verdict']}`")
            st.caption(card["detail"])
    with st.expander("Detaylı kanıtı gör", expanded=False):
        st.caption("KÂR MERKEZİ sayfasında masaüstünde 34 kontrolün tamamı görünür. "
                   "Bu özet yalnızca mobil okunabilirlik içindir; karar değiştirmez.")

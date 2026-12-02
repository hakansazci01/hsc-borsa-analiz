"""Dünya İzleme (salt okunur) — küresel bağlam ekranı; emir kaynağı DEĞİLDİR.

Yalnızca ui.global_context.context() sonucunu gösterir. Ağa çıkmaz, emir
göndermez, gizli anahtar okumaz. Türkiye işlemleri tek kuralla (Binance TR) kalır.
"""

from __future__ import annotations

import streamlit as st

from ui.global_context import context



def render() -> None:
    """Salt okunur bağlamı çizer; hiçbir eylem düğmesi/emir akışı içermez."""
    data = context()

    st.title("Dünya İzleme (salt okunur)", icon=":material/public:")
    st.warning(
        "**Bu ekran ASLA emir üretmez veya göndermez.** Dünyayı izle, "
        "Türkiye'de tek yerden, tek kuralla işlem yap: Binance TR. "
        "Global fiyatlar emir kaynağı olamaz; buradaki her şey yalnızca bağlamdır.",
        icon=":material/warning:",
    )
    st.caption(
        f"Ticari ilgililik: **{data['trading_relevance']}** · "
        f"Emir kaynağı: **Hayır** · {data['execution_rule']}"
    )

    if not data["available"]:
        st.info(
            "Dünya bağlamı verisi alınamadı. Veri uydurulmaz: makro olaylar ve "
            "piyasa göstergeleri boş bırakılır.",
            icon=":material/info:",
        )
    else:
        st.subheader("Makro takvim — yüksek / orta önem", divider="gray")
        if data["macro_events"]:
            st.dataframe(
                data["macro_events"], hide_index=True,
                alt="Yüksek/orta önemli günün makro olayları (salt okunur bağlam)",
            )
        else:
            st.caption("Yüksek/orta önemli makro olay bulunamadı.")

        st.subheader("Küresel piyasa göstergeleri (bağlam)", divider="gray")
        if data["market_snapshot"]:
            st.dataframe(
                data["market_snapshot"], hide_index=True,
                alt="Küresel piyasa göstergeleri (emir kaynağı değil)",
            )
        else:
            st.caption("Piyasa göstergesi alınamadı.")

    st.caption(
        f"Veri yaşı: {data['data_age'] or 'belirtilmemiş'} — {data['data_age_note']}"
    )

    with st.expander("Sınırlamalar ve güvenlik notu", icon=":material/info:"):
        for item in data["limitations"]:
            st.markdown(f"- {item}")
        st.caption("Kaynaklar: " + ", ".join(data["sources"]))


render()

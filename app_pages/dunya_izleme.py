"""Dünya İzleme (salt okunur) — küresel bağlam ekranı; emir kaynağı DEĞİLDİR.

Yalnızca ui.global_context.context() sonucunu gösterir. Ağa çıkmaz, emir
göndermez, gizli anahtar okumaz. Türkiye işlemleri tek kuralla (Binance TR) kalır.
"""

from __future__ import annotations

import streamlit as st

from ui.global_context import context
import ui.i18n


def render() -> None:
    """Salt okunur bağlamı çizer; hiçbir eylem düğmesi/emir akışı içermez."""
    data = context()

    st.title(ui.i18n.m('Dünya İzleme (salt okunur)'), icon=":material/public:")
    st.warning(
        ui.i18n.m("**Bu ekran ASLA emir üretmez veya göndermez.** Dünyayı izle, Türkiye'de tek yerden, tek kuralla işlem yap: Binance TR. Global fiyatlar emir kaynağı olamaz; buradaki her şey yalnızca bağlamdır."),
        icon=":material/warning:",
    )
    st.caption(
        ui.i18n.m('Ticari ilgililik: **{p0}** · Emir kaynağı: **Hayır** · {p1}', p0=data['trading_relevance'], p1=data['execution_rule'])
    )

    if not data["available"]:
        st.info(
            ui.i18n.m('Dünya bağlamı verisi alınamadı. Veri uydurulmaz: makro olaylar ve piyasa göstergeleri boş bırakılır.'),
            icon=":material/info:",
        )
    else:
        st.subheader(ui.i18n.m('Makro takvim — yüksek / orta önem'), divider="gray")
        if data["macro_events"]:
            st.dataframe(
                data["macro_events"], hide_index=True,
                alt=ui.i18n.m("Yüksek/orta önemli günün makro olayları (salt okunur bağlam)"),
            )
        else:
            st.caption(ui.i18n.m('Yüksek/orta önemli makro olay bulunamadı.'))

        st.subheader(ui.i18n.m('Küresel piyasa göstergeleri (bağlam)'), divider="gray")
        if data["market_snapshot"]:
            st.dataframe(
                data["market_snapshot"], hide_index=True,
                alt=ui.i18n.m("Küresel piyasa göstergeleri (emir kaynağı değil)"),
            )
        else:
            st.caption(ui.i18n.m('Piyasa göstergesi alınamadı.'))

    st.caption(
        ui.i18n.m('Veri yaşı: {p0} — {p1}', p0=data['data_age'] or 'belirtilmemiş', p1=data['data_age_note'])
    )

    with st.expander(ui.i18n.m('Sınırlamalar ve güvenlik notu'), icon=":material/info:"):
        for item in data["limitations"]:
            st.markdown(ui.i18n.m('- {p0}', p0=item))
        st.caption(ui.i18n.m("Kaynaklar: ") + ", ".join(data["sources"]))


render()

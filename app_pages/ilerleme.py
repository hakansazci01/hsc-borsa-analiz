"""Hedefe İlerleme — canlı kanıt barı (gerçek eşiklerden, süs değil)."""

from __future__ import annotations

import streamlit as st

from ui import kanit_ilerleme
from ui import i18n


def render() -> None:
    st.title(i18n.m('Hedefe İlerleme'), icon=":material/trending_up:")
    st.caption(
        i18n.m('Her değer gerçek kanıt dosyasından ve tek eşik kaynağından gelir; 10 saniyede bir tazelenir. Yüksek bar = gerçek emir kapısına yakınlık (yetki DEĞİL). **paper-only/NO-GO.**')
    )
    _bar()


@st.fragment(run_every="10s")
def _bar() -> None:
    p = kanit_ilerleme.ilerleme()
    st.progress(p["yuzde"], text=f"Kanıt tamamlanması: %{p['yuzde100']}")
    st.caption(
        i18n.m('Kaynak: {p0} · güncelleme {p1} · kapı {p2}', p0=p['kaynak'], p1=p.get('guncelleme') or '—', p2='GO' if p['kapi_go'] else 'NO-GO')
    )
    for k in p["kriterler"]:
        yon = "<" if k["iyi"] == "dusuk" else "≥"
        st.progress(
            k["yuzde"],
            text=(f"{k['ad']}: {k['deger'] if k['deger'] is not None else 'ölçülemedi'} "
                  f"(eşik {yon} {k['esik']}) — {'GEÇTİ' if k['gecti'] else 'BEKLİYOR'}"),
        )
    st.caption(p["not"])


render()

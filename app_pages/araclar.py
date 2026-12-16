"""ARAÇLAR - mobilde tek dokunuşla tüm analiz sayfalarına erişim hub'ı.

Salt bağlantı sayfasıdır: veri çekmez, emir üretmez; NO-GO korunur.
"""
from __future__ import annotations

import streamlit as st

from ui import i18n

st.set_page_config(page_title=i18n.m('Araçlar'), page_icon=":material/apps:",
                   layout="wide")

st.title(i18n.m('Araçlar'), icon=":material/apps:")
st.caption(i18n.m(
    'Tüm analiz sayfalarına tek yerden erişim. Salt okunur panel; gerçek emir '
    'gönderilmez, **NO-GO** korunur.'))

GRUPLAR = [
    (i18n.m('Grafik & Oynatma'), [
        ("app_pages/bar_replay.py", i18n.m('Bar Replay'), ":material/replay:"),
        ("app_pages/grafik_studio.py", i18n.m('Grafik Stüdyo'), ":material/draw:"),
    ]),
    (i18n.m('Piyasalar'), [
        ("app_pages/viop.py", i18n.m('VİOP'), ":material/candlestick_chart:"),
        ("app_pages/al_sat.py", i18n.m('Al-Sat'), ":material/swap_vert:"),
        ("app_pages/kapsamli_tarama.py", i18n.m('Kapsamlı Tarama'),
         ":material/travel_explore:"),
        ("app_pages/dunya_borsalari.py", i18n.m('Dünya Borsaları'),
         ":material/public:"),
        ("app_pages/hisse.py", i18n.m('Hisse Analizi'), ":material/query_stats:"),
    ]),
    (i18n.m('Portföy & Risk'), [
        ("app_pages/olasilik_portfoyu.py", i18n.m('Olasılık Portföyü'),
         ":material/casino:"),
        ("app_pages/kar_merkezi.py", i18n.m('Kâr Merkezi'), ":material/savings:"),
        ("app_pages/risk.py", i18n.m('Risk'), ":material/shield:"),
    ]),
]

for baslik, sayfalar in GRUPLAR:
    st.subheader(baslik, divider="gray")
    for i in range(0, len(sayfalar), 2):
        sol, sag = st.columns(2)
        for kolon, (yol, etiket, ikon) in zip(
                (sol, sag), sayfalar[i:i + 2]):
            with kolon, st.container(border=True):
                try:
                    st.page_link(yol, label=etiket, icon=ikon)
                except Exception:
                    st.caption(etiket)

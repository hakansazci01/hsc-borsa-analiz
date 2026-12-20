"""VİOP - vadeli işlem ve opsiyon sözleşmeleri (İş Yatırım verisi).

Veri ~15 dakika gecikmelidir; salt okunur analiz, gerçek emir gönderilmez (NO-GO).
"""
from __future__ import annotations

import altair as alt
import streamlit as st

from ui import i18n
from ui import viop_view as vv

st.set_page_config(page_title=i18n.m('VİOP'), page_icon=":material/candlestick_chart:",
                   layout="wide")

st.title(i18n.m('VİOP · vadeli ve opsiyon'), icon=":material/candlestick_chart:")
st.caption(i18n.m(
    'Borsa İstanbul türev piyasası sözleşmeleri. Veri İş Yatırım kaynaklı ve '
    '**~15 dakika gecikmelidir**. Salt okunur analizdir; gerçek emir '
    'gönderilmez, **NO-GO** korunur.'))


@st.cache_data(ttl=300, show_spinner=False)
def _veri(kaynak: str):
    import borsapy as bp

    v = bp.VIOP()
    df = v.futures if kaynak == "Vadeli" else v.options
    return vv.temizle(df)


secim = st.radio(i18n.m('Piyasa'), [i18n.m("Vadeli"), i18n.m("Opsiyon")], horizontal=True)
secim_kod = "Vadeli" if secim == i18n.m("Vadeli") else "Opsiyon"
try:
    df = _veri(secim_kod)
except Exception as exc:
    st.error(i18n.m('VİOP verisi alınamadı: {p0}', p0=f"{type(exc).__name__}: {exc}"))
    st.stop()

if df.empty:
    st.info(i18n.m('VİOP verisi boş döndü; kaynak geçici olarak yanıt vermiyor olabilir.'))
    st.stop()

ozet = vv.kategori_ozet(df)
m1, m2, m3 = st.columns(3)
m1.metric(i18n.m('Sözleşme'), len(df))
m2.metric(i18n.m('Kategori'), len(ozet))
m3.metric(i18n.m('Toplam hacim (kontrat)'),
          f"{sum(x['hacim'] for x in ozet.values()):,.0f}")

if ozet:
    st.caption(" · ".join(
        f"{k}: {v['adet']}" for k, v in sorted(ozet.items())))

c1, c2 = st.columns(2)
kategori = c1.selectbox(i18n.m('Kategori'),
                        [i18n.m('Tümü')] + sorted(ozet.keys()))
arama = c2.text_input(i18n.m('Ara (kod veya sözleşme adı)'), "")

f = vv.filtre(df, None if kategori == i18n.m('Tümü') else kategori, arama)
st.caption(i18n.m('{p0} sözleşme listeleniyor.', p0=len(f)))
st.dataframe(f, use_container_width=True, height=320)

if secim_kod == "Opsiyon":
    _oz = vv.opsiyon_ozet(df)
    if _oz:
        st.subheader(i18n.m('Opsiyon zinciri özeti'), divider="gray")
        _o1, _o2, _o3 = st.columns(3)
        _o1.metric(i18n.m("Call"), _oz["call"])
        _o2.metric(i18n.m("Put"), _oz["put"])
        _o3.metric(i18n.m('Kullanım fiyatı bilinen'), _oz["kullanim_olan"])
        if _oz["en_hacimli_dayanaklar"]:
            st.caption(i18n.m('En hacimli dayanaklar') + ": " + ", ".join(
                f"{k} ({v:,.0f})" for k, v in _oz["en_hacimli_dayanaklar"]))

if not f.empty:
    st.subheader(i18n.m('En hacimli sözleşmeler'))
    ust = vv.en_hacimli(f, 10)
    st.dataframe(ust, use_container_width=True)
    if "code" in ust.columns and "volume_qty" in ust.columns:
        grafik = alt.Chart(ust).mark_bar(color="#26a69a").encode(
            x=alt.X("code:N", sort="-y", title=None),
            y=alt.Y("volume_qty:Q", title=i18n.m('Hacim (kontrat)')),
            tooltip=["code", "contract", "price", "volume_qty"],
        ).properties(height=260)
        st.altair_chart(grafik, use_container_width=True)

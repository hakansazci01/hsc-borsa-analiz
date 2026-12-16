"""BIST ISI HARİTASI - hisseleri günlük değişime göre renkli kutularda göster.

Veri borsapy'den gerçek günlük mumlardır (paralel tarama, önbellekli).
Salt okunur analizdir; gerçek emir gönderilmez, NO-GO korunur.
"""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from ui import bist_tarama as bst
from ui import i18n

st.set_page_config(page_title=i18n.m('BIST Isı Haritası'),
                   page_icon=":material/grid_view:", layout="wide")

st.title(i18n.m('BIST ısı haritası'), icon=":material/grid_view:")
st.caption(i18n.m(
    'Hisseler günlük değişime göre renklenir: yeşil yükseliş, kırmızı düşüş. '
    'Gerçek borsapy verisiyle taranır; salt okunur analizdir, **NO-GO**.'))

VARSAYILAN = ("THYAO, GARAN, AKBNK, ASELS, SISE, EREGL, TUPRS, KCHOL, "
              "SAHOL, BIMAS, PGSUS, FROTO")


def _mum(sembol: str) -> pd.DataFrame:
    import borsapy as bp

    df = bp.Ticker(sembol).history(period="5d", interval="1d")
    if df is None or getattr(df, "empty", True):
        return pd.DataFrame()
    return pd.DataFrame(df)


metin = st.text_area(i18n.m('Semboller (virgülle)'), VARSAYILAN,
                     key="isi_semboller")
semboller = [s.strip().upper() for s in metin.replace(";", ",").split(",")
             if s.strip()][:100]

yenile = st.button(i18n.m('Isı haritasını yenile'), type="primary",
                   icon=":material/refresh:", key="isi_yenile")
if "isi_sonuc" not in st.session_state or yenile:
    import time as _time

    _t0 = _time.monotonic()
    with st.spinner(i18n.m('Gerçek veriler okunuyor...')):
        st.session_state["isi_sonuc"] = bst.tara(semboller, veri_getir=_mum)
    st.session_state["isi_sure"] = round(_time.monotonic() - _t0, 1)
sonuc = st.session_state["isi_sonuc"]
if "isi_sure" in st.session_state:
    st.caption(i18n.m('Tarama süresi: {p0} sn', p0=st.session_state["isi_sure"]))
adaylar = sonuc["adaylar"]
if not adaylar:
    st.warning(i18n.m('Hiç sembol okunamadı: {p0}',
                      p0=", ".join(f"{k} ({v})" for k, v in sonuc["hatalar"].items())))
    st.stop()

df = pd.DataFrame(adaylar)
PER_SATIR = 10
df = df.reset_index(drop=True)
df["satir"] = df.index // PER_SATIR
df["sutun"] = df.index % PER_SATIR
df["etiket"] = df.apply(
    lambda r: f"{r['sembol']}\n{r['fiyat']:,.2f}\n{r['getiri20_pct']:+.1f}%",
    axis=1)

grafik = (
    alt.Chart(df)
    .mark_rect(cornerRadius=4, stroke="#1f2937", strokeWidth=1)
    .encode(
        x=alt.X("sutun:O", title=None, axis=alt.Axis(labelFontSize=0, ticks=False)),
        y=alt.Y("satir:O", title=None, sort="descending",
                axis=alt.Axis(labelFontSize=0, ticks=False)),
        color=alt.Color("getiri20_pct:Q",
                        scale=alt.Scale(scheme="redyellowgreen", domainMid=0),
                        legend=alt.Legend(title=i18n.m('20 gün %'))),
        tooltip=["sembol", "fiyat", "getiri20_pct", "rsi14", "oynaklik_pct"],
    )
    .properties(height=max(160, 90 * (len(df) // PER_SATIR + 1)))
)
metin_kat = (
    alt.Chart(df)
    .mark_text(fontSize=10, color="#f8fafc")
    .encode(
        x="sutun:O",
        y=alt.Y("satir:O", sort="descending"),
        text="etiket:N",
    )
)

st.altair_chart(grafik + metin_kat, use_container_width=True)

a, b, c = st.columns(3)
a.metric(i18n.m('Okunan'), len(df))
b.metric(i18n.m('Yükselen'), int((df["getiri20_pct"] >= 0).sum()))
c.metric(i18n.m('Düşen'), int((df["getiri20_pct"] < 0).sum()))
st.caption(i18n.m(
    'Isı haritası bir bulgu tablosudur, alım-satım önerisi değildir. '
    '**NO-GO** · CANLI İŞLEM KAPALI.'))

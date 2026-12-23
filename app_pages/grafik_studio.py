"""GRAFİK STÜDYO - çizim araçları: yatay seviye, fibonacci, trend.

Mum grafiği üzerine kullanıcı çizimleri ekler (Altair, ek bağımlılık yok).
Salt okunur analizdir; gerçek emir gönderilmez, NO-GO korunur.
"""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from ui import auth
from ui import chart_alarm as ca
from ui import chart_drawings as cd
from ui import i18n

st.set_page_config(page_title=i18n.m('Grafik Stüdyo'),
                   page_icon=":material/draw:", layout="wide")

st.title(i18n.m('Grafik stüdyo'), icon=":material/draw:")
st.caption(i18n.m(
    'Mum grafiği üzerine yatay seviye, Fibonacci ve trend çizgisi ekle. '
    'Salt okunur analizdir; gerçek emir gönderilmez, **NO-GO** korunur.'))


@st.cache_data(ttl=120, show_spinner=False)
def _veri_yukle(kaynak: str, sembol: str, aralik: str) -> pd.DataFrame:
    if kaynak == i18n.m("BIST hisse (borsapy)"):
        import borsapy as bp

        periyot = "6mo" if aralik == "1d" else "1mo"
        df = bp.Ticker(sembol).history(period=periyot, interval=aralik)
    else:
        from ui import tr_candles

        df = tr_candles.fetch(sembol, interval=aralik, limit=300)
    if df is None or getattr(df, "empty", True):
        return pd.DataFrame()
    return pd.DataFrame(df)


c1, c2, c3 = st.columns(3)
kaynak = c1.selectbox(i18n.m('Kaynak'), [i18n.m("BIST hisse (borsapy)"), i18n.m("Kripto (BTCTurk)")])
sembol = c2.text_input(i18n.m('Sembol'), "THYAO" if kaynak.startswith("BIST") else "BTC_TRY")
aralik = c3.selectbox(i18n.m('Aralık'), ["1d", "1h", "15m"])

try:
    df = _veri_yukle(kaynak, sembol.strip().upper(), aralik)
except Exception as exc:
    df = pd.DataFrame()
    st.error(i18n.m('Veri alınamadı: {p0}', p0=f"{type(exc).__name__}: {exc}"))

if df.empty:
    st.info(i18n.m('Veri yok. Sembolü kontrol et veya farklı aralık seç.'))
    st.stop()

for anahtar, varsayilan in (("gs_seviyeler", []), ("gs_fib", []), ("gs_trend", [])):
    if anahtar not in st.session_state:
        st.session_state[anahtar] = varsayilan

son_fiyat = float(df["Close"].iloc[-1])

with st.expander(i18n.m('Çizim araçları'), expanded=True):
    a, b, d = st.columns(3)
    with a:
        st.markdown(i18n.m('**Yatay seviye**'))
        fiyat = st.number_input(i18n.m('Fiyat'), min_value=0.0,
                                value=son_fiyat, key="gs_fiyat")
        etiket = st.text_input(i18n.m('Etiket'), key="gs_etiket")
        if st.button(i18n.m('Seviye ekle'), icon=":material/add:"):
            try:
                st.session_state["gs_seviyeler"] = cd.seviye_ekle(
                    st.session_state["gs_seviyeler"], fiyat, etiket)
            except ValueError:
                st.warning(i18n.m('Geçersiz fiyat.'))
        if st.session_state["gs_seviyeler"]:
            indeks = st.selectbox(
                i18n.m('Silinecek seviye'),
                range(len(st.session_state["gs_seviyeler"])),
                format_func=lambda i: (
                    f"{st.session_state['gs_seviyeler'][i]['fiyat']:,.2f} "
                    f"{st.session_state['gs_seviyeler'][i]['etiket']}"))
            if st.button(i18n.m('Seçileni sil'), icon=":material/delete:"):
                st.session_state["gs_seviyeler"] = cd.seviye_sil(
                    st.session_state["gs_seviyeler"], indeks)
                st.rerun()
            # Çizilen seviyeyi mevcut alarm defterine bağla (emir YOK).
            if st.button(i18n.m('Seçilene alarm kur'),
                         icon=":material/notifications_active:"):
                sonuc = ca.alarm_kur(
                    auth.current_user(), sembol,
                    st.session_state["gs_seviyeler"][indeks]["fiyat"], son_fiyat)
                if sonuc["ok"]:
                    anahtar = ('Alarm kuruldu: {p0} üstü {p1}'
                               if sonuc["yon"] == "above"
                               else 'Alarm kuruldu: {p0} altı {p1}')
                    st.success(i18n.m(
                        anahtar, p0=sonuc["sembol"],
                        p1=f"{sonuc['seviye']:,.2f}"))
                elif sonuc["kod"] == "giris_gerekli":
                    st.warning(i18n.m('Alarm için giriş gerekli.'))
                else:
                    st.warning(i18n.m('Geçersiz fiyat.'))
    with b:
        st.markdown(i18n.m('**Fibonacci**'))
        fb1 = st.number_input(i18n.m('Başlangıç'), min_value=0.0,
                              value=float(df[i18n.m("Low")].min()), key="gs_fb1")
        fb2 = st.number_input(i18n.m('Bitiş'), min_value=0.0,
                              value=float(df[i18n.m("High")].max()), key="gs_fb2")
        if st.button(i18n.m('Fibonacci çiz'), icon=":material/straighten:"):
            try:
                st.session_state["gs_fib"] = cd.fib_seviyeleri(fb1, fb2)
            except ValueError:
                st.warning(i18n.m('Geçersiz fiyat.'))
    with d:
        st.markdown(i18n.m('**Trend çizgisi**'))
        tarihler = [str(x)[:19] for x in df.index]
        t1 = st.selectbox(i18n.m('Başlangıç tarihi'), tarihler, index=0, key="gs_t1")
        p1 = st.number_input(i18n.m('Başlangıç fiyatı'), min_value=0.0,
                             value=float(df[i18n.m("Close")].iloc[0]), key="gs_p1")
        t2 = st.selectbox(i18n.m('Bitiş tarihi'), tarihler,
                          index=len(tarihler) - 1, key="gs_t2")
        p2 = st.number_input(i18n.m('Bitiş fiyatı'), min_value=0.0,
                             value=son_fiyat, key="gs_p2")
        if st.button(i18n.m('Trend çiz'), icon=":material/trending_up:"):
            if cd.trend_gecerli(t1, p1, t2, p2):
                st.session_state["gs_trend"] = [
                    {"t": t1, "f": p1}, {"t": t2, "f": p2}]
            else:
                st.warning(i18n.m('Trend için iki farklı nokta gerekir.'))
    if st.button(i18n.m('Tüm çizimleri temizle'), icon=":material/layers_clear:"):
        st.session_state["gs_seviyeler"] = []
        st.session_state["gs_fib"] = []
        st.session_state["gs_trend"] = []
        st.rerun()

# --- Grafik katmanları ---
g = df.copy()
g["Tarih"] = pd.to_datetime(g.index)

x = alt.X("Tarih:T", title=None)
fitil = alt.Chart(g).mark_rule().encode(
    x=x, y=alt.Y("Low:Q", title=i18n.m('Fiyat')), y2="High:Q",
    color=alt.condition("datum.Close >= datum.Open",
                       alt.value("#26a69a"), alt.value("#ef5350")))
govde = alt.Chart(g).mark_bar(size=6).encode(
    x=x, y="Open:Q", y2="Close:Q",
    color=alt.condition("datum.Close >= datum.Open",
                       alt.value("#26a69a"), alt.value("#ef5350")))
katmanlar = [fitil, govde]

if st.session_state["gs_seviyeler"]:
    s = pd.DataFrame(st.session_state["gs_seviyeler"])
    katmanlar.append(alt.Chart(s).mark_rule(color="#f0c000").encode(y="fiyat:Q"))
    if s["etiket"].str.len().sum():
        katmanlar.append(alt.Chart(s).mark_text(
            align="left", dx=4, color="#f0c000", text="etiket").encode(
            y="fiyat:Q", x=alt.value(8)))

if st.session_state["gs_fib"]:
    f = pd.DataFrame(st.session_state["gs_fib"])
    katmanlar.append(alt.Chart(f).mark_rule(
        strokeDash=[6, 4], color="#7c4dff").encode(y="fiyat:Q"))
    katmanlar.append(alt.Chart(f).mark_text(
        align="right", dx=-4, color="#7c4dff",
        text="fiyat").encode(
        y="fiyat:Q", x=alt.value(420), text=alt.Text("fiyat:Q", format=".2f")))

if len(st.session_state["gs_trend"]) == 2:
    t = pd.DataFrame(st.session_state["gs_trend"]).rename(
        columns={"t": "Tarih", "f": "fiyat"})
    t["Tarih"] = pd.to_datetime(t["Tarih"])
    katmanlar.append(alt.Chart(t).mark_line(
        color="#00b0ff", strokeWidth=2).encode(x="Tarih:T", y="fiyat:Q"))

grafik = alt.layer(*katmanlar).properties(height=420).interactive()
st.altair_chart(grafik, use_container_width=True)

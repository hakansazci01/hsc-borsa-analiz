"""BAR REPLAY - geçmiş mumları adım adım oynat (salt okunur, NO-GO).

Geçmiş veriyi bir mum geri/ileri oynatarak strateji çalışmasını görselleştirir.
Hiçbir gerçek emir göndermez; kâğıt analizdir.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from ui import bar_replay as br
from ui import i18n

st.set_page_config(page_title=i18n.m('Bar Replay'), page_icon=":material/replay:",
                   layout="wide")

st.title(i18n.m('Bar replay'), icon=":material/replay:")
st.caption(i18n.m(
    'Geçmiş mumları adım adım oynat: her adımda RSI/SMA yeniden hesaplanır. '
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

ust = br.son_konum(df)
st.session_state["br_ust"] = ust
if "br_konum" not in st.session_state or st.session_state["br_konum"] > ust:
    st.session_state["br_konum"] = ust
if "br_oynat" not in st.session_state:
    st.session_state["br_oynat"] = False


b1, b2, b3, b4, b5 = st.columns(5)
if b1.button(i18n.m('Başa sar'), icon=":material/restart_alt:"):
    st.session_state["br_konum"] = 20 if ust >= 20 else 0
if b2.button(i18n.m('Geri'), icon=":material/chevron_left:"):
    st.session_state["br_konum"] = br.adim(st.session_state["br_konum"], -1, ust)
if b3.button(i18n.m('İleri'), icon=":material/chevron_right:"):
    st.session_state["br_konum"] = br.adim(st.session_state["br_konum"], 1, ust)
if b4.button(i18n.m('Sona git'), icon=":material/last_page:"):
    st.session_state["br_konum"] = ust
if b5.button(
        i18n.m('Durdur') if st.session_state["br_oynat"] else i18n.m('Oynat'),
        icon=":material/pause:" if st.session_state["br_oynat"]
        else ":material/play_arrow:", type="primary"):
    st.session_state["br_oynat"] = not st.session_state["br_oynat"]
    st.rerun()

st.selectbox(i18n.m('Oynatma hızı (mum/sn)'), [1, 2, 5], index=0, key="br_hiz")

konum = st.slider(i18n.m('Mum konumu'), 0, ust, st.session_state["br_konum"])
st.session_state["br_konum"] = konum


def _ciz(konum: int) -> None:
    p = br.pencere(df, konum)
    son = p.iloc[-1]
    kapanis = p["Close"]
    rsi = br.rsi(kapanis)
    sma = br.sma(kapanis, 20)

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric(i18n.m("Açılış"), f"{float(son['Open']):,.2f}")
    m2.metric(i18n.m("Yüksek"), f"{float(son['High']):,.2f}")
    m3.metric(i18n.m("Düşük"), f"{float(son['Low']):,.2f}")
    m4.metric(i18n.m("Kapanış"), f"{float(son['Close']):,.2f}")
    m5.metric("RSI(14)", "-" if rsi is None else rsi)

    if sma is not None:
        st.caption(i18n.m('SMA(20): {p0} · Konum {p1}/{p2}',
                          p0=f"{sma:,.2f}", p1=konum + 1, p2=ust + 1))

    st.line_chart(p[["Close"]], height=260)
    st.dataframe(p.tail(6)[[i18n.m("Open"), i18n.m("High"), i18n.m("Low"), i18n.m("Close"), i18n.m("Volume")]]
                 if i18n.m("Volume") in p.columns
                 else p.tail(6)[[i18n.m("Open"), i18n.m("High"), i18n.m("Low"), i18n.m("Close")]],
                 use_container_width=True)


@st.fragment(run_every="1s")
def _canli_bolum() -> None:
    """Oynat açıksa saniyede bir hız kadar ilerlet ve çizimi tazele."""
    if st.session_state.get("br_oynat"):
        hiz = int(st.session_state.get("br_hiz", 1))
        yeni = br.adim(st.session_state.get("br_konum", 0), hiz,
                       int(st.session_state.get("br_ust", 0)))
        if yeni == st.session_state.get("br_konum"):
            st.session_state["br_oynat"] = False
        st.session_state["br_konum"] = yeni
    _ciz(int(st.session_state.get("br_konum", 0)))


_canli_bolum()

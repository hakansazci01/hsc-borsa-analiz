"""BTC Akıllı Asistan — BTC_TRY için gözlem/danışmanlık sayfası.

Yalnızca danışmanlık: emir gönderilmez, gerçek emir kapısının durumu
bilgi amaçlı gösterilir. Veri ``ui.btc_asistan`` üzerinden gelir
(15 dk EMA9/20 + RSI7, maliyet, çapraz fiyat, merkezi kapı).
"""

from __future__ import annotations

import streamlit as st

from ui import btc_asistan
from ui import i18n


def render() -> None:
    st.title(i18n.m('BTC Akıllı Asistan'), icon=":material/currency_bitcoin:")
    st.caption(
        i18n.m('BTC_TRY için 15 dakikalık EMA/RSI gözlemi — **yalnızca danışmanlık**. Emir gönderilmez; merkezi kapı (NO-GO) ne olursa olsun bu sayfa yetki açmaz. Yatırım tavsiyesi değildir.')
    )
    _panel()


@st.fragment(run_every="10s")
def _panel() -> None:
    a = btc_asistan.analiz()

    def _fmt(v, suf=""):
        return "—" if v is None else f"{v}{suf}"

    col1, col2, col3, col4 = st.columns(4)
    col1.metric(i18n.m("BTC fiyatı (₺)"), _fmt(a.get("price")))
    col2.metric(i18n.m("Gözlem"), a.get("decision") or "—")
    col3.metric(i18n.m("RSI (15 dk)"), _fmt(a.get("rsi")))
    col4.metric(
        i18n.m("Gidiş-dönüş maliyet"),
        _fmt(
            f"%{a['maliyet_pct']:.2f}" if a.get("maliyet_pct") is not None else None
        ),
    )

    left, right = st.columns(2)
    with left:
        st.subheader(i18n.m('Lehte kanıtlar'))
        for item in a.get("lehte") or []:
            st.write(i18n.m('- {p0}', p0=item))
        if not a.get("lehte"):
            st.write(i18n.m('- belirgin kanıt yok'))
    with right:
        st.subheader(i18n.m('Aleyhte kanıtlar'))
        for item in a.get("aleyhte") or []:
            st.write(i18n.m('- {p0}', p0=item))
        if not a.get("aleyhte"):
            st.write(i18n.m('- belirgin kanıt yok'))

    st.subheader(i18n.m('Bunu geçersiz kılacaklar'))
    for item in a.get("gecersizlestiren") or []:
        st.write(i18n.m('- {p0}', p0=item))

    kapi = a.get("kapi") or {}
    st.caption(
        i18n.m('Merkezi emir kapısı: {p0} · paper_only={p1} · gözlem güveni %{p2} · güncelleme {p3}', p0='AÇIK (bilgi amaçlı)' if kapi.get('acik') else 'KAPALI', p1=kapi.get('paper_only', True), p2=a.get('confidence', 0), p3=a.get('updated_at', '—'))
    )
    try:
        _arka = btc_asistan.durum_oku()
    except Exception:
        _arka = {}
    if _arka:
        st.caption(
            i18n.m("Arka plan kaydı: {p0} · karar {p1} · fiyat ₺{p2} (tr_runner thread'i 60 sn'de bir yazar)", p0=_arka.get('updated_at', '—'), p1=_arka.get('decision', '—'), p2=_arka.get('price', '—'))
        )
    else:
        st.caption(i18n.m("Arka plan kaydı bekleniyor (tr_runner thread'i ilk turda yazar)."))
    if a.get("metin"):
        with st.expander(i18n.m('Asistan yorumu (iki taraflı)')):
            st.markdown(a["metin"])
    st.caption(a.get("not") or "")


render()

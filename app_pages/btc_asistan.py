"""BTC Akıllı Asistan — BTC_TRY için gözlem/danışmanlık sayfası.

Yalnızca danışmanlık: emir gönderilmez, gerçek emir kapısının durumu
bilgi amaçlı gösterilir. Veri ``ui.btc_asistan`` üzerinden gelir
(15 dk EMA9/20 + RSI7, maliyet, çapraz fiyat, merkezi kapı).
"""

from __future__ import annotations

import streamlit as st

from ui import btc_asistan


def render() -> None:
    st.title("BTC Akıllı Asistan", icon=":material/currency_bitcoin:")
    st.caption(
        "BTC_TRY için 15 dakikalık EMA/RSI gözlemi — **yalnızca danışmanlık**. "
        "Emir gönderilmez; merkezi kapı (NO-GO) ne olursa olsun bu sayfa "
        "yetki açmaz. Yatırım tavsiyesi değildir."
    )
    _panel()


@st.fragment(run_every="10s")
def _panel() -> None:
    a = btc_asistan.analiz()

    def _fmt(v, suf=""):
        return "—" if v is None else f"{v}{suf}"

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("BTC fiyatı (₺)", _fmt(a.get("price")))
    col2.metric("Gözlem", a.get("decision") or "—")
    col3.metric("RSI (15 dk)", _fmt(a.get("rsi")))
    col4.metric(
        "Gidiş-dönüş maliyet",
        _fmt(
            f"%{a['maliyet_pct']:.2f}" if a.get("maliyet_pct") is not None else None
        ),
    )

    left, right = st.columns(2)
    with left:
        st.subheader("Lehte kanıtlar")
        for item in a.get("lehte") or []:
            st.write(f"- {item}")
        if not a.get("lehte"):
            st.write("- belirgin kanıt yok")
    with right:
        st.subheader("Aleyhte kanıtlar")
        for item in a.get("aleyhte") or []:
            st.write(f"- {item}")
        if not a.get("aleyhte"):
            st.write("- belirgin kanıt yok")

    st.subheader("Bunu geçersiz kılacaklar")
    for item in a.get("gecersizlestiren") or []:
        st.write(f"- {item}")

    kapi = a.get("kapi") or {}
    st.caption(
        f"Merkezi emir kapısı: {'AÇIK (bilgi amaçlı)' if kapi.get('acik') else 'KAPALI'} "
        f"· paper_only={kapi.get('paper_only', True)} "
        f"· gözlem güveni %{a.get('confidence', 0)} "
        f"· güncelleme {a.get('updated_at', '—')}"
    )
    try:
        _arka = btc_asistan.durum_oku()
    except Exception:
        _arka = {}
    if _arka:
        st.caption(
            f"Arka plan kaydı: {_arka.get('updated_at', '—')} · "
            f"karar {_arka.get('decision', '—')} · "
            f"fiyat ₺{_arka.get('price', '—')} (tr_runner thread'i 60 sn'de bir yazar)"
        )
    else:
        st.caption("Arka plan kaydı bekleniyor (tr_runner thread'i ilk turda yazar).")
    if a.get("metin"):
        with st.expander("Asistan yorumu (iki taraflı)"):
            st.markdown(a["metin"])
    st.caption(a.get("not") or "")


render()

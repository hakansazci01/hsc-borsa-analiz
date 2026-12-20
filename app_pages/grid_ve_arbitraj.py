"""GRID & ARBİTRAJ — ek strateji araçları (kağıt, emir YOK)."""
from __future__ import annotations

import streamlit as st

from ui import arbitraj, bnb_public_data, grid_strateji, public_klines
from ui import i18n

st.set_page_config(page_title=i18n.m('Grid & Arbitraj'), page_icon=":material/grid_on:",
                   layout="wide")
st.title(i18n.m('Grid & Arbitraj'))
st.caption(i18n.m('Izgara (grid) ve borsalar arası fiyat farkı tarayıcısı. **NO-GO** · yalnızca kağıt analiz, gerçek emir gönderilmez.'))

st.subheader(i18n.m('1) Izgara (Grid) stratejisi'), divider="gray")
g1, g2 = st.columns(2)
grid_pct = g1.slider(i18n.m("Izgara aralığı %"), 0.2, 3.0, 0.5, 0.1, key="gr_aralik")
seviye = g2.slider(i18n.m("Seviye sayısı"), 2, 10, 5, 1, key="gr_seviye")
maliyet = st.number_input(i18n.m('Tur maliyeti %'), min_value=0.0, value=0.6,
                          step=0.1, key="gr_maliyet")

if st.button(i18n.m('GERÇEK BTC VERİSİNDE TEST ET'), icon=":material/play_arrow:",
             key="gr_test"):
    try:
        oran = float(bnb_public_data.usdtry())
        satirlar = public_klines.fetch("BTCUSDT", "1h", total=1500)
        fiyatlar = [float(r[4]) * oran for r in satirlar if float(r[4]) > 0]
        r = grid_strateji.evaluate(fiyatlar, cost_pct=maliyet,
                                   grid_pct=grid_pct, levels=seviye)
        if not r.get("ran"):
            st.warning(str(r.get("reason", i18n.m("hesaplanamadı"))))
        else:
            a, b, c, d = st.columns(4)
            a.metric(i18n.m("Net %"), r["net_pct"])
            b.metric(i18n.m("Alış"), r["alis"])
            c.metric(i18n.m("Satış"), r["satis"])
            d.metric(i18n.m("Açık envanter"), r["acik_envanter"])
            st.caption(i18n.m('Uyarı: sert tek yönlü trendlerde grid envanter biriktirir; bu sonuç maliyet sonrasıdır.'))
    except Exception as exc:
        st.warning(i18n.m('Test yapılamadı: {p0}', p0=type(exc).__name__),
                   icon=":material/warning:")

st.subheader(i18n.m('2) Borsalar arası arbitraj tarayıcı'), divider="gray")
st.caption(i18n.m("Binance, Coinbase ve Kraken'in kamuya açık BTC/USD fiyatları okunur; iki taraflı %0,10 komisyon + %0,02 kayma varsayılır."))
if st.button(i18n.m('CANLI FİYATLARI TARA'), icon=":material/search:", key="arb_tara"):
    r = arbitraj.tara()
    if not r.get("ran"):
        st.warning(str(r.get("reason", i18n.m("taranamadı"))))
    else:
        st.metric(i18n.m('Okunan borsa'), r["quotes"])
        st.dataframe(r["rows"], use_container_width=True, hide_index=True)
        var = [x for x in r["rows"] if x["sinyal"] == "VAR"]
        if var:
            st.warning(i18n.m('Fiyat farkı var ama eş zamanlı transfer/likidite altyapısı olmadan gerçek arbitraj yapılamaz. **NO-GO**'), icon=":material/warning:")
        else:
            st.caption(i18n.m('Maliyet sonrası fırsat yok; **NO-GO** korunuyor.'))
else:
    st.caption(i18n.m('Tarama için düğmeye basın. Otomatik gerçek emir YOK.'))

st.caption(i18n.m('Bu araçlar kağıt araştırmadır; bakiye etkilenmez. **NO-GO** · CANLI İŞLEM KAPALI.'))

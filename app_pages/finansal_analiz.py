"""Finansal Analiz — drawdown, güven aralığı, varyans sürüklemesi, maliyet eşiği.

Gerçek BTC_TRY mumları üzerinde maliyetli grid simülasyonu çalıştırır ve
`ui.financial_analytics` ile derinlemesine ölçüm yapar. Ağ çağrısı yalnızca
"ANALİZ ET" düğmesiyle olur (AppTest güvenli). EDGE İDDİASI VERMEZ.
"""

from __future__ import annotations

import streamlit as st

from ui import fee_model
from ui import financial_analytics as fa
from ui import user_labels as _ul
from ui import i18n

st.set_page_config(page_title=i18n.m('Finansal Analiz'), page_icon=":material/query_stats:",
                   layout="wide")

st.title(i18n.m('Finansal Analiz — Drawdown, Belirsizlik ve Büyüme'))
st.caption(i18n.m('Maliyet düşülmüş net getiriler üzerinden Ulcer Index, su altı süresi, güven aralığı, varyans sürüklemesi ve maliyet başabaş eşiği.'))

st.error(i18n.m('**EDGE IDDIASI YOK · CANLI EMİR YOK** — bu ölçümler tanısal; GO kararı DSR/PBO/walk-forward ve ön kayıt kapılarıyla verilir.'), icon=":material/lock:")

interval = st.selectbox(i18n.m('Zaman dilimi'), ["15m", "1h", "4h"], index=2)
gap_pct = st.number_input(i18n.m('Grid aralığı (%)'), min_value=0.5, max_value=5.0,
                          value=1.5, step=0.1) / 100.0
layers = st.number_input(i18n.m('Kademe'), min_value=1, max_value=5, value=4)

if st.button(i18n.m('ANALİZ ET'), icon=":material/analytics:", type="primary"):
    with st.spinner(i18n.m('Gerçek BTC_TRY verisi alınıyor...')):
        try:
            from ui import grid_research as gr
            from ui import tr_candles
            frame = tr_candles.fetch("BTC_TRY", interval, 500)
        except Exception as exc:
            frame = None
            st.warning(i18n.m('Veri alınamadı: {p0}', p0=type(exc).__name__))
    if frame is not None and not frame.empty:
        costs = fee_model.from_config(None)
        sim = gr.simulate_grid(frame, gap_pct, int(layers), gr._costs(None),
                               recenter=True, execution="maker")
        r = fa.report(sim["returns"], cost_pct=0.0)  # maliyet simülasyonda düşüldü
        st.subheader(i18n.m('BTC_TRY {p0} · %{p1:.1f} · {p2} kademe', p0=interval, p1=gap_pct * 100, p2=layers))
        c1, c2, c3, c4 = st.columns(4)
        c1.metric(i18n.m("Max Drawdown"), f"{r['equity']['max_drawdown_pct']:.2f}%")
        c2.metric(i18n.m("Ulcer Index"), f"{r['equity']['ulcer_index']:.3f}")
        c3.metric(i18n.m("En uzun su altı"), f"{r['equity']['longest_underwater_bars']} bar")
        c4.metric(i18n.m("İşlem"), sim["trades"])
        st.markdown(i18n.m('**Net beklenti:** {p0:.4f}% (GA {p1:.4f} .. {p2:.4f}) — güvenilir: {p3}', p0=r['expectancy']['mean_pct'], p1=r['expectancy']['low_pct'], p2=r['expectancy']['high_pct'], p3=r['expectancy']['reliable']))
        st.markdown(i18n.m('**Varyans sürüklemesi:** {p0:.4f} puan → yaklaşık geometrik büyüme {p1:.4f}%', p0=r['growth']['variance_drag_pct'], p1=r['growth']['approx_geometric_pct']))
        st.markdown(i18n.m('**Maliyet eşiği:** brüt en az %{p0:.2f} gerekli; ölçülen brüt %{p1:.4f} → {p2}', p0=r['cost']['minimum_required_gross_pct'], p1=r['cost']['gross_expectancy_pct'], p2='GEÇTİ' if r['cost']['beats_cost'] else 'GEÇMEDİ'))
    else:
        st.info(i18n.m('Yeterli mum verisi yok.'))
else:
    st.info(i18n.m('Analiz için **ANALİZ ET** düğmesine basın. Sayfa açılırken ağ çağrısı yapılmaz.'))

st.caption(_ul.clean(i18n.m("Kod: ui/financial_analytics.py · ui/fee_model.py · "
                     "Testler: tests/test_financial_analytics.py")))

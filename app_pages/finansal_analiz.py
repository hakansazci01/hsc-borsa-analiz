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

st.set_page_config(page_title="Finansal Analiz", page_icon=":material/query_stats:",
                   layout="wide")

st.title("Finansal Analiz — Drawdown, Belirsizlik ve Büyüme")
st.caption("Maliyet düşülmüş net getiriler üzerinden Ulcer Index, su altı süresi, "
           "güven aralığı, varyans sürüklemesi ve maliyet başabaş eşiği.")

st.error("**EDGE IDDIASI YOK · CANLI EMİR YOK** — bu ölçümler tanısal; GO kararı "
         "DSR/PBO/walk-forward ve ön kayıt kapılarıyla verilir.", icon=":material/lock:")

interval = st.selectbox("Zaman dilimi", ["15m", "1h", "4h"], index=2)
gap_pct = st.number_input("Grid aralığı (%)", min_value=0.5, max_value=5.0,
                          value=1.5, step=0.1) / 100.0
layers = st.number_input("Kademe", min_value=1, max_value=5, value=4)

if st.button("ANALİZ ET", icon=":material/analytics:", type="primary"):
    with st.spinner("Gerçek BTC_TRY verisi alınıyor..."):
        try:
            from ui import grid_research as gr
            from ui import tr_candles
            frame = tr_candles.fetch("BTC_TRY", interval, 500)
        except Exception as exc:
            frame = None
            st.warning(f"Veri alınamadı: {type(exc).__name__}")
    if frame is not None and not frame.empty:
        costs = fee_model.from_config(None)
        sim = gr.simulate_grid(frame, gap_pct, int(layers), gr._costs(None),
                               recenter=True, execution="maker")
        r = fa.report(sim["returns"], cost_pct=0.0)  # maliyet simülasyonda düşüldü
        st.subheader(f"BTC_TRY {interval} · %{gap_pct*100:.1f} · {layers} kademe")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Max Drawdown", f"{r['equity']['max_drawdown_pct']:.2f}%")
        c2.metric("Ulcer Index", f"{r['equity']['ulcer_index']:.3f}")
        c3.metric("En uzun su altı", f"{r['equity']['longest_underwater_bars']} bar")
        c4.metric("İşlem", sim["trades"])
        st.markdown(f"**Net beklenti:** {r['expectancy']['mean_pct']:.4f}% "
                    f"(GA {r['expectancy']['low_pct']:.4f} .. {r['expectancy']['high_pct']:.4f}) "
                    f"— güvenilir: {r['expectancy']['reliable']}")
        st.markdown(f"**Varyans sürüklemesi:** {r['growth']['variance_drag_pct']:.4f} puan "
                    f"→ yaklaşık geometrik büyüme {r['growth']['approx_geometric_pct']:.4f}%")
        st.markdown(f"**Maliyet eşiği:** brüt en az %{r['cost']['minimum_required_gross_pct']:.2f} "
                    f"gerekli; ölçülen brüt %{r['cost']['gross_expectancy_pct']:.4f} → "
                    f"{'GEÇTİ' if r['cost']['beats_cost'] else 'GEÇMEDİ'}")
    else:
        st.info("Yeterli mum verisi yok.")
else:
    st.info("Analiz için **ANALİZ ET** düğmesine basın. Sayfa açılırken ağ çağrısı yapılmaz.")

st.caption(_ul.clean("Kod: ui/financial_analytics.py · ui/fee_model.py · "
                     "Testler: tests/test_financial_analytics.py"))

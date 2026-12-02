# -*- coding: utf-8 -*-
"""KALDIRAÇ SİMÜLATÖRÜ — eğitim/kağıt, gerçek emir YOK."""
from __future__ import annotations

import streamlit as st

from ui import kaldirac

st.set_page_config(page_title="Kaldıraç Simülatörü",
                   page_icon=":material/bar_chart:", layout="wide")
st.title("Kaldıraç Simülatörü")
st.error("Türkiye'de kaldıraçlı döviz (Forex) işlemleri SPK denetimine "
         "tabidir. Bu sayfa **eğitim simülasyonudur**; gerçek kaldıraçlı "
         "emir gönderilmez, **NO-GO**.", icon=":material/gavel:")

st.markdown(
    "Mantık: **marj × kaldıraç = işlem tutarı**. Kâr/zarar fiyat "
    "değişiminin **tüm işlem tutarı** üzerinden hesaplanır. Teminat "
    "belli seviyenin altına düşerse **margin call / likidasyon** olur. "
    "Yani kaldıraç kârı da zararı da aynı oranda büyütür."
)

k1, k2, k3 = st.columns(3)
marj = k1.number_input("Marj (₺)", min_value=10.0, value=100.0, step=10.0,
                       key="kd_marj")
kaldirac_orani = k2.slider("Kaldıraç", 1.0, 20.0, 5.0, 1.0, key="kd_kald")
giris = k3.number_input("Giriş fiyatı", min_value=0.01, value=100.0,
                        step=0.01, key="kd_giris")
s1, s2 = st.columns(2)
stop = s1.number_input("Stop-loss %", min_value=0.1, value=1.0, step=0.1,
                       key="kd_stop")
take = s2.number_input("Take-profit %", min_value=0.1, value=1.0, step=0.1,
                       key="kd_take")

p = kaldirac.plan(marj, kaldirac_orani, entry=giris,
                  stop_pct=stop, take_pct=take)
if p.get("ran"):
    a, b, c, d = st.columns(4)
    a.metric("İşlem tutarı", f"₺{p['islem_tutari_try']:,.2f}")
    b.metric("Stop'ta zarar", f"₺{p['zarar_try']:,.2f}")
    c.metric("Hedefte kâr", f"₺{p['kar_try']:,.2f}")
    d.metric("Likidasyon fiyatı", p["likidasyon_fiyati"])
    st.caption(f"Marjın %{p['risk_marj_orani']*100:.1f}'i tek stop'ta risk altında. "
               "Kaldıraç arttıkça bu oran hızla büyür.")

st.subheader("Senaryo simülasyonu", divider="gray")
senaryo = st.selectbox("Fiyat senaryosu", [
    "Yatay (0,0,0,0)", "Hafif dalgalı (-1,+1,-1,+2)",
    "Sert düşüş (-3,-2,-4,+1)", "Güçlü trend (+2,+3,+4,+2)"],
    key="kd_senaryo")
SERILER = {
    "Yatay (0,0,0,0)": [0, 0, 0, 0],
    "Hafif dalgalı (-1,+1,-1,+2)": [-1, 1, -1, 2],
    "Sert düşüş (-3,-2,-4,+1)": [-3, -2, -4, 1],
    "Güçlü trend (+2,+3,+4,+2)": [2, 3, 4, 2],
}
if st.button("SİMÜLE ET", icon=":material/play_arrow:", key="kd_sim"):
    r = kaldirac.simulate(marj, kaldirac_orani, SERILER[senaryo])
    if r.get("ran"):
        st.metric("Son özkaynak", f"₺{r['son_ozkaynak_try']:,.2f}")
        if r["likidasyon"]:
            st.error("**LİKİDASYON** — teminat yetersiz kaldı, pozisyon "
                     "kapatıldı. Bu, kaldıraçlı işlemin en büyük riskidir.",
                     icon=":material/warning:")
        else:
            st.success("Teminat korundu; gerçek emir gönderilmedi.",
                       icon=":material/check:")
        st.caption(f"En iyi bar %{r['en_iyi_bar_pct']}, en kötü bar "
                   f"%{r['en_kotu_bar_pct']} — kaldıraç bunları "
                   f"{kaldirac_orani:.0f} kat büyütür.")

st.caption("Bu araç yalnızca risk eğitimi içindir. Sistemde gerçek "
           "kaldıraçlı emir, broker bağlantısı ve teminat takibi YOK. "
           "**NO-GO** · CANLI İŞLEM KAPALI.")

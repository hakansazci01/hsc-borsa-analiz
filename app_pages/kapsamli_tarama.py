# -*- coding: utf-8 -*-
"""KAPSAMLI TARAMA — tüm coinlerin gerçek verisiyle taranması."""
from __future__ import annotations

import streamlit as st

from ui import kapsamli_tarama as kt, sembol_katalogu as sk

st.set_page_config(page_title="Kapsamlı Tarama",
                   page_icon=":material/travel_explore:", layout="wide")
st.title("Kapsamlı Tarama — Tüm Coinler")
st.caption("Katalogdaki **tüm coinlerin** gerçek fiyat, oynaklık, hacim ve "
           "olasılık verisi taranır; popüler olmayan/düşük hacimli adaylar "
           "da değerlendirilir. **NO-GO** · emir gönderilmez.")

c1, c2 = st.columns(2)
c1.metric("Katalogdaki coin", len(sk.semboller()))
c2.metric("Tur maliyeti", "%0,5")
st.caption("Tarama 1 dakikalık/günlük mumlardan gerçek veri okur; her aday "
           "için maliyeti aşacak hareket ve likidite kontrol edilir.")

if st.button("TÜM COINLERİ TARA", type="primary",
             icon=":material/play_arrow:", key="kt_tara"):
    with st.spinner("Gerçek veriler okunuyor..."):
        sonuc = kt.tara()
    st.session_state["kt_sonuc"] = sonuc

sonuc = st.session_state.get("kt_sonuc")
if not sonuc:
    st.info("Tarama için düğmeye basın. Önbellek yok, her seferinde gerçek "
            "veri okunur.")
elif not sonuc.get("ran"):
    st.warning(str(sonuc.get("reason", "taranamadı")))
else:
    a, b, c = st.columns(3)
    a.metric("Taranan", sonuc["taranan"])
    b.metric("Okunan", sonuc["okunan"])
    c.metric("Uygun aday", len(sonuc["uygun"]))
    uygun = sonuc["uygun"]
    if uygun:
        st.subheader("Alınabilirlik ilkesi — ilk 10 aday", divider="gray")
        st.caption("Puan: olasılık üstünlüğü + maliyeti aşan hareket + likidite "
                   "+ trend uyumu − aşırı kovalama cezası. Kâr vaadi değildir.")
        st.dataframe([{
            "Coin": r["sembol"], "Alınabilirlik": r["alinabilirlik"],
            "Olasılık %": r["olasilik_pct"],
            "Fiyat": r["fiyat"], "24s %": r["degisim24"],
            "Oynaklık %": r["oynaklik_pct"],
            "Likidite $": r["likidite_usd"],
            "Düşük hacim": r["dusuk_hacim"],
        } for r in uygun[:10]], use_container_width=True, hide_index=True)
        st.caption("Diğer uygun adaylar (11–40):")
        st.dataframe([{
            "Coin": r["sembol"], "Alınabilirlik": r["alinabilirlik"],
            "Olasılık %": r["olasilik_pct"], "Fiyat": r["fiyat"],
            "24s %": r["degisim24"], "Likidite $": r["likidite_usd"],
            "Düşük hacim": r["dusuk_hacim"],
        } for r in uygun[10:40]], use_container_width=True, hide_index=True)
        alt = sonuc["dusuk_hacimli"]
        st.subheader("Popüler olmayan / düşük hacimli adaylar", divider="gray")
        if alt:
            st.dataframe([{
                "Coin": r["sembol"], "Olasılık %": r["olasilik_pct"],
                "Likidite $": r["likidite_usd"], "Oynaklık %": r["oynaklik_pct"],
            } for r in alt[:40]], use_container_width=True, hide_index=True)
            st.warning("Düşük hacimli coinlerde spread ve kayma yüksek olabilir; "
                       "liste bulgudur, alım önerisi değildir. **NO-GO**",
                       icon=":material/warning:")
        else:
            st.caption("Uygun düşük hacimli aday bulunamadı.")
    else:
        st.info("Maliyet eşiğini ve olasılık eşiğini geçen aday yok — "
                "işlem açmamak doğru davranıştır.")

st.caption("Sonuçlar gerçek veriye dayanır ama kâr garantisi değildir. "
           "Sistem otomatik emir göndermez. **NO-GO** · CANLI İŞLEM KAPALI.")

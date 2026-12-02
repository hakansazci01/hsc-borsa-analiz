"""DÜNYA BORSALARI — bölge → borsa → sembol iç içe, salt okunur (::DEV74)."""
from __future__ import annotations

import streamlit as st

from ui import global_markets as gm
from ui.user_labels import clean as _clean

st.set_page_config(page_title="Dünya Borsaları", page_icon=":material/public:",
                   layout="wide")

st.title("Dünya borsaları", icon=":material/public:")
st.caption("30 borsa, bölge → borsa → sembol iç içe. Veri Yahoo Finance "
           "(yfinance) üzerinden, **API anahtarı YOK**. Bu bir analiz panelidir; "
           "hiçbir gerçek emir gönderilmez, maliyet sonrası NET kanıtı "
           "doğrulanmadan **NO-GO** korunur.")

s = gm.snapshot()
c1, c2, c3 = st.columns(3)
c1.metric("Borsa", s["exchange_count"])
c2.metric("Sembol", s["symbol_count"])
c3.metric("Bölge", len(s["regions"]))

v = gm.validate()
st.caption(f"Sembol doğrulaması: {v['checked']} sembol · {v['unique']} benzersiz "
           f"· {len(v['invalid'])} sorun · {len(v['duplicates'])} yinelenen · NO-GO")
if v["invalid"] or v["duplicates"]:
    st.warning("Sembol haritasında eksik/sonek hatası var — veri kullanılmadan önce "
               "denetim kaydına bakın. Bu bir analiz uyarısıdır, emir değildir.")

for region in s["regions"]:
    with st.expander(f"{region['region']} · {len(region['exchanges'])} borsa",
                     expanded=False):
        for ex in region["exchanges"]:
            with st.expander(f"{ex['code']} · {ex['name']} "
                             f"({ex['count']} sembol · sonek {ex['suffix']})"):
                st.caption(_clean("Semboller: " + ", ".join(ex["symbols"])))
                st.caption("Fiyat okumak için backend /global/fetch kullanın; "
                           "bu sayfa otomatik ağ çağrısı YAPMAZ.")

st.caption(s["reason"])

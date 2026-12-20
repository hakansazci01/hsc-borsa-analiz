"""DÜNYA BORSALARI — bölge → borsa → sembol iç içe, salt okunur (::DEV74)."""
from __future__ import annotations

import streamlit as st

from ui import global_markets as gm
from ui.user_labels import clean as _clean
from ui import i18n

st.set_page_config(page_title=i18n.m('Dünya Borsaları'), page_icon=":material/public:",
                   layout="wide")

st.title(i18n.m('Dünya borsaları'), icon=":material/public:")
st.caption(i18n.m('30 borsa, bölge → borsa → sembol iç içe. Veri Yahoo Finance (yfinance) üzerinden, **API anahtarı YOK**. Bu bir analiz panelidir; hiçbir gerçek emir gönderilmez, maliyet sonrası NET kanıtı doğrulanmadan **NO-GO** korunur.'))

s = gm.snapshot()
c1, c2, c3 = st.columns(3)
c1.metric(i18n.m("Borsa"), s["exchange_count"])
c2.metric(i18n.m("Sembol"), s["symbol_count"])
c3.metric(i18n.m("Bölge"), len(s["regions"]))

v = gm.validate()
st.caption(i18n.m('Sembol doğrulaması: {p0} sembol · {p1} benzersiz · {p2} sorun · {p3} yinelenen · NO-GO', p0=v['checked'], p1=v['unique'], p2=len(v['invalid']), p3=len(v['duplicates'])))
if v["invalid"] or v["duplicates"]:
    st.warning(i18n.m('Sembol haritasında eksik/sonek hatası var — veri kullanılmadan önce denetim kaydına bakın. Bu bir analiz uyarısıdır, emir değildir.'))

for region in s["regions"]:
    with st.expander(i18n.m('{p0} · {p1} borsa', p0=region['region'], p1=len(region['exchanges'])),
                     expanded=False):
        for ex in region["exchanges"]:
            with st.expander(i18n.m('{p0} · {p1} ({p2} sembol · sonek {p3})', p0=ex['code'], p1=ex['name'], p2=ex['count'], p3=ex['suffix'])):
                st.caption(_clean(i18n.m("Semboller: ") + ", ".join(ex["symbols"])))
                st.caption(i18n.m('Fiyat okumak için backend /global/fetch kullanın; bu sayfa otomatik ağ çağrısı YAPMAZ.'))

st.caption(s["reason"])

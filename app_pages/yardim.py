"""1.1 — Yardım sayfası: sorun giderme başlıkları + arama (sır sormaz)."""
from __future__ import annotations

import streamlit as st

from ui import i18n, yardim_merkezi as ym

st.set_page_config(page_title=i18n.m("Yardım"), page_icon=":material/help:", layout="wide")
st.title(i18n.m("Yardım"))
st.caption(i18n.m("Sorun giderme adımları. Soru sormaz, sır istemez; yalnız yerel belgelere işaret eder."))
_q = st.text_input(i18n.m("Ara"), key="yardim_ara", placeholder=i18n.m("ör. bağlantı, yedek, 2FA"))
_sonuc = ym.ara(_q)
if not _sonuc:
    st.info(i18n.m("Eşleşen başlık yok."))
for _k in _sonuc:
    with st.expander(_k["baslik"], expanded=bool(_q)):
        for _i, _a in enumerate(_k["adimlar"], 1):
            st.write(f"{_i}. {_a}")
        st.caption(i18n.m("İlgili belge: {p0}", p0=_k["belge"]))

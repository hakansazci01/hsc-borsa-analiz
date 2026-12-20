"""KÂR ODAKLI TAKTİK — kullanıcının stratejisi, canlı uygulama kanıtı.

Sabit koine bağlı kalmayan, maliyet ve komisyonu hesaba katan, kârı koruyan,
sıkıntıda başka adaya geçen taktik tek kaynaktan okunur. Emir/GO vermez.
"""
from __future__ import annotations

import streamlit as st

from ui import kar_odakli_strateji as kos
from ui import i18n

st.set_page_config(page_title=i18n.m('Kâr stratejisi'),
                   page_icon=":material/trending_up:", layout="wide")
st.error(i18n.m('### CANLI İŞLEM KAPALI — taktik görünümü, otomatik GO YOK / NO-GO'),
         icon=":material/lock:")

st.header(i18n.m('Uygulanan taktik'), divider="gray")
st.caption(i18n.m('Aşağıdaki kurallar tek kaynak olarak tutulur; karar kodları bu kuralları kullanır.'))
for anahtar, metin in kos.TAKTIK.items():
    with st.container(border=True):
        st.markdown(i18n.m('**{p0}** — {p1}', p0=anahtar.upper(), p1=metin))

st.header(i18n.m('Bugünkü uygulama'), divider="gray")
o = kos.gunluk_ozet()
c1, c2, c3 = st.columns(3)
c1.metric(i18n.m("Taranan çift"), o["taranan"])
c2.metric(i18n.m("Uygun aday"), o["uygun"])
c3.metric(i18n.m("Rotasyon"), f"{o['bugunku_rotasyon']}/{o['rotasyon_limiti']}")
st.write(i18n.m('**Onaylı coinler:** {p0}', p0=', '.join(o['onayli']) or 'yok'))
st.write(i18n.m('**Açık pozisyonlar:** {p0}', p0=', '.join(o['acik_pozisyonlar']) or 'yok'))
st.info(o["karar"])

st.header(i18n.m('Maliyet farkı örneği'), divider="gray")
st.caption(i18n.m('Adayın olasılık avantajı, tur maliyeti (%0,25) + belirsizlik marjı (%1,00) üzerine çıkmadıkça rotasyon yapılmaz.'))
a, b = st.columns(2)
p1 = a.number_input(i18n.m("Mevcut coin olasılığı"), 0.0, 1.0, 0.60, 0.01)
p2 = b.number_input(i18n.m("Aday coin olasılığı"), 0.0, 1.0, 0.63, 0.01)
ok, neden = kos.rotasyon_gerekli(p1, p2)
st.success(neden) if ok else st.warning(neden)
st.caption(i18n.m('NOT: Olasılık modeli tahmindir; gerçek kâr garantisi vermez. Bu hesap yalnızca gereksiz komisyon döngüsünü engeller · NO-GO.'))

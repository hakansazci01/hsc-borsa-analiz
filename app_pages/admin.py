"""YÖNETİM PANELİ — kullanıcılar, eylemler ve yetkiler (salt okunur)."""
from __future__ import annotations

import streamlit as st

from ui import admin_panel as ap
from ui import i18n

_user = st.session_state.get("user")
if not ap.is_admin(_user):
    st.error(i18n.m('Bu sayfa yalnızca yönetici içindir. Yetki: **NO-GO**.'))
    st.stop()

st.set_page_config(page_title=i18n.m('Yönetim'), page_icon=":material/admin_panel_settings:",
                   layout="wide")
st.title(i18n.m('Yönetim paneli'), icon=":material/admin_panel_settings:")
st.caption(i18n.m('Kimin ne yaptığını ve hangi yetkileri olduğunu görürsünüz. Şifreler ve API anahtarları ASLA gösterilmez. Bu panel gerçek emir göndermez; **NO-GO** korunur.'))

s = ap.snapshot()
c1, c2, c3 = st.columns(3)
c1.metric(i18n.m("Kullanıcı"), s["totals"]["users"])
c2.metric(i18n.m("Kayıtlı eylem"), s["totals"]["actions"])
c3.metric(i18n.m("Yönetici"), s["totals"]["admins"])

with st.expander(i18n.m('Kullanıcılar ve roller'), expanded=True):
    st.dataframe(s["users"], use_container_width=True, hide_index=True)

with st.expander(i18n.m('Yetki matrisi')):
    for role, items in s["permissions"].items():
        st.markdown(i18n.m('**{p0}**', p0=role))
        for item in items:
            st.write(i18n.m('- {p0}', p0=item))

with st.expander(i18n.m('Son kullanıcı eylemleri')):
    if s["actions"]:
        rows = [{k: r.get(k) for k in ("at", "user", "action", "target", "detail")}
                for r in s["actions"]]
        st.dataframe(rows, use_container_width=True, hide_index=True)
    else:
        st.caption(i18n.m('Henüz kayıtlı kullanıcı eylemi yok.'))

with st.expander(i18n.m('Dağıtım öncesi kontrol listesi')):
    try:
        from ui import deploy_checklist as _dc

        d = _dc.snapshot()
        st.caption(i18n.m('Hazır: **{p0}** · {p1}/{p2} kontrol geçti. Bu liste tam doğrulamanın yerine geçmez: `tests\\dogrula.py` ayrıca koşulmalı.', p0='EVET' if d['ready'] else 'HAYIR', p1=d['passed'], p2=d['total']))
        st.dataframe(d["checks"], use_container_width=True, hide_index=True)
    except Exception as exc:
        st.caption(i18n.m('Kontrol listesi okunamadı: {p0} · NO-GO', p0=type(exc).__name__))

with st.expander(i18n.m('Güvenlik kilidi alarm/log kuralları')):
    try:
        from ui import gate_alerts as _ga

        g = _ga.snapshot()
        st.caption(i18n.m('Tetikleyici → eylem → bildirim kuralları (finansal detay YOK):'))
        for key, rule in g["rules"].items():
            st.markdown(i18n.m('- **{p0}**: {p1} → {p2}', p0=key, p1=rule['trigger'], p2=rule['action']))
        if g["events"]:
            st.dataframe(g["events"], use_container_width=True, hide_index=True)
        else:
            st.caption(i18n.m('Henüz kilit olayı kaydedilmedi.'))
    except Exception as exc:
        st.caption(i18n.m('Alarm kaydı okunamadı: {p0} · NO-GO', p0=type(exc).__name__))

with st.expander(i18n.m('Oturum ve cihaz özeti')):
    st.json(s["access"])

st.caption(s["reason"])

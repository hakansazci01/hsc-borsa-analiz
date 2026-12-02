"""YÖNETİM PANELİ — kullanıcılar, eylemler ve yetkiler (salt okunur)."""
from __future__ import annotations

import streamlit as st

from ui import admin_panel as ap

_user = st.session_state.get("user")
if not ap.is_admin(_user):
    st.error("Bu sayfa yalnızca yönetici içindir. Yetki: **NO-GO**.")
    st.stop()

st.set_page_config(page_title="Yönetim", page_icon=":material/admin_panel_settings:",
                   layout="wide")
st.title("Yönetim paneli", icon=":material/admin_panel_settings:")
st.caption("Kimin ne yaptığını ve hangi yetkileri olduğunu görürsünüz. "
           "Şifreler ve API anahtarları ASLA gösterilmez. Bu panel gerçek emir "
           "göndermez; **NO-GO** korunur.")

s = ap.snapshot()
c1, c2, c3 = st.columns(3)
c1.metric("Kullanıcı", s["totals"]["users"])
c2.metric("Kayıtlı eylem", s["totals"]["actions"])
c3.metric("Yönetici", s["totals"]["admins"])

with st.expander("Kullanıcılar ve roller", expanded=True):
    st.dataframe(s["users"], use_container_width=True, hide_index=True)

with st.expander("Yetki matrisi"):
    for role, items in s["permissions"].items():
        st.markdown(f"**{role}**")
        for item in items:
            st.write(f"- {item}")

with st.expander("Son kullanıcı eylemleri"):
    if s["actions"]:
        rows = [{k: r.get(k) for k in ("at", "user", "action", "target", "detail")}
                for r in s["actions"]]
        st.dataframe(rows, use_container_width=True, hide_index=True)
    else:
        st.caption("Henüz kayıtlı kullanıcı eylemi yok.")

with st.expander("Dağıtım öncesi kontrol listesi"):
    try:
        from ui import deploy_checklist as _dc

        d = _dc.snapshot()
        st.caption(f"Hazır: **{'EVET' if d['ready'] else 'HAYIR'}** · "
                   f"{d['passed']}/{d['total']} kontrol geçti. Bu liste tam "
                   "doğrulamanın yerine geçmez: `tests\\dogrula.py` ayrıca koşulmalı.")
        st.dataframe(d["checks"], use_container_width=True, hide_index=True)
    except Exception as exc:
        st.caption(f"Kontrol listesi okunamadı: {type(exc).__name__} · NO-GO")

with st.expander("Güvenlik kilidi alarm/log kuralları"):
    try:
        from ui import gate_alerts as _ga

        g = _ga.snapshot()
        st.caption("Tetikleyici → eylem → bildirim kuralları (finansal detay YOK):")
        for key, rule in g["rules"].items():
            st.markdown(f"- **{key}**: {rule['trigger']} → {rule['action']}")
        if g["events"]:
            st.dataframe(g["events"], use_container_width=True, hide_index=True)
        else:
            st.caption("Henüz kilit olayı kaydedilmedi.")
    except Exception as exc:
        st.caption(f"Alarm kaydı okunamadı: {type(exc).__name__} · NO-GO")

with st.expander("Oturum ve cihaz özeti"):
    st.json(s["access"])

st.caption(s["reason"])

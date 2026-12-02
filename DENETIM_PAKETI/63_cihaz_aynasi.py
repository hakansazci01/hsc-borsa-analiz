"""CİHAZ AYNASI — mobil ↔ masaüstü canlı oturum aynası ve karşılıklı kontrol.

CANLI İŞLEM (ticari emir) YOK. Bu sayfa yalnızca oturum görünürlüğü ve
okunur yönlendirme komutları sağlar.
"""

from __future__ import annotations

import time

import streamlit as st

from ui import session_mirror as sm

st.set_page_config(page_title="Cihaz Aynası", page_icon=":material/devices:", layout="wide")
st.error("### CANLI İŞLEM KAPALI — cihaz aynası salt izleme/kontrol", icon=":material/lock:")

# Cihaz kimliği: URL ?device=mobil|masaustu veya elle seçim
_q = st.query_params.get("device", "")
device = sm.session_device(_q)
if "mirror_device" not in st.session_state:
    st.session_state.mirror_device = device
device = st.session_state.mirror_device

col1, col2 = st.columns([1, 2])
with col1:
    selected = st.selectbox("Bu cihaz", list(sm.KNOWN_DEVICES),
                            index=0 if device == sm.DEVICE_MOBILE else 1)
    if selected != device:
        st.session_state.mirror_device = selected
        device = selected
    other = sm.DEVICE_MOBILE if device == sm.DEVICE_DESKTOP else sm.DEVICE_DESKTOP
    st.caption(f"**Karşı cihaz:** {other}")
    st.caption("APK `?device=mobil`, EXE `?device=masaustu` ile açılır. "
               "Buradan elle de değiştirebilirsiniz.")

with col2:
    st.subheader("Karşılıklı kontrol", divider="gray")
    a, b, c, d = st.columns(4)
    if a.button("Sayfaya yönlendir", key="cmd_nav"):
        page = st.text_input("Hedef sayfa", value="ANA PANEL", key="nav_target")
        sm.send_command(device, other, "navigate", page)
        st.rerun()
    if b.button("Durum iste", key="cmd_status"):
        sm.send_command(device, other, "status_request", "durum/net/NO-GO")
        st.rerun()
    if c.button("Odakla", key="cmd_focus"):
        sm.send_command(device, other, "focus_page", "cihaz_aynasi")
        st.rerun()
    if d.button("İzlemeyi duraklat", key="cmd_pause"):
        sm.send_command(device, other, "pause_monitor", "kullanıcı istedi")
        st.rerun()

st.subheader("Bekleyen komutlar", divider="gray")
sm.auto_acknowledge(device)  # komutlar okununca otomatik 'görüldü'
# Meta onayı: komutu cihaz otomatik uygular, elle işaretleme yedek kalır.
for _cmd in sm.poll_commands(device):
    _res = sm.apply_command(_cmd)
    if _res.get("applied") or _res.get("timeout"):
        st.toast(f"Komut uygulandı: {_cmd.get('action')}" if _res.get("applied")
                 else "Komut zaman aşımına uğradı", icon=":material/check:")

state = sm.mirror_state(device)
if state["pending_commands"]:
    for cmd in state["pending_commands"]:
        st.info(f"**{cmd['from']} → {cmd['to']}**: {cmd['action']} · {cmd['payload']} "
                f"({cmd['at']})")
        if st.button("Tamamlandı olarak işaretle", key=f"done_{cmd['id']}"):
            sm.mark_done(cmd["id"])
            st.rerun()
else:
    st.caption("Bekleyen komut yok.")

st.subheader("Canlı olay akışı (1 sn)", divider="gray")
placeholder = st.empty()
tick = st.empty()
last = st.session_state.get("mirror_tick", 0)
last += 1
st.session_state.mirror_tick = last

with placeholder.container():
    ev = sm.read_events(25)
    if ev:
        for e in reversed(ev[-12:]):
            mark = "📱" if e.get("device") == sm.DEVICE_MOBILE else "🖥️"
            st.caption(f"{mark} **{e['device']}** · {e['at']} · {e['action']} · {e['detail']}")
    else:
        st.info("Henüz olay yok. Diğer cihazdan bir sayfa açın.")

tick.caption(f"Yenileme #{last} · otomatik yenileme için sayfayı 1 sn'de bir yenileyin "
             "(Streamlit `st.fragment` + rerun).")

# Bu sayfaya girişi olay olarak kaydet (her rerun'da degil)
if st.session_state.get("mirror_logged") != f"{device}|cihaz_aynasi":
    sm.log_event(device, "navigate", "cihaz_aynasi", user=st.session_state.get("user", ""))
    st.session_state.mirror_logged = f"{device}|cihaz_aynasi"

st.caption("Kod: ui/session_mirror.py · Canlı emir YOK · NO-GO onaylı.")

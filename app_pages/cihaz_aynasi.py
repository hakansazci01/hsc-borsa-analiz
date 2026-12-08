"""CİHAZ AYNASI — mobil ↔ masaüstü ARDIŞIK oturum aynası.

Meta onaylı sıralı durum makinesi (ui/mirror_sequence.py):
    pending → seen → done   (veya 10 sn → timeout)
Sadece sıradaki (en küçük seq) komut uygulanır; atlama yok, idempotent.
Her iki cihaz 2 sn'de bir otomatik yoklar (st.fragment run_every) — böylece
komutlar kullanıcı müdahalesi olmadan sırayla işlenir.
CANLI İŞLEM (ticari emir) YOK.
"""

from __future__ import annotations

import time
from typing import Any

import streamlit as st

from ui import mirror_sequence as ms
from ui import session_mirror as sm
from ui import user_labels as _ul

st.set_page_config(page_title="Cihaz Aynası", page_icon=":material/devices:", layout="wide")

st.error("### CANLI İŞLEM KAPALI — cihaz aynası salt izleme/kontrol", icon=":material/lock:")

_q = st.query_params.get("device", "")
device = sm.session_device(_q)
if "mirror_device" not in st.session_state:
    st.session_state.mirror_device = device
device = st.session_state.mirror_device
other = sm.DEVICE_MOBILE if device == sm.DEVICE_DESKTOP else sm.DEVICE_DESKTOP
_user = st.session_state.get("user", "")  # ::DEV110 kuyruk kullanıcı bazlı

# Meta ::ONAY20 — komutların GERÇEK etkisi. `apply_next` yalnızca bu etki
# başarılıysa `done` yazar; aksi halde komut kuyrukta kalır (fail-closed).
PAGE_MAP = {
    "BOT DURUMU": "app_pages/bot_durumu.py",
    "ANA PANEL": "app_pages/ana_panel.py",
    "KÂR MERKEZİ": "app_pages/kar_merkezi.py",
    "CIHAZ AYNASI": "app_pages/cihaz_aynasi.py",
    "cihaz_aynasi": "app_pages/cihaz_aynasi.py",
    "CANLI İŞLEM AKIŞI": "app_pages/otonom_durum.py",
    "AKILLI PANEL": "app_pages/akilli_panel.py",
    "DENETİM VE DOĞRULAMA": "app_pages/denetim.py",
}


def _page_path(payload: Any) -> str:
    raw = str(payload or "").strip()
    if raw.endswith(".py"):
        return raw
    target = PAGE_MAP.get(raw) or PAGE_MAP.get(raw.upper())
    return target or "app_pages/ana_panel.py"


def _apply_effect(cmd: dict[str, Any], dev: str) -> dict[str, Any]:
    action = str(cmd.get("action", ""))
    if action in ("navigate", "focus_page"):
        target = _page_path(cmd.get("payload", ""))
        try:
            st.switch_page(target)
        except Exception as exc:
            return {"ok": False, "reason": f"gecis_hatasi:{type(exc).__name__}"}
        return {"ok": True, "note": f"sayfa:{target}"}
    if action == "status_request":
        peer = sm.DEVICE_MOBILE if dev == sm.DEVICE_DESKTOP else sm.DEVICE_DESKTOP
        hs = ms.heartbeat_status(peer)
        stt = ms.state_of(dev, _user)
        summary = (f"{peer}: {'çevrimiçi' if hs['online'] else 'çevrimdışı'} · "
                   f"aktif {stt['active']} · tamamlanan {stt['done']} · NO-GO")
        return ms.write_reply(cmd.get("from", ""), cmd.get("seq", ""), summary)
    if action == "alert_notify":
        # ::DEV103 — yalnızca ekran bildirimi; para/emir/işlem YOK.
        st.toast(str(cmd.get("payload") or "Fiyat alarmı")[:160],
                 icon=":material/notifications:")
        return {"ok": True, "note": "alarm_gosterildi"}
    if action == "pause_monitor":
        st.session_state.mirror_paused = True
        return {"ok": True, "note": "izleme duraklatıldı"}
    return {"ok": False, "reason": "bilinmeyen_aksiyon"}

with st.expander("ℹ️ Ardışık çalışma mantığı (Meta onaylı)", expanded=False):
    st.markdown("""
    1. **Gönder**: `pending` + sıra no (seq) — komut kuyruğa girer
    2. **Görüldü**: hedef cihaz `ack` → `seen`
    3. **Uygula**: sadece **sıradaki** (en küçük seq) komut → `done`
    4. **Kayıp yok**: görülen komut ASLA `timeout`'a düşmez; cihaz dönünce kaldığı yerden devam
    - Her cihaz 2 sn'de heartbeat yazar; 6 sn sessizlik = çevrimdışı
    - Kuyruk diskdedir; yeniden başlatmada seq kaldığı yerden sürer
    - Aynı komut iki kez çalışmaz (idempotent) · atlanmaz · tüm geçişler denetimde
    """)

col1, col2 = st.columns([1, 2])
with col1:
    selected = st.selectbox("Bu cihaz", list(sm.KNOWN_DEVICES),
                            index=0 if device == sm.DEVICE_MOBILE else 1)
    if selected != device:
        st.session_state.mirror_device = selected
        ms.persist_device(st.session_state.get("user", ""), selected)
        st.rerun()
    st.caption(f"**Karşı cihaz:** {other} · APK `?device=mobil`, EXE `?device=masaustu`")
    nav_target = st.text_input("Yönlendirilecek sayfa", value="ANA PANEL", key="nav_target")

with col2:
    st.subheader("Karşılıklı kontrol (sıralı)", divider="gray")
    a, b, c, d = st.columns(4)
    if a.button("Sayfaya yönlendir", key="cmd_nav"):
        ms.enqueue(device, other, "navigate", nav_target, user=_user)
        st.rerun()
    if b.button("Durum iste", key="cmd_status"):
        ms.enqueue(device, other, "status_request", "durum/net/NO-GO", user=_user)
        st.rerun()
    if c.button("Odakla", key="cmd_focus"):
        ms.enqueue(device, other, "focus_page", "cihaz_aynasi", user=_user)
        st.rerun()
    if d.button("İzlemeyi duraklat", key="cmd_pause"):
        ms.enqueue(device, other, "pause_monitor", "kullanıcı istedi", user=_user)
        st.rerun()


@st.fragment(run_every="2s")
def _mirror_live(dev: str) -> None:
    """2 sn'de bir bağımsız yenilenir: görüldü → sıradaki komutu uygula → durumu göster."""
    if st.session_state.get("mirror_paused"):
        st.warning("⏸️ İzleme duraklatıldı — heartbeat/ack/apply çalışmıyor.")
        if st.button("İzlemeyi sürdür", key="cmd_resume", icon=":material/play_arrow:"):
            st.session_state.mirror_paused = False
            st.rerun(scope="fragment")
        return
    st.session_state.mirror_tick_stamp = time.strftime("%H:%M:%S")
    ms.heartbeat(dev)  # Meta ::SIRA2 — 2 sn'de bir yaşam işareti (diskde)
    ms.ack(dev, _user)
    res = ms.apply_next(dev, effect=lambda c: _apply_effect(c, dev), user=_user)
    if res.get("applied") or res.get("timeout"):
        tag = f"#{res['seq']} uygulandı" if res.get("applied") else f"#{res['seq']} zaman aşımı"
        st.toast(tag, icon=":material/check:" if res.get("applied") else ":material/warning:")
    elif res.get("effect_ok") is False:
        st.warning(f"#{res.get('seq')} etki başarısız: {res.get('reason', '?')} "
                   "— komut kuyrukta bekliyor (veri kaybı yok).")

    st.subheader("Komut durumu", divider="gray")
    state = ms.state_of(dev, _user)
    k1, k2, k3 = st.columns(3)
    k1.metric("Aktif", state["active"])
    k2.metric("Tamamlanan", state["done"])
    k3.metric("Sıradaki seq", state["next_seq"] if state["next_seq"] is not None else "—")

    h1, h2 = st.columns(2)
    for col, who in ((h1, dev), (h2, other)):
        hs = ms.heartbeat_status(who)
        badge = "🟢 ÇEVRİMİÇİ" if hs["online"] else "🔴 ÇEVRİMDIŞI"
        col.caption(f"{badge} · **{who}** · {hs['beats']} heartbeat · "
                    f"son: {hs['last_seen'] or '—'}")
    resume = ms.queue_resume_state(dev, _user)
    st.caption(f"Disk kuyruğu: {resume['pending']} bekleyen · "
               f"yeni seq {resume['next_new_seq']} · kalıcı: {resume['persisted']}")

    nxt = ms.next_for(dev, _user).get("command")
    if nxt:
        st.info(f"**Sıradaki #{nxt.get('seq', '—')}** · {nxt.get('action', '—')} · "
                f"durum: {nxt.get('status', '—')} · "
                f"{nxt.get('from', '—')} → {nxt.get('to', '—')}")
    else:
        st.caption("Bekleyen komut yok — sistem senkron.")

    replies = ms.read_replies(dev, limit=3)
    if replies:
        st.caption("Gelen durum yanıtları: " + " · ".join(
            f"#{r['seq']} {r['summary']}" for r in replies))

    st.subheader("Canlı olay akışı (2 sn)", divider="gray")
    ev = sm.read_events(15)
    if ev:
        for e in reversed(ev[-10:]):
            mark = "📱" if e.get("device") == sm.DEVICE_MOBILE else "🖥️"
            st.caption(f"{mark} **{e['device']}** · {e['at']} · {e['action']} · {e['detail']}")
    else:
        st.info("Henüz olay yok.")

    st.caption("Otomatik yenileme açık · her 2 sn · son kontrol: "
               + st.session_state.get("mirror_tick_stamp", ""))


_mirror_live(device)

if st.session_state.get("mirror_logged") != f"{device}|cihaz_aynasi":
    sm.log_event(device, "navigate", "cihaz_aynasi", user=st.session_state.get("user", ""))
    st.session_state.mirror_logged = f"{device}|cihaz_aynasi"

st.caption(_ul.clean("Kod: ui/mirror_sequence.py (ardışık) · Canlı emir YOK · "
                     "NO-GO onaylı."))

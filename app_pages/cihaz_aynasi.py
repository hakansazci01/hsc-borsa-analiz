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
from ui import i18n

st.set_page_config(page_title=i18n.m('Cihaz Aynası'), page_icon=":material/devices:", layout="wide")

st.error(i18n.m('### CANLI İŞLEM KAPALI — cihaz aynası salt izleme/kontrol'), icon=":material/lock:")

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
        st.toast(str(cmd.get("payload") or i18n.m("Fiyat alarmı"))[:160],
                 icon=":material/notifications:")
        return {"ok": True, "note": "alarm_gosterildi"}
    if action == "pause_monitor":
        st.session_state.mirror_paused = True
        return {"ok": True, "note": "izleme duraklatıldı"}
    return {"ok": False, "reason": "bilinmeyen_aksiyon"}

with st.expander(i18n.m('ℹ️ Ardışık çalışma mantığı (Meta onaylı)'), expanded=False):
    st.markdown(i18n.m("\n    1. **Gönder**: `pending` + sıra no (seq) — komut kuyruğa girer\n    2. **Görüldü**: hedef cihaz `ack` → `seen`\n    3. **Uygula**: sadece **sıradaki** (en küçük seq) komut → `done`\n    4. **Kayıp yok**: görülen komut ASLA `timeout`'a düşmez; cihaz dönünce kaldığı yerden devam\n    - Her cihaz 2 sn'de heartbeat yazar; 6 sn sessizlik = çevrimdışı\n    - Kuyruk diskdedir; yeniden başlatmada seq kaldığı yerden sürer\n    - Aynı komut iki kez çalışmaz (idempotent) · atlanmaz · tüm geçişler denetimde\n    "))

col1, col2 = st.columns([1, 2])
with col1:
    selected = st.selectbox(i18n.m('Bu cihaz'), list(sm.KNOWN_DEVICES),
                            index=0 if device == sm.DEVICE_MOBILE else 1)
    if selected != device:
        st.session_state.mirror_device = selected
        ms.persist_device(st.session_state.get("user", ""), selected)
        st.rerun()
    st.caption(i18n.m('**Karşı cihaz:** {p0} · APK `?device=mobil`, EXE `?device=masaustu`', p0=other))
    nav_target = st.text_input(i18n.m('Yönlendirilecek sayfa'), value=i18n.m("ANA PANEL"), key="nav_target")

with col2:
    st.subheader(i18n.m('Karşılıklı kontrol (sıralı)'), divider="gray")
    a, b, c, d = st.columns(4)
    if a.button(i18n.m("Sayfaya yönlendir"), key="cmd_nav"):
        ms.enqueue(device, other, "navigate", nav_target, user=_user)
        st.rerun()
    if b.button(i18n.m("Durum iste"), key="cmd_status"):
        ms.enqueue(device, other, "status_request", "durum/net/NO-GO", user=_user)
        st.rerun()
    if c.button(i18n.m("Odakla"), key="cmd_focus"):
        ms.enqueue(device, other, "focus_page", "cihaz_aynasi", user=_user)
        st.rerun()
    if d.button(i18n.m("İzlemeyi duraklat"), key="cmd_pause"):
        ms.enqueue(device, other, "pause_monitor", "kullanıcı istedi", user=_user)
        st.rerun()


@st.fragment(run_every="2s")
def _mirror_live(dev: str) -> None:
    """2 sn'de bir bağımsız yenilenir: görüldü → sıradaki komutu uygula → durumu göster."""
    if st.session_state.get("mirror_paused"):
        st.warning(i18n.m('⏸️ İzleme duraklatıldı — heartbeat/ack/apply çalışmıyor.'))
        if st.button(i18n.m('İzlemeyi sürdür'), key="cmd_resume", icon=":material/play_arrow:"):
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
        st.warning(i18n.m('#{p0} etki başarısız: {p1} — komut kuyrukta bekliyor (veri kaybı yok).', p0=res.get('seq'), p1=res.get('reason', '?')))

    st.subheader(i18n.m('Komut durumu'), divider="gray")
    state = ms.state_of(dev, _user)
    k1, k2, k3 = st.columns(3)
    k1.metric(i18n.m("Aktif"), state["active"])
    k2.metric(i18n.m("Tamamlanan"), state["done"])
    k3.metric(i18n.m("Sıradaki seq"), state["next_seq"] if state["next_seq"] is not None else "—")

    h1, h2 = st.columns(2)
    for col, who in ((h1, dev), (h2, other)):
        hs = ms.heartbeat_status(who)
        badge = "🟢 ÇEVRİMİÇİ" if hs["online"] else "🔴 ÇEVRİMDIŞI"
        col.caption(f"{badge} · **{who}** · {hs['beats']} heartbeat · "
                    f"son: {hs['last_seen'] or '—'}")
    resume = ms.queue_resume_state(dev, _user)
    st.caption(i18n.m('Disk kuyruğu: {p0} bekleyen · yeni seq {p1} · kalıcı: {p2}', p0=resume['pending'], p1=resume['next_new_seq'], p2=resume['persisted']))

    nxt = ms.next_for(dev, _user).get("command")
    if nxt:
        st.info(i18n.m('**Sıradaki #{p0}** · {p1} · durum: {p2} · {p3} → {p4}', p0=nxt.get('seq', '—'), p1=nxt.get('action', '—'), p2=nxt.get('status', '—'), p3=nxt.get('from', '—'), p4=nxt.get('to', '—')))
    else:
        st.caption(i18n.m('Bekleyen komut yok — sistem senkron.'))

    replies = ms.read_replies(dev, limit=3)
    if replies:
        st.caption(i18n.m("Gelen durum yanıtları: ") + " · ".join(
            f"#{r['seq']} {r['summary']}" for r in replies))

    st.subheader(i18n.m('Canlı olay akışı (2 sn)'), divider="gray")
    ev = sm.read_events(15)
    if ev:
        for e in reversed(ev[-10:]):
            mark = "📱" if e.get("device") == sm.DEVICE_MOBILE else "🖥️"
            st.caption(i18n.m('{p0} **{p1}** · {p2} · {p3} · {p4}', p0=mark, p1=e['device'], p2=e['at'], p3=e['action'], p4=e['detail']))
    else:
        st.info(i18n.m('Henüz olay yok.'))

    st.caption(i18n.m("Otomatik yenileme açık · her 2 sn · son kontrol: ")
               + st.session_state.get("mirror_tick_stamp", ""))


_mirror_live(device)

if st.session_state.get("mirror_logged") != f"{device}|cihaz_aynasi":
    sm.log_event(device, "navigate", "cihaz_aynasi", user=st.session_state.get("user", ""))
    st.session_state.mirror_logged = f"{device}|cihaz_aynasi"

st.caption(_ul.clean(i18n.m("Kod: ui/mirror_sequence.py (ardışık) · Canlı emir YOK · "
                     "NO-GO onaylı.")))

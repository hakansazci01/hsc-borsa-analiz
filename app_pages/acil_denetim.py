"""ACİL DENETİM — HERŞEYİ SAT / TRY'YE GEÇ + 72s rapor + Kar/Zarar panosu."""
from __future__ import annotations

import os
import time

import streamlit as st

from ui import acil_denetim as ad
from ui import binance_tr_bot, kill_switch
from ui import i18n

st.set_page_config(page_title=i18n.m('Acil Denetim'),
                   page_icon=":material/emergency:", layout="wide")
st.title(i18n.m('Acil Denetim ve Kar/Zarar Panosu'))
st.caption(i18n.m('Tek bakışta durum: gerçek emir sayısı, kağıt net, kilit durumu. Acil düğme yalnızca sizin onayınızla çalışır. **NO-GO**.'))

kullanici = st.session_state.get("user", "misafir")
kz = ad.kar_zarar(kullanici)

c1, c2, c3, c4 = st.columns(4)
c1.metric(i18n.m("Gerçek emir"), kz["gercek_emir"])
c2.metric(i18n.m("Acil satış"), kz["acil_emir"])
c3.metric(i18n.m("Kağıt net"), f"%{kz['kagit_net_pct']:.2f}")
c4.metric(i18n.m("Kill-switch"), i18n.m("AÇIK 🛑") if kz["kill_switch"] else i18n.m("PASİF ✅"))

st.subheader(i18n.m('72 saatlik inceleme raporu'), divider="gray")
if st.button(i18n.m('72 SAATLİK RAPORU OLUŞTUR'), icon=":material/assessment:",
             key="ad_rapor"):
    st.session_state["ad_rapor_sonuc"] = ad.rapor_72s(kullanici)
if st.session_state.get("ad_rapor_sonuc"):
    r = st.session_state["ad_rapor_sonuc"]
    st.json({k: v for k, v in r.items() if k != "olusturma"})
    st.caption(i18n.m("Oluşturulma: ") + time.strftime(
        i18n.m("%d.%m.%Y %H:%M:%S"), time.localtime(r["olusturma"])))

st.subheader(i18n.m("ACİL: HERŞEYİ SAT, TRY'YE GEÇ"), divider="gray")
st.error(i18n.m('Bu düğme gerçek emir gönderir ve ardından **tüm yolları kilitler**. Yalnızca gerçekten istediğinizde kullanın. İşlem sonuçları deftere yazılır; hiçbir coin kalıcı olarak saklanmaz.'), icon=":material/warning:")
onay = st.checkbox(i18n.m("Evet, tüm varlıkları satıp TRY'ye geçmek istiyorum"),
                   key="ad_onay")
ifade = st.text_input(i18n.m('Onay ifadesi: "ACİL-SAT"'), key="ad_ifade",
                      type="password")
if st.button(i18n.m("🛑 HERŞEYİ SAT VE TRY'YE GEÇ"), type="primary",
             icon=":material/emergency:", key="ad_acil"):
    r = ad.emergency_flat(kullanici, confirm=onay, phrase=ifade)
    (st.success if r.get("ok") else st.error)(
        str(r.get("reason", "İşlem tamamlandı"))[:300]
        if not r.get("ok") else "Emir denemeleri tamamlandı; kill-switch açık.",
        icon=":material/check:" if r.get("ok") else ":material/error:")
    for x in r.get("sonuclar", []):
        st.write(i18n.m('**{p0}** · {p1} · {p2}', p0=x['varlik'], p1='OK' if x.get('ok') else 'RED', p2=str(x.get('reason', ''))[:120]))
    st.caption(i18n.m("Varsayılan kapı hâlâ NO-GO; yeni işlem için kill-switch'i elle kaldırmanız gerekir."))

st.subheader(i18n.m('Kilitleri kaldırma (iki adamlı onay)'), divider="gray")
st.caption(i18n.m('Acil düğmeyi kullandıysanız kill-switch açık kalır. Kaldırmak için açık ifade GEREKLİDİR; sistem otomatik kaldırmaz.'))
ks_ifade = st.text_input(i18n.m('Kaldırma ifadesi: CANLI-EMIR-ONAYLIYORUM'),
                         key="ks_ifade", type="password")
if st.button(i18n.m("KILL-SWITCH'İ KALDIR"), icon=":material/lock_open:",
             key=i18n.m("ks_kaldır")):
    eski = os.environ.get("BOT_LIVE_CONFIRM")
    try:
        os.environ["BOT_LIVE_CONFIRM"] = "1"
        r = kill_switch.disengage(ks_ifade, actor=kullanici)
    finally:
        if eski is None:
            os.environ.pop("BOT_LIVE_CONFIRM", None)
        else:
            os.environ["BOT_LIVE_CONFIRM"] = eski
    if r.get("ok"):
        st.success(i18n.m('Kill-switch kaldırıldı. Yeni işlem için ayrıca otonom modu başlatmanız gerekir.'), icon=":material/check:")
        st.rerun()
    else:
        st.error("RED: " + str(r.get("reason")) +
                 i18n.m(" — ifade tam olarak CANLI-EMIR-ONAYLIYORUM olmalı."),
                 icon=":material/error:")

# ::DEV — HALT (reject_burst / 429) ayrı bir güvenlik durumudur; kill-switch
# düğmesi onu kaldırmaz. Aynı iki adamlı onayla kaldırma düğmesi eklenir.
_halt_now, _halt_reason = kill_switch.is_halted()
if _halt_now:
    st.warning(i18n.m('**HALT AKTİF:** {p0} — gerçek emirler durdu. Aşağıdaki düğmeyle kaldırabilirsiniz.', p0=_halt_reason), icon=":material/warning:")
if st.button(i18n.m("HALT'I KALDIR"), icon=":material/lock_open:", key=i18n.m("halt_kaldır")):
    eski = os.environ.get("BOT_LIVE_CONFIRM")
    try:
        os.environ["BOT_LIVE_CONFIRM"] = "1"
        r = kill_switch.clear_halt(ks_ifade, actor=kullanici)
    finally:
        if eski is None:
            os.environ.pop("BOT_LIVE_CONFIRM", None)
        else:
            os.environ["BOT_LIVE_CONFIRM"] = eski
    if r.get("ok"):
        st.success(i18n.m('HALT kaldırıldı. Motor 60 sn içinde yeniden başlayacak.'),
                   icon=":material/check:")
        st.rerun()
    else:
        st.error("RED: " + str(r.get("reason")) +
                 i18n.m(" — ifade tam olarak CANLI-EMIR-ONAYLIYORUM olmalı."),
                 icon=":material/error:")

st.caption(i18n.m('"not_armed" hatası Binance TR yerel armanın kapalı olduğunu gösterir. Aşağıdan açabilirsiniz.'))
y1, y2 = st.columns(2)
with y1:
    if st.button(i18n.m("YEREL ARM'I AÇ (Binance TR)"), key="tr_arm_ac"):
        binance_tr_bot.set_local_armed(True)
        st.success(i18n.m('Yerel arm açıldı.'), icon=":material/check:")
with y2:
    if st.button(i18n.m("YEREL ARM'I KAPAT"), key="tr_arm_kapat"):
        binance_tr_bot.set_local_armed(False)
        st.caption(i18n.m('Yerel arm kapatıldı.'))
st.caption(i18n.m('Kill-switch kaldırılsa bile varsayılan kapı PAPER-ONLY / **NO-GO** olarak kalır; gerçek emir için Kullanıcı Kararı sayfasındaki onay düğmesini kullanın.'))

st.caption(i18n.m('Sistem sizin adınıza sürekli gerçek emir yönetmez. Bu sayfa yalnızca denetim, rapor ve acil çıkış sağlar. **NO-GO** · CANLI İŞLEM KAPALI.'))

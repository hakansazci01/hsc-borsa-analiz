# -*- coding: utf-8 -*-
"""ACİL DENETİM — HERŞEYİ SAT / TRY'YE GEÇ + 72s rapor + K/Z panosu."""
from __future__ import annotations

import os
import time

import streamlit as st

from ui import (acil_denetim as ad, binance_tr_bot, kill_switch,
                kullanici_emir as ke)

st.set_page_config(page_title="Acil Denetim",
                   page_icon=":material/emergency:", layout="wide")
st.title("Acil Denetim ve Kâr/Zarar Panosu")
st.caption("Tek bakışta durum: gerçek emir sayısı, kağıt net, kilit durumu. "
           "Acil düğme yalnızca sizin onayınızla çalışır. **NO-GO**.")

kullanici = st.session_state.get("user", "misafir")
kz = ad.kar_zarar(kullanici)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Gerçek emir", kz["gercek_emir"])
c2.metric("Acil satış", kz["acil_emir"])
c3.metric("Kağıt net", f"%{kz['kagit_net_pct']:.2f}")
c4.metric("Kill-switch", "AÇIK 🛑" if kz["kill_switch"] else "PASİF ✅")

st.subheader("72 saatlik inceleme raporu", divider="gray")
if st.button("72 SAATLİK RAPORU OLUŞTUR", icon=":material/assessment:",
             key="ad_rapor"):
    r = ad.rapor_72s(kullanici)
    st.session_state["ad_rapor"] = r
if st.session_state.get("ad_rapor"):
    r = st.session_state["ad_rapor"]
    st.json({k: v for k, v in r.items() if k != "olusturma"})
    st.caption("Oluşturulma: " + time.strftime(
        "%d.%m.%Y %H:%M:%S", time.localtime(r["olusturma"])))

st.subheader("ACİL: HERŞEYİ SAT, TRY'YE GEÇ", divider="gray")
st.error("Bu düğme gerçek emir gönderir ve ardından **tüm yolları kilitler**. "
         "Yalnızca gerçekten istediğinizde kullanın. İşlem sonuçları deftere "
         "yazılır; hiçbir coin kalıcı olarak saklanmaz.", icon=":material/warning:")
onay = st.checkbox("Evet, tüm varlıkları satıp TRY'ye geçmek istiyorum",
                   key="ad_onay")
ifade = st.text_input('Onay ifadesi: "ACİL-SAT"', key="ad_ifade",
                      type="password")
if st.button("🛑 HERŞEYİ SAT VE TRY'YE GEÇ", type="primary",
             icon=":material/emergency:", key="ad_acil"):
    r = ad.emergency_flat(kullanici, confirm=onay, phrase=ifade)
    (st.success if r.get("ok") else st.error)(
        str(r.get("reason", "İşlem tamamlandı"))[:300]
        if not r.get("ok") else "Emir denemeleri tamamlandı; kill-switch açık.",
        icon=":material/check:" if r.get("ok") else ":material/error:")
    for x in r.get("sonuclar", []):
        st.write(f"**{x['varlik']}** · {'OK' if x.get('ok') else 'RED'} · "
                 f"{str(x.get('reason',''))[:120]}")
    st.caption("Varsayılan kapı hâlâ NO-GO; yeni işlem için kill-switch'i "
               "elle kaldırmanız gerekir.")

st.subheader("Kilitleri kaldırma (iki adamlı onay)", divider="gray")
st.caption("Acil düğmeyi kullandıysanız kill-switch açık kalır. Kaldırmak için "
           "açık ifade GEREKLİDİR; sistem otomatik kaldırmaz.")
ks_ifade = st.text_input("Kaldırma ifadesi: CANLI-EMIR-ONAYLIYORUM",
                         key="ks_ifade", type="password")
if st.button("KILL-SWITCH'İ KALDIR", icon=":material/lock_open:",
             key="ks_kaldır"):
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
        st.success("Kill-switch kaldırıldı. Yeni işlem için ayrıca otonom "
                   "modu başlatmanız gerekir.", icon=":material/check:")
        st.rerun()
    else:
        st.error("RED: " + str(r.get("reason")) +
                 " — ifade tam olarak CANLI-EMIR-ONAYLIYORUM olmalı.",
                 icon=":material/error:")

# ::DEV — HALT (reject_burst / 429) ayrı bir güvenlik durumudur; kill-switch
# düğmesi onu kaldırmaz. Aynı iki adamlı onayla kaldırma düğmesi eklenir.
_halt_now, _halt_reason = kill_switch.is_halted()
if _halt_now:
    st.warning(f"**HALT AKTİF:** {_halt_reason} — gerçek emirler durdu. "
               "Aşağıdaki düğmeyle kaldırabilirsiniz.", icon=":material/warning:")
if st.button("HALT'I KALDIR", icon=":material/lock_open:", key="halt_kaldır"):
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
        st.success("HALT kaldırıldı. Motor 60 sn içinde yeniden başlayacak.",
                   icon=":material/check:")
        st.rerun()
    else:
        st.error("RED: " + str(r.get("reason")) +
                 " — ifade tam olarak CANLI-EMIR-ONAYLIYORUM olmalı.",
                 icon=":material/error:")

st.caption('"not_armed" hatası Binance TR yerel armanın kapalı olduğunu '
           "gösterir. Aşağıdan açabilirsiniz.")
y1, y2 = st.columns(2)
with y1:
    if st.button("YEREL ARM'I AÇ (Binance TR)", key="tr_arm_ac"):
        binance_tr_bot.set_local_armed(True)
        st.success("Yerel arm açıldı.", icon=":material/check:")
with y2:
    if st.button("YEREL ARM'I KAPAT", key="tr_arm_kapat"):
        binance_tr_bot.set_local_armed(False)
        st.caption("Yerel arm kapatıldı.")
st.caption("Kill-switch kaldırılsa bile varsayılan kapı PAPER-ONLY / **NO-GO** "
           "olarak kalır; gerçek emir için Kullanıcı Kararı sayfasındaki "
           "onay düğmesini kullanın.")

st.caption("Sistem sizin adınıza sürekli gerçek emir yönetmez. Bu sayfa "
           "yalnızca denetim, rapor ve acil çıkış sağlar. **NO-GO** · "
           "CANLI İŞLEM KAPALI.")

"""YÖNETİM MERKEZİ — üst düzey yönetici görünümü (Windows + Android ortak).

Kullanıcı adları, şifre kasası (onaylı açılış), tüm aktivite kayıtları ve
yetki matrisi tek ekranda. Salt okunur; emir/GO/para çekme YOK, NO-GO korunur.
"""
from __future__ import annotations

import streamlit as st

from ui import admin_gozlem as ag
from ui import sifre_kasasi as kasa
from ui import i18n

st.set_page_config(page_title=i18n.m('Yönetim Merkezi'),
                   page_icon=":material/admin_panel_settings:", layout="wide")
st.error(i18n.m('### CANLI İŞLEM KAPALI — yönetim görünümü salt okunur / NO-GO'),
         icon=":material/lock:")

_user = str(st.session_state.get("user") or "")
if not _user or st.session_state.get("guest_read_only"):
    st.warning(i18n.m('Bu sayfayı görmek için kayıtlı kullanıcıyla giriş yapın (misafir erişimi salt okunur değildir).'))
    st.stop()

tabs = st.tabs([i18n.m('Kullanıcılar'), i18n.m('Şifre kasası'), i18n.m('Aktivite'), i18n.m('Yetki matrisi')])

with tabs[0]:
    st.header(i18n.m('Tüm kullanıcılar'), divider="gray")
    d = ag.kullanicilar()
    st.caption(i18n.m('Toplam **{p0}** hesap · kasadaki **{p1}** şifre · algoritma {p2}', p0=len(d['kullanicilar']), p1=d['kasa']['vaultlu_hesap'], p2=d['kullanicilar'][0]['algoritma'] if d['kullanicilar'] else '—'))
    st.dataframe(d["kullanicilar"], use_container_width=True, hide_index=True)

with tabs[1]:
    st.header(i18n.m('Yönetici şifre kasası'), divider="gray")
    durum = kasa.durum()
    st.caption(i18n.m('Anahtar mevcut: **{p0}** · vaultlu hesap: **{p1}/{p2}**', p0=durum['master_var'], p1=durum['vaultlu_hesap'], p2=durum['toplam_hesap']))
    st.info(i18n.m('Eski hesapların şifresi yalnızca tuzlu PBKDF2 hash olarak saklıdır ve **kurtarılamaz**. Yeni kayıt/sıfırlamalar kasaya da yazılır; aşağıda yönetici onayıyla açılabilir. Her açılış denetim kaydına girer.'))
    accounts = [r["kullanici"] for r in ag.kullanicilar()["kullanicilar"]]
    hedef = st.selectbox(i18n.m('Kullanıcı'), accounts, key="yon_kasa_user")
    onay = st.text_input(i18n.m("Onay için 'YONETICI-ONAYI' yazın"), key="yon_kasa_onay")
    if st.button(i18n.m('Şifreyi göster'), type="primary", key="yon_kasa_goster"):
        r = kasa.goster(hedef, onay)
        if r.get("ok"):
            st.success(i18n.m('**{p0}** şifresi: `{p1}`', p0=r['kullanici'], p1=r['sifre']))
            st.caption(r["reason"])
        else:
            st.error(str(r.get("reason")))
    st.caption(i18n.m('Son kasa olayları'))
    st.json(durum["son_olaylar"])

with tabs[2]:
    st.header(i18n.m('Kullanıcı aktivitesi'), divider="gray")
    secilen = st.selectbox(i18n.m('Kullanıcı seçin'),
                           [r["kullanici"] for r in ag.kullanicilar()["kullanicilar"]],
                           key="yon_akt_user")
    a = ag.aktivite(secilen)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric(i18n.m("Emir"), a["emir_sayisi"])
    c2.metric(i18n.m("Cihaz komutu"), a["komut_sayisi"])
    c3.metric(i18n.m("Oturum"), a["oturum_sayisi"])
    c4.metric(i18n.m("Karar"), a["karar_sayisi"])
    st.subheader(i18n.m('Emirler'))
    st.json(a["emirler"])
    st.subheader(i18n.m('Cihaz komutları'))
    st.json(a["cihaz_komutlari"])
    st.subheader(i18n.m('Ayar değişiklikleri'))
    st.json(a["ayar_degisiklikleri"])

with tabs[3]:
    st.header(i18n.m('Yetki matrisi'), divider="gray")
    st.dataframe(ag.yetki_matrisi()["roller"], use_container_width=True,
                 hide_index=True)
    st.caption(i18n.m('Gerçek emir yetkisi yalnızca kullanıcı onayındadır; yönetici görünümü bile otomatik GO vermez · NO-GO.'))

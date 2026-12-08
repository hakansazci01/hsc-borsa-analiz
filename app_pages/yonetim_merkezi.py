"""YÖNETİM MERKEZİ — üst düzey yönetici görünümü (Windows + Android ortak).

Kullanıcı adları, şifre kasası (onaylı açılış), tüm aktivite kayıtları ve
yetki matrisi tek ekranda. Salt okunur; emir/GO/para çekme YOK, NO-GO korunur.
"""
from __future__ import annotations

import streamlit as st

from ui import admin_gozlem as ag
from ui import sifre_kasasi as kasa

st.set_page_config(page_title="Yönetim Merkezi",
                   page_icon=":material/admin_panel_settings:", layout="wide")
st.error("### CANLI İŞLEM KAPALI — yönetim görünümü salt okunur / NO-GO",
         icon=":material/lock:")

_user = str(st.session_state.get("user") or "")
if not _user or st.session_state.get("guest_read_only"):
    st.warning("Bu sayfayı görmek için kayıtlı kullanıcıyla giriş yapın "
               "(misafir erişimi salt okunur değildir).")
    st.stop()

tabs = st.tabs(["Kullanıcılar", "Şifre kasası", "Aktivite", "Yetki matrisi"])

with tabs[0]:
    st.header("Tüm kullanıcılar", divider="gray")
    d = ag.kullanicilar()
    st.caption(f"Toplam **{len(d['kullanicilar'])}** hesap · "
               f"kasadaki **{d['kasa']['vaultlu_hesap']}** şifre · "
               f"algoritma {d['kullanicilar'][0]['algoritma'] if d['kullanicilar'] else '—'}")
    st.dataframe(d["kullanicilar"], use_container_width=True, hide_index=True)

with tabs[1]:
    st.header("Yönetici şifre kasası", divider="gray")
    durum = kasa.durum()
    st.caption(f"Anahtar mevcut: **{durum['master_var']}** · "
               f"vaultlu hesap: **{durum['vaultlu_hesap']}/{durum['toplam_hesap']}**")
    st.info("Eski hesapların şifresi yalnızca tuzlu PBKDF2 hash olarak saklıdır "
            "ve **kurtarılamaz**. Yeni kayıt/sıfırlamalar kasaya da yazılır; "
            "aşağıda yönetici onayıyla açılabilir. Her açılış denetim kaydına girer.")
    accounts = [r["kullanici"] for r in ag.kullanicilar()["kullanicilar"]]
    hedef = st.selectbox("Kullanıcı", accounts, key="yon_kasa_user")
    onay = st.text_input("Onay için 'YONETICI-ONAYI' yazın", key="yon_kasa_onay")
    if st.button("Şifreyi göster", type="primary", key="yon_kasa_goster"):
        r = kasa.goster(hedef, onay)
        if r.get("ok"):
            st.success(f"**{r['kullanici']}** şifresi: `{r['sifre']}`")
            st.caption(r["reason"])
        else:
            st.error(str(r.get("reason")))
    st.caption("Son kasa olayları")
    st.json(durum["son_olaylar"])

with tabs[2]:
    st.header("Kullanıcı aktivitesi", divider="gray")
    secilen = st.selectbox("Kullanıcı seçin",
                           [r["kullanici"] for r in ag.kullanicilar()["kullanicilar"]],
                           key="yon_akt_user")
    a = ag.aktivite(secilen)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Emir", a["emir_sayisi"])
    c2.metric("Cihaz komutu", a["komut_sayisi"])
    c3.metric("Oturum", a["oturum_sayisi"])
    c4.metric("Karar", a["karar_sayisi"])
    st.subheader("Emirler")
    st.json(a["emirler"])
    st.subheader("Cihaz komutları")
    st.json(a["cihaz_komutlari"])
    st.subheader("Ayar değişiklikleri")
    st.json(a["ayar_degisiklikleri"])

with tabs[3]:
    st.header("Yetki matrisi", divider="gray")
    st.dataframe(ag.yetki_matrisi()["roller"], use_container_width=True,
                 hide_index=True)
    st.caption("Gerçek emir yetkisi yalnızca kullanıcı onayındadır; "
               "yönetici görünümü bile otomatik GO vermez · NO-GO.")

"""KİMLİK VE ERİŞİM — Windows + Android ortak hesap/şifre görünümü.

Şifreler tuzlu PBKDF2 hash olarak saklanır; düz metin yoktur ve
kurtarılamaz. Bu sayfa kullanıcı adlarını, şifre durumunu, mobil yetkileri
ve dışarıdan erişim adımlarını gösterir. Emir/GO vermez, NO-GO korunur.
"""
from __future__ import annotations

import streamlit as st

from ui import kimlik_yonetimi as ky
from ui import i18n

st.set_page_config(page_title=i18n.m('Kimlik ve Erişim'),
                   page_icon=":material/key:", layout="wide")
st.error(i18n.m('### CANLI İŞLEM KAPALI — kimlik görünümü salt okunur / NO-GO'),
         icon=":material/lock:")
# Ana anahtar OneDrive içindeyse uyar (taşıma YAPILMAZ — Hakan'ın kararı).
from ui import dosya_izni as _izni  # noqa: E402

_od_uyari = _izni.onedrive_uyarisi()
if _od_uyari:
    st.warning(_od_uyari, icon=":material/key:")

st.header(i18n.m('Kullanıcı adları ve şifre durumu'), divider="gray")
hes = ky.hesaplar()
st.caption(i18n.m('Şifre algoritması: **{p0}** · kayıtlı hesap: **{p1}**', p0=hes['algoritma'], p1=hes['hesap_sayisi']))
st.info(i18n.m("Şifreler **asla düz metin saklanmaz**; tuzlu PBKDF2 hash'i geri çözülemez. Bu yüzden mevcut şifrenizi 'görmek' mümkün değil — güvenlik gereği. Aşağıdan **yeni şifre belirleyebilirsiniz**."))
if hes["hesaplar"]:
    st.dataframe(hes["hesaplar"], use_container_width=True, hide_index=True)
else:
    st.caption(i18n.m('Kayıtlı kullanıcı yok.'))

with st.expander(i18n.m('Şifre sıfırla (kullanıcı onayı gerekir)')):
    hedef = st.selectbox(i18n.m('Kullanıcı'), [r["kullanici"] for r in hes["hesaplar"]])
    yeni = st.text_input(i18n.m('Yeni şifre (en az 10 karakter)'), type="password",
                         key="ky_yeni_sifre")
    onay = st.text_input(i18n.m("Onay için 'SIFIRLA' yazın"), key="ky_onay")
    if st.button(i18n.m('Şifreyi sıfırla'), type="primary", key="ky_sifirla"):
        if str(onay).strip().upper() != "SIFIRLA":
            st.error(i18n.m('Onay metni hatalı — işlem yapılmadı.'))
        else:
            r = ky.sifre_sifirla(hedef, yeni)
            st.success(r["reason"]) if r.get("ok") else st.error(str(r.get("reason")))

st.header(i18n.m('Mobil yetkiler'), divider="gray")
m = ky.mobil_yetkiler()
st.write(i18n.m("Telefondan PC'ye gönderilebilecek komutlar:"))
for row in m["izinli"]:
    st.markdown(i18n.m('- **{p0}** (`{p1}`)', p0=row['aciklama'], p1=row['komut']))
st.caption(m["not"])
st.json({"gerçek_emir_yetkisi": m["emir_yetkisi"],
         "para_cekme": m["para_cekme"],
         "otomatik_go": m["gercek_emir_baslatma"],
         "verdict": "NO-GO"})

st.header(i18n.m('Dışarıdan erişim (ev dışı)'), divider="gray")
d = ky.dis_erisim_rehberi()
st.caption(i18n.m('Şu anki LAN IP: **{p0}** · APK: `{p1}`', p0=d['lan_ip'], p1=d['apk_link']))
for i, adim in enumerate(d["adimlar"], 1):
    st.markdown(i18n.m('{p0}. {p1}', p0=i, p1=adim))
st.warning(d["uyari"])
st.caption(i18n.m('Bu ayarlar kullanıcı tarafından router/DDNS üzerinde yapılır; uygulama tarafında host alanına hostname yazmak yeterlidir. Gerçek emir yetkisi otomatik açılmaz · NO-GO.'))

# P0-74 — 2FA/TOTP yönetimi (varsayılan KAPALI; sır dosyada şifreli).
from ui import totp_2fa as _t2  # noqa: E402

st.header(i18n.m('İki adımlı doğrulama (2FA)'), divider="gray")
_oturum_kullanici = st.session_state.get("user")
if not _oturum_kullanici:
    st.caption(i18n.m('2FA yönetimi için giriş yapın.'))
else:
    _d = _t2.durum(_oturum_kullanici)
    if _d["aktif"]:
        st.success(i18n.m('2FA AÇIK · kalan kurtarma kodu: {p0}',
                          p0=_d["kurtarma_kalan"]))
        _kapat_kod = st.text_input(i18n.m('Mevcut 2FA veya kurtarma kodu'),
                                  key="t2_kapat_kod", type="password")
        if st.button(i18n.m('2FA kapat'), key="t2_kapat"):
            _r = _t2.kapat(_oturum_kullanici, _kapat_kod)
            if _r.get("ok"):
                st.success(i18n.m('2FA kapatıldı.'))
                st.rerun()
            else:
                st.error(i18n.m('Kod geçersiz.'))
    else:
        st.caption(i18n.m('2FA kapalı. Authenticator ile açabilirsiniz.'))
        if st.button(i18n.m('2FA kur'), key="t2_baslat"):
            st.session_state["t2_kurulum"] = _t2.baslat(_oturum_kullanici)
        _kur = st.session_state.get("t2_kurulum")
        if isinstance(_kur, dict) and _kur.get("ok"):
            st.markdown(i18n.m(
                'Authenticator uygulamasına bu anahtarı girin (veya URI):'))
            st.code(str(_kur.get("sir")), language=None)
            st.text_input("URI", value=str(_kur.get("uri")), disabled=True,
                          key="t2_uri")
            _etkin_kod = st.text_input(i18n.m('Authenticator kodu (6 hane)'),
                                       key="t2_etkin_kod")
            if st.button(i18n.m('Doğrula ve etkinleştir'), key="t2_etkinlestir"):
                _r = _t2.etkinlestir(_oturum_kullanici, _etkin_kod)
                if _r.get("ok"):
                    st.session_state["t2_kurtarma"] = _r.get("kurtarma") or []
                    st.session_state.pop("t2_kurulum", None)
                    st.success(i18n.m('2FA etkinleştirildi.'))
                else:
                    st.error(i18n.m('Kod geçersiz.'))
    _kurtarma = st.session_state.get("t2_kurtarma")
    if _kurtarma:
        st.warning(i18n.m(
            'Kurtarma kodları BİR KEZ gösterilir; güvenli yere yazın:'))
        st.code("\n".join(str(x) for x in _kurtarma), language=None)
        if st.button(i18n.m('Kodları gördüm, gizle'), key="t2_kurtarma_gizle"):
            st.session_state.pop("t2_kurtarma", None)
            st.rerun()

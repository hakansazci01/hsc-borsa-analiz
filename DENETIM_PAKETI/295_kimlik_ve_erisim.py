"""KİMLİK VE ERİŞİM — Windows + Android ortak hesap/şifre görünümü.

Şifreler tuzlu PBKDF2 hash olarak saklanır; düz metin yoktur ve
kurtarılamaz. Bu sayfa kullanıcı adlarını, şifre durumunu, mobil yetkileri
ve dışarıdan erişim adımlarını gösterir. Emir/GO vermez, NO-GO korunur.
"""
from __future__ import annotations

import streamlit as st

from ui import kimlik_yonetimi as ky

st.set_page_config(page_title="Kimlik ve Erişim",
                   page_icon=":material/key:", layout="wide")
st.error("### CANLI İŞLEM KAPALI — kimlik görünümü salt okunur / NO-GO",
         icon=":material/lock:")

st.header("Kullanıcı adları ve şifre durumu", divider="gray")
hes = ky.hesaplar()
st.caption(f"Şifre algoritması: **{hes['algoritma']}** · "
           f"kayıtlı hesap: **{hes['hesap_sayisi']}**")
st.info("Şifreler **asla düz metin saklanmaz**; tuzlu PBKDF2 hash'i geri "
        "çözülemez. Bu yüzden mevcut şifrenizi 'görmek' mümkün değil — "
        "güvenlik gereği. Aşağıdan **yeni şifre belirleyebilirsiniz**.")
if hes["hesaplar"]:
    st.dataframe(hes["hesaplar"], use_container_width=True, hide_index=True)
else:
    st.caption("Kayıtlı kullanıcı yok.")

with st.expander("Şifre sıfırla (kullanıcı onayı gerekir)"):
    hedef = st.selectbox("Kullanıcı", [r["kullanici"] for r in hes["hesaplar"]])
    yeni = st.text_input("Yeni şifre (en az 10 karakter)", type="password",
                         key="ky_yeni_sifre")
    onay = st.text_input("Onay için 'SIFIRLA' yazın", key="ky_onay")
    if st.button("Şifreyi sıfırla", type="primary", key="ky_sifirla"):
        if str(onay).strip().upper() != "SIFIRLA":
            st.error("Onay metni hatalı — işlem yapılmadı.")
        else:
            r = ky.sifre_sifirla(hedef, yeni)
            st.success(r["reason"]) if r.get("ok") else st.error(str(r.get("reason")))

st.header("Mobil yetkiler", divider="gray")
m = ky.mobil_yetkiler()
st.write("Telefondan PC'ye gönderilebilecek komutlar:")
for row in m["izinli"]:
    st.markdown(f"- **{row['aciklama']}** (`{row['komut']}`)")
st.caption(m["not"])
st.json({"gerçek_emir_yetkisi": m["emir_yetkisi"],
         "para_cekme": m["para_cekme"],
         "otomatik_go": m["gercek_emir_baslatma"],
         "verdict": "NO-GO"})

st.header("Dışarıdan erişim (ev dışı)", divider="gray")
d = ky.dis_erisim_rehberi()
st.caption(f"Şu anki LAN IP: **{d['lan_ip']}** · "
           f"APK: `{d['apk_link']}`")
for i, adim in enumerate(d["adimlar"], 1):
    st.markdown(f"{i}. {adim}")
st.warning(d["uyari"])
st.caption("Bu ayarlar kullanıcı tarafından router/DDNS üzerinde yapılır; "
           "uygulama tarafında host alanına hostname yazmak yeterlidir. "
           "Gerçek emir yetkisi otomatik açılmaz · NO-GO.")

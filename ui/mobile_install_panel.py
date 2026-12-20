"""ANA GİRİŞ — telefon kurulum sihirbazı (Meta ::DEV75).

Kullanıcıya ham URL / kodlanmış SMS metni gösterilmez: numaralı adımlar,
okunabilir Türkçe SMS metni, SMS uygulamasına devir, kopyalanabilir bağlantı,
QR ve tek kullanımlık durum rozeti. Gerçek emir YOK, NO-GO korunur.
"""
from __future__ import annotations

from urllib.parse import parse_qs, urlparse

import streamlit as st
from ui import i18n  # i18n kapsama

SMS_STEPS = (
    "1) Aşağıdaki SMS metnini telefonunuza gönderin (veya 'SMS uygulamasında aç')",
    "2) Telefonda bağlantıyı açın ve APK'yı indirin",
    "3) Android 'Bilinmeyen kaynaklardan yükleme' onayını verin",
    "4) Uygulamayı açıp ilk açılışta PC IP adresini girin",
)


def sms_text(sms_uri: str) -> str:
    """sms:<numara>?body=... içindeki Türkçe mesajı okunur hale getirir."""
    try:
        query = parse_qs(urlparse(sms_uri).query)
        return (query.get("body") or [""])[0]
    except (ValueError, TypeError):
        return ""


def phone_of(sms_uri: str) -> str:
    """Yalnızca geçerli `sms:` URI'sinden telefon numarası döndürür."""
    try:
        parsed = urlparse(str(sms_uri or ""))
        if parsed.scheme != "sms" or not parsed.path:
            return ""
        return parsed.path
    except (ValueError, TypeError):
        return ""


def render(prefix: str = "entry") -> None:
    from ui import action_feedback as af
    from ui import clipboard as clip
    from ui import install_bridge as ib
    from ui import qr_display as qr

    with st.container(border=True):
        if st.session_state.pop(f"{prefix}_reset_notice", False):
            af.render("install.reset", True)
        # ::DEV — SÜRESİZ doğrudan bağlantı (öncelikli). Token/TTL/SMS gerekmez,
        # etkileşim yok: bağlantıyı açınca APK doğrudan iner.
        dogrudan = ib.permanent_link()
        if dogrudan.get("ok"):
            st.header(i18n.m("APK indir · sınırsız bağlantı"), divider="gray")
            st.caption(i18n.m("Bu bağlantının süresi yok, tek kullanımlık değil. "
                       "Telefonda açınca APK doğrudan iner — SMS, kod veya "
                       "buton gerekmez. **PAPER-ONLY · NO-GO.**"))
            st.code(dogrudan["url"], language=None)
            dcol, qcol = st.columns([3, 1])
            with dcol:
                if st.button(i18n.m("Süresiz bağlantıyı kopyala"),
                             key=f"{prefix}_direct_copy",
                             use_container_width=True):
                    st.session_state[f"{prefix}_direct_copied"] = clip.copy_text(
                        dogrudan["url"])
                if st.session_state.get(f"{prefix}_direct_copied") is True:
                    st.caption(i18n.m("✅ Kopyalandı."))
            with qcol:
                img = qr.qr_for_link(dogrudan["url"])
                if img:
                    st.image(img, width=120)
            st.caption(f"Dosya: {dogrudan['filename']} · "
                       f"{dogrudan['size'] / 1048576:.1f} MB · "
                       f"SHA256 {str(dogrudan['sha256'])[:12]}…")
            st.markdown("---")

        st.header(i18n.m("Telefona kurulum · 4 adımda"), divider="gray")  # ::DEV101 h2
        st.caption(
            i18n.m("PC IP'sini siz girmezsiniz — bilgisayar kendi adresini belirtir. "
            "SMS API anahtarı ve kamera izni YOK. "
            "**PAPER-ONLY — gerçek emir gönderilmez, NO-GO korunur.**")
        )

        mode = st.radio(
            i18n.m("Ne yapmak istiyorsunuz?"),
            [i18n.m("Telefona uygulamayı kur"), i18n.m("Telefonu PC'den yönet (izinli komutlar)")],
            key=f"{prefix}_install_mode", horizontal=True,
        )
        install = str(mode).startswith("Telefona")
        phone = st.text_input(
            i18n.m("Android cep telefonu (ülke koduyla)"), value="+90 ",
            key=f"{prefix}_install_phone",
            help=i18n.m("Yalnızca kurulum bağlantısını göndermek için kullanılır; "
                 "hiçbir yere kaydedilmez."),
        )

        key = f"{prefix}_install_result"
        if st.button(i18n.m("Bağlantıyı hazırla"), key=f"{prefix}_install_create",
                     type="primary"):
            code = "mobile" if install else "windows"
            r = ib.issue(code, phone, 600)
            st.session_state[key] = r

        r = st.session_state.get(key)
        if r and r.get("ok"):
            # ::DEV80 — kullanıcı "ne oldu / nasıl / ne bekleniyor / sonuç" görür.
            af.render("install.link", r.get("ok") is True,
                      "Tek kullanımlık bağlantı hazır; 10 dakika geçerli.")
            text = sms_text(r["sms_uri"])
            st.info(f"**Gönderilecek SMS** ({phone_of(r['sms_uri'])}):\n\n{text}")

            link_col, action_col = st.columns([3, 1])
            with link_col:
                st.caption(i18n.m("Bağlantıyı telefonda açınca **'APK'yı indir'** "
                           "düğmesine basın (elle kopyalamak için kutudaki "
                           "simgeyi de kullanabilirsiniz):"))
                st.code(r["url"], language=None)
            with action_col:
                # ::DEV76 — gerçek kopyala düğmesi (kutudaki ikona güvenilmez).
                if st.button(i18n.m("Bağlantıyı kopyala"),
                             key=f"{prefix}_install_copy",
                             use_container_width=True):
                    st.session_state[f"{prefix}_copied"] = clip.copy_text(r["url"])
                copied = st.session_state.get(f"{prefix}_copied")
                if copied is True:
                    st.caption(i18n.m("✅ Bağlantı kopyalandı — SMS'e yapıştırabilirsiniz."))
                elif copied is False:
                    st.caption(i18n.m("Kopyalanamadı — bağlantıyı kutudan seçip kopyalayın."))
                if copied is not None:
                    af.render("install.copy", copied is True)
                if st.link_button(i18n.m("SMS uygulamasında aç"), r["sms_uri"],
                                  use_container_width=True):
                    st.session_state[f"{prefix}_sms_opened"] = True
                if st.session_state.get(f"{prefix}_sms_opened"):
                    af.render("install.sms", True)

            with st.expander(i18n.m("QR ile tarama (kamera izni gerekmez)")):
                img = qr.qr_for_link(r["url"])
                if img:
                    st.image(img, width=180)
                    st.caption(i18n.m("Telefonun kendi kamera uygulamasıyla tarayın; "
                               "uygulamamız kamera izni istemez."))
                else:
                    st.caption(i18n.m("QR üretilemedi — bağlantıyı kopyalayabilirsiniz."))

            st.markdown(i18n.m("**Sıradaki adımlar**"))
            for i, step in enumerate(SMS_STEPS):
                st.checkbox(step, key=f"{prefix}_step_{i}",
                            help=i18n.m("Yalnızca takip işareti; durumu değiştirmez."))
            st.caption(i18n.m("Kurulumdan sonra Windows'ta KÂR MERKEZİ → "
                       "Telefon kurulumu sayfasından cihazı doğrulayın. "
                       "Tüm kanıtlar salt okunur, emir YOK."))

        elif r and not r.get("ok"):
            st.error(f"Bağlantı hazırlanamadı: {r.get('reason')} · NO-GO")

        state = ib.status(5)
        counts = state["counts"]
        st.caption(
            f"Durum: {counts['geçerli']} geçerli · {counts['kullanıldı']} "
            f"kullanıldı · {counts['süresi doldu']} süresi doldu · NO-GO"
        )
        if st.button(i18n.m("Yeni bağlantı oluştur"), key=f"{prefix}_install_reset"):
            st.session_state.pop(key, None)
            st.session_state.pop(f"{prefix}_copied", None)
            st.session_state.pop(f"{prefix}_sms_opened", None)
            st.session_state[f"{prefix}_reset_notice"] = True
            for i in range(len(SMS_STEPS)):
                st.session_state.pop(f"{prefix}_step_{i}", None)
            st.rerun()

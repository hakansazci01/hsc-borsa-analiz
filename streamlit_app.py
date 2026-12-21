"""
HSC Borsa Analiz — akıllı hisse sinyal paneli.

Çalıştırmak için:  streamlit run streamlit_app.py
"""

from __future__ import annotations
from ui import i18n  # i18n kapsama

from urllib.parse import urlparse

import streamlit as st


def _mobile_request() -> bool:
    """::DEV95 — WebView/telefon oturumu (cookie veya URL üzerinden)."""
    try:
        value = str(st.query_params.get("device", "") or
                    st.context.cookies.get("hsc_device", "") or "").strip().lower()
        return value == "mobil"
    except Exception:
        return False


_MOBILE = _mobile_request()

st.set_page_config(
    page_title=i18n.m("HSC Borsa Analiz"),
    page_icon=":material/show_chart:",
    layout="centered" if _MOBILE else "wide",
    initial_sidebar_state="collapsed" if _MOBILE else "expanded",
)

from ui import auth  # noqa: E402
from ui import totp_2fa as _t2fa  # noqa: E402 ::P0-74 iki adımlı doğrulama
from ui import admin_panel as _admin  # noqa: E402 ::DEV88 yönetici paneli
from ui import legal_consent as _legal  # noqa: E402 ::F3 yasal onay kaydi
from ui import mobile_layout as _mlayout  # noqa: E402 ::DEV95 mobil düzen
from ui import session_persistence as _session  # noqa: E402 ::DEV84 F5 oturumu
from ui import disclosure, guide_ui, motion, tr_ui, visual  # noqa: E402
from ui import rtl as _rtl  # noqa: E402 ::F5 sagdan-sola yerlesim
from ui.windows_safety import render as _safety  # noqa: E402 ::DEV72 ana giriş şeridi
from ui import mobile_install_panel  # noqa: E402 ::DEV72 ana giriş
from ui.core import load_settings  # noqa: E402
from ui.market_ticker import render_sidebar_ticker  # noqa: E402
from ui.password_tools import generate_password, strength  # noqa: E402
from ui.style import inject_modern_style  # noqa: E402

# F5: Arapça seçiliyse panel sağdan-sola yerleşir (diğer diller değişmez).
_rtl.uygula()

# PWA: Android/iOS ana ekrana eklenebilir (manifest + service worker)
# L8 — app `static` served at `/app/static`; JS `unsafe_allow_javascript`.
st.html(
    '<link rel="manifest" href="/app/static/manifest.json">'
    '<meta name="theme-color" content="#22C55E">'
    '<script>if("serviceWorker" in navigator){'
    'navigator.serviceWorker.register("/app/static/sw.js")'
    '.catch((err)=>{console.error("sw register failed", err);});}</script>',
    unsafe_allow_javascript=True,
)

if _MOBILE:
    # ::DEV96 — menü Streamlit düğmesiyle açılır (ham JS çalışmıyordu).
    _menu_col, _ = st.columns([1, 5])
    with _menu_col:
        if st.button("☰" if not st.session_state.get("mobile_menu_open") else "✕",
                     key="mobile_menu_toggle", help=i18n.m("Menüyü aç / kapat"),
                     use_container_width=True):
            st.session_state.mobile_menu_open = not st.session_state.get(
                "mobile_menu_open", False)
            st.rerun()
    # ::DEV100 — yazı boyutu ve kontrast (Baymard 2026 erişilebilirlik)
    _scale = float(st.session_state.get("mobile_scale", 1.0))
    _contrast = bool(st.session_state.get("mobile_contrast", False))
    _a_col, _b_col, _c_col, _ = st.columns([1, 1, 2, 4])
    with _a_col:
        if st.button("A-", key="mobile_font_down", help=i18n.m("Yazıyı küçült")):
            st.session_state.mobile_scale = max(
                _mlayout.TEXT_SCALES[0],
                _mlayout.TEXT_SCALES[max(0, _mlayout.TEXT_SCALES.index(
                    min(_mlayout.TEXT_SCALES, key=lambda x: abs(x - _scale))) - 1)])
            st.rerun()
    with _b_col:
        if st.button("A+", key="mobile_font_up", help=i18n.m("Yazıyı büyüt")):
            _idx = _mlayout.TEXT_SCALES.index(
                min(_mlayout.TEXT_SCALES, key=lambda x: abs(x - _scale)))
            st.session_state.mobile_scale = _mlayout.TEXT_SCALES[
                min(len(_mlayout.TEXT_SCALES) - 1, _idx + 1)]
            st.rerun()
    with _c_col:
        if st.button(i18n.m("Kontrast: AÇIK") if _contrast else i18n.m("Kontrast: KAPALI"),
                     key="mobile_contrast_toggle", use_container_width=True):
            st.session_state.mobile_contrast = not _contrast
            st.rerun()
    if st.query_params.get("device") != "mobil":
        st.query_params["device"] = "mobil"  # sayfa gezinmesinde korunur

if not _MOBILE:
    # L1 — `_MOBILE` cihaz flag'i false olsa bile dar viewport'ta navigasyon
    # kurtarma. Hamburger her zaman render edilir; wide viewport CSS ile gizlenir.
    _menu_col, _ = st.columns([1, 5])
    with _menu_col:
        if st.button("☰" if not st.session_state.get("mobile_menu_open") else "✕",
                     key="mobile_menu_toggle_narrow", help=i18n.m("Menüyü aç / kapat"),
                     use_container_width=True):
            st.session_state.mobile_menu_open = not st.session_state.get(
                "mobile_menu_open", False)
            st.rerun()

# ::DEV101 — mobil stilleri görünüm boyutuna göre uygula (media query karar verir).
_mlayout.inject(bool(st.session_state.get("mobile_menu_open")),
                float(st.session_state.get("mobile_scale", 1.0)),
                bool(st.session_state.get("mobile_contrast", False)))
inject_modern_style()


def _is_main_page() -> bool:
    """::DEV85 — ana betik TÜM sayfalarda çalışır; gerçek ana sayfayı ayırır."""
    try:
        path = urlparse(str(st.context.url)).path.rstrip("/")
        return path in ("", "/")
    except Exception:
        return True  # bilinmiyorsa ana sayfa varsayılır (fail-open: görünürlük)


if _is_main_page():
    _safety()  # ::DEV72 — yalnızca ANA SAYFADA PAPER-ONLY / GERÇEK EMİR YOK / NO-GO
motion.inject_motion_tokens()  # hareket token'ları + reduced-motion koruması
visual.inject_visual_css()  # kart, rozet ve animasyon stilleri (hv- öneki)
tr_ui.install()  # Streamlit'in İngilizce menü/toolbar etiketlerini Türkçe yapar


if "user" not in st.session_state:
    st.session_state.user = None
if "settings_owner" not in st.session_state:
    st.session_state.settings_owner = None
if "bot_batch" not in st.session_state:
    st.session_state.bot_batch = []
    st.session_state.pending_symbols = []
if "pending_symbols" not in st.session_state:
    st.session_state.pending_symbols = []

# ::DEV84 — F5 / yenilemede oturum sıfırlanmasın; kullanıcı bulunduğu sayfada kalsın.
if not st.session_state.get("user"):
    _session.restore()

# ::DEV93 — Android WebView'den gelen imzalı oturum anahtarı ile giriş.
if not st.session_state.get("user"):
    # ::DEV94 — anahtar URL'de DEĞİL, HttpOnly benzeri yerel çerezde taşınır.
    try:
        _tok = str(st.context.cookies.get("hsc_token") or "")
    except Exception:
        _tok = ""
    if _tok:
        from ui import mobile_session as _ms

        _mobile_user = _ms.verify_token(_tok)
        if _mobile_user:
            st.session_state.user = _mobile_user
            st.session_state.hsc_token = _tok
            st.session_state.guest_read_only = False


def _logout() -> None:
    try:
        from ui import mobile_session as _ms

        _ms.revoke(str(st.session_state.get("hsc_token") or ""))
    except Exception:
        pass
    _session.clear()
    st.session_state.user = None
    st.session_state.guest_read_only = False
    st.session_state.settings_owner = None
    st.session_state.pop("settings", None)
    st.session_state.pop("bot_messages", None)
    st.session_state.pop("bot_last", None)
    st.session_state.pop("live_decisions", None)
    st.session_state.pop("hsc_token", None)


def _render_auth() -> None:
    brand_col, form_col = st.columns([1.05, 1.25], gap="large")
    with brand_col:
        visual.brand_panel()

    with form_col:
        st.title(i18n.m("HSC borsa analiz"), icon=":material/show_chart:")
        st.caption(
            i18n.m("Kişisel ayarlarınız, kurgusal portföyünüz ve karar geçmişiniz kullanıcı adınıza saklanır. "
            "Şifreler tuzlu PBKDF2 ile hash'lenir; düz metin tutulmaz.")
        )
        guide_ui.inject_guide_css()
        guide_ui.tip(
            "Kullanıcı bilgilerini nereye, nasıl girmeli?",
            [
                "**İlk kez kullanıyorsunuz:** Kayıt ol sekmesinde kullanıcı adı (3-32 karakter) ve şifre (en az 10 karakter) belirleyin.",
                "**Şifre zorlanıyorsa:** Güçlü şifre öner düğmesi sizin için güvenli bir şifre üretir.",
                "**Daha önce kayıt olduysanız:** Giriş yap sekmesinden aynı kullanıcı adı ve şifreyi yazın.",
                "**API anahtarı gerekmez:** ntfy/Telegram/e-posta opsiyoneldir; Ayarlar sayfasından sonra ekleyebilirsiniz.",
            ],
            key="auth_userinfo",
            label="Bilgileri nereye gireceğim?",
        )
        login_tab, register_tab = st.tabs([i18n.m("Giriş yap"), i18n.m("Kayıt ol")])

        with login_tab:
            with st.form("login_form", border=False):
                username = st.text_input(i18n.m("Kullanıcı adı"), key="login_user")
                password = st.text_input(i18n.m("Şifre"), type="password", key="login_pass")
                # P0-74: 2FA kapalıysa bu alan yok sayılır (eski giriş aynen).
                iki_kod = st.text_input(
                    i18n.m("2FA kodu (2FA açıksa)"), key="login_2fa",
                    help=i18n.m("Authenticator uygulamasındaki 6 haneli kod veya kurtarma kodu."))
                if st.form_submit_button(i18n.m("Giriş yap"), type="primary", width="stretch"):
                    try:
                        ad = auth.login(username, password)
                        iki = _t2fa.dogrula(ad, iki_kod)
                        if not iki["ok"]:
                            if iki.get("reason") == "cok_fazla_deneme":
                                st.error(
                                    "2FA çok fazla yanlış deneme — "
                                    f"{int(iki.get('kalan_sn') or 0)} sn sonra "
                                    "tekrar deneyin. Giriş yapılmadı.",
                                    icon=":material/error:")
                            else:
                                st.error(
                                    i18n.m("2FA kodu geçersiz veya süresi dolmuş — "
                                    "giriş yapılmadı."),
                                    icon=":material/error:")
                        else:
                            st.session_state.user = ad
                            st.session_state.guest_read_only = False
                            _session.persist(st.session_state.user)
                            st.rerun()
                    except ValueError as exc:
                        st.error(str(exc), icon=":material/error:")

        with register_tab:
            if st.button(
                i18n.m("Güçlü şifre öner"), icon=":material/key:", key="suggest_password",
                help=i18n.m("Kriptografik güvenli, rastgele bir şifre üretir."),
            ):
                st.session_state.reg_pass = generate_password(16)
                st.toast(i18n.m("Güçlü bir şifre önerildi. Şifre alanına yazıldı."), icon=":material/check:")

            with st.form("register_form", border=False):
                new_user = st.text_input(i18n.m("Kullanıcı adı (3-32 karakter)"), key="reg_user")
                new_pass = st.text_input(i18n.m("Şifre (en az 10 karakter)"), type="password", key="reg_pass")
                pw = strength(st.session_state.get("reg_pass", ""))
                st.progress(
                    pw["score"] / 4,
                    text=f"Şifre gücü: **{pw['label']}**",
                )
                st.caption(
                    i18n.m("Kontrol: ") + " · ".join(
                        f"{'✓' if ok else '✗'} {name}" for name, ok in pw["checks"].items()
                    )
                )
                with st.expander(i18n.m("Kullanım koşulları · Gizlilik · Risk uyarısı")):
                    st.markdown(
                        i18n.m("**Özet:** Bu uygulama analiz ve karar-destek aracıdır; "
                        "**yatırım tavsiyesi değildir**. Kripto varlıklar yüksek "
                        "oynaklık taşır ve sermayenin tamamı kaybedilebilir. "
                        "Gerçek emir yetkisi varsayılan olarak **kapalıdır (NO-GO)**. "
                        "Verileriniz üçüncü taraflarla paylaşılmaz; API anahtarları "
                        "yalnızca yerel şifreli kasada tutulur. 18 yaşından küçükler "
                        "için değildir. Bulunduğunuz ülkenin vergi ve düzenlemelerine "
                        "uymak sizin sorumluluğunuzdadır.")
                    )
                    st.caption(f"Tam metin: {_legal.DOKUMAN} (TR/EN)")
                onay = st.checkbox(
                    i18n.m("Kullanım koşullarını, gizlilik politikasını ve risk uyarısını "
                    "okudum ve kabul ediyorum."), key="reg_legal")
                if st.form_submit_button(i18n.m("Hesap oluştur"), width="stretch"):
                    if not onay:
                        st.error(
                            i18n.m("Devam etmek için yasal metinleri kabul etmelisiniz."),
                            icon=":material/gavel:")
                    else:
                        try:
                            auth.register(new_user, new_pass)
                            _legal.kabul_et(new_user)
                            st.success(i18n.m("Hesap oluşturuldu. Giriş yapabilirsiniz."), icon=":material/check:")
                        except ValueError as exc:
                            st.error(str(exc), icon=":material/error:")

        # Meta 17. parti — misafir girişi: salt okunur, yazma/emir YOK.
        if st.button(i18n.m("Misafir olarak devam"), key="guest_login",
                     icon=":material/visibility:", width="stretch"):
            from ui import meta_tasks_batch17 as mb17
            guest = mb17.guest_access()
            if guest["ok"] and guest["read_only"]:
                st.session_state.user = "misafir"
                st.session_state.guest_read_only = True
                _session.persist("misafir", guest=True)
                st.rerun()

        st.caption(
            i18n.m("Yerel tek kullanıcı oturumudur. İnternet üzerinden yayınlama için "
            "Streamlit `st.login()` + OIDC kullanılmalıdır.")
        )
        visual.login_feature_panel()

    visual.auth_footer()
    # ::DEV72 — ana girişte mobil kurulum (giriş yapmadan kullanılabilir)
    mobile_install_panel.render("entry")


if not st.session_state.user:
    _render_auth()
    st.stop()

user = st.session_state.user
_admin.ensure_admin()  # ::DEV88 — ilk yerel hesap yönetici olur
# F3 — yasal onay: kayıtlı değilse bir kez istenir ve kalıcı kaydedilir.
if _legal.gerekli(user):
    with st.container(border=True):
        st.warning(
            i18n.m("Yasal onay gerekli: devam ederken kullanım koşulları, gizlilik "
            "politikası ve risk uyarısı onayı kaydedilir."),
            icon=":material/gavel:")
        with st.expander(i18n.m("Kullanım koşulları · Gizlilik · Risk uyarısı")):
            st.markdown(
                i18n.m("**Özet:** Analiz/karar-destek aracıdır, **yatırım tavsiyesi "
                "değildir**. Kripto varlıklar oynaktır; tüm sermaye kaybedilebilir. "
                "Gerçek emir yetkisi varsayılan olarak **kapalıdır (NO-GO)**. "
                "Veriler üçüncü taraflarla paylaşılmaz; API anahtarları yerel "
                "şifreli kasada tutulur. 18+ · ülke vergi/düzenleme sorumluluğu "
                "kullanıcıdadır.")
            )
            st.caption(f"Tam metin: {_legal.DOKUMAN} (TR/EN)")
        _onay = st.checkbox(i18n.m("Okudum ve kabul ediyorum"),
                            key=f"legal_onay_{user}")
        if st.button(i18n.m("Onayla ve kaydet"), key="legal_kaydet",
                     type="primary", disabled=not _onay):
            _legal.kabul_et(user)
            st.rerun()
disclosure.render_once(user)
if st.session_state.settings_owner != user or "settings" not in st.session_state:
    st.session_state.settings = load_settings(auth.settings_path(user))
    st.session_state.settings_owner = user
    symbols = st.session_state.settings.get("symbols", [])
    st.session_state.selected_symbol = symbols[0] if symbols else "THYAO"
    st.session_state.live_decisions = []
    st.session_state.bot_messages = []
    st.session_state.bot_last = None
    st.session_state.bot_batch = []
    st.session_state.pending_symbols = []

if "selected_symbol" not in st.session_state:
    st.session_state.selected_symbol = (
        st.session_state.settings.get("symbols", ["THYAO"])[0]
    )

from ui.market_session import status as session_status  # noqa: E402
from ui.pnl_tracker import record_mark  # noqa: E402
from ui.scheduler import auto_check_fragment  # noqa: E402


@st.fragment(run_every="60s")
def _global_scheduler_fragment() -> None:
    """Tüm sayfalarda çalışır: zamanlı tarama, seans hazırlığı, açılış güncellemesi."""
    auto_check_fragment(st.session_state.user, st.session_state.settings)
    # ::DEV105/106 — fiyat alarmları TÜM sayfalarda 60 sn'de bir değerlendirilir.
    # DEV106: yalnızca seçili sembol değil, bekleyen alarmı olan TÜM semboller;
    # WS fiyatının hangi sembole ait olduğu belirsiz olduğu için sembol başına
    # REST fiyatı + toplam zaman bütçesi (backpressure) kullanılır.
    try:
        from ui import alert_feed, audit_log
        from ui import mirror_sequence as _ms
        from ui import alert_text as _at, session_mirror as _sm
        from ui import watch_alerts as _wa

        _prices = alert_feed.price_map(st.session_state.user)
        if _prices:
            _fired = _wa.evaluate(st.session_state.user, _prices)
            _dev = st.session_state.get("mirror_device") or _sm.session_device(
                str(st.query_params.get("device", "")))
            _other = (_sm.DEVICE_MOBILE if _dev == _sm.DEVICE_DESKTOP
                      else _sm.DEVICE_DESKTOP)
            for _a in _fired[:3]:
                # ::DEV173 — yerel yol da aynı bileşik anahtarı kullanır.
                _key = _ms.notify_key(_a, _other, st.session_state.user)
                # ::DEV136 — tetikleme kullanıcının denetim günlüğüne de yazılır.
                audit_log.append(st.session_state.user, "FIYAT_ALARMI_TETIKLENDI",
                                 {"decision": "NO-GO", "source": "yerel_fiyat",
                                  "symbol": _a.get("symbol", ""),
                                  "threshold": _a.get("threshold", ""),
                                  "fired_price": _a.get("fired_price", ""),
                                  "idempotency_key": _key})
                _ms.enqueue(_dev, _other, "alert_notify",
                            _at.message(_a),  # ::DEV112 sade Türkçe bildirim
                            user=st.session_state.user,  # ::DEV110 kullanıcı bazlı
                            idempotency_key=_key)
    except Exception as exc:
        # ::DEV178 — sessiz kalma yok; hata denetim durumunda görünür.
        try:
            from ui import alert_scheduler as _sched

            _sched.note_local_error(exc)
        except Exception:
            pass

    # ::DEV108 — bu cihaza gelen bildirimler HER sayfada teslim edilir.
    # (yalnızca Cihaz aynası açıkken çalışma hatası giderildi); sıra korunur.
    try:
        from ui import mirror_sequence as _ms2, session_mirror as _sm2

        if not st.session_state.get("mirror_paused"):
            _dev2 = st.session_state.get("mirror_device") or _sm2.session_device(
                str(st.query_params.get("device", "")))
            _ms2.ack(_dev2, st.session_state.user)

            def _notify_effect(cmd: dict) -> dict:
                # st.toast() None döndürür — apply_next açık onay bekler.
                st.toast(str(cmd.get("payload") or i18n.m("Fiyat alarmı"))[:160],
                         icon=":material/notifications:")
                return {"ok": True, "note": "alarm_gosterildi"}

            _ms2.apply_notify(_dev2, effect=_notify_effect,
                              user=st.session_state.user)
    except Exception as exc:
        # ::DEV178 — teslimat hatası da sessiz kalmasın.
        try:
            from ui import alert_scheduler as _sched2

            _sched2.note_local_error(exc)
        except Exception:
            pass


@st.fragment(run_every="5m")
def _global_pnl_fragment() -> None:
    """Seans içinde 15 dk'lık Kar/Zarar işaretlerini kaydeder."""
    if session_status()["in_session"]:
        record_mark(st.session_state.user, st.session_state.settings)


_global_scheduler_fragment()
_global_pnl_fragment()

st.logo("assets/logo.png", size="small", icon_image="assets/logo.png")
if _is_main_page():
    # ::DEV85 — başlık, açıklama ve kurulum paneli YALNIZCA ana sayfada.
    st.title(i18n.m("HSC borsa analiz"), icon=":material/show_chart:")
    st.caption(_session.oturum_bilgisi(
        user, guest=bool(st.session_state.get("guest_read_only")))["text"])
    # ::DEV72 — giriş sonrası mobil kurulum paneli kişi başına yalnızca bir kez
    # gösterilir; kapatılabilir ve sonraki açılışta gelmez (kapı render içinde).
    mobile_install_panel.render("main_entry")
render_sidebar_ticker()
guide_ui.render_global_guide()
if not _is_main_page():
    # ::DEV117 — NO-GO güvencesi HER sayfada görünsün (ana sayfada zaten var).
    # L12/L11 — hardcoded `paper-only` iddia yerine `truth_engine` dynamic
    # `mode`, `kill`, `halt`, `edge`, `paper` + `kill_reason` özeti.
    _safety()

with st.sidebar:
    if st.session_state.get("mobile_menu_open"):
        if st.button(i18n.m("✕ Menüyü kapat"), key="mobile_menu_close",
                     use_container_width=True):
            st.session_state.mobile_menu_open = False
            st.rerun()
    st.caption(f"Oturum: **{user}**")
    # Dil seçici (F0/F1) — tercih kalıcı; çeviri kapsamı F1'de genişler.
    try:

        _secili = st.selectbox(
            _i18n.cevir("dil.secim"), list(_i18n.DILLER),
            index=list(_i18n.DILLER).index(_i18n.dil()),
            format_func=lambda k: {"tr": i18n.m("Türkçe"), "en": i18n.m("English"), "de": i18n.m("Deutsch"), "ar": "العربية"}.get(k, k),
            key="dil_secici")
        if _secili != _i18n.dil():
            _i18n.dil_ayarla(_secili)
            st.rerun()
    except Exception:
        pass
    # ::DEV — otonom durum HER sayfada tek satırda görünsün (sayfa gezmek gerekmesin).
    try:
        from ui import otonom_durum as _odurum

        st.caption(_odurum.badge(user))
    except Exception:
        pass
    st.toggle(
        i18n.m("Sinyalleri kapat (kill switch)"),
        key="signals_off",
        help=i18n.m("Açıkken veri kapısı tüm AL/SAT sinyallerini BEKLE'ye çeker; mevcut veri korunur."),
    )
    if st.button(
        i18n.m("Ayarları dosyadan yeniden yükle"), icon=":material/refresh:", key="reload_settings_button",
        help=i18n.m("Kayıtlı ayarları diskten okur; oturumu kapatmadan uygular."),
    ):
        st.session_state.settings = load_settings(auth.settings_path(user))
        st.session_state.settings_owner = user
        st.toast(i18n.m("Ayarlar yeniden yüklendi."), icon=":material/check:")
    if st.button(i18n.m("Çıkış yap"), icon=":material/logout:", key="logout_button", on_click=_logout):
        pass

# Cihaz aynası: her oturum açılışında cihazı kaydet
try:
    from ui import session_mirror as _mirror, mirror_sequence as _seq
    _raw_dev = str(st.query_params.get("device", ""))
    _dev = _mirror.session_device(_raw_dev)
    if not _mirror.device_from_query(_raw_dev):  # query yoksa son cihazı geri yükle
        _saved = _seq.load_device(st.session_state.get("user", ""))
        if _saved:
            _dev = _saved
    _seq.persist_device(st.session_state.get("user", ""), _dev)
    st.session_state.setdefault("mirror_device", _dev)
    _mirror.log_event(_dev, "session_start", str(st.query_params.get("device", "")),
                      user=st.session_state.get("user", ""))
except Exception:
    pass

# ::DEV3 — kalıcı cihaz kimliği: kullanıcı hangi cihazda olduğunu her sayfada görür.
try:
    from ui import trust_display as _tdisp

    st.sidebar.caption(_tdisp.device_badge(
        st.session_state.get("mirror_device", i18n.m("BİLİNMEYEN"))))
    from ui import agent_status as _astat

    st.sidebar.caption(_astat.badge())
except Exception:
    pass

nav_pages = [
        st.Page(
            "app_pages/akilli_panel.py",
                title=i18n.m("Akıllı Panel"),
                icon=":material/auto_awesome:",
                help=i18n.m("Sade 3 adımda piyasa durumu, tek net karar ve kurgusal portföy; rejime göre yöntem önerisi."),
            ),
        st.Page(
            "app_pages/varliklarim.py",
                title=i18n.m("VARLIKLARIM"),
                icon=":material/account_balance_wallet:",
                help=i18n.m("Gerçek alınmış/satılmış varlıklar, alınmış vs anlık TRY değeri ve komisyonlar — Windows ve Android aynı sayfa."),
            ),
        st.Page(
            "app_pages/bot_durumu.py",
                title=i18n.m("BOT DURUMU"),
                icon=":material/traffic:",
                help=i18n.m("Canlı durum: büyük AÇIK/KAPALI ışığı, kilitler, watchdog, bakiye, frenler — her saniye."),
            ),
        st.Page(
            "app_pages/yardim.py",
            title=i18n.m("Yardım"),
            icon=":material/help:",
            url_path="yardim",
        ),
        st.Page(
            "app_pages/sistem_durumu.py",
            title=i18n.m("SİSTEM DURUMU"),
            icon=":material/fact_check:",
            help=i18n.m("Sistem çalışıyor mu? Neler test edildi, neler edilmedi, her menü ne yapıyor — net bilgi."),
        ),
        st.Page(
            "app_pages/grid_ve_arbitraj.py",
            title=i18n.m("Grid & Arbitraj"),
            icon=":material/grid_on:",
            help=i18n.m("Izgara stratejisi ve borsalar arası fiyat farkı tarayıcısı (kağıt)."),
        ),
        st.Page(
            "app_pages/acil_denetim.py",
            title=i18n.m("Acil Denetim"),
            icon=":material/emergency:",
            help=i18n.m("Kar/Zarar panosu, 72 saatlik rapor ve HERŞEYİ SAT / TRY'YE GEÇ acil düğmesi."),
        ),
        st.Page(
            "app_pages/kapsamli_tarama.py",
            title=i18n.m("Kapsamlı Tarama"),
            icon=":material/travel_explore:",
            help=i18n.m("Tüm coinlerin gerçek verisiyle taranması; düşük hacimli adaylar dahil."),
        ),
        st.Page(
            "app_pages/bar_replay.py",
            title=i18n.m("Bar Replay"),
            icon=":material/replay:",
            help=i18n.m("Geçmiş mumları adım adım oynat; RSI/SMA her adımda yeniden hesaplanır (salt okunur, NO-GO)."),
        ),
        st.Page(
            "app_pages/grafik_studio.py",
            title=i18n.m("Grafik Stüdyo"),
            icon=":material/draw:",
            help=i18n.m("Mum grafiği üzerine yatay seviye, Fibonacci ve trend çizimi (salt okunur, NO-GO)."),
        ),
        st.Page(
            "app_pages/viop.py",
            title=i18n.m("VİOP"),
            icon=":material/candlestick_chart:",
            help=i18n.m("Vadeli ve opsiyon sözleşmeleri (İş Yatırım, ~15 dk gecikmeli; salt okunur, NO-GO)."),
        ),
        st.Page(
            "app_pages/araclar.py",
            title=i18n.m("Araçlar"),
            icon=":material/apps:",
            help=i18n.m("Mobilde tek dokunuşla tüm analiz sayfalarına erişim merkezi."),
        ),
        st.Page(
            "app_pages/al_sat.py",
            title=i18n.m("Al-Sat"),
            icon=":material/swap_vert:",
            help=i18n.m("Kâğıt al-sat + gerçek emir fişi (sorumluluk onaylı; gerçek emir NO-GO)."),
        ),
        st.Page(
            "app_pages/bist_isi_haritasi.py",
            title=i18n.m("BIST Isı Haritası"),
            icon=":material/grid_view:",
            help=i18n.m("Hisseleri günlük değişime göre renkli ızgarada göster (gerçek veri, NO-GO)."),
        ),
        st.Page(
            "app_pages/sermaye_rotasyonu.py",
            title=i18n.m("Sermaye Rotasyonu"),
            icon=":material/account_balance_wallet:",
            help=i18n.m("Gerçek Binance TR bakiyesi ve gerçek fiyatlarla parçalı hedef dağılım planı."),
        ),
        st.Page(
            "app_pages/kurallarim.py",
            title=i18n.m("Kurallarım"),
            icon=":material/rule:",
            help=i18n.m("Kendi koşullu al/sat/bekle kurallarınız, limitler ve tetiklenme hatırlatmaları."),
        ),
        st.Page(
            "app_pages/akilli_yaptirim.py",
            title=i18n.m("Akıllı Yaptırımlar"),
            icon=":material/gavel:",
            help=i18n.m("Kapanan kurgusal işlemlerin istatistiğiyle kademeli kısıt kararları ve eşikler."),
        ),
        st.Page(
            "app_pages/kullanici_karari.py",
            title=i18n.m("Kullanıcı Kararı"),
            icon=":material/gavel:",
            help=i18n.m("Analizlere rağmen gerçek para işlemi isteyen kullanıcı için bilinçli, kayıtlı karar akışı."),
        ),
        st.Page(
            "app_pages/cihaz_aynasi.py",
            title=i18n.m("Cihaz aynası"),
            icon=":material/devices:",
            help=i18n.m("Mobil ↔ masaüstü canlı oturum aynası ve karşılıklı kontrol (salt okunur)."),
        ),
        st.Page(
            "app_pages/kar_stratejisi.py",
            title=i18n.m("Kâr stratejisi"),
            icon=":material/trending_up:",
            help=i18n.m("Kâr odaklı taktik: geniş evren, maliyet farkındalığı, kâr kilidi ve rotasyon."),
        ),
        st.Page(
            "app_pages/piyasa_korumasi.py",
            title=i18n.m("Piyasa koruması"),
            icon=":material/security:",
            help=i18n.m("Sermaye erime kalkanı: TR primi, gerçek makas, derinlik, "
                 "ölçülen kayma ve veri tazeliği — salt okunur."),
        ),
        st.Page(
            "app_pages/otonom_yetki.py",
            title=i18n.m("Otonom yetki"),
            icon=":material/self_improvement:",
            help=i18n.m("Kanıt geçince gerçek ALIM otomatik açılır; insan onayı yok. "
                 "Satış (stop/kâr) her zaman serbesttir — salt okunur pano."),
        ),
        st.Page(
            "app_pages/yonetim_merkezi.py",
            title=i18n.m("Yönetim merkezi"),
            icon=":material/admin_panel_settings:",
            help=i18n.m("Üst düzey yönetici: kullanıcılar, şifre kasası, aktivite ve yetki matrisi."),
        ),
        st.Page(
            "app_pages/kimlik_ve_erisim.py",
            title=i18n.m("Kimlik ve erişim"),
            icon=":material/key:",
            help=i18n.m("Kullanıcı adları, güvenli şifre sıfırlama, mobil yetkiler ve dışarıdan erişim rehberi."),
        ),
        st.Page(
            "app_pages/ana_panel.py",
            title=i18n.m("ANA PANEL"),
            icon=":material/dashboard:",
            help=i18n.m("Tüm görsel eklentiler ve izleme verisi tek ekranda (salt okunur)."),
        ),
        st.Page(
            "app_pages/karar_ekrani.py",
            title=i18n.m("Karar Ekranı"),
            icon=":material/target:",
            help=i18n.m("Tek ekranda karar, edge, risk ve koruma durumu."),
        ),
        st.Page(
            "app_pages/kar_merkezi.py",
            title=i18n.m("KÂR MERKEZİ"),
            icon=":material/insights:",
            help=i18n.m("Edge kilidi, HODL karşılaştırması, maliyet modeli ve Meta işbirliği tek ekranda."),
        ),
        st.Page(
            "app_pages/olasilik_portfoyu.py",
            title=i18n.m("Olasılık Portföyü"),
            icon=":material/auto_awesome:",
            help=i18n.m("Olasılığa göre parçalı dağıtım: yükselişte tut, düşüş öngörüsünde sat (kağıt mod)."),
        ),
        st.Page(
            "app_pages/otonom_durum.py",
                title=i18n.m("CANLI İŞLEM AKIŞI"),
                icon=":material/stream:",
                help=i18n.m("Ne aldım, ne sattım, Kar/Zarar, başarı oranları, işlem defteri — 10 sn'de bir yenilenen gerçek veri."),
            ),
        st.Page(
            "app_pages/ajans.py",
            title=i18n.m("İşlem ajansı"),
                icon=":material/psychology:",
                help=i18n.m("Rejime uyarlanmış çoklu zaman dilimi uyumu ile tam işlem planı ve ön kontrol üretir."),
            ),
            st.Page(
                "app_pages/anlik.py",
                title=i18n.m("Anlık sinyal"),
                icon=":material/flash_on:",
                help=i18n.m("Canlı 1 dakikalık mumlardan 5m/15m tetikleyici koşullarıyla anlık AL/SAT sinyali üretir."),
            ),
            st.Page(
                "app_pages/terminal.py",
                title=i18n.m("Sinyal terminali"),
                icon=":material/monitoring:",
                help=i18n.m("İzlenen hisseleri 15 saniyede bir değerlendirir; karar değişiminde anında bildirim gönderir."),
            ),
            st.Page(
                "app_pages/hesabim.py",
                title=i18n.m("Hesabım"),
                icon=":material/person:",
                help=i18n.m("Kurgusal portföyünüzü, karar geçmişinizi ve verilerinizi yönetir."),
            ),
            st.Page(
                "app_pages/performans.py",
                title=i18n.m("Sinyal performansı"),
                icon=":material/query_stats:",
                help=i18n.m("Kapanan her kurgusal sinyali R çarpanıyla kaydeden şeffaf sonuç defteri ve performans KPI'ları."),
            ),
            st.Page(
                "app_pages/ayarlar.py",
                title=i18n.m("Ayarlar"),
                icon=":material/settings:",
                help=i18n.m("İzleme listesi, eşikler, gösterge ağırlıkları ve risk parametrelerini düzenler."),
            ),
        st.Page(
            "app_pages/tarayici.py",
                title=i18n.m("BIST tarayıcı"),
                icon=":material/radar:",
                help=i18n.m("BIST'te kayıtlı 804 hissenin tamamını teknik koşullarla tarar."),
            ),
            st.Page(
                "app_pages/bot.py",
                title=i18n.m("İşlem botu"),
                icon=":material/smart_toy:",
                help=i18n.m("BIST hissesini yazın; canlı fiyat, KAP ve teknik sinyallerle anında AL/BEKLE/SAT kararı verir."),
            ),
            st.Page(
                "app_pages/canli.py",
                title=i18n.m("Canlı işlem"),
                icon=":material/bolt:",
                help=i18n.m("Gerçek BIST fiyatları, KAP haberleri ve teknik sinyallerle anlık AL/BEKLE/SAT kararı üretir."),
            ),
            st.Page(
                "app_pages/btc_asistan.py",
                title=i18n.m("BTC Akıllı Asistan"),
                icon=":material/currency_bitcoin:",
                help=i18n.m("BTC_TRY için 15 dk EMA/RSI gözlem asistanı — yalnızca danışmanlık, emir yok, NO-GO."),
            ),
            st.Page(
                "app_pages/emir_provasi.py",
                title=i18n.m("Emir Provası"),
                icon=":material/fact_check:",
                help=i18n.m("Gerçek fiyat ve borsa filtreleriyle emir gövdesini doğrular — gönderim yok, NO-GO."),
            ),
            st.Page(
                "app_pages/ilerleme.py",
                title=i18n.m("Hedefe İlerleme"),
                icon=":material/trending_up:",
                help=i18n.m("Kanıt eşiklerine yakınlık barı (10 sn tazeleme) — yetki değil, NO-GO."),
            ),
            st.Page(
                "app_pages/risk.py",
                title=i18n.m("Akıllı risk merkezi"),
                icon=":material/shield:",
                help=i18n.m("Piyasa rejimi, Kelly pozisyon boyutu, Monte Carlo zarar olasılığı ve portföy riskini analiz eder."),
            ),
            st.Page(
                "app_pages/laboratuvar.py",
                title=i18n.m("Strateji laboratuvarı"),
                icon=":material/science:",
                help=i18n.m("Walk-forward doğrulama, parametre duyarlılığı ve işlem koruma katmanını gösterir."),
            ),
            st.Page(
                "app_pages/denetim.py",
                title=i18n.m("Denetim ve doğrulama"),
                icon=":material/fact_check:",
                help=i18n.m("Hata kaynaklarını, istatistiksel güveni ve gerçek para öncesi zorunlu kontrolleri gösterir."),
            ),
            st.Page(
                "app_pages/hata_panosu.py",
                title=i18n.m("Hata Panosu"),
                icon=":material/error:",
                help=i18n.m("Ret, HALT, UNKNOWN, mutabakat uyuşmazlığı ve 429/5xx sayıları ile neden kırılımları — sıfırlar dahil, tek sayfada."),
            ),
            st.Page(
                "app_pages/paper_raporu.py",
                title=i18n.m("Paper Raporu (14 gün)"),
                icon=":material/assignment_late:",
                help=i18n.m("14 günlük paper-forward raporu: işlem sayısı, net Kar/Zarar, rejim kapsamı ve GO/NO-GO nedenleri."),
            ),
            st.Page(
                "app_pages/dunya_izleme.py",
                title=i18n.m("Dünya İzleme (salt okunur)"),
                icon=":material/public:",
                help=i18n.m("Makro takvim ve piyasa bağlamı — yalnızca izleme; emir kaynağı DEĞİLDİR."),
            ),
            st.Page(
                "app_pages/dunya_borsalari.py",
                title=i18n.m("Dünya Borsaları (salt okunur)"),
                icon=":material/public:",
                help=i18n.m("30 borsa, bölge → borsa → sembol; API anahtarı YOK, emir YOK, NO-GO."),
            ),
            st.Page(
                "app_pages/piyasa.py",
                title=i18n.m("Piyasa analizi"),
                icon=":material/dashboard:",
                help=i18n.m("İzleme listesini tarar, AL/SAT sinyallerini ve güven skorlarını gösterir."),
            ),
            st.Page(
                "app_pages/hisse.py",
                title=i18n.m("Hisse detayı"),
                icon=":material/analytics:",
                help=i18n.m("Tek hissenin grafiklerini, gösterge gerekçelerini ve akıllı analist yorumunu gösterir."),
            ),
            st.Page(
                "app_pages/portfoy.py",
                title=i18n.m("Portföy ve test"),
                icon=":material/account_balance_wallet:",
                help=i18n.m("Risk profiline göre dağılım önerisi ve backtest getiri karşılaştırması sunar."),
            ),
            st.Page(
                "app_pages/meta_isbirligi.py",
                title=i18n.m("Meta işbirliği"),
                icon=":material/groups:",
                help=i18n.m("Meta AI ↔ OpenCode hipotez-test-karar döngüsünün şeffaf kanıt kaydı (salt okunur)."),
            ),
            st.Page(
                "app_pages/sinyal_kalitesi.py",
                title=i18n.m("Sinyal kalitesi"),
                icon=":material/insights:",
                help=i18n.m("Rank IC, isabet, bozunma ve turnover ile sinyalin bilgi taşıyıp taşımadığını ölçer."),
            ),
            st.Page(
                "app_pages/firsat_maliyeti.py",
                title=i18n.m("Fırsat maliyeti"),
                icon=":material/compare_arrows:",
                help=i18n.m("Strateji net getirisini aynı dönemde BTC tutmak ve nakit/USD ile karşılaştırır."),
            ),
            st.Page(
                "app_pages/finansal_analiz.py",
                title=i18n.m("Finansal analiz"),
                icon=":material/query_stats:",
                help=i18n.m("Ulcer Index, drawdown süresi, net beklenti güven aralığı ve maliyet eşiği."),
            ),
]

# ::DEV88 — yönetici paneli yalnızca yetkili kullanıcıda görünür.
if _admin.is_admin(user):
    nav_pages.append(
        st.Page(
            "app_pages/admin.py",
            title=i18n.m("YÖNETİM (admin)"),
            icon=":material/admin_panel_settings:",
            help=i18n.m("Kullanıcılar, eylemler ve yetkiler — salt okunur, NO-GO."),
        )
    )

if _MOBILE:
    # ::DEV97 — yalnızca st.navigation'a verilmiş Page nesneleri link olabilir.
    _nav_items = (
        ("Ana Panel", "ana_panel.py"), ("Varlıklarım", "varliklarim.py"),
        ("Kâr", "kar_merkezi.py"), ("Araçlar", "araclar.py"),
        ("Borsa", "dunya_borsalari.py"), ("Cihaz", "cihaz_aynasi.py"),
    )

    def _registered_page(path: str):
        name = path[:-3] if path.endswith(".py") else path
        for _p in nav_pages:
            if str(getattr(_p, "url_path", "") or "") == name:
                return _p
        return None

    with st.container(key="hscBottomNav"):
        for _col, (_label, _path) in zip(st.columns(6), _nav_items):
            with _col:
                _pobj = _registered_page(_path)
                if _pobj is not None:
                    st.page_link(_pobj, label=_label)

page = st.navigation(nav_pages, position="sidebar", expanded=True)
page.run()

# Cihaz aynası: sayfa gezinmesini olay olarak kaydet
try:
    # st.navigation Page nesnesi döndürür; `.page` alt alanı her sürümde yok.
    # Önce onu dene, yoksa nesnenin kendisini kullan → kayıtta "?" yerine
    # gerçek sayfa adı (url_path) yazılır.
    _cur = getattr(page, "page", None) or page
    _name = (getattr(_cur, "title", None)
             or getattr(_cur, "url_path", None)
             or str(st.query_params.get("device", "")) or "?")
    _key = f"{st.session_state.get('mirror_device','?')}|{_name}"
    if st.session_state.get("mirror_last_page") != _key:
        _mirror.log_event(st.session_state.get("mirror_device", "MASAÜSTÜ"),
                          "navigate", str(_name),
                          user=st.session_state.get("user", ""))
        st.session_state.mirror_last_page = _key
except Exception:
    pass

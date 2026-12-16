"""AL-SAT - sorumluluk onaylı kâğıt işlem + gerçek emir fişi.

Gerçek BIST emri aracı kurum üzerinden gider; bu sistem emir iletmez (NO-GO).
Kullanıcı onay verirse kâğıt (kurgusal) al-sat kaydı yapılır ve aracı kurumda
elle iletmek için emir fişi üretilir.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from ui import i18n

st.set_page_config(page_title=i18n.m('Al-Sat'), page_icon=":material/swap_vert:",
                   layout="wide")

st.title(i18n.m('Al-Sat'), icon=":material/swap_vert:")
st.caption(i18n.m(
    'Bu sayfa kâğıt (kurgusal) al-sat yapar. Gerçek emir gönderilmez: BIST '
    'emirleri aracı kurum üzerinden gider; sistem yalnızca analiz ve emir '
    'fişi üretir. **NO-GO**'))

kullanici = st.session_state.get("user", "")
if not kullanici:
    st.warning(i18n.m('Giriş gerekli: önce kullanıcı adı ve şifreyle giriş yapın.'))
    st.stop()

from ui import paper  # noqa: E402


@st.cache_data(ttl=60, show_spinner=False)
def _fiyat(sembol: str) -> float | None:
    try:
        import borsapy as bp

        h = bp.Ticker(sembol).history(period="5d", interval="1d")
        if h is None or getattr(h, "empty", True):
            return None
        return float(h["Close"].iloc[-1])
    except Exception:
        return None


c1, c2 = st.columns([1, 2])
sembol = c1.text_input(i18n.m('Sembol'), "THYAO").strip().upper()
fiyat = _fiyat(sembol)
if fiyat is None:
    c2.info(i18n.m('Canlı fiyat alınamadı; fiyatı elle girin.'))
    fiyat = 0.0
else:
    c2.metric(i18n.m('Canlı fiyat'), f"{fiyat:,.2f} TL")

yon = st.radio(i18n.m('Yön'), [i18n.m('AL (kâğıt aç)'), i18n.m('SAT (kâğıt kapat)')],
               horizontal=True, key="alsat_yon")

if yon == i18n.m('AL (kâğıt aç)'):
    a, b, d, e = st.columns(4)
    miktar = a.number_input(i18n.m('Miktar (lot)'), min_value=1.0, value=10.0,
                            step=1.0, key="alsat_miktar")
    islem_fiyat = b.number_input(i18n.m('Fiyat (TL)'), min_value=0.0,
                                 value=float(fiyat), key="alsat_fiyat")
    stop = d.number_input(i18n.m('Stop (opsiyonel)'), min_value=0.0, value=0.0,
                          key="alsat_stop")
    hedef = e.number_input(i18n.m('Hedef (opsiyonel)'), min_value=0.0, value=0.0,
                           key="alsat_hedef")
    gerekce = st.text_input(i18n.m('Gerekçe'), i18n.m('kullanıcı kararı'),
                            key="alsat_gerekce")
else:
    pozisyonlar = paper.load_positions(kullanici)
    if not pozisyonlar:
        st.info(i18n.m('Kapatılacak pozisyon yok.'))
        st.stop()
    secenekler = {str(p.get("id")): p for p in pozisyonlar}
    secilen = st.selectbox(
        i18n.m('Pozisyon'), list(secenekler),
        format_func=lambda i: (
            f"{secenekler[i].get('symbol')} · {secenekler[i].get('qty')} lot · "
            f"giriş {float(secenekler[i].get('entry', 0)):,.2f}"))
    islem_fiyat = st.number_input(i18n.m('Fiyat (TL)'), min_value=0.0,
                                  value=float(fiyat), key="alsat_satis_fiyat")
    gerekce = st.text_input(i18n.m('Gerekçe'), i18n.m('kullanıcı kararı'),
                            key="alsat_satis_gerekce")

st.divider()
st.warning(i18n.m(
    'Bu işlem KÂĞIT işlemdir: gerçek para hareket etmez ve gerçek emir '
    'gönderilmez. Gösterilen analiz yatırım tavsiyesi değildir. Gerçek '
    'işlem kararı ve sorumluluğu tamamen size aittir; gerçek emri aracı '
    'kurum uygulamanızdan elle iletirsiniz.'), icon=":material/warning:")

onay = st.checkbox(i18n.m('Riskleri anladım; sorumluluk bana aittir.'),
                   key="alsat_onay")

if st.button(i18n.m('İşlemi onayla (kâğıt)'), type="primary",
             icon=":material/check_circle:", disabled=not onay, key="alsat_gonder"):
    try:
        if yon == i18n.m('AL (kâğıt aç)'):
            paper.open_position(
                kullanici, sembol, miktar, islem_fiyat,
                stop or None, hedef or None, 50, gerekce)
        else:
            sonuc = paper.close_position(
                kullanici, secilen, islem_fiyat, gerekce or "kullanıcı Sat")
            if sonuc is None:
                st.error(i18n.m('Pozisyon kapatılamadı.'))
                st.stop()
        st.success(i18n.m('İşlem yapıldı (kâğıt).'))
    except ValueError as exc:
        st.error(str(exc))
    except Exception as exc:
        st.error(i18n.m('Hata: {p0}', p0=f"{type(exc).__name__}: {exc}"))

with st.expander(i18n.m('Gerçek emir fişi'), expanded=False):
    st.caption(i18n.m(
        'Bu bilgilerle aracı kurum uygulamasından emir verebilirsiniz. '
        'Sistem gerçek emir göndermez.'))
    fis = pd.DataFrame([{
        i18n.m('Sembol'): sembol,
        i18n.m('Yön'): (i18n.m('Al') if yon == i18n.m('AL (kâğıt aç)')
                        else i18n.m('Sat')),
        i18n.m('Miktar (lot)'): miktar if yon == i18n.m('AL (kâğıt aç)') else "-",
        i18n.m('Fiyat (TL)'): islem_fiyat,
        i18n.m('Tahmini tutar (TL)'):
            (miktar * islem_fiyat) if yon == i18n.m('AL (kâğıt aç)') else "-",
    }])
    st.dataframe(fis, hide_index=True, use_container_width=True)

if st.session_state.get("alsat_onay"):
    st.subheader(i18n.m('Açık kâğıt pozisyonlar'), divider="gray")
    mevcut = paper.load_positions(kullanici)
    if mevcut:
        st.dataframe(mevcut, use_container_width=True, hide_index=True)
    else:
        st.caption(i18n.m('Açık pozisyon yok.'))

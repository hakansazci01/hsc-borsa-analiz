"""Emir Provası — gerçek Binance TR fiyatı ve filtreleriyle kuru doğrulama.

Sayfa emir GÖNDERMEZ; yalnızca "bu emir gönderilebilir mi?" sorusunu gerçek
kotasyon ve borsa metadata'sıyla yanıtlar. Merkezi kapı ayrı bir mekanizmadır.
"""
from __future__ import annotations

import streamlit as st

from ui import order_rehearsal as prova
from ui import i18n

st.set_page_config(page_title=i18n.m('Emir Provası'), page_icon=":material/fact_check:",
                   layout="wide")

st.title(i18n.m('Emir Provası'), icon=":material/fact_check:")
st.caption(
    i18n.m('Gerçek Binance TR kotasyonu, LOT_SIZE / PRICE_FILTER / NOTIONAL filtreleri ve hesap bakiyesiyle emir gövdesi doğrulanır. **Bu sayfa emir göndermez, kapıyı açmaz, paper-only/NO-GO.**')
)

c1, c2, c3 = st.columns([1, 1, 1])
with c1:
    symbol = st.selectbox(i18n.m('Sembol'), ["BTC_TRY", "ETH_TRY", "BNB_TRY"],
                          index=0)
with c2:
    side = st.selectbox(i18n.m('Taraf'), ["BUY", "SELL"], index=0)
with c3:
    notional = st.number_input(i18n.m('Tutar (₺)'), min_value=10.0, max_value=100000.0,
                               value=100.0, step=10.0)
post_only = st.checkbox(i18n.m('Post-only (maker, tip 7) — komisyon %0,1'),
                        value=False,
                        help=i18n.m('Alışta en iyi alışın altına, satışta en iyi satışın üstüne fiyat koyar; taker olmaz.'))
_algo_secim = st.selectbox(
    i18n.m('İcra yöntemi'), [i18n.m("Tek emir"), i18n.m("TWAP (5 dilim / 30 dk)"),
                       i18n.m("Iceberg (görünen ≈ çeyrek)")],
    help=i18n.m('Büyük emri dilimlemek piyasa etkisini azaltır; yalnızca PLAN üretilir.'))
_algo = {i18n.m("Tek emir"): "", i18n.m("TWAP (5 dilim / 30 dk)"): "twap",
         i18n.m("Iceberg (görünen ≈ çeyrek)"): "iceberg"}[_algo_secim]

sonuc = prova.rehearse(symbol, side, notional, post_only=post_only, algo=_algo)
hazir = bool(sonuc.get("hazir"))
if hazir:
    st.success(i18n.m('Emir gövdesi GEÇERLİ — borsa filtreleri ve bakiye uygun. Yine de gönderim yapılmadı (kapı ayrı, NO-GO).'),
               icon=":material/check_circle:")
else:
    st.warning(i18n.m('Emir gövdesi şu an GÖNDERİLEMEZ — nedenler aşağıda.'),
               icon=":material/warning:")

def _kisa_sayi(v) -> str:
    try:
        s = f"{float(v):.8f}".rstrip("0").rstrip(".")
        return s or "0"
    except (TypeError, ValueError):
        return "—" if v in (None, "") else str(v)


m1, m2, m3, m4 = st.columns(4)
m1.metric(i18n.m("Canlı fiyat"), _kisa_sayi(sonuc.get("price")))
m2.metric(i18n.m("Emir fiyatı / tick"),
          f"{_kisa_sayi(sonuc.get('price_tick'))} / {_kisa_sayi(sonuc.get('tick'))}")
m3.metric(i18n.m("Miktar"), _kisa_sayi(sonuc.get("quantity")))
m4.metric(i18n.m("Gerçek notional"), f"₺{sonuc.get('actual_notional_try', 0):,.2f}")
if post_only:
    st.caption(i18n.m('Maker fiyatı: {p0} · emir tipi {p1} (post-only)', p0=sonuc.get('maker_price'), p1=sonuc.get('order_type')))

st.subheader(i18n.m('Doğrulama nedenleri'))
for neden in sonuc.get("nedenler") or []:
    st.write(i18n.m('- {p0}', p0=neden))
if not sonuc.get("nedenler"):
    st.write(i18n.m('- Engel yok; filtreler ve bakiye uygun.'))

with st.expander(i18n.m('Ham prova çıktısı')):
    st.json(sonuc)

_plan = sonuc.get("execution_plan")
if isinstance(_plan, dict):
    st.subheader(i18n.m('İcra planı · {p0}', p0=_plan.get('algo')))
    if _plan.get("ok"):
        st.caption(
            i18n.m('{p0} dilim · toplam ₺{p1} · plan emri GÖNDERMEZ · NO-GO', p0=_plan.get('slice_count'), p1=_plan.get('total_notional_try')))
        st.dataframe(_plan.get("slices") or [], hide_index=True, width="stretch")
    else:
        st.warning(i18n.m('İcra planı üretilemedi: {p0}', p0=_plan.get('reason')))

st.caption(sonuc.get("not") or "")

"""GERÇEK VARLIKLARIM — Windows ve Android (WebView) aynı sayfa.

Borsadaki gerçek bakiyeler, gerçek alış/satış dolumları, ALINMIŞ değer ile
ŞU ANKİ Türk Lirası değeri ve komisyonlar. Tek veri kaynağı:
ui.gercek_varliklar.snapshot(). Yalnızca okur, emir göndermez.

::DEV — BAKİYE CANLI: sayfa içeriği her 10 saniyede bir kendini yeniler ve
Binance TR'den taze bakiye/fiyat okur. Böylece "bakiye sistemi anlık veri ile
düzenli çalışır"; kullanıcı sayfayı elle yenilemek zorunda kalmaz.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from ui import gercek_varliklar as gv
from ui import i18n

st.set_page_config(page_title=i18n.m('Varlıklarım'))

# Canlı yenileme aralığı (Streamlit fragment). Bakiye + fiyatlar her turda
# gerçek Binance TR API'sinden okunur.
CANLI_ARALIK = "10s"


@st.fragment(run_every=CANLI_ARALIK)
def _canli_varliklar() -> None:
    st.title(i18n.m('Varlıklarım — gerçek alım/satım'),
             icon=":material/account_balance_wallet:")
    st.caption(i18n.m('Binance TR gerçek bakiyeleri ve dolum kayıtları · alınmış değer vurgulu, anlık değer canlı · komisyonlar gerçek hesap oranlarıyla · salt okunur, emir gönderilmez.'))
    st.caption(i18n.m("🟢 **CANLI** — bakiye ve fiyatlar her **{p0}** yeniden Binance TR'den okunur. Son değer aşağıdaki 'Son güncelleme' alanında görünür.", p0=CANLI_ARALIK))

    _s = gv.snapshot()
    _o = _s["ozet"]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric(i18n.m("Nakit TRY"), f"₺{_o['nakit_try']:,.2f}")
    c2.metric(i18n.m("Varlık değeri (şu an)"), f"₺{_o['varlik_degeri_try']:,.2f}")
    c3.metric(i18n.m("Alınmış maliyet"), f"₺{_o['alis_maliyeti_try']:,.2f}")
    c4.metric(i18n.m("Açık Kar/Zarar"), f"{_o['acik_kz_try']:+,.2f} ₺")

    c5, c6, c7 = st.columns(3)
    c5.metric(i18n.m("Gerçekleşen Kar/Zarar"), f"{_o['gerceklesen_kz_try']:+,.2f} ₺",
              help=i18n.m("Dolum defterindeki alım/satım eşleştirmesi"))
    c6.metric(i18n.m("Ödenen komisyon"), f"₺{_o['odenen_komisyon_try']:,.2f}",
              help=f"maker %{_o['maker']*100:.3f} · taker %{_o['taker']*100:.3f}")
    _zaman = str(_s.get("zaman") or "")
    _saat = _zaman.split()[-1] if " " in _zaman else _zaman
    c7.metric(i18n.m("Son güncelleme"), _saat,
              help=f"{_zaman} · {_o['komisyon_kaynagi']}")

    st.subheader(i18n.m('Açık varlıklar — alınmış ↔ şu an'), divider="gray")
    if _s["varliklar"]:
        df = pd.DataFrame(_s["varliklar"]).rename(columns={
            "sembol": i18n.m("Varlık"), "adet": i18n.m("Adet"),
            "birim_alis": i18n.m("Alınmış birim ₺"), "birim_suan": i18n.m("Şu anki birim ₺"),
            "alis_degeri_try": i18n.m("ALINMIŞ DEĞER ₺"), "anlik_degeri_try": i18n.m("ŞU ANKİ DEĞER ₺"),
            "kz_try": i18n.m("Kar/Zarar ₺"), "kz_yuzde": i18n.m("Kar/Zarar %"),
        })
        st.dataframe(
            df.style.highlight_max(subset=[i18n.m("ALINMIŞ DEĞER ₺"), i18n.m("ŞU ANKİ DEĞER ₺")],
                                   color="#1d4ed8")
                  .highlight_max(subset=[i18n.m("ŞU ANKİ DEĞER ₺")], color="#166534"),
            width="stretch", hide_index=True,
        )
        for v in _s["varliklar"]:
            st.caption(
                i18n.m('**{p0}** · {p1:.6f} adet · alınmış **₺{p2:,.2f}** · şu an **₺{p3:,.2f}** · **{p4:+,.2f} ₺ (%{p5:+.2f})**', p0=v['sembol'], p1=v['adet'], p2=v['alis_degeri_try'], p3=v['anlik_degeri_try'], p4=v['kz_try'], p5=v['kz_yuzde'])
            )
    else:
        st.info(i18n.m('Borsada TRY/BNB dışında açık varlık yok.'))

    st.subheader(i18n.m('Alım / satım defteri'), divider="gray")
    if _s["islemler"]:
        df2 = pd.DataFrame(_s["islemler"]).rename(columns={
            "saat": i18n.m("Zaman"), "sembol": i18n.m("Varlık"), "islem": i18n.m("İşlem"),
            "adet": i18n.m("Adet"), "dolum_fiyati": i18n.m("Dolum fiyatı ₺"),
            "tutar_try": i18n.m("Tutar ₺"), "komisyon_try": i18n.m("Komisyon ₺"),
            "komisyon_turu": i18n.m("Komisyon türü"), "emir_no": i18n.m("Emir no"),
            "net_try": i18n.m("Net ₺"),
        })
        st.dataframe(df2, width="stretch", hide_index=True)
        st.caption(i18n.m('Her satır gerçek borsa dolumudur. Komisyon, hesabın canlı maker/taker oranıyla hesaplanır; AL emirlerinde negatif, SAT emirlerinde tutar−komisyon olarak gösterilir.'))
    else:
        st.info(i18n.m('Henüz gerçek dolum kaydı yok.'))


_canli_varliklar()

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

st.set_page_config(page_title="Varlıklarım")

# Canlı yenileme aralığı (Streamlit fragment). Bakiye + fiyatlar her turda
# gerçek Binance TR API'sinden okunur.
CANLI_ARALIK = "10s"


@st.fragment(run_every=CANLI_ARALIK)
def _canli_varliklar() -> None:
    st.title("Varlıklarım — gerçek alım/satım",
             icon=":material/account_balance_wallet:")
    st.caption("Binance TR gerçek bakiyeleri ve dolum kayıtları · alınmış değer "
               "vurgulu, anlık değer canlı · komisyonlar gerçek hesap oranlarıyla · "
               "salt okunur, emir gönderilmez.")
    st.caption(f"🟢 **CANLI** — bakiye ve fiyatlar her **{CANLI_ARALIK}** yeniden "
               "Binance TR'den okunur. Son değer aşağıdaki 'Son güncelleme' "
               "alanında görünür.")

    _s = gv.snapshot()
    _o = _s["ozet"]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Nakit TRY", f"₺{_o['nakit_try']:,.2f}")
    c2.metric("Varlık değeri (şu an)", f"₺{_o['varlik_degeri_try']:,.2f}")
    c3.metric("Alınmış maliyet", f"₺{_o['alis_maliyeti_try']:,.2f}")
    c4.metric("Açık K/Z", f"{_o['acik_kz_try']:+,.2f} ₺")

    c5, c6, c7 = st.columns(3)
    c5.metric("Gerçekleşen K/Z", f"{_o['gerceklesen_kz_try']:+,.2f} ₺",
              help="Dolum defterindeki alım/satım eşleştirmesi")
    c6.metric("Ödenen komisyon", f"₺{_o['odenen_komisyon_try']:,.2f}",
              help=f"maker %{_o['maker']*100:.3f} · taker %{_o['taker']*100:.3f}")
    c7.metric("Son güncelleme", _s["zaman"], help=_o["komisyon_kaynagi"])

    st.subheader("Açık varlıklar — alınmış ↔ şu an", divider="gray")
    if _s["varliklar"]:
        df = pd.DataFrame(_s["varliklar"]).rename(columns={
            "sembol": "Varlık", "adet": "Adet",
            "birim_alis": "Alınmış birim ₺", "birim_suan": "Şu anki birim ₺",
            "alis_degeri_try": "ALINMIŞ DEĞER ₺", "anlik_degeri_try": "ŞU ANKİ DEĞER ₺",
            "kz_try": "K/Z ₺", "kz_yuzde": "K/Z %",
        })
        st.dataframe(
            df.style.highlight_max(subset=["ALINMIŞ DEĞER ₺", "ŞU ANKİ DEĞER ₺"],
                                   color="#1d4ed8")
                  .highlight_max(subset=["ŞU ANKİ DEĞER ₺"], color="#166534"),
            width="stretch", hide_index=True,
        )
        for v in _s["varliklar"]:
            st.caption(
                f"**{v['sembol']}** · {v['adet']:.6f} adet · "
                f"alınmış **₺{v['alis_degeri_try']:,.2f}** · "
                f"şu an **₺{v['anlik_degeri_try']:,.2f}** · "
                f"**{v['kz_try']:+,.2f} ₺ (%{v['kz_yuzde']:+.2f})**"
            )
    else:
        st.info("Borsada TRY/BNB dışında açık varlık yok.")

    st.subheader("Alım / satım defteri", divider="gray")
    if _s["islemler"]:
        df2 = pd.DataFrame(_s["islemler"]).rename(columns={
            "saat": "Zaman", "sembol": "Varlık", "islem": "İşlem",
            "adet": "Adet", "dolum_fiyati": "Dolum fiyatı ₺",
            "tutar_try": "Tutar ₺", "komisyon_try": "Komisyon ₺",
            "komisyon_turu": "Komisyon türü", "emir_no": "Emir no",
            "net_try": "Net ₺",
        })
        st.dataframe(df2, width="stretch", hide_index=True)
        st.caption("Her satır gerçek borsa dolumudur. Komisyon, hesabın canlı "
                   "maker/taker oranıyla hesaplanır; AL emirlerinde negatif, "
                   "SAT emirlerinde tutar−komisyon olarak gösterilir.")
    else:
        st.info("Henüz gerçek dolum kaydı yok.")


_canli_varliklar()

# -*- coding: utf-8 -*-
"""SERMAYE ROTASYONU — gerçek hesap bakiyesi ve gerçek fiyatlarla plan."""
from __future__ import annotations

import streamlit as st

from ui import sermaye_rotasyonu as sr

st.set_page_config(page_title="Sermaye Rotasyonu",
                   page_icon=":material/account_balance_wallet:", layout="wide")
st.title("Sermaye Rotasyonu — Gerçek Bakiye")
st.caption("Binance TR hesabındaki **gerçek** varlıklar ve **gerçek** fiyatlarla "
           "parçalı hedef dağılım önerisi. **NO-GO** · plan otomatik emir göndermez.")

if st.button("GERÇEK VERİYLE YENİLE", icon=":material/refresh:", key="sr_yenile"):
    st.rerun()

snap = sr.snapshot()
b = snap["bilanco"]
p = snap["plan"]

c1, c2, c3 = st.columns(3)
c1.metric("Toplam bakiye", f"₺{float(b.get('toplam_try', 0)):,.2f}")
c2.metric("Okunan varlık", len(b.get("satirlar", [])))
c3.metric("Gönderilen emir", 0)
if b.get("bilinmeyen_fiyat"):
    st.warning("TRY karşılığı okunamayan varlıklar: " +
               ", ".join(b["bilinmeyen_fiyat"]) +
               " — toplama dahil edilmedi.", icon=":material/info:")

st.subheader("1) Gerçek bilanço", divider="gray")
if b.get("satirlar"):
    st.dataframe([{
        "Varlık": r["varlik"], "Serbest": r["serbest"], "Kilitli": r["kilitli"],
        "Birim fiyat (₺)": r["birim_try"], "Değer (₺)": r["deger_try"],
    } for r in b["satirlar"]], use_container_width=True, hide_index=True)
else:
    st.warning("Hesaptan varlık okunamadı.", icon=":material/warning:")

st.subheader("2) Parçalı rotasyon planı", divider="gray")
if p.get("ran"):
    st.caption(f"Toplam ₺{p['toplam_try']:,.2f} · parça başına "
               f"₺{p['parca_try']:,.2f} · varsayılan tur maliyeti "
               f"%{float(p['cost_pct']):.1f}")
    st.dataframe(p["hedefler"], use_container_width=True, hide_index=True)
    st.caption("Her hedef için maliyet ve gerekli minimum fiyat hareketi "
               "gösterildi. Bu hareket sağlanmazsa geçiş zarar eder.")
else:
    st.info(str(p.get("reason", "Plan üretilemedi")))

st.error("Bu ekran yalnızca **gerçek veriyle hesaplanmış plandır**; emir "
         "gönderilmez. Gerçek emir için Kullanıcı Kararı sayfasındaki onaylı "
         "yol kullanılır. **NO-GO** · PAPER-ONLY varsayılandır.",
         icon=":material/lock:")

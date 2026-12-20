"""SERMAYE ROTASYONU — gerçek hesap bakiyesi ve gerçek fiyatlarla plan."""
from __future__ import annotations

import streamlit as st

from ui import sermaye_rotasyonu as sr
from ui import i18n

st.set_page_config(page_title=i18n.m('Sermaye Rotasyonu'),
                   page_icon=":material/account_balance_wallet:", layout="wide")
st.title(i18n.m('Sermaye Rotasyonu — Gerçek Bakiye'))
st.caption(i18n.m('Binance TR hesabındaki **gerçek** varlıklar ve **gerçek** fiyatlarla parçalı hedef dağılım önerisi. **NO-GO** · plan otomatik emir göndermez.'))

if st.button(i18n.m('GERÇEK VERİYLE YENİLE'), icon=":material/refresh:", key="sr_yenile"):
    st.rerun()

snap = sr.snapshot()
b = snap["bilanco"]
p = snap["plan"]

c1, c2, c3 = st.columns(3)
c1.metric(i18n.m("Toplam bakiye"), f"₺{float(b.get('toplam_try', 0)):,.2f}")
c2.metric(i18n.m("Okunan varlık"), len(b.get("satirlar", [])))
c3.metric(i18n.m("Gönderilen emir"), 0)
if b.get("bilinmeyen_fiyat"):
    st.warning(i18n.m("TRY karşılığı okunamayan varlıklar: ") +
               ", ".join(b["bilinmeyen_fiyat"]) +
               i18n.m(" — toplama dahil edilmedi."), icon=":material/info:")

st.subheader(i18n.m('1) Gerçek bilanço'), divider="gray")
if b.get("satirlar"):
    st.dataframe([{
        i18n.m("Varlık"): r["varlik"], i18n.m("Serbest"): r["serbest"], i18n.m("Kilitli"): r["kilitli"],
        i18n.m("Birim fiyat (₺)"): r["birim_try"], i18n.m("Değer (₺)"): r["deger_try"],
    } for r in b["satirlar"]], use_container_width=True, hide_index=True)
else:
    st.warning(i18n.m('Hesaptan varlık okunamadı.'), icon=":material/warning:")

st.subheader(i18n.m('2) Parçalı rotasyon planı'), divider="gray")
if p.get("ran"):
    st.caption(i18n.m('Toplam ₺{p0:,.2f} · parça başına ₺{p1:,.2f} · varsayılan tur maliyeti %{p2:.1f}', p0=p['toplam_try'], p1=p['parca_try'], p2=float(p['cost_pct'])))
    st.dataframe(p["hedefler"], use_container_width=True, hide_index=True)
    st.caption(i18n.m('Her hedef için maliyet ve gerekli minimum fiyat hareketi gösterildi. Bu hareket sağlanmazsa geçiş zarar eder.'))
else:
    st.info(str(p.get("reason", i18n.m("Plan üretilemedi"))))

st.error(i18n.m('Bu ekran yalnızca **gerçek veriyle hesaplanmış plandır**; emir gönderilmez. Gerçek emir için Kullanıcı Kararı sayfasındaki onaylı yol kullanılır. **NO-GO** · PAPER-ONLY varsayılandır.'),
         icon=":material/lock:")

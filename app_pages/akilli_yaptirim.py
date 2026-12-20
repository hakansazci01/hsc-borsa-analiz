"""AKILLI YAPTIRIMLAR — sembol bazlı istatistik ve kademeli karar paneli."""
from __future__ import annotations

import streamlit as st

from ui import akilli_yaptirim as ay
from ui import order_gate
from ui import i18n

st.set_page_config(page_title=i18n.m('Akıllı Yaptırımlar'),
                   page_icon=":material/gavel:", layout="wide")

st.title(i18n.m('Akıllı Yaptırımlar'))
st.caption(i18n.m('Kapanan kurgusal işlemlerin maliyet sonrası istatistiğine göre her coin için kademeli karar üretir. **NO-GO** · gerçek emir kapalı.'))

gate = order_gate.status()
snap = ay.snapshot()
cfg = snap["config"]
satirlar = snap["rows"]

c1, c2, c3, c4 = st.columns(4)
c1.metric(i18n.m("İzlenen coin"), len(satirlar))
c2.metric("DURDUR", sum(1 for r in satirlar if r["level"] == "DURDUR"))
c3.metric(i18n.m("SOĞUT"), sum(1 for r in satirlar if r["level"] == "SOGUT"))
c4.metric(i18n.m("Kağıt mod"), i18n.m("AÇIK") if cfg.get("enabled") else "KAPALI")

st.subheader(i18n.m('İstatistikler ve kararlar'), divider="gray")
if satirlar:
    tablo = []
    for r in satirlar:
        tablo.append({
            "Coin": r["symbol"],
            "İşlem": r["trades"],
            "Net %": r["net_pct"],
            "Beklenti %": r["mean_pct"],
            "GA alt": r["ci_low"],
            "GA üst": r["ci_high"],
            "Kazanma": r["win_rate"],
            "Maks DD %": r["max_drawdown_pct"],
            "Seviye": r["level"],
            "Gerekçe": r["reason"],
        })
    st.dataframe(tablo, use_container_width=True, hide_index=True)
else:
    st.info(i18n.m('Henüz kapanan kurgusal işlem yok; yaptırım kararı üretilemedi.'))

st.subheader(i18n.m('Seviyeler ne anlama geliyor?'), divider="gray")
st.markdown(
    i18n.m('- **YOK:** İstatistiksel sorun görünmüyor; kurgusal motor serbestçe işlem yapabilir.\n- **UYARI:** Kazanma oranı düşük veya güven aralığı sıfırı geçiyor; izleme devam eder.\n- **KÜÇÜLT:** Drawdown eşik aştı; parça büyüklüğü azaltılmalı.\n- **SOĞUT:** Ortalama net beklenti eşik altında; yeni girişler yavaşlatılmalı.\n- **DURDUR:** Net beklentinin güven aralığı tamamen negatif; coin yeni parça almaz.')
)

st.subheader(i18n.m('Eşikleri siz belirleyin'), divider="gray")
aktif = st.toggle(i18n.m('Yaptırımları kağıt motora uygula'),
                  value=bool(cfg.get("enabled", True)), key="ay_aktif")
a1, a2, a3 = st.columns(3)
m_min = a1.number_input(i18n.m("En az işlem"), min_value=3, max_value=60,
                        value=int(cfg["min_trades"]), key="ay_min")
m_ci = a2.number_input(i18n.m("Güven aralığı için işlem"), min_value=5, max_value=100,
                       value=int(cfg["bad_ci_trades"]), key="ay_ci")
m_zayif = a3.number_input(i18n.m("Zayıf beklenti eşiği %"), min_value=-3.0,
                          max_value=0.0, value=float(cfg["weak_mean_pct"]),
                          step=0.05, key="ay_zayif")
b1, b2 = st.columns(2)
m_dd = b1.number_input(i18n.m("Azami drawdown %"), min_value=0.5, max_value=30.0,
                       value=float(cfg["max_drawdown_pct"]), step=0.5, key="ay_dd")
m_wr = b2.slider(i18n.m("Asgari kazanma oranı"), 0.1, 0.9,
                 float(cfg["low_win_rate"]), 0.05, key="ay_wr")

if st.button(i18n.m('EŞİKLERİ KAYDET'), icon=":material/save:", key="ay_kaydet"):
    ay.save_config(enabled=aktif, min_trades=m_min, bad_ci_trades=m_ci,
                   weak_mean_pct=m_zayif, max_drawdown_pct=m_dd,
                   low_win_rate=m_wr)
    st.toast(i18n.m('Akıllı yaptırım eşikleri güncellendi.'), icon=":material/check:")
    st.rerun()

st.caption(i18n.m('Bu kararlar yalnızca kurgusal motoru etkiler; gerçek emir kapısı değişmez. Uyarılar bilgilendirmedir, karar sizin. **NO-GO** · CANLI İŞLEM KAPALI.'))

"""Paper Raporu (14 gün) — gerçek paper-forward defterinden kayan, çevrimdışı rapor.

Sayfa yalnızca yerel defteri okur; ağa çıkmaz, emir göndermez, bakiye/K-Z
göstermez. Karar gerekçeleri sade bir dille gösterilir; rejim veya kural uyumu
verisi yoksa "var sayılmaz" denir, hiçbir yüzde uydurulmaz.
"""

from __future__ import annotations

import streamlit as st

from ui import paper_report
from ui import i18n


def render() -> None:
    """Raporu çiz — modül yüklenirken çağrılır (Streamlit sayfa giriş noktası)."""
    data = paper_report.report(days=14)
    verdict = data["verdict"]
    totals = data["totals"]

    st.title(i18n.m('Paper Raporu (14 gün)'), icon=":material/description:")
    st.caption(
        i18n.m('Kayan pencere **{p0} → {p1}**. Tek kaynak yerel `ui.paper_forward` defteridir; uydurma işlem yoktur. Rapor çevrimdışıdır: ağa çıkmaz, emir göndermez, canlı adım önermez.', p0=data['window']['start'], p1=data['window']['end'])
    )

    if verdict["go"]:
        st.success(i18n.m('GO — tüm kriterler defter kayıtlarıyla doğrulandı. Yine de emir YOK.'))
    else:
        st.error(
            i18n.m('NO-GO — canlı işlem YOK. Aşağıdaki gerekçeler kaldırılmadığı sürece bu rapor canlı geçiş izni vermez.'),
            icon=":material/block:",
        )

    st.subheader(i18n.m('Karar gerekçeleri'), divider="gray")
    for code in verdict["reason_codes"]:
        st.markdown(i18n.m('- `{p0}` — {p1}', p0=code, p1=verdict['failed'][code]))
    if not verdict["reason_codes"]:
        st.write(i18n.m('Başarısız kriter yok (kayıtlarla doğrulandı).'))

    c1, c2, c3, c4 = st.columns(4)
    c1.metric(i18n.m("Tamamlanan işlem"), int(data["completed_trades"]))
    c2.metric(i18n.m("Net Kar/Zarar"), f"{totals['net_pnl']:+.2f}")
    c3.metric(i18n.m("Wilson alt sınır"), f"%{data['wilson_lower_pct']:.2f}")
    c4.metric(i18n.m("Maksimum düşüş"), f"{data['max_drawdown']:.2f}")

    st.subheader(i18n.m('Günlük kayıtlar'), divider="gray")
    st.caption(i18n.m('Kayıt olmayan günler sıfır olarak gösterilir; eksik gün uydurulmaz.'))
    st.dataframe(
        data["daily"],
        hide_index=True,
        width="stretch",
    )

    st.subheader(i18n.m('Toplamlar ve risk'), divider="gray")
    adherence = (
        f"{data['rule_adherence']:.4f}"
        if data["rule_adherence_measured"] and data["rule_adherence"] is not None
        else "ölçülmedi (var sayılmadı)"
    )
    st.write(
        i18n.m('- Toplam komisyon: **{p0:.2f}** · Kar/Zarar: **{p1} / {p2}**', p0=totals['commission'], p1=totals['wins'], p2=totals['losses'])
    )
    st.write(
        i18n.m('- Kazanma oranı: **%{p0:.2f}** · Wilson alt sınır: **%{p1:.2f}**', p0=data['win_rate_pct'], p1=data['wilson_lower_pct'])
    )
    st.write(
        i18n.m('- En uzun zarar serisi: **{p0}** · Kayıtlı rejim sayısı: **{p1}** ({p2})', p0=data['longest_loss_streak'], p1=data['regime_count'], p2=', '.join(data['regimes']) or 'yok')
    )
    st.write(i18n.m('- Tek işlemin kâr payı: **%{p0:.2f}** · Kural uyumu: **{p1}**', p0=data['outlier_share_pct'], p1=adherence))

    with st.expander(i18n.m('Markdown raporu (yerel)'), icon=":material/code:"):
        st.code(paper_report.to_markdown(data), language="markdown")

    st.caption(
        i18n.m('Bu sayfa yalnızca gerçek paper işlemlerinin maliyet sonrası net sonuçlarını özetler. 14 gün tek başına yeterli değildir: en az 30 tamamlanmış işlem ve en az iki farklı piyasa rejimi kayıtlı olmadan canlı adım söz konusu değildir.')
    )


render()

"""Paper Raporu (14 gün) — gerçek paper-forward defterinden kayan, çevrimdışı rapor.

Sayfa yalnızca yerel defteri okur; ağa çıkmaz, emir göndermez, bakiye/K-Z
göstermez. Karar gerekçeleri sade bir dille gösterilir; rejim veya kural uyumu
verisi yoksa "var sayılmaz" denir, hiçbir yüzde uydurulmaz.
"""

from __future__ import annotations

import streamlit as st

from ui import paper_report



def render() -> None:
    """Raporu çiz — modül yüklenirken çağrılır (Streamlit sayfa giriş noktası)."""
    data = paper_report.report(days=14)
    verdict = data["verdict"]
    totals = data["totals"]

    st.title("Paper Raporu (14 gün)", icon=":material/description:")
    st.caption(
        f"Kayan pencere **{data['window']['start']} → {data['window']['end']}**. "
        "Tek kaynak yerel `ui.paper_forward` defteridir; uydurma işlem yoktur. "
        "Rapor çevrimdışıdır: ağa çıkmaz, emir göndermez, canlı adım önermez."
    )

    if verdict["go"]:
        st.success("GO — tüm kriterler defter kayıtlarıyla doğrulandı. Yine de emir YOK.")
    else:
        st.error(
            "NO-GO — canlı işlem YOK. Aşağıdaki gerekçeler kaldırılmadığı sürece "
            "bu rapor canlı geçiş izni vermez.",
            icon=":material/block:",
        )

    st.subheader("Karar gerekçeleri", divider="gray")
    for code in verdict["reason_codes"]:
        st.markdown(f"- `{code}` — {verdict['failed'][code]}")
    if not verdict["reason_codes"]:
        st.write("Başarısız kriter yok (kayıtlarla doğrulandı).")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Tamamlanan işlem", int(data["completed_trades"]))
    c2.metric("Net K/Z", f"{totals['net_pnl']:+.2f}")
    c3.metric("Wilson alt sınır", f"%{data['wilson_lower_pct']:.2f}")
    c4.metric("Maksimum düşüş", f"{data['max_drawdown']:.2f}")

    st.subheader("Günlük kayıtlar", divider="gray")
    st.caption("Kayıt olmayan günler sıfır olarak gösterilir; eksik gün uydurulmaz.")
    st.dataframe(
        data["daily"],
        hide_index=True,
        width="stretch",
    )

    st.subheader("Toplamlar ve risk", divider="gray")
    adherence = (
        f"{data['rule_adherence']:.4f}"
        if data["rule_adherence_measured"] and data["rule_adherence"] is not None
        else "ölçülmedi (var sayılmadı)"
    )
    st.write(
        f"- Toplam komisyon: **{totals['commission']:.2f}** · "
        f"Kâr / zarar: **{totals['wins']} / {totals['losses']}**"
    )
    st.write(
        f"- Kazanma oranı: **%{data['win_rate_pct']:.2f}** · "
        f"Wilson alt sınır: **%{data['wilson_lower_pct']:.2f}**"
    )
    st.write(
        f"- En uzun zarar serisi: **{data['longest_loss_streak']}** · "
        f"Kayıtlı rejim sayısı: **{data['regime_count']}** "
        f"({', '.join(data['regimes']) or 'yok'})"
    )
    st.write(f"- Tek işlemin kâr payı: **%{data['outlier_share_pct']:.2f}** · "
             f"Kural uyumu: **{adherence}**")

    with st.expander("Markdown raporu (yerel)", icon=":material/code:"):
        st.code(paper_report.to_markdown(data), language="markdown")

    st.caption(
        "Bu sayfa yalnızca gerçek paper işlemlerinin maliyet sonrası net sonuçlarını "
        "özetler. 14 gün tek başına yeterli değildir: en az 30 tamamlanmış işlem ve "
        "en az iki farklı piyasa rejimi kayıtlı olmadan canlı adım söz konusu değildir."
    )


render()

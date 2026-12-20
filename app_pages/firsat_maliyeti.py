"""Fırsat maliyeti / HODL karşılaştırma panosu — Meta Tur-7 önerisi.

Bir stratejinin fee-sonrası net getirisi, aynı dönemde sadece BTC tutmak ve
nakit/USD karşısında gösterilir. Tutmayı yenemeyen veya net ≤ 0 olan sonuç
NO-GO kalır; sahte "+%0,3 kâr" iddiası bu panelde tutmaz.
"""

from __future__ import annotations

import json

import streamlit as st

from ui import auth
from ui import i18n

SNAPSHOT = auth.USERS_DIR / "grid_research_snapshot.json"

st.set_page_config(page_title=i18n.m('Fırsat Maliyeti'), page_icon=":material/compare_arrows:",
                   layout="wide")

st.title(i18n.m('Fırsat Maliyeti — Strateji vs Tut (HODL)'))
st.caption(i18n.m('Aynı dönemde: fee-sonrası strateji net getirisi · sadece BTC tutmak · nakit/USD. Strateji tutmayı yenemiyorsa veya net ≤ 0 ise NO-GO.'))

st.error(i18n.m('**CANLI EMİR YOK** — bu panel yalnızca ölçüm gösterir; GO-ADAYI bile olsa DSR/PBO/walk-forward kapıları ayrıca zorunludur.'), icon=":material/lock:")

if not SNAPSHOT.is_file():
    st.info(i18n.m("Henüz araştırma snapshot'ı yok. Laboratuvar → grid araştırması çalıştırın."))
else:
    try:
        snap = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        st.warning(i18n.m('Snapshot okunamadı: {p0}', p0=type(exc).__name__))
        snap = {}
    h = snap.get("hodl_check") or {}
    if not h:
        st.info(i18n.m('Bu snapshot HODL karşılaştırması içermiyor (eski sürüm). Yeni bir grid araştırması çalıştırın.'))
    else:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric(i18n.m("Strateji NET"), f"{h.get('strategy_net_pct'):.3f}%"
                  if h.get("strategy_net_pct") is not None else "—")
        c2.metric(i18n.m("Sadece Tut (HODL)"), f"{h.get('hodl_pct'):.3f}%"
                  if h.get("hodl_pct") is not None else "—")
        c3.metric(i18n.m("Nakit / USD"), f"{h.get('cash_pct'):.3f}%"
                  if h.get('cash_pct') is not None else "—")
        c4.metric(i18n.m("Fark (vs HODL)"), f"{h.get('excess_vs_hodl_pct'):+.3f} puan"
                  if h.get('excess_vs_hodl_pct') is not None else "—")
        verdict = h.get("verdict", "NO-GO")
        if verdict == "NO-GO":
            st.error(i18n.m("**NO-GO** — ") + ", ".join(h.get("reasons", [])),
                     icon=":material/block:")
        else:
            st.success(i18n.m('**GO-ADAYI** — yine de DSR/PBO/walk-forward kapıları zorunlu.'))
        st.caption(i18n.m('Kayıt: {p0} · {p1} {p2} · edge_found={p3}', p0=snap.get('at'), p1=snap.get('symbol'), p2=snap.get('interval'), p3=snap.get('edge_found')))
        st.caption(i18n.m("Not: ") + str(h.get("note", "")))
        from ui import user_labels as _ul
        st.caption(_ul.clean(i18n.m("Kod: ui/opportunity_cost.py · "
                             "Testler: tests/test_opportunity_cost.py · "
                             "Entegrasyon: ui/grid_research.py::research")))

"""Fırsat maliyeti / HODL karşılaştırma panosu — Meta Tur-7 önerisi.

Bir stratejinin fee-sonrası net getirisi, aynı dönemde sadece BTC tutmak ve
nakit/USD karşısında gösterilir. Tutmayı yenemeyen veya net ≤ 0 olan sonuç
NO-GO kalır; sahte "+%0,3 kâr" iddiası bu panelde tutmaz.
"""

from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from ui import auth

SNAPSHOT = auth.USERS_DIR / "grid_research_snapshot.json"

st.set_page_config(page_title="Fırsat Maliyeti", page_icon=":material/compare_arrows:",
                   layout="wide")

st.title("Fırsat Maliyeti — Strateji vs Tut (HODL)")
st.caption("Aynı dönemde: fee-sonrası strateji net getirisi · sadece BTC tutmak · nakit/USD. "
           "Strateji tutmayı yenemiyorsa veya net ≤ 0 ise NO-GO.")

st.error("**CANLI EMİR YOK** — bu panel yalnızca ölçüm gösterir; GO-ADAYI bile olsa "
         "DSR/PBO/walk-forward kapıları ayrıca zorunludur.", icon=":material/lock:")

if not SNAPSHOT.is_file():
    st.info("Henüz araştırma snapshot'ı yok. Laboratuvar → grid araştırması çalıştırın.")
else:
    try:
        snap = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        st.warning(f"Snapshot okunamadı: {type(exc).__name__}")
        snap = {}
    h = snap.get("hodl_check") or {}
    if not h:
        st.info("Bu snapshot HODL karşılaştırması içermiyor (eski sürüm). "
                "Yeni bir grid araştırması çalıştırın.")
    else:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Strateji NET", f"{h.get('strategy_net_pct'):.3f}%"
                  if h.get("strategy_net_pct") is not None else "—")
        c2.metric("Sadece Tut (HODL)", f"{h.get('hodl_pct'):.3f}%"
                  if h.get("hodl_pct") is not None else "—")
        c3.metric("Nakit / USD", f"{h.get('cash_pct'):.3f}%"
                  if h.get('cash_pct') is not None else "—")
        c4.metric("Fark (vs HODL)", f"{h.get('excess_vs_hodl_pct'):+.3f} puan"
                  if h.get('excess_vs_hodl_pct') is not None else "—")
        verdict = h.get("verdict", "NO-GO")
        if verdict == "NO-GO":
            st.error(f"**NO-GO** — " + ", ".join(h.get("reasons", [])),
                     icon=":material/block:")
        else:
            st.success("**GO-ADAYI** — yine de DSR/PBO/walk-forward kapıları zorunlu.")
        st.caption(f"Kayıt: {snap.get('at')} · {snap.get('symbol')} {snap.get('interval')} · "
                   f"edge_found={snap.get('edge_found')}")
        st.caption("Not: " + str(h.get("note", "")))
        from ui import user_labels as _ul
        st.caption(_ul.clean("Kod: ui/opportunity_cost.py · "
                             "Testler: tests/test_opportunity_cost.py · "
                             "Entegrasyon: ui/grid_research.py::research"))

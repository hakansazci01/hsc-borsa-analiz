"""WINDOWS GÜVENLİK ŞERİDİ — F0: tek doğruluk motorundan türetilir.

Eskiden "PAPER-ONLY · GERÇEK EMİR YOK" SABİT yazı tüm sayfalarda görünürdü;
otonom gerçek mod açıkken bile aynı metin kalıyordu. Artık metin
`ui.truth_engine.snapshot()` değerinden üretilir. Salt görseldir; karar,
kilit veya emir davranışını DEĞİŞTİRMEZ.
"""
from __future__ import annotations

import streamlit as st

from ui import truth_engine


def render() -> None:
    try:
        snap = truth_engine.snapshot()
        text = truth_engine.banner_text(snap)
        mode = str(snap.get("mode") or "PAPER")
    except Exception:
        # Fail-closed: doğruluk motoru okunamazsa en güvenli (PAPER) metin.
        text = "PAPER-ONLY · GERÇEK ALIM-SATIM EMRİ GÖNDERİLMEZ · NO-GO"
        mode = "PAPER"

    if mode == "HALTED":
        color = "#b45309"
    elif mode == "PAPER":
        color = "#8b0000"
    else:
        color = "#166534"

    safe = (text.replace("\\", "\\\\").replace("'", "\\'")
            .replace("\n", " "))
    st.markdown(
        '<div style="background:' + color + ';color:#ffffff;padding:6px 10px;'
        'border-radius:6px;text-align:center;font-weight:700;font-size:12px;'
        'margin-bottom:8px;">' + safe + '</div>',
        unsafe_allow_html=True,
    )

# -*- coding: utf-8 -*-
"""WINDOWS GÜVENLİK ŞERİDİ — Meta ::DEV64.

Tüm Windows sayfalarında aynı PAPER-ONLY / GERÇEK EMİR YOK / NO-GO
uyarısını gösterir. Mobildeki DEV60 banner'ı ile aynı mantık. Salt görsel;
karar, kilit veya emir davranışını DEĞİŞTİRMEZ.
"""
from __future__ import annotations

import streamlit as st

TEXT = "PAPER-ONLY · GERÇEK ALIM-SATIM EMRİ GÖNDERİLMEZ · NO-GO"


def render() -> None:
    st.markdown(
        '<div style="background:#8b0000;color:#ffffff;padding:6px 10px;'
        'border-radius:6px;text-align:center;font-weight:700;font-size:12px;'
        'margin-bottom:8px;">' + TEXT + '</div>',
        unsafe_allow_html=True,
    )

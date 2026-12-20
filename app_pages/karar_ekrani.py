"""Karar Ekranı — tek ekranda karar, edge, risk, koruma."""
from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from ui import i18n

ROOT = Path(__file__).resolve().parent.parent


def _read_json(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def _cfg_get(key, default=None):
    try:
        from borsa_bot.config import Config
        return Config().get("trading", key, default=default)
    except Exception:
        return default


st.title(i18n.m("Karar Ekranı"))

state = _read_json(ROOT / "users" / "olasilik_motor_state.json") or {}
paper = _read_json(ROOT / "users" / "bot_feature_test" / "paper_engine.json")
positions = state.get("positions") or {}
closed = state.get("closed")
net_cum = state.get("net_pct_cum")
baslangic = state.get("baslangic_kasa")

st.subheader(i18n.m("Karar"))
st.write(i18n.m("Pozisyon sayısı:"), len(positions) if isinstance(positions, dict) else "—")
if isinstance(positions, dict) and positions:
    for sym, pos in positions.items():
        giris = pos.get("entry", "—")
        try:
            giris = f"{float(giris):.6g}"
        except (TypeError, ValueError):
            giris = giris if giris not in (None, "") else "—"
        st.write(i18n.m("- {p0}: giriş {p1}, strateji {p2}", p0=sym, p1=giris, p2=pos.get('strategy', '—')))
else:
    st.write(i18n.m("Açık pozisyon yok → BEKLE"))

st.subheader(i18n.m("Edge"))
min_edge = _cfg_get("min_edge_pct", None)
st.write(i18n.m("min_edge_pct (config):"), min_edge if min_edge is not None else "—")
st.write(i18n.m("Maliyet eşiği geçti mi: ") + ("—" if min_edge is None else i18n.m("kaynak yok (sinyal akışı gerekli)")))
st.caption(i18n.m("beklenen kazanç < min_edge_pct → geçmedi"))

st.subheader(i18n.m("Risk"))
st.write(i18n.m("Açık pozisyon sayısı:"), len(positions) if isinstance(positions, dict) else "—")
st.write(i18n.m("Kapanan işlem:"), closed if closed is not None else "—")
st.write(i18n.m("Kümülatif net (%):"), round(float(net_cum), 2) if net_cum is not None else "—")
st.write(i18n.m("Başlangıç kasa:"), baslangic if baslangic is not None else "—")
if paper:
    nakit = paper.get("nakit")
    st.write(i18n.m("Paper nakit:"), nakit if nakit is not None else "—")
else:
    st.write(i18n.m("Paper engine: —"))

st.subheader(i18n.m("Koruma"))
st.write(i18n.m("Veri tazeliği: kaynak yoksa —"))
st.write(i18n.m("Kill-switch: —"))
st.write(i18n.m("Borsadaki stop: —"))


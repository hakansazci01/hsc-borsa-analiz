"""Sinyal kalite analitiği — backtest öncesi bilgi taşıma testi (salt okunur).

Rank IC, yatay bazlı isabet, bozunma ve turnover ölçer. EDGE IDDIASI VERMEZ;
maliyet düşülür, küçük örneklem güvenilmez işaretlenir, canlı izin yoktur.
Ağ çağrısı yalnızca kullanıcı "ANALİZ ET" düğmesine bastığında yapılır.
"""

from __future__ import annotations

import contextlib

import numpy as np
import streamlit as st

from ui import signal_quality as sq
from ui import user_labels as _ul
from ui import i18n

st.set_page_config(page_title=i18n.m('Sinyal Kalitesi'), page_icon=":material/insights:", layout="wide")

st.title(i18n.m('Sinyal Kalitesi'))
st.caption(i18n.m("Bir sinyal backtest'e girmeden önce gerçekten bilgi taşıyor mu? Spearman rank IC, isabet oranı, bozunma ve turnover — maliyet sonrası."))

st.error(i18n.m('**EDGE IDDIASI YOK · CANLI EMİR YOK** — bu ölçümler yalnızca tanısal; GO kararı laboratuvar modülündeki DSR/PBO/walk-forward kapılarıyla verilir.'),
         icon=":material/lock:")

col1, col2 = st.columns([2, 1])
with col1:
    symbol = st.text_input(i18n.m('Sembol'), value="THYAO.IS").strip().upper() or "THYAO.IS"
with col2:
    period = st.selectbox(i18n.m('Yataylar (gün)'), [5, 10, 20], index=2)
horizons = (1, 5, 20) if period == 20 else ((1, 3, 5) if period == 5 else (1, 5, 10))

if st.button(i18n.m('ANALİZ ET'), icon=":material/analytics:", type="primary"):
    with st.spinner(i18n.m('Gerçek veri alınıyor ve ölçülüyor...')):
        try:
            from ui import core, data_freshness
            frame = core.analyze_symbol(symbol)
            close = np.asarray(frame["Close"].values, dtype=float) if frame is not None else np.asarray([])
        except Exception as exc:
            close = np.asarray([])
            st.warning(i18n.m('Veri alınamadı: {p0}', p0=type(exc).__name__))
    if len(close) > max(horizons) + 5:
        # Basit, şeffaf sinyal: 5 günlük getirinin z-skoru (yön tahmini)
        ret5 = np.diff(close, n=5)
        signal = ret5 / (np.std(ret5) + 1e-12)
        signal = np.concatenate([np.zeros(5), signal])
        forwards: dict[int, np.ndarray] = {}
        for h in horizons:
            fwd = np.full(len(close), np.nan)
            fwd[:-h] = (close[h:] - close[:-h]) / close[:-h] * 100.0
            forwards[h] = fwd[:len(signal)]
        report = sq.report(signal, forwards, cost_pct=0.6,
                           signal_matrix={symbol: signal.tolist()})
        st.subheader(i18n.m('{p0} — sonuçlar', p0=symbol))
        a, b, c = st.columns(3)
        ic = report["ic"]
        a.metric(i18n.m("Rank IC"), f"{ic['ic']:.4f}" if ic.get("ic") is not None else "—",
                 help=f"n={ic.get('n')}, p={ic.get('p_value')}")
        b.metric(i18n.m("Güvenilir"), "EVET" if ic.get("reliable") else "HAYIR")
        c.metric(i18n.m("Turnover"), f"{report['turnover']['turnover']:.3f}"
                 if report["turnover"].get("turnover") is not None else "—")
        st.caption(i18n.m("Sinyal bozunumu (IC eğrisi): ") +
                   ", ".join(f"{k}bar={v}" for k, v in report["decay"]["ic_curve"].items()))
        st.json(report["hit_rate"])
        with contextlib.suppress(Exception):
            st.caption(i18n.m("Veri tazeliği: ") + str(data_freshness.snapshot(symbol))[:300])
    else:
        st.info(i18n.m('Yeterli mum verisi yok (en az {p0} bar gerekli).', p0=max(horizons) + 6))
else:
    st.info(i18n.m('Analiz için sembol girip **ANALİZ ET** düğmesine basın. Sayfa açılırken ağ çağrısı yapılmaz.'))

# --- GRID kanıt özeti (reports/grid_kanit_ozet.json varsa) ---
try:
    import json as _json
    from pathlib import Path as _P

    import altair as _alt
    import pandas as _pd

    _kok = _P(__file__).resolve().parent.parent
    _ozet_yolu = _kok / "reports" / "grid_kanit_ozet.json"
    if _ozet_yolu.exists():
        _oz = _json.loads(_ozet_yolu.read_text(encoding="utf-8"))
        st.subheader(i18n.m('GRID kanıt özeti'), divider="gray")
        _k1, _k2, _k3, _k4 = st.columns(4)
        _k1.metric(i18n.m('OOS pozitif'), _oz["oos"]["pozitif"])
        _k2.metric("PBO", str(_oz["gunluk"]["pbo"]))
        _k3.metric(i18n.m("DSR (günlük)"), str(_oz["gunluk"]["dsr"]))
        _k4.metric(i18n.m('p=0,3 dolumda pozitif'), _oz["dolum"]["0.3"])
        _tf = _pd.DataFrame(
            [{"aralik": k, "dsr": v}
             for k, v in _oz["zaman_dilimi_dsr"].items()])
        st.altair_chart(
            _alt.Chart(_tf).mark_bar(color="#60A5FA").encode(
                x=_alt.X("aralik:N", title=None),
                y=_alt.Y("dsr:Q", title="DSR"),
                tooltip=["aralik", "dsr"],
            ).properties(height=180),
            use_container_width=True,
        )
        st.caption(str(_oz.get("yorum", "")))
except Exception:
    pass

# --- Kanıt raporları: reports/ klasöründeki markdown dosyaları (varsa) ---
try:
    from pathlib import Path as _P

    _kok = _P(__file__).resolve().parent.parent
    _raporlar = sorted((_kok / "reports").glob("*.md"))
    if _raporlar:
        with st.expander(i18n.m('Kanıt raporları'), expanded=False):
            _sec = st.selectbox(i18n.m('Rapor'),
                                [p.name for p in _raporlar], key="sk_rapor")
            st.markdown((_kok / "reports" / _sec).read_text(encoding="utf-8"))
except Exception:
    pass

st.caption(_ul.clean(i18n.m("Kod: ui/signal_quality.py · Testler: tests/test_signal_quality.py · "
                     "Maliyet: ui/fee_model.py (tek kaynak)")))

st.subheader(i18n.m('HAC / Newey-West doğrulaması'), divider="gray")
st.caption(i18n.m("Örtüşen forward return'ler naive t-stat'ı şişirir. HAC standart hata, ICIR, blok bootstrap ve Holm düzeltmesiyle **gerçek** anlamlılık ölçülür. Kaynak: ML4T Diagnostic, Hansen-Hodrick 1980."))
try:
    st.json({
        "HAC": "Bartlett çekirdeği, lag = horizon-1",
        "ICIR": "IC serisinin Sharpe'ı (√12 yıllıklandırma açıklayıcıdır)",
        "Bootstrap": "blok uzunluğu = horizon, %95 CI",
        "Holm": "çoklu test aile-wise FWER kontrolü",
        "kanit": "reports/HAC_SINYAL_KALITESI.md",
    })
except Exception:
    st.caption(i18n.m('HAC paneli yüklenemedi.'))

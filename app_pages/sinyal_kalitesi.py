"""Sinyal kalite analitiği — backtest öncesi bilgi taşıma testi (salt okunur).

Rank IC, yatay bazlı isabet, bozunma ve turnover ölçer. EDGE IDDIASI VERMEZ;
maliyet düşülür, küçük örneklem güvenilmez işaretlenir, canlı izin yoktur.
Ağ çağrısı yalnızca kullanıcı "ANALİZ ET" düğmesine bastığında yapılır.
"""

from __future__ import annotations

import numpy as np
import streamlit as st

from ui import signal_quality as sq

st.set_page_config(page_title="Sinyal Kalitesi", page_icon=":material/insights:", layout="wide")

st.title("Sinyal Kalitesi")
st.caption("Bir sinyal backtest'e girmeden önce gerçekten bilgi taşıyor mu? "
           "Spearman rank IC, isabet oranı, bozunma ve turnover — maliyet sonrası.")

st.error("**EDGE IDDIASI YOK · CANLI EMİR YOK** — bu ölçümler yalnızca tanısal; "
         "GO kararı laboratuvar modülündeki DSR/PBO/walk-forward kapılarıyla verilir.",
         icon=":material/lock:")

col1, col2 = st.columns([2, 1])
with col1:
    symbol = st.text_input("Sembol", value="THYAO.IS").strip().upper() or "THYAO.IS"
with col2:
    period = st.selectbox("Yataylar (gün)", [5, 10, 20], index=2)
horizons = (1, 5, 20) if period == 20 else ((1, 3, 5) if period == 5 else (1, 5, 10))

if st.button("ANALİZ ET", icon=":material/analytics:", type="primary"):
    with st.spinner("Gerçek veri alınıyor ve ölçülüyor..."):
        try:
            from ui import core, data_freshness
            frame = core.analyze_symbol(symbol)
            close = np.asarray(frame["Close"].values, dtype=float) if frame is not None else np.asarray([])
        except Exception as exc:
            close = np.asarray([])
            st.warning(f"Veri alınamadı: {type(exc).__name__}")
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
        st.subheader(f"{symbol} — sonuçlar")
        a, b, c = st.columns(3)
        ic = report["ic"]
        a.metric("Rank IC", f"{ic['ic']:.4f}" if ic.get("ic") is not None else "—",
                 help=f"n={ic.get('n')}, p={ic.get('p_value')}")
        b.metric("Güvenilir", "EVET" if ic.get("reliable") else "HAYIR")
        c.metric("Turnover", f"{report['turnover']['turnover']:.3f}"
                 if report["turnover"].get("turnover") is not None else "—")
        st.caption("Sinyal bozunumu (IC eğrisi): " +
                   ", ".join(f"{k}bar={v}" for k, v in report["decay"]["ic_curve"].items()))
        st.json(report["hit_rate"])
        try:
            st.caption("Veri tazeliği: " + str(data_freshness.snapshot(symbol))[:300])
        except Exception:
            pass
    else:
        st.info("Yeterli mum verisi yok (en az "
                f"{max(horizons) + 6} bar gerekli).")
else:
    st.info("Analiz için sembol girip **ANALİZ ET** düğmesine basın. "
            "Sayfa açılırken ağ çağrısı yapılmaz.")

from ui import user_labels as _ul
st.caption(_ul.clean("Kod: ui/signal_quality.py · Testler: tests/test_signal_quality.py · "
                     "Maliyet: ui/fee_model.py (tek kaynak)"))

st.subheader("HAC / Newey-West doğrulaması", divider="gray")
st.caption("Örtüşen forward return'ler naive t-stat'ı şişirir. HAC standart hata, "
           "ICIR, blok bootstrap ve Holm düzeltmesiyle **gerçek** anlamlılık ölçülür. "
           "Kaynak: ML4T Diagnostic, Hansen-Hodrick 1980.")
try:
    from ui import signal_quality_hac as hac
    st.json({
        "HAC": "Bartlett çekirdeği, lag = horizon-1",
        "ICIR": "IC serisinin Sharpe'ı (√12 yıllıklandırma açıklayıcıdır)",
        "Bootstrap": "blok uzunluğu = horizon, %95 CI",
        "Holm": "çoklu test aile-wise FWER kontrolü",
        "kanit": "reports/HAC_SINYAL_KALITESI.md",
    })
except Exception:
    st.caption("HAC paneli yüklenemedi.")

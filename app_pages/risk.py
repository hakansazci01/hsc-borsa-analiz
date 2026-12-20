"""Akıllı Risk & Rejim Merkezi — rejim tespiti, Kelly boyutlandırma, Monte Carlo ve portföy riski."""

from __future__ import annotations

import pandas as pd
import streamlit as st
from ui import i18n

from ui.bist_universe import load_companies, ordered_symbols
from ui.core import analysis_args, analyze_symbol
from ui.help_texts import h
from ui.live_data import BIST_SYMBOLS
from ui.risk_engine import (
    REGIME_COLORS,
    REGIME_ICONS,
    adjust_decision_for_regime,
    detect_regime,
    kelly_sizing,
    monte_carlo,
    portfolio_risk,
)

settings = st.session_state.settings
universe = load_companies()
symbols = ordered_symbols(universe)
st.subheader(i18n.m('Akıllı risk ve rejim merkezi'), divider="gray")
st.caption(
    i18n.m('Kurumsal sistemlerde kullanılan dört yöntem tek panelde: piyasa rejimi tespiti, kesirli Kelly ile pozisyon boyutu, Monte Carlo ile zarar olasılığı ve portföy risk katkısı. Tüm hesaplamalar şeffaftır ve yatırım tavsiyesi değildir.')
)

section = st.segmented_control(
    i18n.m('Bölüm'),
    ["Rejim analizi", "Kelly pozisyon", "Monte Carlo", "Portföy riski"],
    key="risk_section",
    help=i18n.m('Rejim: piyasa durumu · Kelly: pozisyon büyüklüğü · Monte Carlo: zarar olasılığı · Portföy: korelasyon ve risk katkısı.'),
)

symbol = st.selectbox(
    i18n.m('BIST sembolü'), symbols,
    format_func=lambda s: f"{s} · {universe.get(s, BIST_SYMBOLS.get(s, s))}",
    key="risk_symbol", help=h("bist_search"),
)


def _yahoo_symbol(raw: str) -> str:
    s = raw.strip().upper()
    if "." in s:
        return s
    # universe ~800 BIST hissesini içerir; curated sözlükle sınırlamak
    # çoğu sembol için geçersiz Yahoo sembolü üretiyordu.
    return s + ".IS" if s in universe and s != "BIST100" else s


args = analysis_args(settings)

if section == "Rejim analizi":
    try:
        regime = detect_regime(symbol)
    except Exception as exc:
        st.error(i18n.m('Rejim tespiti başarısız: {p0}', p0=exc), icon=":material/error:")
        st.stop()

    with st.container(border=True):
        with st.container(horizontal=True, wrap=True, vertical_alignment="bottom"):
            st.badge(
                regime["regime"], color=REGIME_COLORS[regime["regime"]],
                icon=REGIME_ICONS[regime["regime"]],
            )
            st.markdown(i18n.m('### {p0} · {p1}', p0=symbol, p1=universe.get(symbol, BIST_SYMBOLS.get(symbol, symbol))))
            st.metric(i18n.m('Rejim güveni'), i18n.m('%{p0}', p0=regime['confidence']), help=h("regime_confidence"))
        st.write(regime["advice"])
        st.caption(
            i18n.m('Yöntem: son 1 yılın günlük getirilerinden 21 günlük yıllık oynaklık serisi oluşturulur; 1-Boyutlu k-means ile düşük/yüksek oynaklık kümeleri ayrılır. Trend; SMA50/SMA200 sıralaması, 50 günlük eğim ve 20 günlük momentum ile puanlanır. Yüksek oynaklık baskın rejimi belirler.')
        )

    m1, m2, m3, m4 = st.columns(4)
    m1.metric(i18n.m("Trend skoru"), f"{regime['trend_score']:+.2f}", icon=":material/trending_up:", help=h("trend_score"))
    m2.metric(i18n.m("20 günlük momentum"), f"%{regime['momentum_20d_pct']:+.2f}", icon=":material/bolt:", help=i18n.m("Son 20 günlük getiri. Pozitif değer kısa vadeli yükseliş eğilimini gösterir."))
    m3.metric(i18n.m("50 günlük eğim"), f"%{regime['slope_50d_pct']:+.2f}", icon=":material/show_chart:", help=i18n.m("50 günlük hareketli ortalamanın son 20 gündeki değişimi. Ana eğilimin yönünü gösterir."))
    m4.metric(i18n.m("Yıllık oynaklık"), f"%{regime['volatility_annual_pct']}", icon=":material/equalizer:", help=h("volatility"))
    st.caption(
        i18n.m('Oynaklık kümeleri — düşük: %{p0} · yüksek: %{p1} · mevcut: %{p2}', p0=regime['vol_low_center'], p1=regime['vol_high_center'], p2=regime['volatility_annual_pct'])
    )

    c1, c2 = st.columns([1.4, 1], gap="medium")
    with c1:
        with st.container(border=True):
            st.subheader(i18n.m('Oynaklık geçmişi (120 gün)'), divider="gray")
            hist = pd.DataFrame({
                "Oynaklık %": regime["history"] * 100,
                "Düşük küme": regime["vol_low_center"],
                "Yüksek küme": regime["vol_high_center"],
            })
            st.line_chart(hist, alt="Son 120 günün yıllık oynaklık serisi ve rejim eşikleri")
    with c2:
        with st.container(border=True):
            st.subheader(i18n.m('Canlı karara etkisi'), divider="gray")
            ysym = _yahoo_symbol(symbol)
            try:
                res = analyze_symbol(
                    ysym, args["period"], args["interval"], args["indicators"], args["weights"],
                    args["thresholds"], args["risk"], args["backtest_cfg"], args["guards"],
                )
                from ui.trade_engine import build_decision
                frame = res.get("df")
                if frame is not None and len(frame) > 1:
                    real_change = (
                        float(frame["Close"].iloc[-1]) / float(frame["Close"].iloc[-2]) - 1
                    ) * 100
                else:
                    real_change = 0.0
                real_snap = {
                    "symbol": symbol, "name": universe.get(symbol, symbol),
                    "info": {"price": float(res["info"]["last_close"]), "change_pct": real_change},
                    "signals": {}, "news": None, "intraday": None, "fetched_at": None, "errors": [],
                }
                base = build_decision(real_snap, "Dengeli", settings["risk"])
                adj = adjust_decision_for_regime(base, regime)
                st.markdown(i18n.m('Ham karar: **{p0}** (güven %{p1}, pozisyon %{p2})', p0=base['decision'], p1=base['confidence'], p2=base['position_pct']))
                st.markdown(i18n.m('Rejime uyarlanmış: **{p0}** (güven %{p1}, pozisyon %{p2})', p0=adj['decision'], p1=adj['confidence'], p2=adj['position_pct']))
                st.caption(i18n.m('Bu uyarlama Canlı işlem sayfasındaki karara da uygulanır.'))
            except Exception as exc:
                st.caption(i18n.m('Karar karşılaştırması hesaplanamadı: {p0}', p0=exc))

elif section == "Kelly pozisyon":
    ysym = _yahoo_symbol(symbol)
    try:
        res = analyze_symbol(
            ysym, args["period"], args["interval"], args["indicators"], args["weights"],
            args["thresholds"], args["risk"], args["backtest_cfg"], args["guards"],
        )
    except Exception as exc:
        st.error(i18n.m('Backtest verisi alınamadı: {p0}', p0=exc), icon=":material/error:")
        st.stop()
    k = kelly_sizing(res["backtest"], settings["risk"])

    with st.container(border=True):
        st.subheader(i18n.m('{p0} · Kesirli Kelly analizi', p0=symbol), divider="gray")
        if not k["available"]:
            st.info(k["reason"], icon=":material/info:")
        else:
            st.caption(
                i18n.m('Kelly formülü: f = W − (1−W)/R. W kazanma olasılığı, R ortalama kazanç / ortalama kayıp. Aşırı bahis riskine karşı **yarım Kelly** kullanılır ve işlem başına **%2 sert tavan** uygulanır.')
            )
            m1, m2, m3, m4 = st.columns(4)
            trade_pnl = [
                float(t["pnl_pct"])
                for t in res["backtest"].get("trades", [])
                if str(t.get("type", "")).startswith("EXIT") and "pnl_pct" in t
            ]
            m1.metric(i18n.m("Kazanma oranı"), f"%{k['win_rate_pct']}",
                      icon=":material/verified:", help=h("win_rate"))
            m2.metric(i18n.m("Ödeme oranı (R)"), f"{k['payoff_ratio']:.2f}",
                      icon=":material/compare_arrows:", help=i18n.m("Ortalama kazancın ortalama kayba oranı. 2,0 kazançların kayıpların iki katı olduğunu gösterir."))
            m3.metric(i18n.m("Beklenti / işlem"), f"%{k['expectancy_pct']:+.2f}",
                      icon=":material/calculate:", chart_data=trade_pnl or None,
                      chart_type="bar", help=i18n.m("Her işlemde beklenen ortalama getiri. Negatifse strateji uzun vadede zarar eder."))
            m4.metric(i18n.m("İşlem sayısı"), k["trades"],
                      icon=":material/format_list_numbered:", help=i18n.m("Kelly hesabında kullanılan kapanmış backtest işleminin sayısı."))

            c1, c2 = st.columns([1, 1.2], gap="medium")
            with c1:
                st.dataframe(
                    pd.DataFrame([
                        {i18n.m("Ölçü"): i18n.m("Ham Kelly"), i18n.m("Değer"): f"%{k['kelly_pct']}"},
                        {i18n.m("Ölçü"): i18n.m("Yarım Kelly"), i18n.m("Değer"): f"%{k['half_kelly_pct']}"},
                        {i18n.m("Ölçü"): i18n.m("Sert tavan"), i18n.m("Değer"): f"%{k['hard_cap_pct']:.0f}"},
                        {i18n.m("Ölçü"): i18n.m("Önerilen risk"), i18n.m("Değer"): f"%{k['suggested_risk_pct']}"},
                        {i18n.m("Ölçü"): i18n.m("Önerilen pozisyon"), i18n.m("Değer"): f"%{k['suggested_position_pct']}"},
                        {i18n.m("Ölçü"): i18n.m("Mevcut sabit pozisyon"), i18n.m("Değer"): f"%{k['current_position_pct']}"},
                        {i18n.m("Ölçü"): i18n.m("Önerilen tutar"), i18n.m("Değer"): f"{k['suggested_amount']:,.0f}"},
                    ]),
                    hide_index=True, alt=i18n.m("Kelly kriteri pozisyon boyutlandırma sonuçları"),
                )
            with c2:
                comp = pd.DataFrame({
                    "Seçenek": ["Mevcut sabit", "Kelly önerisi", "Risk tavanı"],
                    "Sermaye %": [k["current_position_pct"], k["suggested_position_pct"], 100 / max(int(settings["risk"]["max_positions"]), 1)],
                })
                st.bar_chart(comp, x="Seçenek", y="Sermaye %", alt="Mevcut ve Kelly önerilen pozisyon büyüklükleri")
            if k["kelly_pct"] <= 0:
                st.warning(
                    i18n.m("Stratejinin bu hisse üzerindeki beklentisi negatif: Kelly payı sıfır. Kurumsal yaklaşımda bu durumda işlem açılmaz; sinyal 'AL' bile olsa risk yönetimi devreye girer."),
                    icon=":material/gpp_maybe:",
                )
            st.caption(
                i18n.m('Ortalama kazanç %{p0}, ortalama kayıp %{p1}. Pozisyon, stop mesafesi ({p2:.0f}%) ve azami açık pozisyon ({p3}) sınırıyla da sınırlandırıldı.', p0=k['avg_win_pct'], p1=k['avg_loss_pct'], p2=settings['risk']['stop_loss_pct'] * 100, p3=settings['risk']['max_positions'])
            )

elif section == "Monte Carlo":
    ysym = _yahoo_symbol(symbol)
    try:
        res = analyze_symbol(
            ysym, args["period"], args["interval"], args["indicators"], args["weights"],
            args["thresholds"], args["risk"], args["backtest_cfg"], args["guards"],
        )
    except Exception as exc:
        st.error(i18n.m('Backtest verisi alınamadı: {p0}', p0=exc), icon=":material/error:")
        st.stop()
    sims = st.slider(i18n.m('Simülasyon sayısı'), 500, 5000, 2000, 500, key="mc_sims", help=h("simulations"))
    mc = monte_carlo(res["backtest"], settings["risk"], simulations=sims)

    with st.container(border=True):
        st.subheader(i18n.m('{p0} · Monte Carlo risk projeksiyonu', p0=symbol), divider="gray")
        if mc is None:
            st.info(i18n.m('Simülasyon için en az 3 kapanmış işlem gerekir.'), icon=":material/info:")
        else:
            st.caption(
                i18n.m("{p0} geçmiş işlemin getirisi rastgele yeniden örneklenip {p1:,} olası gelecek senaryosu oluşturuldu (bootstrap, tohum=42). Her senaryoda sermayenin %{p2}'i riske atıldı.", p0=mc['trade_count'], p1=mc['simulations'], p2=mc['position_size_pct'])
            )
            from ui.methodology import simulation_notes

            simulation_notes(
                "Monte Carlo metodolojisi — girdiler gerçek",
                f"{symbol} için {args['period']} / {args['interval']} gerçek OHLCV verisinden "
                "çalıştırılan backtest'in kapanmış işlemleri",
                f"{mc['trade_count']} gerçek işlem getirisi · {mc['simulations']:,} senaryo · sabit tohum 42 (tekrarlanabilir)",
                "Geçmiş işlem dağılımı geleceği garanti etmez; kuyruk riski ve veri gecikmesi ayrıca değerlendirilmelidir.",
            )
            m1, m2, m3, m4 = st.columns(4)
            m1.metric(i18n.m("Zarar olasılığı"), f"%{mc['prob_loss_pct']}", icon=":material/warning:", help=h("monte_carlo"))
            m2.metric(i18n.m("VaR %95"), f"%{mc['var95_pct']}", icon=":material/shield:", help=h("var95"))
            m3.metric(i18n.m("CVaR %95"), f"%{mc['cvar95_pct']}", icon=":material/gpp_maybe:", help=h("cvar95"))
            m4.metric(i18n.m("Medyan getiri"), f"%{mc['median_return_pct']:+.2f}", icon=":material/percent:", help=i18n.m("Tüm senaryoların ortanca getirisi. Yarısı daha iyi, yarısı daha kötü sonuçlandı demektir."))

            m5, m6, m7 = st.columns(3)
            m5.metric(i18n.m("En iyi senaryo"), f"%{mc['best_pct']:+.1f}", icon=":material/arrow_upward:", help=i18n.m("Simülasyonlar içindeki en yüksek getiri; tek bir iyimser senaryodur."))
            m6.metric(i18n.m("En kötü senaryo"), f"%{mc['worst_pct']:+.1f}", icon=":material/arrow_downward:", help=i18n.m("Simülasyonlar içindeki en kötü getiri; kuyruk riskini gösterir."))
            m7.metric(i18n.m("Medyan maks. düşüş"), f"%{mc['median_max_dd_pct']}", icon=":material/trending_down:", help=h("max_drawdown"))

            dist = pd.cut(pd.Series(mc["distribution"]), bins=36)
            hist = pd.DataFrame({
                "Getiri %": [interval.mid * 100 - 100 for interval in dist.cat.categories],
                "Senaryo": dist.value_counts().sort_index().values,
            })
            st.bar_chart(hist, x="Getiri %", y="Senaryo", alt="Monte Carlo simülasyonlarının getiri dağılımı")
            st.caption(
                i18n.m("VaR %95: en kötü %5'lik dilimdeki kayıp. CVaR %95: o dilimin ortalaması (beklenen kayıp). Geçmiş işlem dağılımı geleceği garanti etmez.")
            )

else:
    try:
        frames = []
        for sym in settings["symbols"]:
            r = analyze_symbol(
                sym, args["period"], args["interval"], args["indicators"], args["weights"],
                args["thresholds"], args["risk"], args["backtest_cfg"], args["guards"],
            )
            close = r["df"]["Close"].astype(float)
            frames.append(close.pct_change().rename(sym))
        returns = pd.concat(frames, axis=1, sort=False)
        pr = portfolio_risk(returns)
    except Exception as exc:
        st.error(i18n.m('Portföy riski hesaplanamadı: {p0}', p0=exc), icon=":material/error:")
        st.stop()

    with st.container(border=True):
        st.subheader(i18n.m('İzleme listesi portföy riski'), divider="gray")
        if pr is None:
            st.info(i18n.m('Korelasyon için en az 2 hisse ve 30 günlük ortak veri gerekir.'), icon=":material/info:")
        else:
            m1, m2, m3 = st.columns(3)
            m1.metric(i18n.m("Portföy yıllık oynaklık"), f"%{pr['portfolio_vol_pct']}", help=h("volatility"))
            m2.metric(i18n.m("Çeşitlendirme skoru"), f"%{pr['diversification_score']}", help=h("diversification"))
            m3.metric(i18n.m("Ortalama korelasyon"), f"{pr['avg_correlation']:.2f}", help=h("correlation"))

            c1, c2 = st.columns([1, 1], gap="medium")
            with c1:
                st.subheader(i18n.m('Korelasyon matrisi'), divider="gray")
                corr_long = pr["correlation"].reset_index().melt(
                    id_vars="index", var_name="Hisse2", value_name="Korelasyon"
                ).rename(columns={"index": "Hisse1"})
                import altair as alt
                heat = (
                    alt.Chart(corr_long)
                    .mark_rect()
                    .encode(
                        x=alt.X("Hisse1:N", title=None),
                        y=alt.Y("Hisse2:N", title=None),
                        color=alt.Color(
                            "Korelasyon:Q",
                            scale=alt.Scale(domain=[-1, 1], scheme="redyellowgreen"),
                        ),
                        tooltip=["Hisse1:N", "Hisse2:N", alt.Tooltip("Korelasyon:Q", format=".2f")],
                    )
                    .properties(height=260)
                )
                st.altair_chart(heat, alt="İzleme listesindeki hisselerin korelasyon matrisi")
            with c2:
                st.subheader(i18n.m('Risk katkısı'), divider="gray")
                contrib = pd.DataFrame(
                    [{"Hisse": k, "Risk katkısı %": v} for k, v in pr["risk_contributions"].items()]
                ).sort_values("Risk katkısı %", ascending=False)
                st.dataframe(
                    contrib, hide_index=True, alt=i18n.m("Hisselerin portföy riskine katkısı"),
                    column_config={i18n.m("Risk katkısı %"): st.column_config.NumberColumn(help=h("risk_contribution"))},
                )
                st.caption(i18n.m('Eşit ağırlık varsayılır. Yüksek korelasyon, çeşitlendirme faydasını azaltır.'))

st.container(height=1, border=False)
with st.container(border=True):
    st.subheader(i18n.m('Risk kuralları ve devre kesici'), divider="gray")
    risk = settings["risk"]
    st.table({
        i18n.m("İşlem başına azami risk"): f"%{risk['stop_loss_pct']*100:.0f} stop-loss",
        i18n.m("Pozisyon büyüklüğü"): f"%{risk['position_size_pct']*100:.0f} sermaye",
        i18n.m("Azami açık pozisyon"): str(risk["max_positions"]),
        i18n.m("Başlangıç sermayesi"): f"{risk['initial_capital']:,.0f}",
        i18n.m("Uygulanan tavan"): i18n.m("%2 sermaye / işlem (Kelly + sert cap)"),
    }, border="horizontal", width="content",
       alt=i18n.m("Risk kuralları: işlem başına stop-loss yüzdesi, pozisyon büyüklüğü, azami açık pozisyon sayısı, başlangıç sermayesi ve Kelly sonrası sert tavan."))
    st.caption(
        i18n.m("Rejim motoru yüksek oynaklık veya düşüş rejiminde pozisyon önerisini otomatik azaltır; güven eşiği altındaki AL sinyallerini BEKLE'ye çevirir. Ayarlar sayfasından limitleri değiştirebilirsiniz.")
    )

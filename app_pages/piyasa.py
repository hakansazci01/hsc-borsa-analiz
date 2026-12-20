"""Piyasa analizi: tüm izleme listesinin taranması ve akıllı sinyal paneli."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from ui import breadth, components, event_risk, insights
from ui.core import analysis_args, analyze_symbol, scan_market
from ui.economic_calendar import today_events
from ui.help_texts import h
from ui.signal_display import lamp_row
from ui import i18n

settings = st.session_state.settings
args = analysis_args(settings)
profile = settings["profile"]

with st.container(horizontal=True, horizontal_alignment="right"):
    st.caption(i18n.m('Analiz aralığı: **{p0} / {p1}** · Profil: **{p2}**', p0=args['period'], p1=args['interval'], p2=profile))
    if st.button(i18n.m('Verileri yenile'), icon=":material/refresh:", key="refresh_scan", help=h("instant_analysis")):
        scan_market.clear()
        analyze_symbol.clear()
        st.rerun()

results = list(
    scan_market(
        tuple(settings["symbols"]),
        args["period"], args["interval"], args["indicators"], args["weights"],
        args["thresholds"], args["risk"], args["backtest_cfg"], args["guards"],
    )
)
summary = insights.market_summary(results, profile)

# ---- Üst özet kartları (ikon + mini grafik) ----
al_spark = [
    1 if r.get("info", {}).get("signal") in ("STRONG_BUY", "BUY") else 0
    for r in results
]
sat_spark = [
    1 if r.get("info", {}).get("signal") in ("STRONG_SELL", "SELL") else 0
    for r in results
]
conf_spark = [
    insights.confidence(r["info"], r["backtest"])
    for r in results if "info" in r
]
with st.container(horizontal=True, wrap=True):
    st.metric(i18n.m('Taranan hisse'), summary["total"], border=True,
              icon=":material/leaderboard:", help=h("symbols"))
    st.metric(i18n.m('AL sinyali'), summary["buy_count"], border=True,
              icon=":material/trending_up:", chart_data=al_spark,
              chart_type="bar", help=h("signal"))
    st.metric(i18n.m('SAT sinyali'), summary["sell_count"], border=True,
              icon=":material/trending_down:", chart_data=sat_spark,
              chart_type="bar", help=h("signal"))
    st.metric(i18n.m('Ortalama güven'), i18n.m('%{p0}', p0=summary['avg_confidence']), border=True,
              icon=":material/speed:", chart_data=conf_spark,
              chart_type="line", help=h("confidence"))

st.container(height=1, border=False)

# ---- Akıllı öneri ----
with st.container(border=True):
    st.subheader(i18n.m('Akıllı öneri'), divider="gray")
    pick = summary["pick"]
    if pick:
        pick_bt = next(
            r["backtest"] for r in results
            if r.get("info", {}).get("symbol") == pick["symbol"]
        )
        rec = insights.recommendation(pick["info"], pick_bt, profile, settings["risk"])
        with st.container(horizontal=True, vertical_alignment="bottom"):
            lamp_row({"decision": rec["action"], "confidence": rec["confidence"]})
            st.markdown(i18n.m('### {p0}', p0=pick['symbol']))
            st.markdown(i18n.m('**{p0}** · Güven skoru **%{p1}**', p0=insights.signal_label(pick['info']['signal']), p1=pick['confidence']))
        st.write(rec["rationale"])
        with st.container(horizontal=True, horizontal_alignment="right"):
            if st.button(i18n.m('Hisse detayını aç'), icon=":material/open_in_new:", key="pick_detail", help=i18n.m('Seçilen hissenin grafik ve gösterge detaylarına geçer.')):
                st.session_state.selected_symbol = pick["symbol"]
                st.switch_page(i18n.m('app_pages/hisse.py'))
    else:
        st.info(
            i18n.m('Şu anda seçtiğiniz risk profiline uyan güçlü bir AL sinyali bulunmuyor. Puanlar değiştiğinde burada yeni bir öneri görünecek.'),
            icon=":material/info:",
        )

# ---- Sinyal tablosu + puan grafiği ----
left, right = st.columns([1.7, 1], gap="medium")
with left:
    st.subheader(i18n.m('Sinyal paneli'))
    rows: list[dict] = []
    for r in results:
        if "error" in r:
            rows.append({"Hisse": r["symbol"], "Sinyal": "VERİ HATASI", "Puan": 0,
                         "Fiyat": None, "RSI": None, "Güven": None, "Getiri %": None,
                         "Kazanma %": None, "Maks. düşüş %": None, "Detay": r["symbol"]})
            continue
        info, bt = r["info"], r["backtest"]
        rows.append({
            "Hisse": info["symbol"],
            "Sinyal": insights.signal_label(info["signal"]),
            "Puan": float(info["score"]),
            "Fiyat": float(info["last_close"]),
            "RSI": float(info["rsi"]),
            "Güven": insights.confidence(info, bt),
            "Getiri %": float(bt.get("total_return_pct", 0)),
            "Kazanma %": float(bt.get("win_rate_pct", 0)),
            "Maks. düşüş %": float(bt.get("max_drawdown_pct", 0)),
            "Detay": info["symbol"],
        })
    if not rows:
        st.info(i18n.m('İzleme listesi boş. Ayarlar sayfasından en az bir hisse ekleyin.'), icon=":material/info:")
        st.stop()
    table = pd.DataFrame(rows)

    def _set_detail() -> None:
        click = st.session_state.get("row_action")
        if click:
            st.session_state.selected_symbol = click.label
            st.session_state.detail_requested = True

    def _signal_color(val: str) -> str:
        palette = {
            "Güçlü AL": "#065F46", "AL": "#059669", "NÖTR": "#475569",
            "SAT": "#DC2626", "Güçlü SAT": "#991B1B", "VERİ HATASI": "#7C2D12",
        }
        color = palette.get(val, "#475569")
        return f"background-color: {color}; color: white; font-weight: 600; text-align: center;"

    styled = table.style.map(_signal_color, subset=["Sinyal"])
    st.dataframe(
        styled,
        hide_index=True,
        column_config={
            i18n.m("Sinyal"): st.column_config.TextColumn(i18n.m("Sinyal"), width="small", help=h("signal")),
            i18n.m("Puan"): st.column_config.NumberColumn(i18n.m("Puan"), format="%.2f", help=h("score")),
            i18n.m("Fiyat"): st.column_config.NumberColumn(i18n.m("Fiyat"), format="%.2f", help=h("last_close")),
            "RSI": st.column_config.NumberColumn("RSI", format="%.1f", help=h("rsi")),
            i18n.m("Güven"): st.column_config.ProgressColumn(i18n.m("Güven"), min_value=0, max_value=100, format="%d", help=h("confidence")),
            i18n.m("Getiri %"): st.column_config.NumberColumn(i18n.m("Getiri %"), format="%.1f", help=i18n.m("Backtest boyunca kurgusal sermayenin toplam yüzde değişimi.")),
            i18n.m("Kazanma %"): st.column_config.NumberColumn(i18n.m("Kazanma %"), format="%.1f", help=h("win_rate")),
            i18n.m("Maks. düşüş %"): st.column_config.NumberColumn(i18n.m("Maks. düşüş %"), format="%.1f", help=h("max_drawdown")),
            i18n.m("Detay"): st.column_config.ButtonColumn(i18n.m("Detay"), on_click=_set_detail, key="row_action", type="secondary", help=i18n.m("Bu hissenin detay sayfasına gider.")),
        },
        alt=i18n.m("Hisse sinyalleri, puanlar ve backtest özet metrikleri"),
    )
    if st.session_state.pop("detail_requested", False):
        st.switch_page(i18n.m('app_pages/hisse.py'))

with right:
    st.subheader(i18n.m('Puan dağılımı'))
    components.score_chart(results)
    st.caption(i18n.m('Puan -5 (güçlü sat) ile +5 (güçlü al) arasında değişir.'))

# Piyasa genişliği en sonda: yavaş ağ taraması ana içeriği geciktirmesin.
with st.container(border=True, key="piyasa_breadth"):
    st.subheader(i18n.m('Piyasa genişliği'), divider="gray")
    event_risk.render(event_risk.assess())
    # borsapy taraması ~4,5 sn/hisse: 800 hisse saatler alıyor. Örneklem ve
    # zaman aşımı olsa da sayfayı bloklamaması için kullanıcı isteğine bağlı.
    if "breadth_sonuc" not in st.session_state:
        st.session_state.breadth_sonuc = None
    if st.button(i18n.m('Genişliği hesapla (yavaş tarama; önbellekli)'), key="breadth_hesapla",
                 icon=":material/query_stats:",
                 help=i18n.m('BIST evreninden yayılmış örneklem taranır; sonuç 5 dk önbellekte.')):
        with st.spinner(i18n.m('Piyasa genişliği hesaplanıyor...')):
            st.session_state.breadth_sonuc = breadth.compute()
    if st.session_state.breadth_sonuc:
        breadth.render(st.session_state.breadth_sonuc)
    else:
        st.caption(i18n.m('Tarama yavaş olduğu için isteğe bağlı; düğmeye basınca hesaplanır.'))

with st.expander(i18n.m('Ekonomik takvim (bugün)'), icon=":material/calendar_month:"):
    events = today_events()
    if events:
        st.caption(i18n.m('Türkiye ve yüksek/orta önemli olaylar üstte. Veri: borsapy EconomicCalendar.'))
        st.dataframe(events, hide_index=True, alt=i18n.m("Bugünün ekonomik olay takvimi"))
    else:
        st.caption(i18n.m('Bugün için ekonomik olay bulunamadı.'))

with st.expander(i18n.m('Bu sinyaller nasıl üretiliyor?'), icon=":material/help:"):
    st.markdown(
        i18n.m('Her hisse için RSI, MACD, trend (SMA50/SMA200), Bollinger bantları, Stokastik, OBV ve VWAP göstergeleri ayrı ayrı puanlanır. Ağırlıklı toplam -5..+5 aralığına çevrilir ve AL / SAT / NÖTR olarak sınıflandırılır. **Güven skoru** ise sinyal gücünü, göstergelerin birbirini onaylamasını ve geçmiş test performansını birleştirir. Detaylar **Hisse detayı** sayfasındadır.')
    )

"""Canlı işlem masası: gerçek BIST verisi, KAP haberleri ve anlık AL/BEKLE/SAT kararı."""

from __future__ import annotations

import json
import os
import time
from datetime import datetime
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from ui import (
    autonomous,
    binance_tr_bot,
    broker,
    live_bot,
    live_guard,
    quant_lab,
    tr_journal,
    tr_monitor,
    tr_scalper,
)
from ui.bist_universe import load_companies, ordered_symbols, search_symbols
from ui.components import real_money_warning
from ui.help_texts import h
from ui.live_data import STRATEGIES, get_live_snapshot, scan_bist
from ui.market_session import status as session_status
from ui.order_ticket import build_ticket, render_ticket
from ui.paper import open_position
from ui.risk_engine import REGIME_COLORS, adjust_decision_for_regime, detect_regime
from ui.signal_display import render_signal_panel
from ui.stream import is_stream_alive
from ui.trade_engine import build_decision
from ui import i18n

settings = st.session_state.settings
if "live_decisions" not in st.session_state:
    st.session_state.live_decisions = []

universe = load_companies()
st.subheader(i18n.m('Canlı işlem masası'), divider="gray")
st.caption(
    i18n.m("BIST'te kayıtlı **{p0} şirket** otomatik yüklenir. Seçtiğiniz hisse için gerçek fiyat (WebSocket akışı), KAP bildirimleri ve 9 zaman dilimindeki teknik sinyaller anında analiz edilir. Ücretsiz akış ~15 dakika gecikmelidir. Panel **aracı kuruma emir göndermez**, karar desteği sağlar.", p0=len(universe))
)

query = st.text_input(
    i18n.m('Hisse ara (sembol veya şirket adı)'),
    placeholder=i18n.m('Örn. THYAO, banka, asel'),
    key="live_search",
    help=h("bist_search"),
)
options = search_symbols(universe, query)
if not options:
    options = ordered_symbols(universe)[:60]

controls = st.container(horizontal=True, vertical_alignment="bottom")
with controls:
    symbol = st.selectbox(
        i18n.m('BIST sembolü'),
        options=options,
        format_func=lambda s: f"{s} · {universe.get(s, s)}",
        key="live_symbol",
        help=h("bist_search"),
    )
    strategy = st.segmented_control(
        i18n.m('Strateji'), list(STRATEGIES), key="live_strategy", default="Dengeli", help=h("strategy")
    )
    news_weight = st.slider(
        i18n.m('Haber etkisi %'), 0, 50, 25, 5, key="live_news_weight",
        help=h("news_weight"),
    )
    auto_refresh = st.toggle(i18n.m('Otomatik yenile'), value=True, key="live_auto", help=h("auto_refresh"))
    if st.button(i18n.m('Anlık analiz'), icon=":material/bolt:", key="live_instant", help=h("instant_analysis")):
        get_live_snapshot.clear()
        detect_regime.clear()
        st.rerun()

st.caption(
    i18n.m('Canlı akış: {p0} · Kaynaklar: TradingView WebSocket + KAP + borsapy', p0='bağlı' if is_stream_alive() else 'yedek mod')
)
real_money_warning(compact=True)


def _render_panel(symbol: str, strategy: str, news_weight: int, risk: dict) -> None:
    try:
        snap = get_live_snapshot(symbol)
    except Exception as exc:
        st.error(i18n.m('{p0} için canlı veri alınamadı: {p1}', p0=symbol, p1=exc), icon=":material/error:")
        return

    decision = build_decision(snap, strategy, risk, news_weight / 100.0)
    try:
        regime = detect_regime(symbol)
        decision = adjust_decision_for_regime(decision, regime)
    except Exception:
        regime = None
    info = snap.get("info", {})
    fetched = snap.get("fetched_at")
    fetched_text = fetched.strftime("%d.%m.%Y %H:%M:%S") if isinstance(fetched, datetime) else "—"

    with st.container(horizontal=True, horizontal_alignment="right"):
        session = str(info.get("session") or "—")
        session_tr = {"regular": "Seans açık", "out_of_session": "Seans kapalı", "premarket": "Seans öncesi"}.get(session, session)
        st.caption(
            i18n.m('Son veri: **{p0}** · Fiyat: **{p1}** · Seans: **{p2}** · Kotasyon saati: **{p3}**', p0=fetched_text, p1=snap.get('quote_source', '—'), p2=session_tr, p3=info.get('quote_time') or '—')
        )
        if st.button(i18n.m('Şimdi yenile'), icon=":material/refresh:", key="live_refresh", help=h("instant_analysis")):
            get_live_snapshot.clear()
            st.rerun()

    if snap.get("errors"):
        with st.expander(i18n.m('Veri uyarıları'), icon=":material/warning:"):
            for err in snap["errors"]:
                st.caption(i18n.m('- {p0}', p0=err))

    # ---- Karar kartı ----
    with st.container(border=True, key="decision_card"):
        d = decision["decision"]
        st.subheader(i18n.m('{p0} · {p1}', p0=symbol, p1=decision['name']), divider="gray")
        if regime:
            st.badge(
                i18n.m('Rejim: {p0}', p0=regime['regime']),
                color=REGIME_COLORS.get(regime["regime"], "gray"),
                help=h("regime"),
            )
        render_signal_panel(decision, snap, decision.get("volatility_pct"))
        st.caption(
            f"Strateji: {strategy} · Teknik skor: {decision['technical']['score']:+.2f} · "
            f"Haber skoru: {decision['news']['score']:+.2f} · Karar skoru: {decision['score']:+.2f}"
            + (f" · Rejim güveni: %{regime['confidence']}" if regime else "")
        )
        if regime:
            st.caption(i18n.m('Rejim uyarlaması: {p0}', p0=regime['advice']))

        if decision["reasons"]:
            st.markdown(i18n.m('**Karar gerekçeleri**'))
            for reason in decision["reasons"][:8]:
                icon = ":material/arrow_upward:" if reason["tone"] == "positive" else (
                    ":material/arrow_downward:" if reason["tone"] == "negative" else ":material/remove:"
                )
                st.markdown(i18n.m('- {p0} **{p1}:** {p2}', p0=icon, p1=reason['source'], p2=reason['text']))
        else:
            st.caption(i18n.m('Teknik sinyal veya haber bulunamadı; karar nötr kabul edildi.'))

        if d in ("AL", "SAT"):
            st.divider()
            c1, c2, c3, c4 = st.columns(4)
            c1.metric(i18n.m("Giriş fiyatı"), f"{decision['price']:,.2f}",
                      icon=":material/login:", help=h("last_close"))
            c2.metric(i18n.m("Stop"), f"{decision['stop']:,.2f}",
                      icon=":material/shield:", help=h("stop_loss"))
            c3.metric(i18n.m("Hedef"), f"{decision['target']:,.2f}",
                      icon=":material/flag:", help=h("take_profit"))
            c4.metric(i18n.m("Önerilen pozisyon"), f"%{decision['position_pct']}",
                      icon=":material/pie_chart:", help=h("position_size"))

    # ---- Özet metrikler ----
    with st.container(key="live_market"):
        intraday_data = snap.get("intraday")
        price_spark = (
            intraday_data["Close"].tail(40).astype(float).tolist()
            if intraday_data is not None and not getattr(intraday_data, "empty", True)
            else []
        )
        k1, k2, k3, k4 = st.columns(4)
        k1.metric(
            i18n.m("Son fiyat"), f"{info.get('price') or 0:,.2f} ₺",
            delta=f"{decision['change_pct']:+.2f}%",
            icon=":material/show_chart:", chart_data=price_spark or None,
            chart_type="line", help=h("last_close"),
        )
        vol = info.get("volume")
        k2.metric(i18n.m("Hacim"), f"{vol:,.0f}" if vol else "—",
                  icon=":material/bar_chart:", help=h("volume"))
        k3.metric(i18n.m("Gün aralığı"), f"{info.get('low') or 0:,.2f} - {info.get('high') or 0:,.2f}",
                  icon=":material/swap_vert:", help=h("last_close"))
        k4.metric(i18n.m("5 dk oynaklık"), f"%{decision['volatility_pct']}" if decision["volatility_pct"] else "—",
                  icon=":material/bolt:", help=h("volatility"))

    # ---- Grafik / sinyaller / haberler ----
    left, right = st.columns([1.4, 1], gap="medium")
    with left:
        with st.container(border=True):
            st.subheader(i18n.m('Gün içi fiyat (5 dk)'), divider="gray")
            intraday = snap.get("intraday")
            if intraday is not None and not getattr(intraday, "empty", True):
                dframe = intraday.reset_index()
                dframe = dframe.rename(columns={dframe.columns[0]: "Tarih"})
                dframe["Tarih"] = pd.to_datetime(dframe["Tarih"])
                chart = (
                    alt.Chart(dframe.tail(130))
                    .mark_line(color="#60A5FA", strokeWidth=1.8)
                    .encode(
                        x=alt.X("Tarih:T", title=None),
                        y=alt.Y("Close:Q", title="Fiyat (₺)", scale=alt.Scale(zero=False)),
                        tooltip=[
                            alt.Tooltip("Tarih:T", title="Saat", format="%d.%m %H:%M"),
                            alt.Tooltip("Close:Q", title="Kapanış", format=",.2f"),
                        ],
                    )
                    .properties(height=250)
                    .interactive()
                )
                st.altair_chart(chart, alt=f"{symbol} gün içi 5 dakikalık fiyat grafiği")
            else:
                st.caption(i18n.m('Gün içi veri bulunamadı.'))
        with st.container(border=True):
            st.subheader(i18n.m('Zaman dilimi sinyalleri'), divider="gray")
            tf = pd.DataFrame(decision["technical"]["timeframes"])
            if not tf.empty:
                def _tf_color(val: str) -> str:
                    palette = {
                        "Güçlü AL": "#065F46", "AL": "#059669", "Nötr": "#475569",
                        "SAT": "#DC2626", "Güçlü SAT": "#991B1B",
                    }
                    return f"background-color: {palette.get(val, '#475569')}; color: white; font-weight: 600;"
                st.dataframe(
                    tf.style.map(_tf_color, subset=["recommendation"]),
                    hide_index=True,
                    column_config={
                        "timeframe": st.column_config.TextColumn(i18n.m("Zaman"), help=h("timeframe")),
                        "recommendation": st.column_config.TextColumn(i18n.m("Sinyal"), help=h("recommendation")),
                        "buy": st.column_config.NumberColumn("AL", help=i18n.m("Bu zaman dilimindeki AL yönlü gösterge sayısı.")),
                        "sell": st.column_config.NumberColumn("SAT", help=i18n.m("Bu zaman dilimindeki SAT yönlü gösterge sayısı.")),
                        "neutral": st.column_config.NumberColumn(i18n.m("Nötr"), help=i18n.m("Yön vermeyen gösterge sayısı.")),
                        "weight": st.column_config.NumberColumn(i18n.m("Ağırlık"), help=h("weight")),
                    },
                    alt=i18n.m("Zaman dilimlerine göre teknik alım satım sinyalleri"),
                )
    with right:
        with st.container(border=True):
            st.subheader(i18n.m('İnternet verileri · KAP haberleri'), divider="gray")
            news_items = decision["news"]["items"]
            if news_items:
                news_df = pd.DataFrame(news_items)[["date", "title", "tone"]]
                news_df = news_df.rename(columns={"date": "Tarih", "title": i18n.m("Başlık"), "tone": "Etki"})
                news_df["Etki"] = news_df["Etki"].map(
                    {"positive": "OLUMLU", "negative": "OLUMSUZ", "neutral": "NÖTR"}
                )
                st.dataframe(
                    news_df,
                    hide_index=True,
                    column_config={
                        i18n.m("Başlık"): st.column_config.TextColumn(width="large", help=h("news")),
                        i18n.m("Etki"): st.column_config.TextColumn(help=h("news_impact")),
                        i18n.m("Tarih"): st.column_config.TextColumn(help=i18n.m("KAP bildiriminin yayın tarihi.")),
                    },
                    height=310,
                    alt=i18n.m("KAP ve şirket haberleri ile duyarım etkileri"),
                )
                links = [i for i in news_items if i["url"]][:5]
                if links:
                    st.caption(i18n.m('Haber bağlantıları'))
                    for item in links:
                        st.markdown(i18n.m('- [{p0}]({p1})', p0=item['title'][:60], p1=item['url']))
            else:
                st.caption(i18n.m('Bu sembol için güncel haber bulunamadı.'))

    # ---- Manuel emir taslağı ----
    with st.expander(i18n.m("Manuel emir taslağı (broker'a elle giriş için)"), icon=":material/receipt:"):
        ticket = build_ticket(decision, snap, risk, settings["profile"])
        render_ticket(ticket)
        session = session_status()
        if not session["in_session"]:
            st.caption(i18n.m(':material/warning: {p0} Kurgusal işlem yalnızca seans içinde açılabilir.', p0=session['detail']))
        if ticket["qty"] > 0 and st.button(
            i18n.m('Kurgusal pozisyon aç'),
            key=f"paper_open_live_{symbol}",
            icon=":material/add_circle:",
            disabled=not session["in_session"] or decision.get("decision") != "AL",
            help=i18n.m('Sinyali kurgusal portföyünüze ekler; gerçek emir gönderilmez. Yalnızca seans içinde ve AL sinyalinde.'),
        ):
            open_position(
                st.session_state.user, symbol, ticket["qty"], ticket["price"],
                ticket["stop"], ticket["target"], decision.get("confidence", 0),
                f"Canlı sinyal: {decision['decision']}",
            )
            st.toast(
                i18n.m('{p0} kurgusal pozisyon açıldı. SAT önerilerini Hesabım sayfasında görebilirsiniz.', p0=symbol),
                icon=":material/check:",
            )

    # ---- Karar geçmişi ----
    hist = st.session_state.live_decisions
    last = hist[-1] if hist else None
    now = datetime.now()
    if (
        not last
        or last["Sembol"] != symbol
        or last["Karar"] != d
        or (now - last["time"]).total_seconds() > 300
    ):
        hist.append({
            "Zaman": now.strftime("%H:%M:%S"),
            "Sembol": symbol,
            "Karar": d,
            "Güven": decision["confidence"],
            "Fiyat": decision["price"],
            "time": now,
        })
        st.session_state.live_decisions = hist[-30:]

    with st.expander(i18n.m('Bu oturumdaki kararlar'), icon=":material/history:"):
        log = pd.DataFrame(
            [{k: v for k, v in h.items() if k != "time"} for h in reversed(st.session_state.live_decisions)]
        )
        if not log.empty:
            st.dataframe(log, hide_index=True, alt=i18n.m("Oturum boyunca üretilen AL SAT kararları"))


if auto_refresh:
    @st.fragment(run_every="60s")
    def _auto_panel(sym: str, strat: str, weight: int, risk: dict) -> None:
        _render_panel(sym, strat, weight, risk)

    _auto_panel(symbol, strategy or "Dengeli", news_weight, settings["risk"])
else:
    _render_panel(symbol, strategy or "Dengeli", news_weight, settings["risk"])

# ---- GERÇEK PARA: varsayılan olarak tamamen kilitli ----
with st.expander(i18n.m('GERÇEK PARA emir (varsayılan KAPALI)'), icon=":material/lock:"):
    st.error(
        i18n.m('Bu özellik **gerçek para** ile emir gönderebilir. Uygulama gerçek para için **onaylanmamıştır**; yasal/broker önkoşulları tamamlanmadan açmayın. Tüm kilitler sağlanmadan hiçbir ağ çağrısı yapılmaz.'),
        icon=":material/warning:",
    )
    cfg_live = live_guard.config(settings)
    st.caption(
        i18n.m("Kilit durumu: ")
        + (i18n.m("✅ açık") if cfg_live.get("enabled") else i18n.m("❌ config.yaml live_trading.enabled = false"))
        + " · "
        + (i18n.m("✅ HSC_LIVE_ARMED=YES") if os.environ.get("HSC_LIVE_ARMED") == "YES"
           else i18n.m("❌ HSC_LIVE_ARMED ortam değişkeni yok"))
        + " · "
        + (i18n.m("✅ canlı broker anahtarı var") if broker.live_configured()
           else i18n.m("❌ canlı broker anahtarı yok"))
    )
    phrase = st.text_input(i18n.m('Onay ifadesi'), key="live_phrase", type="password")
    armed = st.checkbox(i18n.m('Oturumu gerçek emir için onaylıyorum'), key="live_armed_session")
    qty_live = st.number_input(
        i18n.m('Adet'), min_value=0.0, value=0.0, step=1.0, key="live_qty",
        help=i18n.m('Tek emir limiti {p0:,.0f} ₺', p0=float(cfg_live.get('max_order_tl', 5000))),
    )
    last_live = (st.session_state.get("live_decisions") or [{}])[-1]
    price_live = float(last_live.get("Fiyat") or 0)
    decision_live = str(last_live.get("Karar") or "BEKLE")
    ok_live, reasons_live, _ = live_guard.check(
        st.session_state.user, symbol, qty_live, price_live,
        phrase=phrase, session_armed=armed, settings=settings,
    )
    if reasons_live:
        st.caption(i18n.m("Eksik kilitler: ") + " · ".join(reasons_live))
    if st.button(
        i18n.m('GERÇEK EMİR GÖNDER'), icon=":material/send:", key="live_send",
        disabled=not ok_live, type="primary",
    ):
        result = live_bot.execute(
            st.session_state.user, symbol,
            decision_live, qty_live, price_live,
            phrase=phrase, session_armed=armed, settings=settings,
        )
        if result.get("ok"):
            st.success(i18n.m('Emir iletildi · broker ID {p0}', p0=result.get('id')), icon=":material/check:")
        else:
            st.warning(result.get("reason", i18n.m("Emir gönderilmedi.")), icon=":material/warning:")
        st.rerun()

    orders = live_bot.recent_orders(st.session_state.user, 10)
    st.dataframe(
        pd.DataFrame(orders) if orders else pd.DataFrame(
            [{"time": "—", "symbol": "—", "decision": "—", "ok": "—", "status": "—"}]
        ),
        hide_index=True,
        alt=i18n.m("Gerçek emir denemelerinin yerel kaydı (anahtar veya hassas veri içermez)"),
    )

# Kullanılmayan global Binance / Gate.io adapter panelleri kaldırıldı.
# Gerçek işlem yolu: Binance TR + OTONOM DURUM paneli.

# ---- BINANCE TR (gercek borsa, imza dogrulandi; emirler kilitle bloklu) ----
with st.expander(i18n.m('Binance TR botu (gerçek borsa — emirler kilitli)'), icon=":material/smart_toy:"):
    from ui.api_keys import render_binance_tr_editor

    render_binance_tr_editor()
    trcfg = binance_tr_bot.cfg(settings)
    st.caption(
        i18n.m("Binance TR, global Binance'den **ayrı borsadır** (`www.binance.tr`). Anahtarınız imzalı hesap sorgusunda **doğrulandı** (code 0). Fiyatlar ve mumlar **gerçek**; bakiye sizin hesabınızın gerçek bakiyesidir. Emir göndermek için aşağıdaki tüm kilitleri açmanız gerekir.")
    )
    st.caption(
        i18n.m("Durum: ")
        + (i18n.m("✅ açık") if trcfg.get("enabled") else i18n.m("❌ kapalı (binance_tr.enabled)"))
        + " · " + (i18n.m("✅ anahtar var") if binance_tr_bot.configured() else i18n.m("❌ anahtar yok"))
        + " · " + (i18n.m("✅ hesap doğrulandı") if binance_tr_bot.account_status().get("ok") else i18n.m("❌ hesap sorgusu başarısız"))
    )
    if st.button(i18n.m('Hesap durumunu sorgula (salt okunur)'), key="btr_account"):
        status = binance_tr_bot.account_status()
        if status.get("ok"):
            st.success(i18n.m('Hesap bağlantısı OK. Gerçek bakiye bilgisi panelde gösterilmez.'), icon=":material/check:")
            st.caption(i18n.m('Hesap alanları: {p0}', p0=', '.join(status.get('fields', []))))
        else:
            st.warning(status.get("reason", i18n.m("Sorgu başarısız.")), icon=":material/warning:")
    tr_symbol = st.selectbox(
        i18n.m('Sembol'), [str(s).upper() for s in trcfg.get("allowed_symbols", ["BTC_USDT"])],
        key="btr_symbol",
    )
    if st.button(i18n.m('15m sinyal al'), icon=":material/flash_on:", key="btr_signal"):
        st.session_state["btr_last_signal"] = binance_tr_bot.quick_signal(tr_symbol)
    trsig = st.session_state.get("btr_last_signal")
    if trsig:
        st.caption(
            i18n.m('Sinyal: **{p0}** · fiyat {p1:,.4f} USDT · RSI {p2} · {p3}', p0=trsig.get('decision'), p1=trsig.get('price', 0), p2=trsig.get('rsi', '—'), p3=trsig.get('reason', ''))
        )
    tr_phrase = st.text_input(i18n.m('Onay ifadesi'), key="btr_phrase", type="password")
    tr_local = st.checkbox(
        i18n.m('Ortam kilidini yerel olarak aç'), value=binance_tr_bot.is_local_armed(), key="btr_local_armed"
    )
    if tr_local != binance_tr_bot.is_local_armed():
        binance_tr_bot.set_local_armed(tr_local)
        st.rerun()
    tr_session = st.checkbox(i18n.m('Oturumu Binance TR emri için onaylıyorum'), key="btr_session")
    st.caption(
        i18n.m('Canlı emir için ayrıca `HSC_BINANCE_TR_LIVE=YES` ortam değişkeni gerekir. Bu kilit kasıtlıdır; shortcuts ile başlatırken yerel kilit kutusunu kullanın.')
    )
    tr_qty = st.number_input(i18n.m('Miktar'), min_value=0.0, value=0.0, step=0.0001, key="btr_qty")
    tr_price = float((trsig or {}).get("price") or 0)
    tr_ok, tr_reasons, _ = binance_tr_bot.guard(
        tr_symbol, tr_qty, tr_price, tr_phrase, tr_session, settings
    )
    if tr_reasons:
        st.caption(i18n.m("Eksik kilitler: ") + " · ".join(tr_reasons))
    tr_side = "buy" if (trsig or {}).get("decision") == "AL" else "sell"
    if st.button(
        i18n.m("BINANCE TR EMIR GONDER"), icon=":material/send:", key="btr_send",
        disabled=not tr_ok or not trsig or trsig.get("decision") == "BEKLE", type="primary",
    ):
        result = binance_tr_bot.execute(
            st.session_state.user, tr_symbol, tr_side, tr_qty, tr_price,
            tr_phrase, tr_session, settings,
        )
        if result.get("ok"):
            st.success(i18n.m('Emir iletildi (GERÇEK borsa, gerçek bakiye).'), icon=":material/check:")
        else:
            st.warning(result.get("reason", i18n.m("Emir gönderilmedi.")), icon=":material/warning:")
        st.rerun()

# ---- BINANCE TR mikro-alsat motoru (PAPER-ONLY ANALİZ) ----
with st.expander(i18n.m('CANLI ANALİZ — anlık alım/satım, kâr, süre, zarar (PAPER-ONLY)'), icon=":material/analytics:", expanded=True):
    from ui import autonomous_ops as _ops
    from ui import order_gate as _gate

    st.caption(
        i18n.m('**PAPER-ONLY — GERÇEK EMİR YOK.** Bu panel yalnızca analiz ve fiyat takibi yapar; hiçbir parasal işlem gerçekleştirmez. **Doğrulanmış kâr kenarı (edge) yok:** 7 gerçek çiftte 228 parametre kombinasyonunun hiçbiri komisyon sonrası pozitif çıkmadı (en iyisi -%0,098/işlem); canlı pilot **-₺0,069** net zarar verdi. Bu nedenle strateji uygulanmaz, yalnızca incelenir. Detay: `docs/STRATEJI_ARASTIRMA_SONUCU.md`.')
    )
    _gate_status = _gate.status()
    st.caption(
        i18n.m("Emir kapısı (`ui.order_gate.status()`): **")
        + (i18n.m("PAPER-ONLY / KAPALI ✅") if _gate_status.get("paper_only")
           else i18n.m("⚠️ DİKKAT — GERÇEK EMİR YOLU AÇIK"))
        + i18n.m("** · config_flag=") + str(_gate_status.get("config_flag"))
        + i18n.m(" · env_flag=") + str(_gate_status.get("env_flag"))
    )
    _analysis_mods = (
        "ui.tr_runner", "ui.autonomous", "ui.autonomous_scheduler", "ui.watchdog_runner",
    )
    try:
        _alive = [n.split(".")[-1] for n in _analysis_mods if _ops.process_state(n)[0]]
    except Exception:
        _alive = []
    _process_txt = ("aktif analiz/otomasyon süreçleri: " + ", ".join(_alive)) if _alive else \
        "analiz süreçleri şu an tespit edilemedi"
    st.caption(
        i18n.m("Süreç durumu: ") + _process_txt
        + i18n.m(". Bu süreçler **yalnızca analiz/arayüz** çalıştırır; **gerçek emir "
        "gönderilmez** (STOP_FILE varlığı 'çalışıyor' anlamına gelmez).")
    )
    st.caption(
        i18n.m("Teknik koşullar yalnızca referans/analiz amaçlıdır (uygulanmaz): hedef %0,80 · %0,40 üzerinde trailing stop · komisyonu kurtaran kilit stop · kârla büyüen pozisyon (₺20'ye kadar) · 15 dk'dan uzun durgun pozisyon serbest bırakılır · azami ₺15 zarar · bakiyeye göre ₺50–100 pozisyon. Panel **5 saniyede bir yenilenir**; fiyatlar gerçek Binance TR API'sinden gelir, sinyal/hesaplamalar yatırım tavsiyesi değildir.")
    )

    @st.fragment(run_every="5s")
    def _live_panel():
        m = tr_monitor.live_metrics()
        s = tr_monitor.summary()
        pos = m["position"]

        k1, k2, k3, k4 = st.columns(4)
        k1.metric(
            i18n.m("Anlık Kar/Zarar (açık)"),
            f"{pos['pnl']:+.2f} ₺" if pos else "—",
            delta=f"{pos['pct']:+.2f}%" if pos else None,
        )
        k2.metric(i18n.m("Gerçekleşen net Kar/Zarar"), f"{s['net_pnl']:+.2f} ₺")
        k3.metric(i18n.m("Geçen süre"), pos["elapsed"] if pos else "—")
        k4.metric(i18n.m("İşlem / Kazanma"), f"{s['trades']} / %{s['win_rate']:.0f}")

        if pos:
            st.markdown(i18n.m('#### {p0} · açık pozisyon', p0=pos['symbol']))
            a, b, c, d = st.columns(4)
            a.metric(i18n.m("Alınan miktar"), f"{pos['qty']}")
            b.metric(i18n.m("Alış fiyatı"), f"{pos['entry']:,.4f} ₺")
            c.metric(i18n.m("Anlık fiyat"), f"{pos['price']:,.4f} ₺" if pos["price"] else "—")
            d.metric(i18n.m("Maliyet / Değer"), f"{pos['cost']:.2f} → {pos['value']:.2f} ₺")
            st.caption(
                i18n.m('Emir ID **{p0}** · başlangıç {p1} · tahmini komisyon {p2:.3f} ₺', p0=pos['order_id'], p1=pos['entry_time'], p2=pos['fee_est'])
            )
            st.progress(pos["progress"], text=(
                f"KİLİTLİ STOP {pos['effective_sl']:,.4f}  ◀──  giriş {pos['entry']:,.4f}  "
                f"──▶  HEDEF {pos['tp']:,.4f}  · zirve {pos['peak']:,.4f}"
            ))
        else:
            st.info(i18n.m('Açık pozisyon yok — motor AL sinyali bekliyor.'), icon=":material/info:")

        st.markdown(i18n.m('##### Bakiyeye uygun tüm çiftlerin anlık durumu'))

        @st.cache_data(ttl=60)
        def _live_pairs():
            return tr_scalper.tradeable_pairs()

        rows = []
        for sym in _live_pairs():
            sig = tr_scalper.signal(sym)
            rows.append({
                "Çift": sym, "Fiyat": sig.get("price"),
                "RSI7": sig.get("rsi"), "Karar": sig.get("decision"),
                "Neden": sig.get("reason"),
            })
        st.dataframe(pd.DataFrame(rows), width='stretch', hide_index=True)

        snaps = tr_monitor.recent_snapshots(180)
        pos_snaps = [x for x in snaps if x.get("symbol")]
        if len(pos_snaps) > 2:
            chart = pd.DataFrame([{
                "Zaman": datetime.fromtimestamp(x["ts"]).strftime("%H:%M:%S"),
                "Kâr %": x.get("pct", 0),
            } for x in pos_snaps]).set_index("Zaman")
            st.line_chart(chart, height=140)

        if m["history"]:
            st.markdown(i18n.m('##### Kapanmış işlemler (komisyon sonrası)'))
            cols = ["symbol", "qty", "entry", "exit", "gross_pnl", "fee",
                    "net_pnl", "duration_sec", "reason", "exit_time"]
            frame = pd.DataFrame(m["history"])
            frame = frame[[c for c in cols if c in frame.columns]]
            frame = frame.rename(columns={
                "symbol": i18n.m("Çift"), "qty": "Adet", "entry": i18n.m("Alış"), "exit": i18n.m("Satış"),
                "gross_pnl": i18n.m("Brüt Kar/Zarar"), "fee": "Komisyon", "net_pnl": "Net Kar/Zarar",
                "duration_sec": i18n.m("Süre (sn)"), "reason": "Neden", "exit_time": "Zaman",
            })
            st.dataframe(frame.tail(8), width='stretch', hide_index=True)

        g1, g2, g3, g4 = st.columns(4)
        g1.metric(i18n.m("Kazanan"), s["wins"])
        g2.metric(i18n.m("Kaybeden"), s["losses"])
        g3.metric(i18n.m("Toplam komisyon"), f"{s['fees']:.3f} ₺")
        g4.metric(i18n.m("Ort. süre"), f"{s['avg_seconds']:.0f} sn")
        st.caption(
            i18n.m('En iyi işlem **{p0:+.2f} ₺** · en kötü işlem **{p1:+.2f} ₺** · azami zarar sınırı ₺15, işlem sayısı sınırı yok (sürekli çalışır).', p0=s['best'], p1=s['worst'])
        )

    _live_panel()

    st.markdown(i18n.m('##### Gerçek para onayı'))
    st.caption(
        i18n.m('config.yaml `binance_tr.enabled: true` olsa bile **onay ifadesi doğrulanmadan emir yok.** Aşağıya `HSC-BINANCE-TR-ARM` yazıp doğrulayın.')
    )
    _phrase = st.text_input(i18n.m('Onay ifadesi'), type="password", key="scalper_phrase_input",
                            placeholder="HSC-BINANCE-TR-ARM")
    if st.button(i18n.m('ONAYI DOĞRULA'), key="scalper_verify_phrase", icon=":material/verified:"):
        _ok, _msg = tr_scalper.set_confirmed_phrase(_phrase)
        (st.success if _ok else st.error)(_msg)
        st.rerun()
    st.caption(i18n.m("Durum: ") + (i18n.m("✅ Onaylandı") if tr_scalper.is_phrase_confirmed() else i18n.m("❌ Onay bekleniyor")))

    ctrl1, ctrl2 = st.columns(2)
    if ctrl1.button(i18n.m("MOTORU BAŞLAT (kalıcı)"), icon=":material/play_arrow:", key="scalper_start",
                    disabled=tr_scalper.STOP_FILE.exists() is False and
                    (tr_scalper.STOP_FILE.parent / "TR_SCALPER_RUN").exists()):
        import subprocess
        import sys
        from pathlib import Path as _P

        root = _P(__file__).resolve().parent.parent
        venv_py = root / ".venv" / "Scripts" / "pythonw.exe"
        if not venv_py.exists():
            venv_py = root / ".venv" / "Scripts" / "python.exe"
        exe = str(venv_py) if venv_py.exists() else sys.executable
        subprocess.Popen(
            [exe, "-m", "ui.tr_runner"], cwd=str(root),
            creationflags=0x00000008 | 0x00000200,  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        st.success(i18n.m('Kalıcı motor başlatıldı. Bilgisayar açık olduğu sürece çalışır.'),
                   icon=":material/check:")
        st.rerun()
    if ctrl2.button(i18n.m("MOTORU DURDUR"), icon=":material/stop:", key="scalper_stop",
                    type="primary", disabled=tr_scalper.STOP_FILE.exists()):
        tr_scalper.STOP_FILE.parent.mkdir(parents=True, exist_ok=True)
        tr_scalper.STOP_FILE.write_text("stopped", encoding="utf-8")
        st.warning(i18n.m('Durdurma sinyali verildi. Motor bir sonraki 15 saniyelik turda duracak.'),
                   icon=":material/warning:")
        st.rerun()

# ---- İŞLEM DEFTERİ ----
with st.expander(i18n.m('İŞLEM DEFTERİ — ne alındı / ne satıldı / neden işlem yok'), icon=":material/receipt:"):
    st.caption(
        i18n.m('Her 15 saniyelik tarama turunun **gerçek** kaydı. `AL`/`SAT` satırları gerçek emirleri, `BEKLE` satırları ise işlem açılmama nedenini gösterir. Hiçbir kayıt uydurulmaz; emir reddi bile olduğu gibi yazılır.')
    )
    records = tr_journal.recent(80)
    if not records:
        st.info(i18n.m('Henüz kayıt yok — motor bir tur tamamladığında burada görünecek.'),
                icon=":material/info:")
    else:
        order_rows = [r for r in records if r.get("kind") == "emir"]
        st.caption(i18n.m('Son {p0} tur · **{p1}** emirsatırı', p0=len(records), p1=len(order_rows)))
        table = []
        for r in reversed(records[-25:]):
            table.append({
                "Zaman": r.get("at", "—"),
                "Tür": r.get("kind", "—"),
                "Olay": " | ".join(r.get("events", [])[:3])[:220],
                "Pozisyon": r.get("position") or "—",
            })
        st.dataframe(pd.DataFrame(table), width='stretch', hide_index=True)
        if order_rows:
            st.markdown(i18n.m('##### Gerçek emirler'))
            st.dataframe(pd.DataFrame([
                {i18n.m("Zaman"): r.get("at"), i18n.m("Kayıtlar"): " | ".join(r.get("events", []))}
                for r in reversed(order_rows[-10:])
            ]), width='stretch', hide_index=True)
        st.caption(i18n.m('Ham kayıt: `users/tr_decision_journal.jsonl`'))

# ---- OTONOM YÖNETİCİ ----
with st.expander(i18n.m('OTONOM YÖNETİCİ — sürekli analiz, kendini test eder'), icon=":material/psychology:"):
    st.caption(
        i18n.m('Saatte bir gerçek veriyi tarar, öngörüsünü gerçekleşen fiyatla karşılaştırır. **Yalnızca** doğrulanmış kârlı edge + yukarı rejim + yeterli isabet varsa motoru kendiliğinden açar; aksi halde kapalı tutar. Sizin müdahaleniz gerekmez.')
    )
    _as = autonomous._load()
    _last = _as.get("last_decision", {})
    _acc = autonomous.accuracy(_as)
    # Doğru canlılık kontrolü: process_state cmdline üzerinden bakar.
    # Eski kod tr_runner._pid_alive() kullanıyordu — o fonksiyon cmdline'da
    # "ui.tr_runner" arar, yönetici cmdline'ı "ui.autonomous" olduğu için
    # sağlıklı yönetici bile "DURDU" görünüyordu.
    from ui import autonomous_ops as _gov_ops

    _gov_alive = _gov_ops.process_state("ui.autonomous")[0]
    m1, m2, m3, m4 = st.columns(4)
    m1.metric(i18n.m("Yönetici"), i18n.m("ÇALIŞIYOR ♻️") if _gov_alive else i18n.m("DURDU ⏹"))
    m2.metric(i18n.m("Son karar"), _last.get("decision", "—"))
    m3.metric(i18n.m("Öngörü isabeti"), f"%{_acc['rate']}" if _acc["rate"] is not None else "—",
              help=f"{_acc['n']} test")
    try:
        _hb = json.loads(autonomous.HEARTBEAT.read_text(encoding="utf-8"))
        _age = int(time.time() - float(_hb.get("ts", 0)))
    except Exception:
        _hb, _age = {}, 999999
    m4.metric(i18n.m("Son nabız"), f"{_age} sn önce",
              help=i18n.m("Sistem her 60 saniyede nabız atar; 300 sn üstü = sorun"))
    if _age > 300:
        st.error(i18n.m('⚠️ Yönetici nabzı 5 dakikadan eski — sistem çalışmıyor olabilir. Paneldeki **YÖNETİCİYİ BAŞLAT** düğmesine basın.'), icon=":material/error:")
    else:
        st.caption(i18n.m('✅ Canlı nabız: **{p0}** · PID **{p1}** · son analiz **{p2}**', p0=_hb.get('at', '—'), p1=_hb.get('pid', '—'), p2=_hb.get('last_analysis', '—')))
    if _last:
        st.caption(
            i18n.m('Son analiz **{p0}** · rejim **{p1}** · doğrulanmış edge **{p2}**', p0=_last.get('at', '—'), p1=_last.get('regime', '—'), p2=_last.get('robust', 0))
        )
        if _last.get("reasons"):
            st.caption(i18n.m("Kapalı kalma nedenleri: ") + " · ".join(_last["reasons"]))
    tests = _as.get("prediction_tests", [])
    if tests:
        st.markdown(i18n.m('##### Öngörü self-test (gerçekleşen fiyata göre)'))
        st.dataframe(pd.DataFrame(tests).tail(8), width='stretch', hide_index=True)
    hgit = _as.get("decisions", [])
    if hgit:
        st.caption(i18n.m('Toplam {p0} otonom karar kaydedildi.', p0=len(hgit)))
    gc1, gc2 = st.columns(2)
    if gc1.button(i18n.m("YÖNETİCİYİ BAŞLAT"), key="autonomous_start", icon=":material/play_arrow:"):
        import subprocess

        root = Path(__file__).resolve().parent.parent
        exe = str(root / ".venv" / "Scripts" / "pythonw.exe")
        if not Path(exe).exists():
            exe = str(root / ".venv" / "Scripts" / "python.exe")
        if not Path(exe).exists():
            exe = sys.executable
        subprocess.Popen(
            [exe, "-m", "ui.autonomous_runner"], cwd=str(root),
            creationflags=0x00000008 | 0x00000200,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        st.success(i18n.m('Otonom yönetici başlatıldı.'), icon=":material/check:")
        st.rerun()
    if gc2.button(i18n.m("YÖNETİCİYİ DURDUR"), key="autonomous_stop", icon=":material/stop:"):
        from pathlib import Path as _P2

        lk = _P2(autonomous.LOCK)
        if lk.exists():
            try:
                pid = int(lk.read_text(encoding="utf-8").strip() or 0)
                if pid:
                    import psutil

                    psutil.Process(pid).terminate()
            except Exception:
                pass
            lk.unlink(missing_ok=True)
        st.warning(i18n.m('Otonom yönetici durduruldu.'), icon=":material/warning:")
        st.rerun()
    if st.button(i18n.m('ŞİMDİ ANALİZ ET'), key="autonomous_now", icon=":material/refresh:"):
        with st.spinner(i18n.m('Gerçek veriler analiz ediliyor...')):
            d = autonomous.run_once()
        st.caption(f"Karar: **{d['decision']}** — " + ("; ".join(d["reasons"]) or i18n.m("edge doğrulandı")))
        st.rerun()

# ---- KANTİTATİF ARAŞTIRMA ----
with st.expander(i18n.m('Kantitatif doğrulama — gerçek veride edge var mı?'), icon=":material/science:"):
    st.caption(
        i18n.m('7 coin × 3 zaman diliminde gerçek Binance verisi, %0,2 komisyon, iç/dış örneklem ayrımı. Eğitimde iyi çıkıp testte çöken stratejiler **doğrulanmış sayılmaz**. Sonuç iddia değil ölçümdür.')
    )

    q = st.session_state.get("quant_result")
    if st.button(i18n.m('Araştırmayı çalıştır'), key="quant_run", icon=":material/play_arrow:"):
        with st.spinner(i18n.m('Gerçek veriler taranıyor...')):
            st.session_state["quant_result"] = quant_lab.research()
        q = st.session_state["quant_result"]
    if q is None:
        st.info(i18n.m('Henüz çalıştırılmadı. Yukarıdaki düğmeyle gerçek verileri tarayın.'),
                icon=":material/info:")
    elif not q.get("ok"):
        st.warning(q.get("reason", i18n.m("Veri yok")), icon=":material/warning:")
    else:
        r = q["regime"]
        st.metric(i18n.m('Piyasa rejimi (BTC 4s)'), r.get("name", "—"),
                  delta=f"{r.get('dist_pct', 0):+.1f}% EMA100'den" if r.get("price") else None)
        a, b, c = st.columns(3)
        a.metric(i18n.m("Gerçek seri"), q["series"])
        b.metric(i18n.m("Test edilen kombinasyon"), q["combinations"])
        c.metric(i18n.m("Doğrulanmış kârlı"), q["robust_count"])
        best = q["best_train"]
        st.caption(
            i18n.m('Eğitimde en iyi: **{p0}** → eğitim **%{p1:+.2f}**, dış örneklem **%{p2:+.2f}**', p0=best['key'], p1=best['train'], p2=best['test'])
        )
        if q["robust_count"] == 0:
            st.error("**Karar: " + q["verdict"] + i18n.m(".** Motor kapalı kalır."), icon=":material/block:")
        else:
            st.warning(i18n.m("Karar: ") + q["verdict"], icon=":material/warning:")

# ---- BIST hızlı tarama ----
with st.expander(i18n.m('BIST hızlı tarama (günlük teknik sinyal)'), icon=":material/radar:"):
    st.caption(
        i18n.m('Popüler BIST hisselerinin günlük teknik AL/SAT sinyallerini listeler. Tarama 2 dakika süreyle önbelleğe alınır.')
    )
    if st.button(i18n.m('Taramayı çalıştır'), icon=":material/play_arrow:", key="bist_scan_run"):
        rows = scan_bist(tuple(ordered_symbols(universe)[:30]))
        scan_df = pd.DataFrame(rows, columns=["Sembol", "Şirket", "Sinyal"])
        scan_df = scan_df.sort_values(
            "Sinyal",
            key=lambda s: s.map({"STRONG_BUY": 0, "BUY": 1, "NEUTRAL": 2, "SELL": 3, "STRONG_SELL": 4}).fillna(5),
        )
        st.dataframe(
            scan_df,
            hide_index=True,
            alt=i18n.m("BIST hisselerinin günlük teknik sinyal taraması"),
        )
        st.caption(i18n.m('Anlık fiyat ve ayrıntılı karar için yukarıdan bir sembol seçin.'))
    else:
        st.caption(i18n.m('Listeyi görmek için **Taramayı çalıştır** düğmesine basın.'))

st.caption(
    i18n.m('Uyarı: Bu araç yatırım tavsiyesi değildir. Ücretsiz veri gecikmeli olabilir; gerçek işlem öncesi güncel fiyat ve KAP bildirimlerini kontrol edin.')
)

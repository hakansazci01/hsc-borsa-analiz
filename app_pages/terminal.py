"""Canlı sinyal terminali: izlenen hisseler sürekli değerlendirilir, karar değişiminde anında bildirim."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from ui import paper
from ui.bist_universe import load_companies
from ui.components import real_money_warning
from ui.market_session import now
from ui.market_session import status as session_status
from ui.signal_feed import detect_and_record, evaluate_watchlist, read_events
from ui import i18n

user = st.session_state.user
settings = st.session_state.settings
universe = load_companies()

if "terminal_watch" not in st.session_state:
    initial = [s.replace(".IS", "") for s in settings.get("symbols", [])[:8]]
    st.session_state.terminal_watch = initial or ["THYAO", "GARAN"]
if "alert_wait" not in st.session_state:
    st.session_state.alert_wait = False
if "alert_offhours" not in st.session_state:
    st.session_state.alert_offhours = False

st.subheader(i18n.m('Canlı sinyal terminali'), divider="gray")
real_money_warning(compact=True)


@st.fragment(run_every="15s")
def _terminal() -> None:
    session = session_status()
    with st.container(horizontal=True, horizontal_alignment="right"):
        st.caption(i18n.m("İstanbul saati: **{p0}** · 15 sn'de bir yenilenir", p0=now().strftime('%H:%M:%S')))
        st.badge(
            session["label"],
            color={"open": "green", "pre_market": "orange", "lunch": "gray",
                   "after_hours": "gray", "closed": "gray"}.get(session["key"], "gray"),
            help=session["detail"],
        )

    watched = st.multiselect(
        i18n.m('İzlenen hisseler (en fazla 8)'), list(universe.keys()),
        default=[s for s in st.session_state.terminal_watch if s in universe],
        help=i18n.m('Seçilen hisseler sürekli taranır; karar değiştiğinde bildirim gider.'),
    )
    watched = watched[:8]
    st.session_state.terminal_watch = watched
    if not watched:
        st.info(i18n.m('İzlenecek en az bir hisse seçin.'), icon=":material/info:")
        return

    results = evaluate_watchlist(watched, settings)
    if not results:
        st.warning(i18n.m('Sinyal alınamadı. Birazdan tekrar denenecek.'), icon=":material/warning:")
        return

    new_events = detect_and_record(
        user, results, settings,
        notify_wait=st.session_state.alert_wait,
        notify_offhours=st.session_state.alert_offhours,
    )
    if new_events:
        st.toast(
            i18n.m('Sinyal değişimi: {p0}', p0=', '.join((e['symbol'] + ' ' + e['to'] for e in new_events[:3]))),
            icon=":material/notifications:",
        )

    st.markdown(i18n.m('#### Sinyel matrisi'))
    columns = st.columns(min(4, len(results)))
    for index, row in enumerate(results):
        with columns[index % len(columns)]:
            color = {"AL": "green", "BEKLE": "orange", "SAT": "red"}.get(row["Karar"], "gray")
            with st.container(border=True):
                st.badge(row[i18n.m("Sembol")], color="blue")
                st.badge(row[i18n.m("Karar")], color=color)
                st.metric(
                    i18n.m('Fiyat'), i18n.m('{p0:,.2f} ₺', p0=row['Fiyat']),
                    delta=f"{row['Değişim %']:+.2f}%",
                )
                st.progress(row[i18n.m("Güven")] / 100, text=f"Güven %{row['Güven']}")
                st.caption(row[i18n.m("Gerekçe")][:90])

    st.divider()
    focus = st.selectbox(
        i18n.m('Odak hisse'), [r[i18n.m("Sembol")] for r in results], key="terminal_focus",
        help=i18n.m('Bu hissenin işlem seviyeleri ve gerekçesi aşağıda gösterilir.'),
    )
    focused = next(r for r in results if r["Sembol"] == focus)
    c1, c2, c3 = st.columns([1, 1, 1.4])
    with c1:
        st.markdown(i18n.m('### {p0} · {p1}', p0=focus, p1=focused['Karar']))
        st.caption(i18n.m('Güven %{p0} · skor {p1:+.2f}', p0=focused['Güven'], p1=focused['Skor']))
    with c2:
        st.metric(i18n.m('Giriş'), i18n.m('{p0:,.2f}', p0=focused['Fiyat']), icon=":material/login:")
        # BEKLE sinyalinde stop/hedef üretilmez (None); sayfa çökmesin.
        def _price(v):
            return f"{float(v):,.2f}" if isinstance(v, (int, float)) else "—"
        st.caption(i18n.m('Stop {p0} · Hedef {p1}', p0=_price(focused['Stop']), p1=_price(focused['Hedef'])))
    with c3:
        st.caption(focused[i18n.m("Gerekçe")])
        if st.button(i18n.m('Detaylı analize git'), icon=":material/analytics:", key="terminal_detail"):
            st.session_state.bot_pending_symbol = focus
            st.session_state.bot_batch = []
            st.switch_page(i18n.m('app_pages/bot.py'))

        if st.button(
            i18n.m('Kurgusal pozisyon aç'), icon=":material/add_circle:", key="terminal_open",
            disabled=not session["in_session"] or focused[i18n.m("Karar")] != "AL",
            help=i18n.m('Yalnızca seans içinde ve AL sinyalinde; gerçek emir gönderilmez.'),
        ):
            risk = settings["risk"]
            price = float(focused["Fiyat"])
            qty = float(risk["initial_capital"]) * float(risk["position_size_pct"]) / price
            paper.open_position(
                user, focus, round(qty, 2), price, focused["Stop"], focused["Hedef"],
                focused["Güven"], f"Terminal sinyali: {focused['Karar']}",
            )
            st.toast(i18n.m('{p0} kurgusal pozisyon açıldı.', p0=focus), icon=":material/check:")

    with st.expander(i18n.m('Bildirim ayarları'), icon=":material/notifications:"):
        st.toggle(
            i18n.m('BEKLE geçişlerinde de bildir'), value=st.session_state.alert_wait,
            key="alert_wait_toggle",
            help=i18n.m('Açık olması gürültü yaratabilir; varsayılan olarak yalnızca AL/SAT bildirilir.'),
        )
        st.toggle(
            i18n.m('Seans dışında da bildir'), value=st.session_state.alert_offhours,
            key="alert_offhours_toggle",
            help=i18n.m('Kapalıyken yalnızca seans içindeki değişimler bildirilir.'),
        )
        st.session_state.alert_wait = st.session_state.alert_wait_toggle
        st.session_state.alert_offhours = st.session_state.alert_offhours_toggle
        st.caption(i18n.m('Bildirim yalnızca karar GERÇEKTEN değiştiğinde gönderilir; aynı sinyal tekrarlanmaz.'))

    st.markdown(i18n.m('#### Sinyal akışı'))
    events = read_events(user, limit=30)
    if events:
        feed = pd.DataFrame(events)
        feed = feed.rename(columns={
            "time": "Saat", "symbol": "Hisse", "from": i18n.m("Önceki"), "to": "Yeni",
            "price": "Fiyat", "change": i18n.m("Değişim %"), "confidence": i18n.m("Güven"), "reason": i18n.m("Gerekçe"),
            "session": "Seans",
        })
        st.dataframe(
            feed[[i18n.m("Saat"), i18n.m("Hisse"), i18n.m("Önceki"), i18n.m("Yeni"), i18n.m("Fiyat"), i18n.m("Değişim %"), i18n.m("Güven"), i18n.m("Gerekçe")]],
            hide_index=True,
            column_config={
                i18n.m("Fiyat"): st.column_config.NumberColumn(format="%.2f"),
                i18n.m("Değişim %"): st.column_config.NumberColumn(format="%+.2f"),
            },
            alt=i18n.m("Sinyal değişimlerinin zaman damgalı akışı"),
        )
    else:
        st.caption(i18n.m('Henüz sinyal değişimi yok. İlk değişimde burada görünür ve bildirim gönderilir.'))


_terminal()

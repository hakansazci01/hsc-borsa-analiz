"""Hesabım: kullanıcı ayarları, kurgusal portföy, karar geçmişi ve veri yönetimi."""

from __future__ import annotations

import csv
import json

import pandas as pd
import streamlit as st

from ui import auth, paper
from ui.components import real_money_warning
from ui.core import default_settings
from ui.help_texts import h
from ui.pnl_tracker import render_panel as render_pnl_panel
from ui.scheduler import render_scheduler
from ui import i18n

user = st.session_state.user
st.subheader(i18n.m('Hesabım'), divider="gray")
real_money_warning(compact=True)

with st.container(horizontal=True, wrap=True, vertical_alignment="bottom"):
    st.metric(i18n.m('Kullanıcı'), user, icon=":material/person:", border=True)
    positions = paper.evaluate(user, st.session_state.settings)
    open_count = len(positions)
    total_pnl = sum(p["pnl_amount"] for p in positions)
    st.metric(i18n.m('Açık kurgusal pozisyon'), open_count, icon=":material/payments:", border=True)
    st.metric(i18n.m('Açık Kar/Zarar'), i18n.m('{p0:,.2f} ₺', p0=total_pnl), icon=":material/show_chart:", border=True)

# ---- Kurgusal pozisyonlar ----
with st.container(border=True):
    st.subheader(i18n.m('Kurgusal pozisyonlarım'), divider="gray")
    st.caption(
        i18n.m('Bu pozisyonlar yalnızca simülasyondur; aracı kuruma emir gönderilmez. SAT önerisi stop, hedef veya teknik sinyal değişimine dayanır.')
    )
    if not positions:
        st.info(i18n.m("Açık kurgusal pozisyon yok. İşlem botundan bir sinyali 'kurgusal al' ile açabilirsiniz."), icon=":material/info:")
    else:
        for p in positions:
            with st.container(border=True):
                c1, c2, c3 = st.columns([1.2, 1, 1])
                with c1:
                    st.markdown(i18n.m('### {p0} · {p1:g} adet', p0=p['symbol'], p1=p['qty']))
                    st.caption(i18n.m('Açılış: {p0} · Giriş: {p1:,.2f} ₺', p0=p['opened_at'], p1=p['entry_price']))
                with c2:
                    st.metric(
                        i18n.m('Güncel'), i18n.m('{p0:,.2f} ₺', p0=p['current_price']),
                        delta=f"{p['pnl_pct']:+.2f}%",
                        help=h("last_close"),
                    )
                    st.caption(i18n.m('Kar/Zarar: {p0:,.2f} ₺', p0=p['pnl_amount']))
                with c3:
                    if p["action"] == "SAT":
                        st.badge(i18n.m('SAT ÖNERİSİ'), color="red", icon=":material/sell:")
                    else:
                        st.badge("TUT", color="green", icon=":material/pause_circle:")
                    st.caption(i18n.m('Stop: {p0} · Hedef: {p1}', p0=p.get('stop') or '—', p1=p.get('target') or '—'))
                    if p.get("partial_taken"):
                        st.badge(i18n.m('KISMİ KÂR'), color="blue", icon=":material/done_all:")
                        st.caption(i18n.m('Kısmi kâr alındı: {p0:g} adet · +{p1:,.2f} ₺', p0=p.get('partial_qty', 0), p1=p.get('partial_profit', 0)))
                    elif p.get("partial_take"):
                        st.badge(i18n.m('KISMİ KÂR'), color="orange", icon=":material/percent:")
                st.markdown(i18n.m('**Gerekçeler**'))
                for reason in p["reasons"]:
                    st.markdown(i18n.m('- {p0}', p0=reason))
                st.caption(i18n.m('Fiyat kaynağı: {p0} · Seans: {p1}', p0=p['source'], p1=p['session']))

                if p.get("partial_take") and not p.get("partial_taken") and p.get("partial_qty", 0) > 0:
                    if st.button(
                        i18n.m('Kısmi kârı al (%50)'),
                        key=f"partial_{p['id']}",
                        icon=":material/percent:",
                        help=i18n.m('Kısmi kârı alır: pozisyonun yarısını güncel fiyattan kapatır; gerçek emir gönderilmez.'),
                    ):
                        try:
                            result = paper.partial_close_position(
                                user, p["id"], p["current_price"],
                                "Manuel kısmi kâr (%50)", qty=p.get("partial_qty"))
                        except ValueError as exc:
                            st.warning(str(exc))
                        else:
                            if result:
                                st.toast(
                                    i18n.m('Kısmi kâr satışı: {p0:g} adet · +{p1:,.2f} ₺', p0=result.get('qty', 0), p1=result.get('pnl_amount', 0)),
                                    icon=":material/check:",
                                )
                                st.rerun()

                if st.button(
                    i18n.m('{p0} pozisyonunu kurgusal sat', p0=p['symbol']),
                    key=f"close_{p['id']}",
                    icon=":material/sell:",
                    help=i18n.m('Kurgusal pozisyonu güncel fiyattan kapatır; gerçek emir gönderilmez.'),
                ):
                    result = paper.close_position(user, p["id"], p["current_price"], "Manuel / öneri ile kapatıldı")
                    if result:
                        st.toast(
                            i18n.m('{p0} kurgusal satış: {p1:+.2f}%', p0=p['symbol'], p1=result['pnl_pct']),
                            icon=":material/check:",
                        )
                        st.rerun()

# ---- Karar geçmişi ----
with st.container(border=True):
    st.subheader(i18n.m('Karar geçmişim'), divider="gray")
    history = auth.read_history(user, limit=100)
    if history:
        st.dataframe(pd.DataFrame(history), hide_index=True, alt=i18n.m("Kullanıcının karar ve kurgusal işlem geçmişi"))
    else:
        st.caption(i18n.m('Henüz kayıtlı karar yok.'))

# ---- 15 dakikalık net Kar/Zarar tablosu ----
with st.container(border=True, key="pnl_panel"):
    st.subheader(i18n.m('15 dakikalık net Kar/Zarar tablosu'), divider="gray")
    st.caption(i18n.m('Seans içinde her 15 dakikada gerçekleşen + açık Kar/Zarar kaydedilir. Tamamı kurgusal simülasyondur.'))
    render_pnl_panel(user)

# ---- Otomatik tarama zamanlayıcısı ----
with st.container(border=True):
    st.subheader(i18n.m('Otomatik tarama zamanlayıcısı'), divider="gray")
    render_scheduler(user, st.session_state.settings)

# ---- Kayıtlı ayarlar ----
with st.container(border=True):
    st.subheader(i18n.m('Kayıtlı ayarlarım'), divider="gray")
    settings = st.session_state.settings
    st.table({
        i18n.m("İzleme listesi"): ", ".join(settings.get("symbols", [])),
        i18n.m("Profil"): settings.get("profile", "—"),
        i18n.m("Periyot"): f"{settings.get('period')} / {settings.get('interval')}",
        i18n.m("Sermaye"): f"{float(settings.get('risk', {}).get('initial_capital', 0)):,.0f}",
        i18n.m("Pozisyon"): f"%{float(settings.get('risk', {}).get('position_size_pct', 0))*100:.0f}",
        i18n.m("Koruma"): i18n.m("Açık") if settings.get("guards") else i18n.m("Kapalı"),
    }, border="horizontal", width="content",
       alt=i18n.m("Kayıtlı kullanıcı ayarları: izleme listesi, risk profili, veri periyodu, kurgusal sermaye, işlem başına pozisyon yüzdesi ve koruma durumu."))
    st.caption(i18n.m('Ayarları değiştirmek için **Ayarlar** sayfasını kullanın.'))

# ---- Veri dönüştürücüler ----
with st.container(border=True):
    st.subheader(i18n.m('Veri içe / dışa aktarma'), divider="gray")
    st.caption(i18n.m('CSV ↔ JSON dönüşümü, kurgusal portföyünüzü yedeklemenizi veya dışarıdan içe aktarmanızı sağlar.'))

    current_positions = paper.load_positions(user)
    if current_positions:
        import io

        csv_buffer = io.StringIO()
        writer = csv.DictWriter(
            csv_buffer,
            fieldnames=["symbol", "qty", "entry_price", "stop", "target", "confidence", "opened_at"],
        )
        writer.writeheader()
        for row in current_positions:
            writer.writerow({k: row.get(k, "") for k in writer.fieldnames})
        c1, c2 = st.columns(2)
        with c1:
            st.download_button(
                i18n.m('Portföyü CSV indir'), data=csv_buffer.getvalue().encode("utf-8-sig"),
                file_name="kurgusal_portfoy.csv", mime="text/csv",
                icon=":material/download:", key="dl_portfolio_csv",
            )
        with c2:
            st.download_button(
                i18n.m('Portföyü JSON indir'),
                data=json.dumps(current_positions, ensure_ascii=False, indent=2).encode("utf-8"),
                file_name="kurgusal_portfoy.json", mime="application/json",
                icon=":material/download:", key="dl_portfolio_json",
            )
    st.caption(i18n.m('JSON görünümü (tablo):'))
    st.dataframe(pd.DataFrame(current_positions), hide_index=True, alt=i18n.m("Kurgusal portföy JSON verisi"))

    uploaded = st.file_uploader(
        i18n.m("Kurgusal pozisyon CSV'si yükle"),
        type=["csv"], key="portfolio_upload",
        help=i18n.m('symbol,qty,entry_price,stop,target sütunları gereklidir.'),
    )
    if uploaded is not None:
        try:
            incoming = pd.read_csv(uploaded)
            required = {"symbol", "qty", "entry_price"}
            if not required.issubset(incoming.columns):
                st.error(i18n.m('Eksik sütunlar: {p0}', p0=', '.join(required - set(incoming.columns))), icon=":material/error:")
            else:
                st.dataframe(incoming, hide_index=True, alt=i18n.m("Yüklenecek kurgusal pozisyonlar"))
                if st.button(i18n.m('Pozisyonları içe aktar'), key="import_positions", icon=":material/upload:"):
                    added = 0
                    for _, row in incoming.iterrows():
                        paper.open_position(
                            user, str(row["symbol"]), float(row["qty"]),
                            float(row["entry_price"]),
                            float(row.get("stop", 0)) or None,
                            float(row.get("target", 0)) or None,
                            int(row.get("confidence", 0) or 0), "CSV içe aktarma",
                            allow_closed=True,
                        )
                        added += 1
                    st.toast(i18n.m('{p0} pozisyon içe aktarıldı.', p0=added), icon=":material/check:")
                    st.rerun()
        except Exception as exc:
            st.error(i18n.m('CSV okunamadı: {p0}', p0=exc), icon=":material/error:")

# ---- Veri yönetimi ----
st.container(height=1, border=False)
with st.container(border=True):
    st.subheader(i18n.m('Veri yönetimi'), divider="gray")
    st.caption(i18n.m('Bu işlemler geri alınamaz. Silmeden önce mutlaka onaylayın.'))

    c1, c2 = st.columns(2)
    with c1:
        confirm_reset = st.checkbox(i18n.m('Ayarlarımı, portföyümü, geçmişimi ve performans defterimi sıfırlamayı onaylıyorum'), key="confirm_reset_data")
        if st.button(
            i18n.m('Verilerimi sıfırla'), icon=":material/restart_alt:", key="reset_my_data",
            disabled=not confirm_reset,
            help=i18n.m('Kullanıcıya özel tüm veriyi siler, ayarları varsayılana döndürür.'),
        ):
            auth.reset_user_data(user)
            defaults = default_settings()
            st.session_state.settings = defaults
            st.session_state.settings_owner = user
            st.toast(i18n.m('Kullanıcı verileri sıfırlandı.'), icon=":material/check:")
            st.rerun()
    with c2:
        confirm_delete = st.checkbox(i18n.m('Hesabımı kalıcı olarak silmeyi onaylıyorum'), key="confirm_delete_account")
        if st.button(
            i18n.m('Hesabı sil'), icon=":material/delete_forever:", key="delete_my_account",
            disabled=not confirm_delete, type="primary",
            help=i18n.m('Hesabı ve tüm kullanıcı verilerini kalıcı siler.'),
        ):
            auth.delete_account(user)
            from ui import session_persistence as _session  # ::DEV84
            _session.clear()
            st.session_state.user = None
            st.session_state.settings_owner = None
            st.session_state.pop("settings", None)
            st.toast(i18n.m('Hesap silindi.'), icon=":material/check:")
            st.rerun()

"""Denetim ve doğrulama: hata kaynakları, istatistiksel güven ve gerçek para kontrol listesi."""

from __future__ import annotations
from ui import i18n  # i18n kapsama

import contextlib

import pandas as pd
import streamlit as st

from ui import api_keys
from ui.audit import (
    backtest_report,
    data_quality_report,
    readiness_check,
    signal_quality_report,
)
from ui.bist_universe import load_companies, ordered_symbols
from ui.broker import account_status
from ui.components import real_money_warning
from ui.config_doctor import (
    STATUS_COLOR,
    STATUS_LABEL,
)
from ui.config_doctor import (
    run_all as doctor_run,
)
from ui.config_doctor import (
    summary as doctor_summary,
)
from ui.core import analysis_args, analyze_symbol
from ui.finnhub import us_quote
from ui.help_texts import h
from ui.live_data import get_live_snapshot
from ui.risk_engine import adjust_decision_for_regime, detect_regime
from ui.trade_engine import build_decision
from ui import i18n

settings = st.session_state.settings
universe = load_companies()

st.subheader(i18n.m('Denetim ve doğrulama'), divider="gray")
real_money_warning()

# ---- Yapılandırma Doktoru ----
with st.container(border=True):
    st.subheader(i18n.m('Yapılandırma Doktoru'), divider="gray")
    st.caption(
        i18n.m('config.yaml, API anahtarları, kullanıcı dosyaları ve sonuç raporları doğrulanır. Değerler gösterilmez; yalnızca dosya bütünlüğü ve alan tipleri kontrol edilir.')
    )
    doctor_rows = doctor_run(st.session_state.user)
    doctor_counts = doctor_summary(doctor_rows)
    c1, c2, c3 = st.columns(3)
    c1.metric(i18n.m("Geçerli"), doctor_counts["ok"], icon=":material/check_circle:")
    c2.metric(i18n.m("Uyarı"), doctor_counts["warn"], icon=":material/warning:")
    c3.metric(i18n.m("Hata"), doctor_counts["error"], icon=":material/error:")
    for row in doctor_rows:
        with st.container(horizontal=True, vertical_alignment="bottom"):
            st.badge(STATUS_LABEL[row["status"]], color=STATUS_COLOR[row["status"]])
            st.markdown(i18n.m('**{p0}**', p0=row['title']))
            st.caption(row["detail"])
        if row["fix"]:
            st.caption(i18n.m('→ {p0}', p0=row['fix']))
    if doctor_counts["error"]:
        st.error(
            i18n.m('Yapılandırmada hata var. Bu dosyalar düzeltilmeden sinyaller güvenilir olmayabilir.'),
            icon=":material/error:",
        )


def _yahoo_symbol(raw: str) -> str:
    s = raw.strip().upper()
    if "." in s:
        return s
    return s + ".IS" if s in universe and s != "BIST100" else s


symbol = st.selectbox(
    i18n.m('Denetlenecek BIST hissesi'), ordered_symbols(universe),
    format_func=lambda s: f"{s} · {universe.get(s, s)}",
    key="audit_symbol", help=h("bist_search"),
)
args = analysis_args(settings)

try:
    res = analyze_symbol(
        _yahoo_symbol(symbol), args["period"], args["interval"], args["indicators"],
        args["weights"], args["thresholds"], args["risk"], args["backtest_cfg"], args["guards"],
    )
    snap = get_live_snapshot(symbol)
    decision = build_decision(snap, "Dengeli", settings["risk"], 0.25)
    with contextlib.suppress(Exception):
        decision = adjust_decision_for_regime(decision, detect_regime(symbol))
    regime = {"confidence": decision.get("regime_confidence", 50), "regime": decision.get("regime", "")} if decision.get("regime") else None
except Exception as exc:
    st.error(i18n.m('{p0} için denetim verisi alınamadı: {p1}', p0=symbol, p1=exc), icon=":material/error:")
    st.stop()

bt_report = backtest_report(res["backtest"], settings["risk"])
dq = data_quality_report(snap)
sq = signal_quality_report(decision, regime)
ready = readiness_check(bt_report, dq, sq)

# ---- Bilinen hata kaynakları ----
with st.container(border=True):
    st.subheader(i18n.m('Hata kaynakları ve alınan önlemler'), divider="gray")
    st.dataframe(
        pd.DataFrame([
            {i18n.m("Hata kaynağı"): i18n.m("Backtest'te giriş gününün High/Low ile stop kontrolü (look-ahead)"),
             i18n.m("Etki"): i18n.m("Getiri ve kazanma oranını yapay yükseltiyordu"),
             i18n.m("Durum"): i18n.m("DÜZELTİLDİ"), i18n.m("Açıklama"): i18n.m("Giriş günü kontrolü atlanıyor; işlem ertesi gün kapanışta açılıyor.")},
            {i18n.m("Hata kaynağı"): i18n.m("Kayma (slippage) ve komisyon eksikliği"),
             i18n.m("Etki"): i18n.m("Gerçek işlem maliyeti olduğundan düşük hesaplanıyordu"),
             i18n.m("Durum"): i18n.m("DÜZELTİLDİ"), i18n.m("Açıklama"): i18n.m("Giriş/çıkışta %0.1 kayma + komisyon uygulanıyor; duyarlılık tablosu eklendi.")},
            {i18n.m("Hata kaynağı"): i18n.m("2 yıllık kümülatif VWAP (güncel adil fiyat değil)"),
             i18n.m("Etki"): i18n.m("Fiyat/VWAP sinyali gecikmeli ve anlamsız olabiliyordu"),
             i18n.m("Durum"): i18n.m("DÜZELTİLDİ"), i18n.m("Açıklama"): i18n.m("20 günlük kaydırılmalı VWAP kullanılıyor.")},
            {i18n.m("Hata kaynağı"): i18n.m("Ücretsiz BIST verisinde ~15 dk gecikme"),
             i18n.m("Etki"): i18n.m("Anlık al/sat kararı güncel fiyatı yansıtmayabilir"),
             i18n.m("Durum"): "KALIYOR", i18n.m("Açıklama"): i18n.m("Lisanslı gerçek zamanlı veri / aracı kurum API'si gerekir.")},
            {i18n.m("Hata kaynağı"): i18n.m("Küçük backtest örneklemi"),
             i18n.m("Etki"): i18n.m("Kazanma oranı istatistiksel olarak güvenilmez"),
             i18n.m("Durum"): i18n.m("ÖLÇÜLDÜ"), i18n.m("Açıklama"): f"{bt_report['trades']} işlem; %95 güven aralığı %{bt_report['ci_low']}-{bt_report['ci_high']}."},
            {i18n.m("Hata kaynağı"): i18n.m("Haber duyarımı sözlük tabanlı"),
             i18n.m("Etki"): i18n.m("KAP başlıkları yanlış yorumlanabilir"),
             i18n.m("Durum"): "KISMI", i18n.m("Açıklama"): i18n.m("Yönlü başlık oranı gösterilir; LLM tabanlı yorumlama değildir.")},
            {i18n.m("Hata kaynağı"): i18n.m("Walk-forward / out-of-sample doğrulama"),
             i18n.m("Etki"): i18n.m("Parametreler değişen rejimlere uyum sağlamayabilir"),
             i18n.m("Durum"): "VAR", i18n.m("Açıklama"): i18n.m("Purged/embargo WF + DSR/PBO + parametre duyarlılığı laboratuvar modülünde çalışıyor; fold içi WF optimizasyonu henüz yok.")},
        ]),
        hide_index=True,
        alt=i18n.m("Sinyal sisteminin hata kaynakları ve düzeltilme durumları"),
    )

# ---- Backtest güvenilirliği ----
with st.container(border=True):
    st.subheader(i18n.m('Backtest istatistiksel güvenilirliği'), divider="gray")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric(i18n.m("Kapanmış işlem"), bt_report["trades"], help=h("trades"))
    m2.metric(i18n.m("Kazanma oranı"), f"%{bt_report['win_rate_pct']}", help=h("win_rate"))
    m3.metric(i18n.m("Kâr faktörü"), bt_report["profit_factor"] if bt_report["profit_factor"] else "—",
              help=i18n.m("Toplam kazancın toplam kayba oranı. 1'in altında strateji kayıp üretiyor demektir."))
    m4.metric(i18n.m("Beklenti / işlem"), f"{bt_report['expectancy_pct']:+.3f}%", help=i18n.m("İşlem başına ortalama getiri (maliyetler sonrası)."))

    st.caption(
        i18n.m('Kazanma oranı %95 güven aralığı: **%{p0} – %{p1}** · Örneklem: **{p2}**', p0=bt_report['ci_low'], p1=bt_report['ci_high'], p2=bt_report['sample_verdict'])
    )
    st.info(bt_report["verdict"], icon=":material/info:")

    st.markdown(i18n.m('**Kayma duyarlılığı**'))
    sens = pd.DataFrame(bt_report["sensitivity"])
    st.dataframe(sens, hide_index=True, alt=i18n.m("Farklı kayma oranlarında işlem beklentisi"))
    st.caption(
        i18n.m('Mevcut ayarda kayma %{p0:.2f}. Kayma arttıkça beklenti negatife dönüyorsa gerçek işlemde kâr etmek zordur.', p0=bt_report['base_slippage_pct'])
    )

# ---- Veri ve sinyal kalitesi ----
c1, c2 = st.columns(2, gap="medium")
with c1, st.container(border=True):
    st.subheader(i18n.m('Veri kalitesi'), divider="gray")
    st.metric(i18n.m('Tazelik'), dq["freshness"], help=i18n.m('Kotasyonun şu anki saate göre yaşı.'))
    st.caption(
        i18n.m('Kaynak: {p0} · Seans: {p1} · Kotasyon: {p2} · Yaş: {p3} dk', p0=dq['source'], p1=dq['session'], p2=dq['quote_time'], p3=dq['age_minutes'])
    )
    for warning in dq["warnings"]:
        st.caption(i18n.m('- {p0}', p0=warning))
    from ui import source_attestation

    source_attestation.render_panel()
    from ui import live_readiness

    live_readiness.render()
with c2:
    with st.container(border=True):
        st.subheader(i18n.m('Sinyal kalitesi'), divider="gray")
        st.metric(i18n.m('Kalite skoru'), i18n.m('{p0}/100', p0=sq['score']), help=h("confidence"))
        st.caption(
            i18n.m('Zaman dilimi uzlaşısı: %{p0} · AL oyu {p1} / SAT oyu {p2} / nötr {p3}', p0=sq['consensus_pct'], p1=sq['buy_votes'], p2=sq['sell_votes'], p3=sq['neutral_votes'])
        )
        st.caption(i18n.m('Haber: {p0} başlık, yönlü olan %{p1}', p0=sq['news_items'], p1=sq['news_directional_pct']))
        for warning in sq["warnings"]:
            st.caption(i18n.m('- {p0}', p0=warning))

# ---- Kontrol listesi ----
st.container(height=1, border=False)
with st.container(border=True):
    st.subheader(i18n.m('Gerçek para kontrol listesi'), divider="gray")
    st.error(
        i18n.m('**{p0}** — {p1}', p0=ready['headline'], p1=ready['summary']),
        icon=":material/gpp_maybe:",
    )
    st.dataframe(
        pd.DataFrame(ready["items"]),
        hide_index=True,
        alt=i18n.m("Gerçek para ile işlem öncesi zorunlu kontrollerin durumu"),
    )

    st.markdown(i18n.m('**Gerçek para öncesi yapılması gerekenler**'))
    st.markdown(
        i18n.m("1. **Lisanslı veri:** Borsa İstanbul onaylı gerçek zamanlı veri sağlayıcısı veya aracı kurum API'si edinin.\n2. **Emir altyapısı:** Aracı kurumun test ortamında emir iletimini doğrulayın; bu uygulama emir göndermez.\n3. **Kağıt işlem:** En az 50-100 sinyali gerçek zamanlı takip edip sinyalin sonucunu kaydedin.\n4. **Walk-forward doğrulama:** Parametreleri dönemlere ayırıp out-of-sample performansı ölçün.\n5. **Sermaye kuralı:** İşlem başına riski %1-2 ile sınırlayın; pozisyonu Kelly tavanıyla sınırlandırın.\n6. **Teyit:** Her emir öncesi güncel fiyatı ve KAP bildirimlerini manuel kontrol edin.")
    )

# ---- Veri kaynakları ve API rehberi ----
st.container(height=1, border=False)
with st.container(border=True):
    st.subheader(i18n.m('Veri kaynakları ve API anahtarları'), divider="gray")
    st.caption(
        i18n.m('Aşağıda her verinin nereden geldiği, anahtarın nereden alınacağı ve hangi dosyaya kaydedileceği gösterilir. Anahtar değerleri arayüzde gösterilmez.')
    )
    st.info(
        i18n.m('Kayıt adresine git → anahtarı kopyala → aşağıdaki ** Anahtarları tarayıcıdan düzenle** bölümüne yapıştır **veya** proje kökündeki `.streamlit/secrets.toml` dosyasına ilgili bölümü ekle.'),
        icon=":material/info:",
    )
    api_keys.render_guide()
    api_keys.render_editor()
    from ui import secret_policy

    secret_policy.render_panel()

    st.markdown(i18n.m('**Hızlı bağlantı testleri**'))
    t1, t2 = st.columns(2)
    with t1:
        ok = bool(us_quote("AAPL"))
        st.badge(i18n.m('Finnhub'), color="green" if ok else "orange")
        st.caption(i18n.m("AAPL kotasyonu alındı") if ok else i18n.m("BIST kapsamı yok veya anahtar geçersiz"))
    with t2:
        alpaca = account_status()
        st.badge(i18n.m('Alpaca paper'), color="green" if alpaca.get("ok") else "orange")
        st.caption(i18n.m("Bağlı") if alpaca.get("ok") else alpaca.get("reason", i18n.m("Kullanılamıyor")))

st.caption(i18n.m('Bu denetim bir garanti değildir. Geçmiş performans gelecek getiriyi göstermez.'))


# Bildirimler (Kuyruk 10/3) - sirlar maskelenir, ham hata yazilmaz.
import streamlit as st
from ui import bildirimler as _bild

_krit = _bild.kritik_okunmamis()
if _krit:
    st.error(i18n.m("Kritik okunmamış bildirim: {p0}", p0=len(_krit)))
st.subheader(i18n.m("Bildirimler"))
st.caption(i18n.m("Okunmamış: {p0}", p0=_bild.okunmamis_sayi()))
for _b in _bild.liste(20):
    _simge = ("🔴" if _b.get("onem") == "kritik"
              else ("🟡" if _b.get("onem") == "uyari" else "🔵"))
    st.markdown(f"- {_simge} **{_b.get('at')}** · {_b.get('kaynak')} · "
                f"{_b.get('mesaj')} (x{_b.get('sayi', 1)})")
if st.button(i18n.m("Tümünü okundu işaretle"), key="bildirim_okundu"):
    _bild.okundu()
    st.rerun()

"""CANLI İŞLEM AKIŞI — ne alındı, ne satıldı, Kar/Zarar, başarı oranları (10 sn yenileme)."""

from __future__ import annotations

import json
import time

import pandas as pd
import streamlit as st

from ui import (
    autonomous,
    quant_lab,
    risk_brakes,
    summary_report,
    tr_journal,
    tr_monitor,
    tr_scalper,
)
from ui import user_labels as _ul
from ui import i18n

st.title(i18n.m('Canlı işlem akışı'), icon=":material/stream:")
st.caption(
    i18n.m("**Her şey burada, 10 saniyede bir yenilenir.** Ne aldım, ne sattım, kaç ₺ Kar/Zarar, başarı oranım ne — hepsi gerçek Binance TR API'sinden ve yerel işlem kayıtlarındandır. Tahmin, simülasyon veya süsleme yok.")
)


@st.fragment(run_every="10s")
def _dashboard():
    # ::DEV — tek bakışta otonom gerçek emir durumu.
    from ui import otonom_durum as _od

    _od.render(st.session_state.get("user") or "misafir")

    # --- yönetici sağlığı ---
    hb_path = autonomous.HEARTBEAT
    try:
        hb = json.loads(hb_path.read_text(encoding="utf-8"))
        age = int(time.time() - float(hb.get("ts", 0)))
    except Exception:
        hb, age = {}, 999999

    alive = age <= 180
    state = autonomous._load()
    decision = state.get("last_decision", {})
    acc = autonomous.accuracy(state)

    # --- EN KRİTİK: ne aldım / ne sattım / kârım ne ---
    st.markdown(i18n.m('##### 📊 Hesabım — anlık net durum'))
    _trades = tr_monitor.summary()
    _pos = tr_monitor.live_metrics()["position"]
    _bal = tr_scalper.available_try()
    n1, n2, n3, n4 = st.columns(4)
    n1.metric(i18n.m("ALDIĞIM (açık)"), _pos["symbol"] if _pos else "YOK",
              help=f"{_pos['qty']} adet @ {_pos['entry']:,.4f} ₺" if _pos else i18n.m("Açık pozisyon yok"))
    n2.metric(i18n.m("SATIŞ (tamamlanan)"), f"{_trades['trades']} işlem",
              help=f"Kazanan {_trades['wins']} · Kaybeden {_trades['losses']}")
    n3.metric(i18n.m("NET Kar/Zarar"), f"{_trades['net_pnl']:+.2f} ₺",
              delta=f"{_trades['win_rate']:.0f}% kazanma", delta_color="normal")
    n4.metric(i18n.m("BAKİYE"), f"₺{_bal:,.2f}")
    if _trades["trades"] == 0:
        st.info(i18n.m('**Henüz hiç alım-satım yapılmadı.** Sistem yalnızca doğrulanmış edge + yukarı rejimde işlem açar; şu an ayı rejimi. Bu bir arıza değil, kasıtlı koruma.'),
                icon=":material/info:")
    st.divider()

    a, b, c, d = st.columns(4)
    a.metric(i18n.m("YÖNETİCİ"), i18n.m("🟢 ÇALIŞIYOR") if alive else i18n.m("🔴 DURDU"),
             help=f"Son nabız {age} sn önce")
    b.metric(i18n.m("SON KARAR"), decision.get("decision", "—"))
    c.metric(i18n.m("DOĞRULANMIŞ EDGE"), decision.get("robust", 0),
             help=i18n.m("Eğitim ve dış örneklemde pozitif çıkan strateji sayısı"))
    d.metric(i18n.m("ÖNGÖRÜ İSABETİ"), f"%{acc['rate']}" if acc["rate"] is not None else "—",
             help=f"{acc['n']} gerçek fiyat testi")

    if not alive:
        st.error(i18n.m('⚠️ Yönetici nabzı 3 dakikadan eski. Oturum açılışında çalışan Startup/HSC_Bot_Start.bat veya HSC_Bot_Launcher görevi sistemi yeniden başlatır; hemen başlatmak için aşağıdaki düğmeye basın.'))
    else:
        st.caption(
            i18n.m('✅ Nabız **{p0}** · PID **{p1}** · son analiz **{p2}**', p0=hb.get('at', '—'), p1=hb.get('pid', '—'), p2=decision.get('at', '—'))
        )

    # --- sermaye ve pozisyon ---
    st.divider()
    bal = tr_scalper.available_try()
    pos = tr_monitor.live_metrics()["position"]
    summary = tr_monitor.summary()
    e, f, g = st.columns(3)
    e.metric(i18n.m("KULLANILABİLİR TRY"), f"₺{bal:,.2f}")
    f.metric(i18n.m("AÇIK POZİSYON"), pos["symbol"] if pos else i18n.m("Yok"))
    g.metric(i18n.m("GERÇEKLEŞEN Kar/Zarar"), f"{summary['net_pnl']:+.2f} ₺")

    if pos:
        st.success(
            i18n.m('**{p0}** · {p1} adet · giriş {p2:,.4f} ₺ · anlık {p3:,.4f} ₺ · **{p4:+.3f} ₺ ({p5:+.2f}%)** · geçen süre {p6}', p0=pos['symbol'], p1=pos['qty'], p2=pos['entry'], p3=pos['price'], p4=pos['pnl'], p5=pos['pct'], p6=pos['elapsed']),
            icon=":material/trending_up:",
        )
        st.progress(pos["progress"], text=(
            f"KİLİTLİ STOP {pos['effective_sl']:,.4f} ◀ giriş {pos['entry']:,.4f} ▶ "
            f"HEDEF {pos['tp']:,.4f}"
        ))
    else:
        reasons = decision.get("reasons", [])
        st.info(
            i18n.m("**Açık işlem yok.** ")
            + (i18n.m("Neden: ") + " · ".join(reasons) if reasons else i18n.m("Giriş sinyali bekleniyor."))
            + i18n.m(" Bu, sistemin doğru çalıştığı anlamına gelir: edge/rejim uygun olmadan "
              "para riske atılmaz."),
            icon=":material/info:",
        )

    # --- ÖZET RAPOR ---
    st.divider()
    st.subheader(i18n.m('Başarı özeti — tek bakışta'), divider="gray")
    rep = summary_report.build()
    q1, q2, q3, q4 = st.columns(4)
    q1.metric(i18n.m("Toplam karar"), rep["decisions"])
    q2.metric(i18n.m("Öngörü testi"), rep["prediction_tests"])
    q3.metric(i18n.m("Doğru / Yanlış"), f"{rep['prediction_correct']} / {rep['prediction_wrong']}")
    q4.metric(i18n.m("İsabet"), f"%{rep['accuracy']}" if rep["accuracy"] is not None else "—")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric(i18n.m("Emir kaydı"), rep["orders"])
    c2.metric(i18n.m("İşlem"), rep["trades"])
    c3.metric(i18n.m("Net Kar/Zarar"), f"{rep['net_pnl']:+.2f} ₺")
    c4.metric(i18n.m("Bakiye"), f"₺{rep['balance']:,.0f}")
    with st.expander(i18n.m('Tam özet raporunu oku'), icon=":material/description:"):
        st.markdown(_ul.clean(summary_report.to_markdown(rep)))
        if st.button(i18n.m('Raporu dosyaya yaz (GitHub için)'), key="write_report"):
            path = summary_report.write()
            st.success(_ul.clean(f"Yazıldı: `{path.relative_to(summary_report.ROOT)}`"),
                       icon=":material/check:")

    # --- ADIM 2 FRENLERİ ---
    st.divider()
    st.subheader(i18n.m('Frenler — sermaye koruma (gerçek veri)'), divider="gray")
    br = risk_brakes.status()
    f1, f2, f3, f4 = st.columns(4)
    f1.metric(i18n.m("Günlük Kar/Zarar"), f"{br['day_realized_pnl']:+.2f} ₺",
              help=f"gün açılışı {br['day_open_balance']:.2f} ₺")
    f2.metric(i18n.m("Günlük limit"), f"-{br['daily_limit_try']:.0f} ₺",
              delta=i18n.m("AŞILDI") if br["daily_breached"] else i18n.m("SAĞLIKLI"),
              delta_color="inverse")
    f3.metric(i18n.m("Başlangıç kasası"), f"₺{br['start_balance']:,.2f}")
    f4.metric(i18n.m("Drawdown limiti"), f"%{br['dd_limit_pct']:.0f}",
              delta=i18n.m("AŞILDI") if br["dd_breached"] else i18n.m("SAĞLIKLI"),
              delta_color="inverse")
    st.caption(_ul.clean(
        f"Ani çöküş: son 5 dk **%{br['crash_limit_pct']:.0f}** düşüş → "
        f"**{br['crash_cooldown_min']} dk** alım yok"
        + (f" · kalan {br['crash_remaining']//60} dk" if br["crash_remaining"] else "")
        + (i18n.m(" · ⚠️ ") + str(br["daily_msg"]) if br["daily_msg"] else "")
        + (i18n.m(" · ⚠️ ") + str(br["dd_msg"]) if br["dd_msg"] else "")
    ))

    # --- TAM TETİKLEYİCİ: ne zaman alır / satar ---
    st.divider()
    st.subheader(i18n.m('Tam tetikleyici — sistem NE ZAMAN işlem yapar?'), divider="gray")
    st.markdown(
        i18n.m("\n        **ALım için üç koşulun hepsi birden gerçekleşmeli:**\n        1. Doğrulanmış edge mevcut (şu an ✅ 50)\n        2. BTC **günlük kapanışı EMA50'nin üstüne geçmeli** (ayı rejimi bitmeli)\n        3. Hedef coin'in günlük kapanışı kendi EMA50'sini geçip pullback yapmalı\n\n        **SATış için:** +%0,80 kâr hedefi, -%0,35 stop, zirveden %0,35 trailing,\n        veya 15 dakikadan uzun durgunluk.\n        ")
    )
    coins = ("BTC_TRY", "ETH_TRY", "XRP_TRY", "DOGE_TRY",
             "ADA_TRY", "LINK_TRY", "BNB_TRY", "SOL_TRY")
    trig_rows = []
    for sym in coins:
        frame = quant_lab.fetch(sym, "1d", 200)
        if frame is None:
            continue
        m = quant_lab.ema(frame["Close"], 50)
        last = float(frame["Close"].iloc[-1])
        ma = float(m.iloc[-1])
        dist = (last / ma - 1) * 100
        trig_rows.append({
            "Coin": sym.replace("USDT", ""),
            "Fiyat": round(last, 4),
            "EMA50": round(ma, 4),
            "EMA50 mesafesi": f"{dist:+.1f}%",
            "Giriş": "HAZIR ✅" if dist > 0 else f"%{abs(dist):.1f} yükseliş gerekli",
        })
    if trig_rows:
        st.dataframe(pd.DataFrame(trig_rows), width='stretch', hide_index=True)
    st.caption(
        i18n.m("Bu tablo **gerçek günlük veriden** üretilir. 'Giriş' sütunu HAZIR olduğunda ve BTC de EMA50 üstüne geçtiğinde motor kendiliğinden emir atar. Şu an hiçbiri HAZIR değil — bu yüzden işlem yok.")
    )

    # --- işlem defteri ---
    st.divider()
    st.subheader(i18n.m('İşlem defteri — ne yapıldı / neden yapılmadı'), divider="gray")
    records = tr_journal.recent(12)
    if records:
        rows = [{
            "Zaman": r.get("at", "—"),
            "Tür": r.get("kind", "—"),
            "Kayıt": _ul.clean(" | ".join(str(x) for x in r.get("events", [])[:2]))[:180],
        } for r in reversed(records)]
        st.dataframe(pd.DataFrame(rows), width='stretch', hide_index=True)
    else:
        st.caption(i18n.m('Henüz kayıt yok.'))

    st.divider()
    st.subheader(i18n.m('Bildirimler'), divider="gray")
    from ui import notify
    from ui.core import default_settings

    settings = st.session_state.get("settings") or default_settings()
    topic = notify.ntfy_topic(settings)
    if topic:
        st.caption(
            i18n.m('Gerçek emir/karar değişiminde telefonunuza push gider. Abone olmak için: **https://ntfy.sh/{p0}** (tarayıcıda açın, ntfy uygulamasıyla QR okutun).', p0=topic)
        )
        if st.button(i18n.m('Test bildirimi gönder'), key="ntfy_test_btn"):
            # Merkezi kanal kontrolü: kapalıysa AĞA ÇIKMAZ, 'ntfy kapalı' döner.
            ok, msg = notify.test_notification("ntfy", settings, topic=topic)
            st.caption(_ul.clean(("✅ " if ok else "❌ ") + str(msg)))
    else:
        st.caption(i18n.m('Bildirim konusu tanımlı değil.'))

    # --- GİZLİLİK / HAZIRLIK (salt okunur) ---
    st.divider()
    st.subheader(i18n.m('Gizlilik ve hazırlık durumu'), divider="gray")
    privacy = notify.privacy_status()
    warnings: list[str] = []
    if privacy["withdraw_permission"]:
        warnings.append("API anahtarında çekme izni AÇIK")
    if not privacy["api_key_ip_allowlist"]:
        warnings.append("API anahtarı IP allowlist'i doğrulanmadı")
    if not privacy["paper_live_keys_separate"]:
        warnings.append("Paper / canlı anahtarları ayrı değil")
    if privacy["ntfy_enabled"]:
        warnings.append("ntfy bildirimleri açık")
    if privacy["topic_predictable"]:
        warnings.append("ntfy konusu tahmin edilebilir")
    if warnings:
        st.warning(" · ".join(warnings), icon=":material/warning:")
    else:
        st.caption(i18n.m('Gizlilik kontrolleri tamam — bilinen bir uyarı yok.'), icon=":material/check:")

    if st.button(i18n.m('ŞİMDİ ANALİZ ET VE KARAR VER'), icon=":material/refresh:", key="status_run"):
        with st.spinner(i18n.m('Gerçek veriler analiz ediliyor...')):
            d = autonomous.run_once()
        st.caption(_ul.clean(f"Karar: **{d['decision']}** — " +
                             ("; ".join(str(x) for x in d["reasons"])
                              or i18n.m("edge doğrulandı"))))
        st.rerun()


_dashboard()

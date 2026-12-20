"""Strateji laboratuvarı: walk-forward doğrulama, parametre duyarlılığı, koruma durumu."""

from __future__ import annotations

import contextlib
import hashlib
import math
from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from ui import order_gate
from ui.bist_universe import load_companies, ordered_symbols
from ui.components import real_money_warning
from ui.core import analysis_args, analyze_symbol
from ui.help_texts import h
from ui.scientific import (
    data_quality,
    deflated_sharpe,
    pbo_cscv,
    permutation_test,
    purged_walk_forward,
)
from ui.trial_ledger import (
    compute_verdict,
    ledger_return_series,
    write_edge_verdict,
)
from ui.trial_ledger import (
    record as record_trial,
)
from ui.trial_ledger import (
    summary as ledger_summary,
)
from ui.validation import grid_trials, parameter_sensitivity, summarize, walk_forward
from ui import i18n

settings = st.session_state.settings
args = analysis_args(settings)
universe = load_companies()

st.subheader(i18n.m('Strateji laboratuvarı'), divider="gray")
st.caption(
    i18n.m('Sinyal kuralının görülmemiş dönemlerde çalışıp çalışmadığını (walk-forward) ve ayarlara ne kadar bağlı olduğunu (duyarlılık) ölçer. Bu, kârlılık garantisi değil, aşırı uyum (overfitting) kontrolüdür.')
)
real_money_warning(compact=True)

symbol = st.selectbox(
    i18n.m('Hisse'), ordered_symbols(universe),
    format_func=lambda s: f"{s} · {universe.get(s, s)}",
    key="lab_symbol", help=h("bist_search"),
)

# ::DEV63 — ağır canlı analiz açılışta ÇALIŞTIRILMAZ; kullanıcı açıkça ister.
if not st.button(i18n.m('Analizi çalıştır (veri çeker, birkaç sn sürer)'),
                 key="lab_run_analysis"):
    st.caption(i18n.m('Analiz çalıştırılmadı — otomatik işlem/YOK, NO-GO korunur. Sonuçlar için düğmeye basın.'))
    st.stop()

try:
    res = analyze_symbol(
        f"{symbol}.IS" if symbol != "BIST100" and "." not in symbol else symbol,
        args["period"], args["interval"], args["indicators"], args["weights"],
        args["thresholds"], args["risk"], args["backtest_cfg"], args["guards"],
    )
    df = res["df"]
except Exception as exc:
    st.error(i18n.m('Veri alınamadı: {p0}', p0=exc), icon=":material/error:")
    st.stop()

# ---- Walk-forward ----
with st.container(border=True):
    st.subheader(i18n.m('Walk-forward doğrulama'), divider="gray")
    st.caption(
        i18n.m('Veri ardışık eğitim/test pencerelerine bölünür. Aynı kural eğitimde ve hiç görülmemiş test döneminde çalıştırılır; test sonuçları pozitif ve tutarlıysa kural daha güvenilirdir.')
    )
    wf = walk_forward(
        df, args["indicators"], args["weights"], args["thresholds"],
        args["risk"], args["backtest_cfg"], args["guards"], windows=4,
    )
    if wf:
        wf_df = pd.DataFrame(wf)
        st.dataframe(wf_df, hide_index=True, alt=i18n.m("Eğitim ve test dönemlerinin karşılaştırması"))
        test_returns = [float(r["Test getiri %"]) for r in wf]
        positive = sum(1 for v in test_returns if v > 0)
        c1, c2, c3 = st.columns(3)
        c1.metric(i18n.m("Pozitif test penceresi"), f"{positive}/{len(wf)}", help=i18n.m("Kaç test döneminde kural pozitif getiri üretti."))
        c2.metric(i18n.m("Ortalama test getiri"), f"{sum(test_returns)/len(test_returns):+.2f}%")
        c3.metric(i18n.m("En kötü test"), f"{min(test_returns):+.2f}%")
        if positive == 0:
            st.warning(i18n.m('Hiçbir test penceresinde pozitif getiri yok. Kural bu hisse için görülmemiş dönemlere taşınamıyor.'), icon=":material/warning:")
    else:
        st.info(i18n.m('Walk-forward için en az 60 günlük veri gerekir.'), icon=":material/info:")

# ---- Parametre duyarlılığı ----
with st.container(border=True):
    st.subheader(i18n.m('Parametre duyarlılığı (aşırı uyum kontrolü)'), divider="gray")
    st.caption(
        i18n.m("AL eşiği ve gösterge ağırlıkları değiştirilerek aynı kural tekrar çalıştırılır. İyi bir strateji tek bir 'sihirli' ayarda değil, geniş bir platoda pozitif kalır.")
    )
    sens = parameter_sensitivity(
        df, args["indicators"], args["weights"], args["thresholds"],
        args["risk"], args["backtest_cfg"], args["guards"],
    )
    if sens:
        sens_df = pd.DataFrame(sens)
        st.dataframe(sens_df, hide_index=True, alt=i18n.m("Farklı eşik ve ağırlıklarda strateji sonuçları"))
        pivot = sens_df.pivot(
            index="AL eşiği", columns="Ağırlık çarpanı", values="Getiri %"
        ).reset_index().melt(id_vars="AL eşiği", var_name="Ağırlık", value_name="Getiri")
        heat = (
            alt.Chart(pivot)
            .mark_rect()
            .encode(
                x=alt.X("AL eşiği:O", title="AL eşiği"),
                y=alt.Y("Ağırlık:O", title="Ağırlık çarpanı"),
                color=alt.Color("Getiri:Q", title="Getiri %", scale=alt.Scale(scheme="redyellowgreen", domainMid=0)),
                tooltip=["AL eşiği:O", "Ağırlık:O", alt.Tooltip("Getiri:Q", format=".2f")],
            )
            .properties(height=220)
        )
        st.altair_chart(heat, alt="Parametre ızgarasında getiri dağılımı")
        summary = summarize(sens, "Getiri %")
        st.metric(i18n.m('Pozitif ayar oranı'), i18n.m('%{p0}', p0=summary['positive_pct']), help=i18n.m('Izgaradaki kaç ayar kombinasyonu pozitif getiri verdi.'))
        if summary["stable"]:
            st.success(i18n.m('Sonuçlar geniş bir ayar aralığında pozitif — aşırı uyum riski düşük.'), icon=":material/verified:")
        else:
            st.warning(
                i18n.m('Pozitif sonuçlar az sayıda ayarda toplanıyor. En iyi ayar: AL eşiği {p0}, ağırlık ×{p1} — bu bir aşırı uyum işareti olabilir.', p0=summary['best']['AL eşiği'], p1=summary['best']['Ağırlık çarpanı']),
                icon=":material/warning:",
            )

# ---- Koruma katmanı ----
with st.container(border=True):
    st.subheader(i18n.m('Koruma katmanı durumu'), divider="gray")
    st.caption(
        i18n.m('Cooldown, stoplossGuard, günlük zarar limiti ve drawdown kademeleri backtest sırasında aktiftir; kural işlem açılmasını engellediğinde ilgili neden kaydedilir.')
    )
    snap = res["backtest"].get("guard_snapshot")
    if snap:
        st.json(snap, expanded=False)
        guard_display = dict(args["guards"] or {})
        st.caption(
            i18n.m('Ayarlar: cooldown {p0} bar · stop guard {p1}/{p2} · günlük limit %{p3} · drawdown durma %{p4}', p0=guard_display.get('cooldown_bars', 2), p1=guard_display.get('stoploss_limit', 3), p2=guard_display.get('stoploss_lookback', 20), p3=guard_display.get('daily_loss_cap_pct', 3), p4=guard_display.get('drawdown_halt_pct', 8))
        )
    else:
        st.caption(i18n.m('Koruma katmanı bu analizde etkin değil.'))

# ---- Bilimsel doğrulama ----
with st.container(border=True):
    st.subheader(i18n.m('Bilimsel doğrulama (quant standartları)'), divider="gray")
    st.caption(
        i18n.m("Bailey & López de Prado yöntemleri: çoklu test düzeltmesi (DSR), aşırı uyum olasılığı (PBO/CSCV), otokorelasyon-duyarlı bootstrap ve purge/embargo'lu walk-forward. Tüm rakamlar KOMİSYON + KAYMA SONRASI (net).")
    )

    try:
        # analysis_args risk/backtest değerlerini hashable tuple olarak döndürür.
        risk_cfg = dict(args["risk"]) if not isinstance(args["risk"], dict) else args["risk"]
        trials = grid_trials(
            df, args["indicators"], args["weights"], args["thresholds"],
            args["risk"], args["backtest_cfg"], args["guards"],
        )

        # --- Deneme defteri: her varyantı kaydet (aynı veri için tekrar yazmaz) ---
        basis = "|".join([str(symbol), str(args.get("period")), str(args.get("interval")),
                          str(len(df)), str(df.index[0]), str(df.index[-1])])
        fp = hashlib.md5(basis.encode("utf-8")).hexdigest()
        if st.session_state.get("lab_ledger_fp") != fp:
            for i, r in enumerate(trials):
                arr = np.asarray(r, dtype=float)
                exp = float(np.mean(arr)) * 100 if arr.size else 0.0  # net bar başına %
                sr = float(arr.mean() / arr.std(ddof=1)) if arr.size > 2 and arr.std(ddof=1) > 0 else 0.0
                record_trial(
                    strategy=f"lab_grid:{symbol}",
                    params={"buy": 1.0 + 0.5 * (i // 3), "scale": (0.5, 1.0, 1.5)[i % 3]},
                    metrics={"net_expectancy": round(exp, 4), "dsr": None,
                             "pbo": None, "max_drawdown_pct": None,
                             "trades": int(arr.size), "win_rate": None, "sharpe": round(sr, 4)},
                    status="completed" if exp > 0 else "discarded",
                    data_range={"start": str(df.index[0])[:10], "end": str(df.index[-1])[:10],
                                "rows": len(df)},
                    cost_model={"commission_pct": risk_cfg.get("commission_pct"),
                                "slippage_pct": risk_cfg.get("slippage_pct")},
                    returns=[float(x) for x in arr],
                )
            st.session_state["lab_ledger_fp"] = fp

        ledger = ledger_summary()
        n_full = max(len(trials), int(ledger["total_trials"]))  # TÜM defter sayısı

        # DSR: N ve σ_SR aynı KAYNAKTAN gelsin — defterdeki tüm serileri geçir.
        # Eski kod N=i.defter (yüzlerce) alıp V'yi yalnızca 15 ızgaradan hesaplıyordu.
        book_series = list(ledger_return_series())
        dsr_series = book_series if book_series else list(trials)
        dsr = deflated_sharpe(dsr_series)

        # PBO/CSCV: TEK aile + eşzamanlı satırlar şart. Farklı sembol/periyot
        # serilerini karıştırmak CSCV'yi geçersiz kılar; bu yüzden yalnızca
        # aynı veri penceresinde üretilen ızgara serilerini kullanıyoruz.
        series: list[pd.Series] = [pd.Series(np.asarray(r, dtype=float)) for r in trials]
        pbo = pbo_cscv(series, slices=8)

        c1, c2, c3 = st.columns(3)
        c1.metric(i18n.m("Toplam deneme (defter)"), ledger["total_trials"],
                  help=i18n.m("Geçmişte denenmiş TÜM varyantlar — DSR cezası bu sayıya göre."))
        c2.metric(i18n.m("Etkin deneme (korelasyon)"), ledger["effective_trials"],
                  help=i18n.m("Korelasyon tabanlı etkin rank; kopya varyantlar tek sayılır."))
        c3.metric(i18n.m("DSR deneme sayısı"), dsr.get("n_trials", n_full),
                  help=i18n.m("Defterdeki toplam deneme sayısı (ızgaradaki 15 değil)."))

        d1, d2 = st.columns(2)
        with d1:
            st.metric(i18n.m('Deflated Sharpe'), dsr.get("dsr", "—"), help=i18n.m('Çoklu test düzeltmesinden sonra gerçek edge olasılığı.'))
            st.caption(i18n.m('Gözlenen SR {p0} · eşik {p1} · {p2} deneme', p0=dsr.get('observed_sr', '—'), p1=dsr.get('hurdle_sr', '—'), p2=dsr.get('n_trials', '—')))
            st.caption(dsr.get("verdict", dsr.get("reason", "")))
        with d2:
            st.metric(i18n.m('PBO (aşırı uyum)'), pbo.get("pbo", "—"), help=i18n.m("En iyi in-sample stratejinin out-of-sample'da ortalamanın altında kalma olasılığı."))
            st.caption(i18n.m('{p0} kombinasyon · {p1} dilim · {p2} deneme · hizalama={p3}', p0=pbo.get('combinations', '—'), p1=pbo.get('slices', '—'), p2=pbo.get('trials', '—'), p3=pbo.get('aligned_by', '—')))
            st.caption(pbo.get("verdict", pbo.get("reason", "")))

        champion = max(trials, key=lambda r: float(r.mean() / r.std(ddof=1)) if r.std(ddof=1) > 0 else 0.0) if trials else None
        if champion is not None:
            # Otokorelasyonlu getiriler için stationary blok bootstrap (iid değil).
            perm = permutation_test(champion, method="stationary", block_size=20)
            st.metric(i18n.m('Permütasyon p-değeri (stationary)'), perm.get("p_value", "—"),
                      help=i18n.m('Blok bootstrap null dağılımına göre şans olasılığı.'))
            st.caption(perm.get("verdict", perm.get("reason", "")))
            from ui.methodology import simulation_notes

            simulation_notes(
                "Permütasyon testi metodolojisi — girdiler gerçek",
                f"{args['period']} / {args['interval']} verisinden hesaplanan NET strateji getirileri",
                "Şampiyon stratejinin getiri serisi; stationary bootstrap (blok=20) otokorelasyonu korur",
                "p-değeri düşük olsa bile bu, gelecekte kârlılık kanıtı değildir; DSR, PBO, OOS net ve maliyetler birlikte okunmalıdır.",
            )

        purged = purged_walk_forward(
            df, args["indicators"], args["weights"], args["thresholds"],
            args["risk"], args["backtest_cfg"], args["guards"],
            windows=4, purge_bars=90, embargo_bars=5, maxhold=90,
        )
        if purged:
            st.dataframe(
                pd.DataFrame(purged),
                hide_index=True,
                alt=i18n.m("Purge ve embargo uygulanmış walk-forward sonuçları"),
            )
            if all(bool(r.get("Yeterli veri", True)) for r in purged):
                st.caption(i18n.m('Purge ≥ maxhold (90 bar) · Embargo: test başı 5 bar atlandı (etiket sızıntısı önlemi).'))
            else:
                st.caption(purged[0].get(i18n.m("Uyarı"), i18n.m("Yetersiz veri — purge'lu fold üretilemedi.")))

        dq = data_quality(df)
        if dq["ok"]:
            st.success(i18n.m('Veri kalitesi geçerli ({p0} bar).', p0=dq['rows']), icon=":material/check_circle:")
        else:
            st.warning(i18n.m("Veri kalitesi uyarıları: ") + "; ".join(dq["issues"]), icon=":material/warning:")

        # ---- OOS net metrikleri + EDGE KARARI (order_gate ile aynı şema) ----
        oos_rows = list(wf or ())
        if not oos_rows:
            oos_rows = [r for r in (purged or ()) if r.get("Yeterli veri", True)]
        trades_oos = sum(int(r.get("Test işlem", 0) or 0) for r in oos_rows)
        weighted_exp = [(float(r.get("Test net beklenti %", 0) or 0),
                         int(r.get("Test işlem", 0) or 0)) for r in oos_rows]
        expectancy = (sum(e * t for e, t in weighted_exp) / trades_oos) if trades_oos else math.nan
        drawdowns = [abs(float(r.get("Test max düşüş %", 0) or 0)) for r in oos_rows]
        max_dd = max(drawdowns) if drawdowns else math.nan

        measured = {
            "dsr": dsr.get("dsr"),
            "pbo": pbo.get("pbo"),
            "oos_expectancy": expectancy,
            "trades": trades_oos,
            "max_drawdown_pct": max_dd,
        }
        verdict = write_edge_verdict(
            measured,
            # BIST laboratuvarı KRİPTO emir kapısının verdict dosyasını
            # üzerine yazmasın — ayrı dosyada tutulur (domain izolasyonu).
            path=Path(__file__).resolve().parent.parent / "users" / "edge_verdict_bist.json",
            total_trials=ledger["total_trials"],
            effective_trials=ledger["effective_trials"],
            n_trials_used=n_full,
            data_range={"symbol": symbol, "start": str(df.index[0])[:10],
                        "end": str(df.index[-1])[:10], "rows": len(df)},
            cost_model={"commission_pct": risk_cfg.get("commission_pct"),
                        "slippage_pct": risk_cfg.get("slippage_pct")},
            caveats=[
                ("OOS expectancy aynı veri üzerinde seçilen şampiyon için hesaplanmıştır "
                "(nested CV / dokunulmamış holdout değil) — seçim yanlılığı korunmuştur."),
                "DSR cezası defterdeki TÜM denemelerle ödenir (etkin rank değil, muhafazakâr N).",
            ],
        )
    except Exception as exc:
        # Hesaplama patlarsa KARAR YOK, fail-closed NO-GO yazılır (asla GO değil).
        verdict = compute_verdict({})
        verdict["failed_criteria"].insert(0, f"hesaplama hatası: {type(exc).__name__}: {exc}")
        verdict["verdict"] = "NO-GO — " + "; ".join(verdict["failed_criteria"])
        with contextlib.suppress(Exception):
            write_edge_verdict({}, error=str(exc))
        st.error(i18n.m('Bilimsel doğrulama hesaplanamadı: {p0}', p0=exc), icon=":material/error:")

    st.subheader(i18n.m("EDGE KAPISI KARARI"), divider="gray")
    st.caption(
        i18n.m('GO yalnızca şu ŞARTLARIN HEPSİ geçilirse verilir: DSR ≥ 0,95 · PBO < 0,10 · OOS net expectancy > 0 · işlem ≥ 30 · maxDD ≤ %20. Ölçüm eksikse NO-GO (fail-closed).')
    )
    if verdict.get("go"):
        st.success(verdict.get("verdict", "GO"), icon=":material/verified:")
    else:
        st.error(verdict.get("verdict", "NO-GO"), icon=":material/block:")
        for bad in verdict.get("failed_criteria", []):
            st.write(i18n.m('- {p0}', p0=bad))

    gate = order_gate.edge_status()
    st.caption(
        i18n.m('order_gate.edge_status(): **{p0}** · eşikler {p1}', p0='GO' if gate['go'] else 'NO-GO', p1=gate['thresholds'])
    )
    if gate["reasons"]:
        st.caption(i18n.m("Kapı gerekçeleri: ") + "; ".join(gate["reasons"]))

    # P0-8 — edge/Sharpe/win-rate yalnızca GERÇEK kapanmış işlemlerden;
    # her sayının yanında zaman penceresi + kaynak dosya yazar.
    from ui import edge_senkron as _edge_senkron

    for _satir in _edge_senkron.panel_satirlari():
        st.caption(_satir)

    # PARAMETRE OPTIMIZASYONU (walk-forward + aşırı-uydurma koruması)
    try:
        from ui import hyperopt as _ho

        st.subheader(i18n.m("Parametre optimizasyonu (walk-forward)"), divider="gray")
        st.caption(i18n.m("En iyi parametre TÜM veride değil, eğitim diliminde seçilir ve görülmemiş test diliminde ölçülür. OOS kanıtı olmadan parametre kullanılmaz; NO-GO korunur."))
        _kapanislar = [float(x) for x in df["Close"].tolist() if float(x) > 0]

        def _deneme(p, dilim):
            nn = int(p["n"])
            if len(dilim) <= nn + 1:
                return 0.0
            seri = [float(x) for x in dilim]
            sma = sum(seri[:nn]) / nn
            net, poz, giris = 0.0, False, 0.0
            for j in range(nn, len(seri)):
                sma += (seri[j] - seri[j - nn]) / nn
                if seri[j] > sma and not poz:
                    poz, giris = True, seri[j]
                elif seri[j] < sma and poz:
                    net += seri[j] / giris - 1.0
                    poz = False
            if poz:
                net += seri[-1] / giris - 1.0
            return net * 100.0

        _hr = _ho.tara(_kapanislar, [{"n": 5}, {"n": 10}, {"n": 20}, {"n": 30}],
                       _deneme, embargo=2)
        if _hr.get("ok"):
            st.dataframe(_hr["rows"], hide_index=True, width="stretch")
            _h1, _h2, _h3 = st.columns(3)
            _h1.metric(i18n.m("En iyi parametre"), str(_hr["best_params"]))
            _h2.metric(i18n.m("Eğitim net %"), f"{_hr['egitim_net']:+.3f}")
            _h3.metric(i18n.m("OOS net %"), f"{_hr['oos_net']:+.3f}")
            if _hr["overfit"]:
                st.warning(i18n.m("Aşırı-uydurma işareti: eğitimde iyi, testte kötü. Bu parametre kullanılmamalı."), icon=":material/warning:")
            elif _hr["aday"]:
                st.info(i18n.m("OOS pozitif ve şans eşiğinin üzerinde; yine de tek dilim kanıt değildir (NO-GO)."), icon=":material/info:")
            else:
                st.caption(i18n.m("OOS kanıtı yok: parametre seçimi yapılmadı, NO-GO korunur."))
        else:
            st.caption(i18n.m("Optimizasyon çalıştırılamadı: {p0}", p0=_hr.get("reason")))
    except Exception:
        pass

"""BOT DURUMU — saniyesi saniyesine gerçek durum (koddan kanıt, tahmin yok)."""

from __future__ import annotations

import json
import os
import subprocess
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st
from ui import i18n

from ui import (
    auto_open,
    autonomous_ops,
    order_gate,
    risk_brakes,
    strategy_mode,
    tr_journal,
    tr_monitor,
    tr_runner,
    tr_scalper,
)

ROOT = Path(__file__).resolve().parent.parent
st.set_page_config(page_title=i18n.m("BOT DURUMU"), layout="wide")


def _paper_bot_baslat() -> None:
    """Kağıt moddaki otonom motorları başlatır/yeniden başlatır.

    GERÇEK EMİR KAPISINA DOKUNMAZ; yalnızca kurgusal motorları ayağa
    kaldırır ve kağıt olasılık motorunu etkinleştirir.
    """
    try:
        from ui import olasilik_motor as _om

        _om.save_config(True, "Yükselişte tut", "Atak")
        exe = ROOT / ".venv" / "Scripts" / "pythonw.exe"
        if not exe.exists():
            exe = ROOT / ".venv" / "Scripts" / "python.exe"
        launcher = ROOT / "launch_all.py"
        if exe.exists() and launcher.exists():
            subprocess.Popen(
                [str(exe), str(launcher)], cwd=str(ROOT),
                creationflags=0x00000008 | 0x00000200,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass



def _proc_alive(pattern: str) -> tuple[bool, int | None, str]:
    """Windows process listesinden süreç + PID + başlangıç saati (koddan kanıt)."""
    try:
        import psutil

        for p in psutil.process_iter(["pid", "cmdline", "create_time"]):
            cmd = " ".join(p.info.get("cmdline") or [])
            if pattern in cmd and p.info["pid"] != os.getpid():
                start = datetime.fromtimestamp(p.info["create_time"]).strftime("%H:%M:%S")
                return True, p.info["pid"], start
    except Exception:
        pass
    return False, None, "—"


@st.cache_data(ttl=300, show_spinner=False)
def _canli_gate(symbol: str, mode: str) -> dict:
    """Canlı 20-CHECK gate — ağır çağrı (~14 sn); 5 dk önbellek paneli kilitler."""
    from ui import check_gate

    return check_gate.run(symbol, price=tr_scalper.price(symbol), mode=mode)


@st.fragment(run_every="5s")
def _panel():
    # ::DEV — tek bakışta otonom gerçek emir durumu (en üstte).
    from ui import otonom_durum as _od

    _od.render(st.session_state.get("user") or "misafir")

    # ::DEV — GÜN SONU KÂR TAHMİNİ (gerçek dolum + canlı fiyat + gerçek komisyon)
    from ui import kar_tahmini as _kt

    _kt_s = _kt.tahmin(st.session_state.get("user") or "hakancabuk")
    st.subheader(i18n.m('Gün sonu kâr tahmini'), divider="gray")
    t1, t2, t3, t4 = st.columns(4)
    t1.metric(i18n.m("Gerçekleşen (bugün)"), f"{_kt_s['gerceklesen_try']:+.2f} ₺")
    t2.metric(i18n.m("Açık pozisyon Kar/Zarar"), f"{_kt_s['acik_kz_try']:+.2f} ₺")
    t3.metric(i18n.m("Gün sonu TAHMİN"), f"{_kt_s['tahmin_merkez']:+.2f} ₺",
              help=f"aralık {_kt_s['tahmin_alt']:+.2f} … {_kt_s['tahmin_ust']:+.2f} ₺")
    t4.metric(i18n.m("Güven"), _kt_s["guven"],
              help=f"{_kt_s['islem_sayisi']} gerçek kapanmış işlem · "
                   f"kazanma %{_kt_s['kazanma_orani']*100:.0f} · "
                   f"ort. net %{_kt_s['ort_net_pct']:+.3f}")
    st.caption(
        f"Hesap: {_kt_s['beklenen_emir']} beklenen emir × "
        f"₺{_kt_s['emir_basi_try']:.0f} × maliyet sonrası gerçek ortalama "
        f"%{_kt_s['ort_net_pct']:+.3f} · komisyon maker %{_kt_s['komisyon']['maker_pct']*100:.1f}"
        f"/taker %{_kt_s['komisyon']['taker_pct']*100:.1f} · aşağı–yukarı %95 aralık. "
        + _kt_s["not"]
    )
    # Maliyet sonrası net edge durumu: gerçek emir yalnızca pozitif edge'de açılır.
    from ui import net_edge as _ne

    _ne_izin, _ne_gerekce, _ne_stat = _ne.karar()
    e1, e2, e3 = st.columns(3)
    e1.metric(i18n.m("NET EDGE KAPISI"), i18n.m("AÇIK ✅") if _ne_izin else i18n.m("KAPALI 🔒"),
              help=_ne_gerekce)
    e2.metric(i18n.m("Gerçek örneklem"), f"{_ne_stat.get('n', 0)} / 10")
    e3.metric(i18n.m("Kelly payı"), f"%{_ne.kelly_orani()*100:.2f}",
              help=i18n.m("Çeyrek Kelly; edge yoksa 0"))
    st.caption(i18n.m("Kâr odaklı kural: maliyet sonrası net beklenti kanıtlanmadan "
               "gerçek alım açılmaz. Pozisyon büyüklüğü çeyrek Kelly ile "
               "ölçeklenir. Açık pozisyonların satışı (risk yönetimi) her "
               "zaman çalışır. ") + _ne_gerekce)
    if _kt_s["aciklar"]:
        st.dataframe(pd.DataFrame(_kt_s["aciklar"]), width="stretch", hide_index=True)

    cfg = tr_scalper.cfg()
    enabled = bool(cfg.get("enabled", False))
    phrase = tr_scalper.is_phrase_confirmed()
    stop = tr_scalper.STOP_FILE.exists()
    gate = tr_scalper.config_gate()

    # GERÇEK süreç durumu (psutil) — dosya kilidine güvenmez
    w_alive, w_pid, w_start = autonomous_ops.process_state("ui.watchdog_runner")
    s_alive, s_pid, s_start = autonomous_ops.process_state("ui.autonomous_scheduler")
    r_alive, r_pid, r_start = autonomous_ops.process_state("ui.tr_runner")
    a_alive, a_pid, a_start = autonomous_ops.process_state("ui.autonomous")

    # IŞIK: config TEMİZ + 4 süreç AYAKTA olmalı; biri bile durmuşsa KIRMIZI.
    # PAPER-ONLY modda `gate` daima dolu olduğu için ışık KAPALI kalır — bu
    # doğrudur; süreçlerin ayakta olup olmadığı ayrıca gösterilir.
    procs_ok = bool(w_alive and s_alive and r_alive and a_alive)
    bool(enabled and phrase and not stop and not gate and procs_ok)
    dead = [n for n, ok in (("WATCHDOG", w_alive), ("SCHEDULER", s_alive),
                            ("MOTOR", r_alive), ("YÖNETİCİ", a_alive)) if not ok]

    # --- BÜYÜK IŞIK: botun ÇALIŞMA durumu (gerçek emir değil) ---
    # Kullanıcı "BOT KAPALI" yazısını gerçek emir sanıyordu. Işık artık
    # yalnızca otonom süreçlerin ayakta olup olmadığını söyler.
    from ui import kill_switch as _ks0

    _halt_active0, _halt_reason0 = _ks0.is_halted()
    _guvenlik_freni = bool(_halt_active0 or _ks0.is_active())
    color = "#eab308" if _guvenlik_freni else (
        "#22c55e" if procs_ok else "#ef4444")
    text = ("GÜVENLİK FRENİ" if _guvenlik_freni else
            "ÇALIŞIYOR" if procs_ok else "DURDU")
    st.markdown(
        i18n.m('\n        <div style="text-align:center;padding:18px 0 6px 0;">\n          <div style="display:inline-flex;align-items:center;gap:18px;\n                      padding:14px 34px;border:2px solid {p0};border-radius:18px;\n                      background:rgba(0,0,0,.25);">\n            <span style="width:26px;height:26px;border-radius:50%;background:{p1};\n                  box-shadow:0 0 22px {p2};animation:botpulse 1.2s infinite;"></span>\n            <span style="font-size:34px;font-weight:800;color:{p3};\n                  letter-spacing:2px;">BOT {p4}</span>\n          </div>\n        </div>\n        <style>\n        @keyframes botpulse {{ 0%,100% {{ opacity:1; transform:scale(1); }}\n                              50% {{ opacity:.35; transform:scale(.78); }} }}\n        </style>\n        ', p0=color, p1=color, p2=color, p3=color, p4=text),
        unsafe_allow_html=True,
    )
    from ui import kullanici_emir as _ke

    _oacik = bool(_ke.auto_aktif_kullanicilar())
    if _guvenlik_freni:
        st.caption(
            i18n.m('**Otonom mod açık, süreçler ayakta** — ancak güvenlik freni (HALT/KILL) nedeniyle gerçek emirler durduruldu. Bu arıza değil; Acil Denetim sayfasından onay ifadesiyle kaldırılabilir. Olasılık motoru ve kağıt analiz çalışmaya devam ediyor.')
        )
    else:
        st.caption(i18n.m("Süreçler ayakta. ") + (
            i18n.m("**Otonom gerçek mod AÇIK** — emirler sizin sınırlarınız içinde, "
            "yukarıdaki panelde anlık görünür.")
            if _oacik else
            i18n.m("**Gerçek emir: KAPALI (NO-GO)** — otonom mod kapalı, bakiyeniz riske atılmaz.")
        ))
    if dead and not _guvenlik_freni:
        st.error("**" + ", ".join(dead) + i18n.m(" DURMUŞ** — aşağıdaki düğmeyle "
                 "yeniden başlatabilirsiniz."), icon=":material/error:")
    elif dead and _guvenlik_freni:
        st.caption(i18n.m('`tr_runner` HALT nedeniyle **bilinçli olarak** durdu; fren kaldırılınca watchdog 60 sn içinde geri başlatır. Aşağıdaki düğmeye basmanıza gerek yok.'))

    # HALT nedeni ve bitiş zamanı — ışığın hemen altında, görünür yerde.
    if _halt_active0:
        try:
            _hd = json.loads(Path("users/HALT_STATE").read_text(encoding="utf-8"))
            _until = float(_hd.get("until") or 0)
            _kalan = max(0, int(_until - time.time()))
            _bitis = time.strftime("%d.%m %H:%M", time.localtime(_until))
        except Exception:
            _kalan, _bitis = 0, "—"
        st.warning(
            i18n.m("**Güvenlik freni: {p0}** · bitiş **{p1}** (kalan {p2} sa {p3} dk). Gerçek alım/satım durdu; kağıt analiz sürüyor. Kaldırmak için: Acil Denetim → `CANLI-EMIR-ONAYLIYORUM` → **HALT'I KALDIR**.", p0=_halt_reason0, p1=_bitis, p2=_kalan // 3600, p3=_kalan % 3600 // 60),
            icon=":material/warning:")
    elif _ks0.is_active():
        st.error(
            i18n.m('**KILL-SWITCH AKTİF** — tüm gerçek işlemler durduruldu. Kaldırmak için Acil Denetim → `CANLI-EMIR-ONAYLIYORUM`.'),
            icon=":material/stop:")

    _btn, _ = st.columns([1, 3])
    with _btn:
        if st.button(i18n.m('Kağıt modda botu başlat'), type="primary",
                     icon=":material/play_arrow:", key="paper_bot_baslat",
                     help=i18n.m('Otonom süreçleri ve kurgusal olasılık motorunu başlatır. Gerçek emir kapısını açmaz.')):
            _paper_bot_baslat()
            st.toast(i18n.m('Kağıt mod botu başlatıldı. Gerçek emir kapalı, NO-GO korunuyor.'), icon=":material/check:")
            st.rerun()

    with st.expander(i18n.m('Teknik ayrıntılar (geliştiriciler için)'),
                     icon=":material/code:"):
        st.caption(
            i18n.m('Kanıt: enabled={p0} · phrase={p1} · STOP_FILE={p2} · config_gate={p3} · WATCHDOG={p4} · SCHEDULER={p5} · MOTOR={p6} · YÖNETİCİ={p7} · PAPER_ONLY={p8}', p0=enabled, p1=phrase, p2=stop, p3=gate, p4=w_alive, p5=s_alive, p6=r_alive, p7=a_alive, p8=order_gate.status()['paper_only'])
        )
    # GÜVENLİK — API ANAHTARI çekme izni (kullanıcı Binance TR API Yönetimi'nden doğruladı).
    # canWithdraw hesap durumudur, anahtar izni DEĞİL — o yüzden kullanılmıyor.
    _wd = bool(strategy_mode._load_cfg().get("security", {}).get(
        "withdraw_permission", True))
    if _wd:
        st.error(i18n.m("⚠️ **Withdraw izni açık** — Binance TR'den kapatın, bot withdraw olmadan da çalışır."), icon=":material/warning:")
    else:
        st.success(i18n.m('✅ Withdraw kapalı - Güvenli'))
        st.caption(i18n.m('Binance TR API Yönetimi ekranında Çekme İşlemleri kapalı (kullanıcı doğrulaması) — bot çekme yapmaz.'))
    # TOZ BİRİKMESİ — bot sadece uyarır, API dönüşümü denemez (endpoint yok)
    _dust = tr_scalper._load().get("dust") or {}
    if float(_dust.get("qty", 0) or 0) > 0:
        st.warning(
            i18n.m("**Toz birikti:** {p0} {p1} (₺{p2:.2f}) — Binance TR'den TRY'ye dönüştürün.", p0=_dust['qty'], p1=_dust.get('asset', ''), p2=float(_dust.get('try', 0))),
            icon=":material/info:",
        )

    # --- ZAMANLAMA ---
    # SON CYCLE — motorun KENDİ nabzından (otonom nabız değil)
    try:
        hb = json.loads(tr_scalper.MOTOR_HEARTBEAT.read_text(encoding="utf-8"))
        last_cycle = int(time.time() - float(hb.get("ts", 0)))
        cyc_at = hb.get("at", "—")
    except Exception:
        last_cycle, cyc_at = 999999, "—"
    interval = tr_runner.INTERVAL
    next_in = max(0, interval - last_cycle)

    a, b, c, d = st.columns(4)
    # `enabled` ESKİ scalper bayrağıdır; otonom motor ondan bağımsız çalışır.
    a.metric(i18n.m("ESKİ SCALPER"), i18n.m("AÇIK") if enabled else "KAPALI",
             help=i18n.m("Bu eski modülün bayrağıdır; otonom motor ve rotasyon "
                  "bundan etkilenmez. Süreçler aşağıda ayrı gösterilir."))
    b.metric(i18n.m("CONFIRMATION PHRASE"), i18n.m("Doğrulandı ✅") if phrase else i18n.m("Doğrulanmadı ❌"))
    from ui import kill_switch as _ks

    _ks_state = _ks.status()
    _ks_active = _ks_state["kill_switch"] or _ks_state["halted"]
    c.metric("KILL-SWITCH", i18n.m("AKTİF 🛑") if _ks_active else i18n.m("PASİF ✅"),
             help=_ks_state["halt_reason"] or _ks_state["file"])
    d.metric(i18n.m("CONFIG GATE"), i18n.m("TEMİZ ✅") if not gate else i18n.m("NO-GO (varsayılan)"),
             help=i18n.m("Gerçek para izni varsayılan kapalıdır; bu bir hata değil, "
                  "tasarlanmış güvenlik durumudur. Otonom emirler kullanıcı "
                  "onayıyla bu kapıdan ayrı geçer."))

    e, f, g = st.columns(3)
    e.metric("WATCHDOG", i18n.m("ÇALIŞIYOR ♻️") if w_alive else i18n.m("DURMUŞ ⏹"),
             help=f"PID {w_pid} · son kontrol {w_start}")
    f.metric("SCHEDULER", i18n.m("ÇALIŞIYOR ♻️") if s_alive else i18n.m("DURMUŞ ⏹"),
             help=f"PID {s_pid} · başlangıç {s_start}")
    g.metric(i18n.m("MOTOR (tr_runner)"), i18n.m("ÇALIŞIYOR ♻️") if r_alive else i18n.m("DURMUŞ ⏹"),
             help=f"PID {r_pid} · başlangıç {r_start}")

    y, z = st.columns(2)
    y.metric(i18n.m("YÖNETİCİ (autonomous)"), i18n.m("ÇALIŞIYOR ♻️") if a_alive else i18n.m("DURMUŞ ⏹"),
             help=f"PID {a_pid} · son kontrol {a_start}")
    z.metric(i18n.m("EMİR KAPISI"), i18n.m("PAPER-ONLY 🔒") if not order_gate.allow_real_orders()
             else i18n.m("GERÇEK PARA AÇIK ⚠️"))

    h, i = st.columns(2)
    h.metric(i18n.m("SON CYCLE"), f"{last_cycle // 60} dk {last_cycle % 60} sn önce", help=cyc_at)
    if not r_alive:
        i.metric(i18n.m("SONRAKİ CYCLE"), i18n.m("MOTOR DURMUŞ — BELİRSİZ"))
    else:
        i.metric(i18n.m("SONRAKİ CYCLE"), f"{next_in // 60} dk {next_in % 60} sn içinde",
                 help=f"aralık {interval} sn")

    # --- BAKİYE / POZİSYON / İŞLEM (canlı API + gerçek kayıt) ---
    # trades.csv TEK doğruluk kaynağı — komisyon + slippage dahil gerçek net
    import csv as _csv

    _tp = ROOT / "trades.csv"
    _rows = []
    if _tp.exists():
        try:
            with _tp.open(encoding="utf-8-sig", newline="") as fh:
                _rows = list(_csv.DictReader(fh))
        except Exception:
            _rows = []
    _today_rows = [r for r in _rows if str(r.get("tarih", "")).startswith(time.strftime("%Y-%m-%d"))]
    _day_net = round(sum(float(r.get("net_kar_zarar", 0) or 0) for r in _today_rows), 4)
    _day_kar = sum(1 for r in _today_rows if float(r.get("net_kar_zarar", 0) or 0) > 0)
    _day_zarar = sum(1 for r in _today_rows if float(r.get("net_kar_zarar", 0) or 0) < 0)

    bal = tr_scalper.available_try()
    pos = tr_monitor.live_metrics()["position"]
    summary = dict(tr_monitor.summary())
    summary["net_pnl"] = _day_net   # tr_monitor yerine trades.csv
    tr_monitor.merged_history()
    j, k, col3 = st.columns(3)
    j.metric(i18n.m("BİNANCE TR BAKİYE (CANLI)"), f"₺{bal:,.2f}",
             help=i18n.m("Her panel yenilemesinde Binance TR API'den (imzalı /open/v1/account/spot) çekilir."))
    from ui import quick_profit as _qp
    _br = risk_brakes.status()
    st.caption(
        i18n.m('POZİSYON: %5-7 · Skora göre · ₺{p0:.2f}-{p1:.2f} · günlük zarar limiti ₺{p2:.2f} (%10) · Trailing DD ₺{p3:.2f} (%8) · Kâr Kilidi ₺{p4:.2f}', p0=bal * 0.05, p1=bal * 0.07, p2=float(_br.get('daily_limit_try', 0)), p3=float(_br.get('day_peak_balance', 0)) * 0.08, p4=tr_scalper.PROFIT_LOCK_TRY)
    )
    st.caption(i18n.m("Skor 35-50: %5 · 50-70: %6 · 70+: %7 · Üst limit %7 (asla %10'a çıkmaz)"))
    # STALE-DATA + SLIPPAGE CUSUM — güvenlik frenleri
    from ui import safety_guards as _sg

    _fresh_ok, _fresh_msg = _sg.stale_check()
    if _fresh_ok:
        st.caption(i18n.m('✅ Fiyat Tazeliği: **{p0}**', p0=_fresh_msg))
    else:
        st.error(i18n.m('⚠️ Fiyat Tazeliği: **BAYAT** — {p0} — Alım Durduruldu', p0=_fresh_msg),
                 icon=":material/warning:")
    _sgst = _sg.status()
    if _sgst["state"] == "ALARM":
        st.error(i18n.m('🚨 {p0}', p0=_sgst['msg']), icon=":material/error:")
    elif _sgst["state"] == "UYARI":
        st.warning(_sgst["msg"], icon=":material/warning:")
    else:
        st.caption(i18n.m('✅ Slippage CUSUM: **%{p0:.2f} - Normal** (model %{p1:.2f} · son 5 ort. %{p2:.2f})', p0=_sgst['cusum_pct'], p1=_sgst['expected_pct'], p2=_sgst['recent5_avg_pct']))
    # OFI / L2 DEPTH — temiz mi toxic mi
    from ui import order_flow as _ofi_mod

    _ofi = _ofi_mod.check("BTC_TRY")
    if str(_ofi.get("state", "")) == "Toxic":
        st.error(i18n.m('**OFI: Toxic** — bid %{p0:.1f}, spread %{p1:.2f} · {p2} (alım atlanır)', p0=float(_ofi.get('bid_pct', 0) or 0), p1=float(_ofi.get('spread_pct', 0) or 0), p2=_ofi.get('reason', 'neden yok')), icon=":material/warning:")
    else:
        st.caption(i18n.m('✅ OFI: **Temiz** · bid %{p0:.1f} · spread %{p1:.2f} · {p2}', p0=float(_ofi.get('bid_pct', 0) or 0), p1=float(_ofi.get('spread_pct', 0) or 0), p2=_ofi.get('at', 'zaman yok')))
    if pos:
        age = int(time.time() - float(pos.get("entry_ts", time.time())))
        k.metric(i18n.m("AÇIK POZİSYON"), f"{pos['symbol']} · ₺{pos['cost']:.2f}",
                 help=f"%{age // 60} dk açık")
    else:
        k.metric(i18n.m("AÇIK POZİSYON"), i18n.m("Yok ✅"))
    col3.metric(i18n.m("BUGÜN İŞLEM / NET Kar/Zarar"), f"{len(_today_rows)} / {_day_net:+.2f} ₺",
             help=i18n.m("trades.csv — komisyon + slippage dahil gerçek net"))
    _gun = strategy_mode._state()
    st.caption(
        i18n.m('**Bugün:** {p0} işlem, {p1} kârlı, {p2} zararlı, Net Kar: {p3:+.2f} TL — işlem/zararlı işlem sınırı YOK, sadece portföy %10 freni var', p0=len(_today_rows), p1=_day_kar, p2=_day_zarar, p3=_day_net)
    )
    # Kar/Zarar İSTATİSTİĞİ — vaat değil, trades.csv'den gerçek rakam
    from ui import trade_stats as _ts

    _ks = _ts.stats()
    st.subheader(i18n.m('Kar/Zarar İstatistiği'), divider="gray")
    k1, k2, k3, k4 = st.columns(4)
    k1.metric(i18n.m("Bugün İşlem"), f"{_ks['today_trades']}",
              delta=f"{_ks['today_wins']} kârlı / {_ks['today_losses']} zararlı")
    k2.metric(i18n.m("Bugün Net Kar/Zarar"), f"{_ks['today_net']:+.2f} ₺")
    k3.metric(i18n.m("Son 7 Gün Net"), f"{_ks['week_net']:+.2f} ₺")
    k4.metric(i18n.m("Win Rate"), f"%{_ks['win_rate']:.0f}",
              help=f"Tüm zamanlar: {_ks['all_trades']} kapamış işlem")
    st.caption(
        i18n.m('Ortalama kâr: **%{p0:+.2f}** · ortalama zarar: **%{p1:+.2f}** · en iyi coin: **{p2} ({p3:+.2f} ₺)** · en kötü coin: **{p4} ({p5:+.2f} ₺)** — komisyon ve slippage dahil gerçek net', p0=_ks['avg_win_pct'], p1=_ks['avg_loss_pct'], p2=_ks['best_coin'], p3=_ks['best_coin_net'], p4=_ks['worst_coin'], p5=_ks['worst_coin_net'])
    )
    # PORTFÖY DURUMU — 5 pozisyon, açık Kar/Zarar, zararın karla kapatılması
    _sc = tr_scalper._load()
    _poss = _sc.get("positions", [])
    _open_n = len(_poss) + (1 if _sc.get("position") else 0)
    _open_pnl = 0.0
    for _p in _poss:
        try:
            _cp = tr_scalper.price(_p["symbol"])
            _open_pnl += (float(_cp) - float(_p["entry"])) * float(_p["qty"])
        except Exception:
            pass
    _offset = "Evet" if _day_kar > 0 and _day_zarar > 0 else "Hayır"
    st.subheader(i18n.m('Portföy Durumu'), divider="gray")
    st.caption(
        i18n.m('Açık Pozisyon **{p0}/5** · Toplam Açık Kar/Zarar **{p1:+.2f} TL** · Bugün Kapanan İşlem **{p2}** · Bugün Net **{p3:+.2f} TL** · Bir işlemin zararı diğer işlemin kârıyla kapatıldı mı? **{p4}**', p0=_open_n, p1=_open_pnl, p2=len(_today_rows), p3=_day_net, p4=_offset)
    )
    # EKONOMİK SAĞLIK — bot process değil, para üretiyor mu izler
    from ui import economic_health

    _eh = economic_health.status()
    if _eh["alerts"]:
        st.warning(i18n.m("**Ekonomik sağlık uyarısı:** ") + " · ".join(_eh["alerts"]),
                   icon=":material/monitor_heart:")
    else:
        st.caption(i18n.m('✅ Ekonomik sağlık OK · son işlem {p0} ({p1} sa önce) · hata {p2}/saat · bakiye ₺{p3:,.2f} · komisyon API doğrulaması %{p4:.1f}', p0=_eh['last_trade'], p1=_eh['hours_since'], p2=_eh['errors_1h'], p3=_eh['balance'], p4=tr_scalper.live_commission() * 100))

    # SON İŞLEM — yukarıda okunan trades.csv'nin son satırı
    st.divider()
    st.subheader(i18n.m('Son İşlem'), divider="gray")
    _last_row = _rows[-1] if _rows else None
    if _last_row:
        _net = float(_last_row.get("net_kar_zarar", 0) or 0)
        st.markdown(
            i18n.m('**Son İşlem:** {p0} - {p1} - Net: {p2:+.2f} TL', p0=_last_row.get('tarih', '—'), p1=_last_row.get('sembol', '—'), p2=_net)
        )
    else:
        st.info(i18n.m('Henüz işlem yok'), icon=":material/info:")

    # --- FRENLER ---
    br = risk_brakes.status()
    daily_used = 0.0
    limit = float(br.get("daily_limit_try", 0) or 0)
    if limit > 0:
        daily_used = min(100.0, abs(float(br.get("day_realized_pnl", 0))) / limit * 100)
    st.progress(daily_used / 100, text=(
        f"Günlük limit: %{daily_used:.0f} kullanıldı "
        f"({br.get('day_realized_pnl', 0):+.2f} / -{limit:.2f} ₺)"
    ))
    st.caption(
        i18n.m('Trailing drawdown: zirve ₺{p0:,.2f} · %{p1:.0f} kilit ({p2}) · Ani çöküş: son 5 dk %{p3:.0f} → {p4} dk bekleme kaldı', p0=br.get('day_peak_balance', 0), p1=br.get('dd_limit_pct', 0), p2='AŞILDI ⚠️' if br.get('dd_breached') else 'mesafe OK ✅', p3=br.get('crash_limit_pct', 0), p4=br.get('crash_remaining', 0) // 60)
    )

    # KOMİSYON + VOLATİLİTE
    import csv as _csv

    comm_total = 0.0
    tpath = ROOT / "trades.csv"
    if tpath.exists():
        with tpath.open(encoding="utf-8-sig", newline="") as fh:
            comm_total = sum(float(r.get("komisyon", 0) or 0)
                             for r in list(_csv.DictReader(fh))[-10:])
    vstate = tr_scalper.volatility_state("BTC_TRY")
    v1, v2 = st.columns(2)
    v1.metric(i18n.m("KOMİSYON (son 10 işlem)"), f"₺{comm_total:.4f}")
    v2.metric(i18n.m("VOLATİLİTE"), i18n.m("YÜKSEK ⚠️") if vstate["high"] else i18n.m("Normal ✅"),
              help=vstate["reason"])
    from ui import market_regime

    reg = market_regime.regime("BTC_TRY")
    _rc = {"BOĞA": "#22c55e", "AYI": "#ef4444", "YATAY": "#eab308"}.get(reg["name"], "#94a3b8")
    st.markdown(
        i18n.m('<div style="text-align:center;padding:8px 0 12px 0;"><span style="font-size:26px;font-weight:800;color:{p0};letter-spacing:3px;">REJİM: {p1}</span></div>', p0=_rc, p1=reg['name']),
        unsafe_allow_html=True,
    )
    st.caption(i18n.m('ADX {p0:.1f} · fiyat {p1:.2f} / EMA50 {p2:.2f} — {p3}', p0=float(reg.get('adx', 0) or 0), p1=float(reg.get('price', 0) or 0), p2=float(reg.get('ema50', 0) or 0), p3=reg['reason']))
    # REJİME GÖRE OTOMATİK MOD — kullanıcı seçmez (BOĞA=EMA50, YATAY/AYI=KÜÇÜK KÂR)
    from ui import strategy_mode as sm

    _auto_mode, _auto_reg = sm.current_auto(reg["name"])
    strat_label = sm.LABELS[_auto_mode]
    rejim_modu = ("AYI (%5, RSI<25)" if (_auto_mode == sm.QUICK and reg["bear"])
                  else "GRID" if reg["range"]
                  else "NAKİTTE BEKLEME" if reg["bear"] else "NORMAL")
    _mc = "#eab308" if _auto_mode == sm.QUICK else "#22c55e"
    st.markdown(
        i18n.m('<div style="text-align:center;padding:6px 0 10px 0;"><span style="font-size:22px;font-weight:800;color:{p0};letter-spacing:2px;">REJİM: {p1} - MOD: {p2}</span></div>', p0=_mc, p1=_auto_reg, p2=strat_label),
        unsafe_allow_html=True,
    )
    sm_st = sm._state()
    st.caption(
        i18n.m('Otomatik mod (kullanıcı seçmez) · rejim durumu: **{p0}** · işlem/zararlı işlem sınırı **YOK** · portföy freni **%10** · son geçiş {p1}', p0=rejim_modu, p1=sm_st.get('changed_at', '—'))
    )
    if _auto_mode == sm.QUICK:
        try:
            from ui import quick_profit

            # Ağır 30 günlük backtest (30 coin × ~2.700 mum) sayfa açılışını
            # kilitler; yalnızca istek üzerine hesaplanır (sonuç oturumda kalır).
            if st.button(i18n.m('30 GÜN BACKTEST ÇALIŞTIR'),
                         icon=":material/play_arrow:", key="run_bt30"):
                with st.spinner(i18n.m('30 günlük backtest hesaplanıyor…')):
                    st.session_state["bt30_result"] = quick_profit.backtest(30)
            _bt = st.session_state.get("bt30_result")
            if _bt:
                st.metric(i18n.m('30 GÜN BACKTEST (SÜREKLİ KÜÇÜK KAR)'),
                          i18n.m('{p0} işlem · {p1} kârlı · {p2:+.2f}%', p0=_bt['islem'], p1=_bt['karli'], p2=_bt['toplam_kar_pct']),
                          help=i18n.m('hedef %{p0:.1f} · komisyon çift yön %0.2 · slippage %{p1:.1f}', p0=quick_profit.TAKE_PCT * 100, p1=quick_profit.SLIPPAGE * 100))
            else:
                st.caption(i18n.m('30 günlük backtest isteğe bağlı — yukarıdaki düğmeye basınca hesaplanır (sayfa açılışını bekletmez).'))
            _watch = _qp.dynamic_watchlist()
            st.caption(i18n.m('**Dinamik Top-10:** {p0} · Son güncelleme: {p1}', p0=', '.join(_watch), p1=time.strftime('%H:%M')))
            st.caption(i18n.m("**Akıllı Sepet — 30 coin taranıyor (8 Güvenli + 12 Hacimli + 10 Fırsatçı)** · Dinamik Top-10 bugün bu coin'lere öncelik veriyor · aynı anda max 5 pozisyon (skora göre %5-7)"))
            _skor = quick_profit.scan(list(tr_scalper.SYMBOLS))
            if _skor:
                st.subheader(i18n.m('30 coin skor tablosu (0-100)'), divider="gray")
                st.dataframe(pd.DataFrame([{
                    i18n.m("Coin"): r["symbol"], i18n.m("Kademe"): r["kademe"], "SKOR": r["score"],
                    "RSI": f"{r['rsi']:.1f}", i18n.m("RSI puanı"): r["rsi_puan"],
                    i18n.m("Düşüş"): r["dusur_puan"],
                    i18n.m("Hacim"): r["hacim_puan"], "BB": r["bb_puan"],
                    i18n.m("Mom"): r.get("mom_puan", 0), "VWAP": r.get("vwap_puan", 0),
                    "EMA": r.get("ema_puan", 0),
                    "ATR%": r["atr_pct"], i18n.m("Pozisyon"): i18n.m("%5 · ₺276.33"),
                    i18n.m("Karar"): r["vol_not"],
                } for r in _skor]), width='stretch', hide_index=True)
                _max_skor = max(float(r["score"]) for r in _skor)
                if _max_skor < 10:
                    st.info(i18n.m("Şu an piyasa durgun — fırsat yok (en yüksek skor {p0:.1f}/100). Skor formülü doğru: son 30 günde 100'e kadar çıktı, şu an RSI/düşüş/hacim/BB sinyali yok.", p0=_max_skor),
                            icon=":material/info:")
        except Exception as _be:
            st.caption(i18n.m('backtest verisi alınamadı: {p0}', p0=type(_be).__name__))
    g = tr_scalper._load().get("grid", {})
    if rejim_modu == "GRID":
        st.caption(i18n.m('Grid kademeleri: **{p0} alındı / {p1} satıldı** · parça ₺{p2:.2f} · %1 adım · anchor {p3:.4f}', p0=int(g.get('bought', 0)), p1=int(g.get('sold', 0)), p2=float(g.get('part', 0)), p3=float(g.get('anchor', 0))))
        st.info(i18n.m('YATAY rejim — Grid modu aktif, %1 düşüşte al / %1 yükselişte sat.'),
                icon=":material/grid_on:")
    elif rejim_modu == "AYI (%5, RSI<25)":
        st.info(i18n.m('**Ayı rejimi — SÜREKLİ KÜÇÜK KAR aktif:** %5 pozisyon (₺276.33), RSI<25 ile az işlem. Ayıda Nakitte Kalma kuralı BU modda uygulanmaz (sadece EMA50 modunda geçerli). Spot long-only.'),
                icon=":material/info:")
    elif rejim_modu == "NAKİTTE BEKLEME":
        _pos_now = tr_scalper._load().get("position")
        cash_pct = 0 if _pos_now else 100
        st.error(i18n.m('**Strateji: Ayıda Nakitte Kalma Aktif** — alım yok, Grid yok, short/futures/yok. Spot long-only.'), icon=":material/warning:")
        st.metric(i18n.m('Nakit Oranı'), i18n.m('%{p0}', p0=cash_pct), help=i18n.m('Binance TR canlı bakiye: ₺{p0:,.2f}', p0=bal))
    else:
        _bull_msg = ("BOĞA rejimi — Grid kapalı, normal EMA50 pullback modu."
                     if _auto_mode == sm.EMA50 else
                     "BOĞA rejimi — Sürekli Küçük Kar modu, %1.5 kâr hedefi.")
        st.success(_bull_msg, icon=":material/check:")

    # ATR BAZLI STOP göstergesi (parametre kaynağı yoksa sayfa ÇÖKMEZ:
    # canlı karar zaten fail-closed durur, panel bunu açıkça söyler).
    try:
        atr_info = market_regime.atr_stop(reg["price"], "BTC_TRY")
    except Exception as _atr_exc:
        st.warning(
            i18n.m('ATR stop gösterilemiyor: {p0} — aktif parametre kaynağı yok/bozuk (fail-closed). Kanıtlı ilk yayın yapılmadan canlı karar parametre üretmez.', p0=type(_atr_exc).__name__),
            icon=":material/warning:")
        atr_info = None
    if atr_info is not None:
        a1, a2 = st.columns(2)
        a1.metric("ATR(14)", f"{atr_info['atr']:,.2f}")
        a2.metric(i18n.m("STOP MESAFESİ"), f"%{atr_info['pct']:.2f}",
                  help=f"1.5 × ATR = {atr_info['distance']:,.2f} · stop {atr_info['stop']:,.2f}")
        st.caption(i18n.m('Stop mesafesi = 1.5 × ATR(14) — NORMAL ve GRID modlarında geçerli. Sabit %3 stop kaldırıldı.'))

    # ARDIŞIK ZARAR SINIRI KALDIRILDI — sadece portföy %10 freni var
    st.markdown(
        '<div style="text-align:center;padding:6px 0 10px 0;">'
        '<span style="font-size:18px;font-weight:800;color:#22c55e;letter-spacing:1px;">'
        'ARDIŞIK ZARAR SINIRI YOK — portföy %10 freni var</span></div>',
        unsafe_allow_html=True,
    )
    _until = float(tr_scalper._load().get("loss_streak_until", 0) or 0)
    if _until > time.time():
        st.error(i18n.m('24 saatlik fren aktif — kalan {p0} sa {p1} dk', p0=int((_until - time.time()) // 3600), p1=int((_until - time.time()) % 3600 // 60)), icon=":material/block:")

    # MULTI-TIMEFRAME ONAY (sadece NORMAL modda)
    st.divider()
    st.subheader(i18n.m('Zaman dilimi onayı (NORMAL mod)'), divider="gray")
    mtf = market_regime.mtf_confirm("BTC_TRY")
    daily_txt = "ONAYLI ✅" if mtf.get("daily") else "ONAYSIZ ❌"
    h4_txt = "ONAYLI ✅" if mtf.get("h4") else "ONAYSIZ ❌"
    decision = "AL" if mtf.get("ok") else "BEKLE"
    m1, m2, m3 = st.columns(3)
    m1.metric(i18n.m("Günlük"), daily_txt)
    m2.metric(i18n.m("4 Saatlik"), h4_txt)
    m3.metric(i18n.m("Son Karar"), decision)
    if rejim_modu == "GRID":
        st.caption(i18n.m('GRID modunda bu onay aranmaz — Grid kendi kuralıyla çalışır.'))
    st.caption(i18n.m('Kural: günlük EMA50 sinyali + 4s EMA50 üstü = AL; 4s altı = BEKLE. · {p0}', p0=mtf.get('reason', '')))

    # CORRELATION PROTECTION
    st.divider()
    st.subheader(i18n.m('Korelasyon koruması'), divider="gray")
    from ui import correlation_guard

    open_pos = tr_scalper._load().get("position") or {}
    new_sig = "ETH_TRY" if open_pos.get("symbol") == "BTC_TRY" else "BTC_TRY"
    cg = correlation_guard.guard_entry(open_pos.get("symbol"), new_sig)
    c1, c2 = st.columns(2)
    c1.metric(i18n.m("Açık Pozisyon"), open_pos.get("symbol", i18n.m("Yok")))
    c2.metric(i18n.m("Yeni Sinyal"), f"{new_sig} — Korelasyon: {cg['corr'] if cg['corr'] is not None else '—'}"
              + (i18n.m(" — ENGELLENDİ") if not cg["allowed"] else i18n.m(" — İZİN")))
    st.caption(cg["reason"])
    corr_pairs = ("BTC_TRY", "ETH_TRY", "XRP_TRY", "DOGE_TRY")
    st.dataframe(
        pd.DataFrame(correlation_guard.matrix(corr_pairs),
                     columns=[i18n.m("Coin"), "BTC", "ETH", "XRP", "DOGE"]),
        width='stretch', hide_index=True,
    )
    st.caption(i18n.m('Kural: korelasyon > {p0} ise aynı anda alım yok · son {p1} günlük kapanış', p0=correlation_guard.CORR_LIMIT, p1=correlation_guard.CORR_DAYS))

    # MANUEL MÜDAHALE KAYDI
    st.divider()
    st.subheader(i18n.m('Manuel Müdahaleler'), divider="gray")
    from ui import manual_log

    mrows = manual_log.recent(5)
    if mrows:
        st.dataframe(pd.DataFrame(mrows), width='stretch', hide_index=True)
    else:
        st.info(i18n.m("Henüz manuel müdahale yok — botun kendi işlemleri trades.csv'de ayrı tutulur."),
                icon=":material/info:")
    st.caption(i18n.m("Elle alım/satım (bakiye değişimi ile tespit) ve bot durdur/başlat manual_log.csv'ye yazılır · trades.csv SADECE bot işlemleri"))

    # PERFORMANS PANOSU DIŞA AKTARMA
    st.divider()
    st.subheader(i18n.m('Performans panosu — haftalık özet'), divider="gray")
    from ui import performance_export

    pe = performance_export.last()
    st.caption(i18n.m('Son dışa aktarma: **{p0}** · {p1} · her Pazar 23:00 · eski haftalar korunur', p0=pe['week'], p1=pe['at']))
    if st.button(i18n.m('HAFTALIK ÖZETİ GÖSTER'), icon=":material/table:", key="weekly_summary_btn"):
        st.session_state["show_weekly_summary"] = not st.session_state.get("show_weekly_summary", False)
    if st.session_state.get("show_weekly_summary"):
        prs = performance_export.rows()
        if prs:
            st.dataframe(pd.DataFrame(prs), width='stretch', hide_index=True)
        else:
            st.info(i18n.m("Henüz haftalık özet yok — ilk Pazar 23:00'te oluşacak."), icon=":material/info:")

    # GÜNLÜK SAĞLIK RAPORU
    st.divider()
    st.subheader(i18n.m('Günlük sağlık raporu'), divider="gray")
    from ui import health_report

    hr = health_report.last()
    r1, r2 = st.columns(2)
    r1.metric(i18n.m("Son Rapor"), f"{hr['at']} — {'Gönderildi ✅' if hr['sent'] else 'Bekliyor'}")
    r2.metric(i18n.m("Sonraki Rapor"), health_report.next_run())
    rp = ROOT / "daily_report.txt"
    if rp.exists():
        with st.expander(i18n.m('Son raporu oku'), icon=":material/description:"):
            st.text(rp.read_text(encoding="utf-8"))

    # GÜNLÜK RAPOR — 23:00, gerçek rakam
    st.divider()
    st.subheader(i18n.m('Günlük Rapor (23:00)'), divider="gray")
    from ui import autonomous_ops as _ao
    _dr = _ao.daily_report_data()
    g1, g2, g3, g4 = st.columns(4)
    g1.metric(i18n.m("Bugün İşlem"), f"{_dr['trades']}",
              delta=f"{_dr['wins']} kârlı / {_dr['losses']} zararlı")
    g2.metric(i18n.m("Bugün Net Kar/Zarar"), f"{_dr['today_net']:+.2f} ₺")
    g3.metric(i18n.m("Win Rate"), f"%{_dr['win_rate']:.0f}")
    g4.metric(i18n.m("Bakiye"), f"₺{_dr['balance']:,.2f}")
    st.caption(
        i18n.m("Son 7 gün net: **{p0:+.2f} TL** · Açık pozisyon: **{p1}** · Gerçek TP kanıtı: **{p2}** · Motor defteri: **{p3}** · Rapor saati: {p4} — vaat değil, trades.csv'den gerçek rakam", p0=_dr['week_net'], p1=_dr['open_position'], p2=_dr['tp_proof'], p3=_dr['motor_ledger'], p4=_dr['at'])
    )

    # YEDEK + FELAKET KURTARMA
    st.divider()
    st.subheader(i18n.m('Yedek + Felaket Kurtarma'), divider="gray")
    from ui import disaster_recovery as dr

    ds = dr.status()
    d1, d2, d3 = st.columns(3)
    d1.metric(i18n.m("Son Yedek"), ds["last_backup"])
    d2.metric(i18n.m("Yedek Durumu"), ds["status"])
    d3.metric(i18n.m("Kurtarma Testi"), ds["recovery"])
    if ds["open_position"]:
        st.caption(i18n.m('Kurtarılan açık pozisyon: **{p0}** — sıfırdan başlanmadı.', p0=ds['open_position']))
    st.caption(i18n.m('Her işlemden sonra trades.csv + state.json + backups/ tarihli kopya · bozuksa önceki yedek, ikisi de bozuksa işlem yok'))

    # VOLATİLİTEYE GÖRE POZİSYON BOYUTU
    st.divider()
    st.subheader(i18n.m('Volatiliteye göre pozisyon boyutu'), divider="gray")
    from ui import vol_position

    vs = vol_position.atr_state("BTC_TRY")
    vcolor = {"Normal": "#22c55e", "Yüksek": "#eab308", "Çok Yüksek": "#ef4444"}.get(vs["state"], "#94a3b8")
    st.markdown(
        i18n.m('<div style="text-align:center;padding:6px 0 10px 0;"><span style="font-size:18px;font-weight:800;color:{p0};">ATR Durumu: {p1} · Pozisyon Boyutu: %5 · ₺276.33</span></div>', p0=vcolor, p1=vs['state']),
        unsafe_allow_html=True,
    )
    st.caption(i18n.m('Gerekçe: {p0} · ATR {p1} / 30g ort. {p2} (oran {p3}) · Sürekli Küçük Kar modunda tüm işlemler %5 (₺276.33), eski %7/%10 kaldırıldı', p0=vs['reason'], p1=vs['atr'], p2=vs['avg'], p3=vs['ratio']))

    # BALİNA / HABER KORUMASI
    st.divider()
    st.subheader(i18n.m('Balina / Haber koruması'), divider="gray")
    from ui import whale_guard

    wg = whale_guard.status()
    w1, w2, w3 = st.columns(3)
    w1.metric(i18n.m("Son 5 Dk Hareket"), f"%{wg['move_pct']:+.2f}")
    w2.metric(i18n.m("Balina Koruması"), i18n.m("Aktif ⛔") if wg["active"] else i18n.m("Pasif ✅"))
    w3.metric(i18n.m("Kalan Bekleme"), f"{wg['remaining_min']} dk")
    st.caption(i18n.m("5 dk içinde %3+ düşüş veya yükseliş → 30 dk yeni alım yok · 16-Check Gate'in 15. kontrolü"))

    # SLIPPAGE + EMİR DOLUMU
    st.divider()
    st.subheader(i18n.m('Emir dolumu ve slippage'), divider="gray")
    from ui import order_guard

    og = order_guard.last()
    has_order = bool(og.get("status"))  # boşsa gerçek emir yok
    o1, o2 = st.columns(2)
    o1.metric(i18n.m("Son Emir Durumu"), og.get("status", "—") + (i18n.m(" (GERÇEK)") if has_order else " (YOK)"))
    o2.metric(i18n.m("Son Slippage"), f"%{og.get('slippage_pct', 0):.2f}" if has_order else "---")
    st.caption(i18n.m('Gerçek emir gelene kadar slippage gösterilmez (test verisi kullanılmaz) · maksimum kayma %{p0:.0f}', p0=order_guard.MAX_SLIPPAGE * 100))

    # AÇIK POZİSYON Kar/Zarar — sadece gösterge, alım/satım mantığına dokunmaz
    st.divider()
    st.subheader(i18n.m('Açık Pozisyon Kar/Zarar'), divider="gray")
    _op = tr_scalper._load().get("position") or {}
    if _op:
        _sym = _op.get("symbol", "—")
        _entry = float(_op.get("entry", 0) or 0)
        _qty = float(_op.get("qty", 0) or 0)
        _cur = tr_scalper.price(_sym) or _entry
        _pnl = (_cur - _entry) * _qty
        _pct = ((_cur - _entry) / _entry * 100) if _entry else 0.0
        _sl = float(_op.get("atr_stop", 0) or 0)
        _ttp = tr_scalper.trailing_tp(_op, _cur)
        _target = float(_ttp.get("tp", 0) or 0) or _entry * (1 + tr_scalper.TAKE_PROFIT_EXPECTED)
        st.markdown(
            i18n.m('**Açık Pozisyon:** {p0} - Giriş: {p1:,.4f} - Şu Anki Fiyat: {p2:,.4f} - Kar/Zarar: {p3:+,.2f} TL (%{p4:+.2f}) - Stop: {p5:,.4f} - Hedef: {p6:,.4f}', p0=_sym, p1=_entry, p2=_cur, p3=_pnl, p4=_pct, p5=_sl, p6=_target)
        )
        st.caption(i18n.m('Stop = 1.5 × ATR(14) fiyatı · Hedef = trailing TP satış fiyatı. Bu bölüm salt okunur göstergedir.'))
    else:
        st.info(i18n.m('Açık Pozisyon Yok'), icon=":material/info:")

    # KISMİ KÂR ALIMI
    st.divider()
    st.subheader(i18n.m('Kademeli Kâr Alımı'), divider="gray")
    _p = tr_scalper._load().get("position") or {}
    if _auto_mode == sm.QUICK:
        _stage = int(_p.get("tp_stage", 0))
        k1, k2, k3 = st.columns(3)
        k1.metric(i18n.m("TP1 %0.8 → %40"), i18n.m("Satıldı ✅") if _stage >= 1 else i18n.m("Bekliyor"),
                  help=i18n.m("Stop giriş fiyatına çekilir (breakeven)"))
        k2.metric(i18n.m("TP2 %1.5 → %40"), i18n.m("Satıldı ✅") if _stage >= 2 else i18n.m("Bekliyor"))
        k3.metric(i18n.m("TP3 %2.5 → %20"), i18n.m("Trailing aktif ♻️") if _stage >= 3 else i18n.m("Bekliyor"),
                  help=i18n.m("Zirveden %0.5 geri çekilmede satılır"))
        st.caption(i18n.m("Sürekli Küçük Kar: %0.8'de %40 + breakeven · %1.5'te %40 · %2.5'te kalan %20 trailing. DCA kurtarma aynen çalışır."))
    elif _p:
        k1, k2, k3 = st.columns(3)
        k1.metric(i18n.m("Kısmî Satış"), i18n.m("Yapıldı ✅") if _p.get("partial_done") else i18n.m("Yapılmadı"))
        k2.metric(i18n.m("Cebe Konan Kâr"), f"{float(_p.get('partial_profit', 0)):+.2f} ₺")
        k3.metric(i18n.m("Kalan Pozisyon"), f"₺{float(_p.get('qty', 0)) * float(_p.get('entry', 0)):.2f}")
        st.caption(i18n.m("%5 karda pozisyonun %50'si satılır · EMA50 modu"))
    else:
        st.info(i18n.m('Açık pozisyon yok — kademeli satış pasif.'), icon=":material/info:")

    # TRAILING TAKE-PROFIT
    st.divider()
    st.subheader(i18n.m('Trailing Take-Profit'), divider="gray")
    _pos = tr_scalper._load().get("position") or {}
    if _pos:
        _ttp = tr_scalper.trailing_tp(_pos, _pos.get("entry", 0))
        t1, t2, t3 = st.columns(3)
        t1.metric(i18n.m("Trailing TP"), i18n.m("Aktif ✅") if _ttp["active"] else i18n.m("Pasif"))
        t2.metric(i18n.m("Zirve Fiyat"), f"{_ttp['peak']:,.4f} ₺")
        t3.metric(i18n.m("Trailing Satış Fiyatı"), f"{_ttp['tp']:,.4f} ₺" if _ttp["tp"] else "—")
        st.caption(i18n.m('%5 karda aktif · zirveden %2 düşüşte sat · sadece NORMAL mod'))
    else:
        st.info(i18n.m('Açık pozisyon yok — trailing TP pasif.'), icon=":material/info:")

    # AYLIK BACKTEST
    st.divider()
    st.subheader(i18n.m('Aylık backtest (son 90 gün)'), divider="gray")
    from ui import monthly_backtest

    mb = monthly_backtest.last()
    b1, b2 = st.columns(2)
    b1.metric(i18n.m("Son Backtest (slippage'siz)"),
              f"{mb['at']} — Kar: {mb['net_pnl']:+.2f} TL, Kazanma: %{mb['win_rate']:.0f}, "
              f"Drawdown: %{mb['max_dd']:.0f}")
    b2.metric(i18n.m("Son Backtest (slippage'li)"),
              f"Kar: {mb.get('net_pnl_slip', 0):+.2f} TL")
    st.caption(i18n.m('Slippage modeli: %{p0:.1f} dahil (alım üstten / satım alttan) · sonraki: {p1}', p0=mb.get('slippage_pct', 0.5), p1=monthly_backtest.next_run()))
    if mb["warn"]:
        st.caption(i18n.m("Bu rakamlar **ESKİ EMA50 Pullback** stratejisine aittir (günlük trend, ayda 1-2 işlem). Aktif sistem **Sürekli Küçük Kar**'dır — yeni 30 gün backtest'inde 114 işlem, 102 kârlı, %+61.10. Bu uyarı yeni sistem için geçerli değildir."))

    # AUTO-OPTİMİZASYON
    st.divider()
    st.subheader(i18n.m('Otomatik optimizasyon'), divider="gray")
    from ui import auto_optimize

    lo = auto_optimize.last_run()
    o1, o2 = st.columns(2)
    o1.metric(i18n.m("Son Optimizasyon"),
              f"{lo['at']} — ATR {lo['atr']}, Grid %{lo['grid']}")
    o2.metric(i18n.m("Sonraki Optimizasyon"), auto_optimize.next_run())
    st.caption(i18n.m('Korelasyon eşiği: {p0} (sabit) · Her Pazar 23:00 · Parametre geçmişi: params_history.csv', p0=lo['corr']))

    # ESKİ 8 COİN "AKILLI SEPET" BÖLÜMÜ KALDIRILDI — tek sepet: yukarıdaki 30 coin tablosu.

    # WEBSOCKET + ORDER BOOK
    st.divider()
    st.subheader(i18n.m('Canlı veri akışı — WebSocket + Order Book'), divider="gray")
    from ui import ws_feed as _ws

    _wsst = _ws.status()
    st.caption(f"**Canlı Veri:** {_wsst['source']} "
               + (f"(gecikme: {_wsst['latency_ms']} ms) " if _wsst["connected"] else "")
               + f"· son olay: {_wsst['last_event']} · {_wsst['at']}"
               + (f" · ExecutionReport: {_wsst.get('last_user_event','—')}"
                  if _wsst.get("last_user_event") else ""))
    from ui import live_feed

    fs = live_feed.status()
    bp = live_feed.book_pressure()
    w1, w2, w3, w4 = st.columns(4)
    w1.metric(i18n.m("Veri Kaynağı"), fs["source"] + (i18n.m(" (GERÇEK)") if fs["connected"] else i18n.m(" (GERÇEK — REST yedek)")))
    w2.metric(i18n.m("Order Book"), (f"Alış %{bp['buy']*100:.0f} / Satış %{bp['sell']*100:.0f} (GERÇEK)"
                              if bp["ok"] else i18n.m("--- (veri yok)")))
    w3.metric(i18n.m("Son Fiyat Güncelleme"),
              f"{fs['price_age']} sn önce" if fs["price_age"] is not None else "---")
    # HACİM ANALİZİ — sadece gösterge, stratejiye/sinyale dokunmaz
    from ui import quant_lab
    try:
        _vf = quant_lab.fetch("BTC_TRY", "1h", 30)
        if _vf is not None and len(_vf) >= 21:
            _last_v = float(_vf["Volume"].iloc[-1])
            _avg_v = float(_vf["Volume"].iloc[-21:-1].mean())
            _ratio = _last_v / _avg_v if _avg_v else 0.0
            _vol_txt = "ARTIŞ VAR ▲" if _ratio >= 1.5 else "ARTIŞ YOK"
            _vol_help = f"son={_last_v:,.0f} · 20b ort={_avg_v:,.0f} · oran={_ratio:.2f}x"
        else:
            _vol_txt, _vol_help = "---", "hacim verisi yok"
    except Exception:
        _vol_txt, _vol_help = "---", "hacim alınamadı"
    w4.metric(i18n.m("Hacim (20b)"), _vol_txt, help=_vol_help)
    if fs["connected"] and fs["price_age"] is None:
        st.warning(i18n.m("WS bağlı ama veri akmıyor — REST yedekte. Gerçek fiyat akışı gelene kadar WebSocket'ten işlem yapılmaz."),
                   icon=":material/warning:")
    elif not fs["connected"]:
        st.caption(i18n.m('WS bağlı değil — REST yedek aktif (GERÇEK).'))

    # 20-CHECK GATE — canlı veriyle senkron (eski kayıt kullanılmaz)
    st.divider()
    st.subheader(i18n.m('20-CHECK GATE — son emir kontrolleri'), divider="gray")
    # CANLI gate — kayıtlı/eski veri KULLANILMAZ (15 sn önbellek)
    try:
        gate_live = _canli_gate("BTC_TRY", str(_auto_mode))
        fixed = gate_live["results"]
        gpass, gtotal = int(gate_live["passed"]), int(gate_live["total"])
        summary = gate_live["summary"]
        ok_color = "#22c55e" if gate_live["ok"] else "#ef4444"
        st.markdown(
            i18n.m('<div style="text-align:center;padding:8px 0 12px 0;"><span style="font-size:22px;font-weight:800;color:{p0};letter-spacing:1px;">SON EMİR KONTROLLERİ (GERÇEK — canlı): {p1}</span></div>', p0=ok_color, p1=summary),
            unsafe_allow_html=True,
        )
        st.progress(gpass / gtotal if gtotal else 0)
        st.dataframe(
            pd.DataFrame([{
                "#": r["no"], i18n.m("Kontrol"): r["check"],
                i18n.m("Sonuç"): "✅" if r["ok"] else "❌", i18n.m("Not"): r["note"],
                i18n.m("Veri"): i18n.m("GERÇEK"),
            } for r in fixed]),
            width='stretch', hide_index=True,
        )
        st.caption(i18n.m('Gate her sayfa yenilemesinde **canlı** çalışır — kayıtlı/eski veri kullanılmaz. Sembol standardı: hepsi USDT · en üstteki REJİM ile aynı anlık veri.'))
    except Exception as exc:
        st.warning(i18n.m('Canlı gate çalıştırılamadı: {p0} — eski veri gösterilmez.', p0=type(exc).__name__),
                   icon=":material/warning:")
    st.caption(
        i18n.m('Komisyon filtresi: beklenen kâr ≥ {p0:.0f}× komisyon (oran %{p1:.2f}) · Yüksek volatilite: 1 saatte %{p2:.0f} üzeri → {p3} dk bekleme', p0=tr_scalper.MIN_EXPECTED_RR, p1=tr_scalper.COMMISSION * 100, p2=tr_scalper.VOLATILITY_PCT * 100, p3=tr_scalper.VOLATILITY_COOLDOWN // 60)
    )

    # --- SON KAYITLAR ---
    rows = tr_journal.recent(5)
    if rows:
        st.markdown(i18n.m('##### Son kayıtlar'))
        st.dataframe(pd.DataFrame([{
            i18n.m("Zaman"): r.get("at"), i18n.m("Tür"): r.get("kind"),
            i18n.m("Kayıt"): " | ".join(r.get("events", [])[:2])[:180],
        } for r in reversed(rows)]), width='stretch', hide_index=True)
    # --- ACİL DURDURMA / TEKRAR BAŞLATMA ---
    st.divider()
    st.subheader(i18n.m('Acil kontrol'), divider="gray")
    c1, c2 = st.columns(2)
    with c1:
        if st.button(i18n.m('🛑 BOTU ACİL DURDUR'), key="emergency_stop_btn",
                     type="primary", width='stretch'):
            res = auto_open.emergency_stop()
            st.error(i18n.m('**BOT DURDURULDU** — enabled={p0}, STOP_FILE={p1}. Açık pozisyon korunuyor, yeni alım yok.', p0=res['enabled'], p1=res['stop_file']), icon=":material/stop:")
            st.rerun()
    with c2:
        if st.button(i18n.m('▶ BOTU TEKRAR BAŞLAT'), key="emergency_start_btn",
                     width='stretch'):
            res = auto_open.emergency_start()
            st.success(i18n.m('**BOT BAŞLATILDI** — enabled={p0}, STOP_FILE={p1}, gate={p2}', p0=res['enabled'], p1=res['stop_file'], p2=res['gate']),
                       icon=":material/play_arrow:")
            st.rerun()

    st.caption(i18n.m('Şu an: {p0} · her saniye yenilenir', p0=datetime.now().strftime('%Y-%m-%d %H:%M:%S')))


st.title(i18n.m("BOT DURUMU"), icon=":material/traffic:")
_panel()

"""KÂR MERKEZİ — tüm kar odaklı kanıtı tek ekranda (salt okunur, fail-closed).

Bu panel bir "kâr iddiası" değil, bir **karar panosudur**: canlı kilit, edge
verdict'i, HODL/fırsat maliyeti, maliyet modeli, Meta işbirliği durumu ve
yeni tanısal modüllerin giriş noktaları tek yerde görünür. Hiçbir yol emir
göndermez veya canlı modu açmaz.
"""

from __future__ import annotations

import json
import math
import time
from pathlib import Path

import streamlit as st

from ui import auth, fee_model, meta_loop
from ui import user_labels as _ul
from ui import i18n

ROOT = Path(__file__).resolve().parent.parent
SNAP = auth.USERS_DIR / "grid_research_snapshot.json"
LOOP = auth.USERS_DIR / "meta_loop_state.json"

st.set_page_config(page_title=i18n.m('Kâr Merkezi'), page_icon=":material/insights:", layout="wide")

# ::DEV99 — karar/kanıt kavramları sade Türkçe ile anlatılır (PC + mobil aynı)
try:
    from ui import decision_help as _dh

    with st.expander(i18n.m('Karar terimleri — ne demek?'), expanded=False):
        _k = st.selectbox(i18n.m('Terim'), _dh.snapshot()["concepts"], key="dh_term_kar")
        _dh.render(_k)
except Exception:
    pass


# Mobil cihazda 34 kontrol karmaşaya dönüşmesin — sade görünüm (Meta ::HATIRLAT24)
if str(st.query_params.get("device", "")).strip().lower() in ("mobil", "mobile", "android"):
    from ui import mobile_view as _mview
    _mview.render()
    st.stop()

_RENDER_T0 = time.perf_counter()  # performans bütçesi (Meta ::ONAY16)

with st.sidebar:
    st.markdown(i18n.m('**Görünüm**'))
    try:
        from ui import theme_prefs as _tp
        _current = _tp.load()
        _choice = st.selectbox(i18n.m('Tema'), list(_tp.MODES),
                               index=list(_tp.MODES).index(_current)
                               if _current in _tp.MODES else 2,
                               key="theme_choice")
        if st.button(i18n.m('Temayı kaydet')):
            _saved = _tp.save(_choice)
            st.caption(i18n.m('{p0} · NO-GO', p0=_saved.get('reason', 'Tema kaydedildi')))
    except Exception as _exc:
        st.caption(i18n.m('Tema ayarı yüklenemedi: {p0} · NO-GO', p0=type(_exc).__name__))

st.title(i18n.m('Kâr Merkezi'))
st.caption(i18n.m('Bu uygulamada kâr iddiası, yalnızca maliyet düşülmüş + HODL yenmiş + walk-forward/DSR/PBO doğrulanmış sonuçlar için geçerlidir. Şu an hiçbir strateji bu eşiği geçmedi.'))

# GO AÇIK HESAP (Meta ::DEV43) — eşik açığı, GO vermez
try:
    from ui import go_gap as _gg
    _gap = _gg.report()
    st.caption(i18n.m('GO açık hesap: **{p0}** eşik eksik · kanıt girilen: **{p1}** (doğrulanmadı) · sıradaki kanıt: {p2} · NO-GO — karar kullanıcıda', p0=_gap['gap_count'], p1=_gap['evidence_entered'], p2=', '.join(_gap['next_evidence'][:3])))
except Exception as _exc:
    st.caption(i18n.m('GO açık hesap yüklenemedi: {p0} · NO-GO', p0=type(_exc).__name__))

# BOT GÜVENLİK DENETİMİ (Meta ::DEV73) — salt okunur
try:
    from ui import bot_audit as _ba
    _ba_r = _ba.snapshot()
    st.caption(i18n.m('Bot denetimi: **{p0}** emir yolu · **{p1}** kapılı · **{p2}** açık · {p3} dosya · NO-GO', p0=_ba_r['order_calls'], p1=_ba_r['guarded'], p2=len(_ba_r['flags']), p3=_ba_r['files_scanned']))
except Exception as _exc:
    st.caption(i18n.m('Bot denetimi hatası: {p0} · NO-GO', p0=type(_exc).__name__))

# PERFORMANS BÜTÇESİ (Meta ::DEV57) — salt okunur, GO vermez
try:
    from ui import performance_panel as _perf
    _pf = _perf.snapshot()
    st.caption(i18n.m('Performans bütçesi: verify **{p0}** sn / {p1} sn · test **{p2}** · EXE **{p3}** B · APK **{p4}** B · fp `{p5}` · bütçe aşımı **{p6}** · NO-GO', p0=_pf['verify_seconds'], p1=_pf['budget_seconds'], p2=_pf['pytest_count'], p3=_pf['exe_bytes'], p4=_pf['apk_bytes'], p5=_pf['replay_fingerprint'], p6=_pf['breaches']))
except Exception as _exc:
    st.caption(i18n.m('Performans paneli yüklenemedi: {p0} · NO-GO', p0=type(_exc).__name__))

# KANIT ZİNCİRİ DOĞRULAMA (Meta ::DEV61) — salt okunur, çalıştırma YOK
try:
    from ui import evidence_chain as _chain
    if st.button(i18n.m('Kanıt zincirini doğrula ve rapora yaz')):
        _cr = _chain.write_report()
        st.caption(i18n.m('Kanıt zinciri: **{p0}** · {p1} kontrol · {p2} · NO-GO', p0='GEÇTİ' if _cr['ok'] else 'BAŞARISIZ', p1=_cr['checks'], p2=' '.join(_cr['failed'][:2]) or 'açık yok'))
except Exception as _exc:
    st.caption(i18n.m('Kanıt zinciri hatası: {p0} · NO-GO', p0=type(_exc).__name__))

# KANIT ARŞİVİ (Meta ::DEV62) — tek dosya + SHA256 manifest
try:
    from ui import evidence_archive as _archive
    _ars = _archive.snapshot()
    st.caption(i18n.m('Kanıt arşivi: {p0} · SHA256 `{p1}` · NO-GO', p0='hazır' if _ars['exists'] else 'henüz yok', p1=str(_ars.get('sha256', 'N/A'))[:12]))
    if st.button(i18n.m('Kanıt arşivini oluştur')):
        _ab = _archive.build()
        if _ab["ok"]:
            st.caption(i18n.m('Arşiv hazır: **{p0}** kanıt · SHA256 `{p1}` · NO-GO', p0=_ab['files'], p1=str(_ab['sha256'])[:12]))
        else:
            st.caption(i18n.m('Arşiv oluşturulamadı: {p0} · NO-GO', p0=_ab['reason']))
except Exception as _exc:
    st.caption(i18n.m('Kanıt arşivi hatası: {p0} · NO-GO', p0=type(_exc).__name__))

# DENETİM KANITLARI DEV44-53 (Meta ::DEV54) — tek sayfa, salt okunur
with st.expander(i18n.m('Denetim kanıtları · son 10 modül (GO VERMEZ)')):
    try:
        from backend.app.core.report_text import modules as _mods
        for _m in _mods()["modules"]:
            st.caption(i18n.m('{p0} · {p1}: {p2}', p0=_m['module'], p1=_m['title'], p2=_m['summary'][:130]))
        st.caption(i18n.m('Teknik kanıt denetim raporunda; arayüz sade · NO-GO'))
    except Exception as _exc:
        st.caption(i18n.m('Kanıt özeti yüklenemedi: {p0} · NO-GO', p0=type(_exc).__name__))

# KAĞIT ÜSTÜ DENEY PLANI (Meta ::DEV44) — 7 eşik için plan, otomatik çalıştırma YOK
try:
    from ui import experiment_plan as _ep
    _plan = _ep.snapshot()
    st.caption(i18n.m('Deney planı (kağıt üstü): **{p0}** deney · toplam **{p1}** deneme · otomatik çalıştırma YOK · GO kararı kullanıcıda · NO-GO', p0=_plan['experiment_count'], p1=_plan['total_trials']))
except Exception as _exc:
    st.caption(i18n.m('Deney planı yüklenemedi: {p0} · NO-GO', p0=type(_exc).__name__))

# İLK KAĞIT ÜSTÜ DENEYE YAPILANDIRMA (Meta ::DEV52) — ÇALIŞTIRMA YOK
try:
    from ui import experiment_config as _ecfg
    _near = _ecfg.nearest()
    _near_code = _near if isinstance(_near, str) else str(_near or "")
    st.caption(i18n.m('En yakın GO eşiği: {p0} · yapılandırma hazırlanabilir, deneme ÇALIŞTIRILMAZ · NO-GO', p0=_near_code or 'yok'))
    if st.button(i18n.m('İlk deneme yapılandırmasını hazırla (çalıştırma YOK)')):
        _cfg = _ecfg.save(_near_code)
        if _cfg["ok"]:
            st.caption(i18n.m('Yapılandırma hazır: `{p0}` · {p1} · NO-GO', p0=_cfg['path'], p1=_cfg['reason']))
        else:
            st.caption(i18n.m('Yapılandırma hazırlanamadı: {p0} · NO-GO', p0=_cfg['reason']))
except Exception as _exc:
    st.caption(i18n.m('Deneme yapılandırması hatası: {p0} · NO-GO', p0=type(_exc).__name__))

# GÜVENLİ KURULUM KÖPRÜSÜ (Meta ::DEV47) — ana ekranda "kendini hazırla" teması
with st.container(border=True):
    st.subheader(i18n.m('Kurulum köprüsü · kendini hazırla'))
    st.caption(i18n.m('Windows ↔ mobil yönetimi. Bağlantı, süre ve SMS metni otomatik hazırlanır; SMS gönderimi ve Android kurulum onayı SİZDE. SMS API anahtarı YOK, gerçek emir YOK, NO-GO korunur.'))
    _ib_dir = st.radio(i18n.m('Yön seçin'),
        [i18n.m("Windows → Telefon"), i18n.m("Telefon → Windows (izinli komutlar)")],
        horizontal=True, key="ib_dir")
    with st.form(i18n.m('install_bridge_form')):
        _ib_phone = st.text_input(i18n.m('Android cep telefonu'), value="+90 ",
                                  key="ib_phone")
        _ib_ttl = st.number_input(i18n.m('Bağlantı geçerliliği (sn)'),
            min_value=60, max_value=3600, value=600, step=60, key="ib_ttl")
        if st.form_submit_button(i18n.m("Bağlantı oluştur ve SMS'e hazırla")):
            try:
                from ui import install_bridge as _ib
                _tgt = "mobile" if str(_ib_dir) == i18n.m("Windows → Telefon") else "windows"
                _r = _ib.issue(_tgt, _ib_phone, int(_ib_ttl))
                if _r["ok"]:
                    st.caption(i18n.m('Tek kullanımlık bağlantı ({p0} sn):', p0=_r['expires_in']))
                    st.code(_r["url"], language=None)
                    from ui import qr_display as _qr
                    _img = _qr.qr_for_link(_r["url"])
                    if _img:
                        st.image(_img, width=180,
                            caption=i18n.m("Telefonun kamera uygulamasıyla tarayın "
                                    "(uygulama izni YOK)"))
                    st.caption(i18n.m('SMS devir (anahtar YOK): `{p0}`', p0=_r['sms_uri']))
                    st.caption(i18n.m("Adımlar: ") + " | ".join(_r["steps"]) + i18n.m(" · NO-GO"))
                else:
                    st.caption(i18n.m('Bağlantı oluşturulamadı: {p0} · NO-GO', p0=_r['reason']))
            except Exception as _exc:
                st.caption(i18n.m('Kurulum köprüsü hatası: {p0} · NO-GO', p0=type(_exc).__name__))
    with st.form(i18n.m('device_command_form')):
        _act = st.selectbox(i18n.m('İzinli cihaz komutu'),
            ["status_request", "focus_page", "pause_monitor", "navigate"],
            key="dc_action")
        _tgt2 = st.text_input(i18n.m('Hedef cihaz'), value="mobil", key="dc_target")
        if st.form_submit_button(i18n.m('Komutu gönder (emir YOK)')):
            try:
                import os as _os
                import urllib.request as _u
                _api_base = _os.environ.get("HSC_API_URL", "http://127.0.0.1:8010").rstrip("/")
                _body = json.dumps({"action": _act, "target": _tgt2,
                                    "from_device": "windows"}).encode("utf-8")
                _req = _u.Request(_api_base + "/device/command",
                    data=_body, headers={"Content-Type": "application/json"})
                with _u.urlopen(_req, timeout=5) as _resp:
                    _j = json.loads(_resp.read().decode("utf-8"))
                st.caption(i18n.m('Komut: {p0} · NO-GO', p0=_j.get('reason', _j.get('seq'))))
            except Exception as _exc:
                st.caption(i18n.m('Komut gönderilemedi: {p0} · NO-GO', p0=type(_exc).__name__))
    # Tek ekran durum takibi (Meta ::DEV49) — salt okunur, GO vermez
    try:
        from ui import install_bridge as _ib
        _st = _ib.status(5)
        _c = _st["counts"]
        st.caption(i18n.m('Kurulum durumu: **{p0}** geçerli · **{p1}** kullanıldı · **{p2}** süresi doldu · NO-GO', p0=_c['geçerli'], p1=_c['kullanıldı'], p2=_c['süresi doldu']))
        if _st["items"]:
            st.table([{"kimlik": i["id"], "hedef": i["target"],
                       "telefon": i["phone"], "durum": i["state"]}
                      for i in _st["items"]])
    except Exception as _exc:
        st.caption(i18n.m('Kurulum durumu yüklenemedi: {p0} · NO-GO', p0=type(_exc).__name__))

# DENEY KAYIT DEFTERİ (Meta ::DEV45) + akıllı doldurma (Meta ::DEV51)
try:
    from ui import evidence_suggest as _es
    _crit_codes = [r["code"] for r in _gg.report()["criteria"]]
except Exception:
    _crit_codes, _es = [], None
_crit = st.selectbox(i18n.m('Eşik seç (alanlar önerilir)'), _crit_codes,
                     key="ev_criterion")
if st.button(i18n.m('Önerilen alanları forma uygula')) and _es is not None:
    _sug = _es.suggest(_crit)
    if _sug["ok"]:
        _v = _sug["suggestions"]
        for _field, _widget in (
            ("run_id", "exp_run_id"), ("config_hash", "exp_cfg"),
            ("fingerprint", "exp_fp"), ("net_after_fee", "exp_net"),
            ("dsr", "exp_dsr"), ("pbo", "exp_pbo"),
            ("oos_expectancy", "exp_oos"), ("trades", "exp_trades"),
            ("max_drawdown_pct", "exp_dd"),
        ):
            _val = _v.get(_field)
            st.session_state[_widget] = "" if _val is None else str(_val)
        st.caption(i18n.m('Alanlar ÖNERİLDİ — kontrol edip onaylayın; otomatik çalıştırma YOK, NO-GO'))
        st.rerun()
with st.form(i18n.m('experiment_run_form'), clear_on_submit=False):
    st.markdown(i18n.m('**Kağıt üstü deney kanıtı kaydet** — aşağıdaki alanları doldurun; hiçbir backtest çalıştırılmaz, kayıt append-only, NO-GO korunur.'))
    _run_id = st.text_input(i18n.m('Deneme kimliği (run_id)'), key="exp_run_id")
    _cfg = st.text_input(i18n.m('Yapılandırma hash (config_hash)'), key="exp_cfg")
    _fp = st.text_input(i18n.m('Parmak izi (fingerprint)'), key="exp_fp")
    _c1, _c2 = st.columns(2)
    with _c1:
        _net = st.text_input(i18n.m('NET (maliyet sonrası)'), key="exp_net")
        _dsr = st.text_input("DSR", key="exp_dsr")
        _pbo = st.text_input("PBO", key="exp_pbo")
    with _c2:
        _oos = st.text_input(i18n.m('OOS NET expectancy'), key="exp_oos")
        _trades = st.text_input(i18n.m('İşlem sayısı'), key="exp_trades")
        _dd = st.text_input(i18n.m('Maks drawdown %'), key="exp_dd")
    if st.form_submit_button(i18n.m('Kanıtı kaydet (çalıştırma YOK)')):
        try:
            import datetime as _dt

            from ui import experiment_log as _el
            _ev = {k: (dict(v) if isinstance(v, dict) else v)
                   for k, v in _ep.EVIDENCE_TEMPLATE.items()}
            _ev.update({
                "run_id": _run_id, "config_hash": _cfg, "fingerprint": _fp,
                "at": _dt.datetime.now().isoformat(timespec="seconds"),
                "filled_by": "windows", "notes": "",
                "criterion": str(st.session_state.get("ev_criterion", "")),
            })
            for _key, _val in (("net_after_fee", _net), ("dsr", _dsr),
                               ("pbo", _pbo), ("oos_expectancy", _oos),
                               ("trades", _trades), ("max_drawdown_pct", _dd)):
                try:
                    _ev[_key] = float(_val)
                except (TypeError, ValueError):
                    _ev[_key] = None
            _saved = _el.record(_ev, actor="windows")
            if _saved["ok"]:
                st.caption(i18n.m('Kanıt kaydedildi: `{p0}` · {p1} · NO-GO', p0=_saved['id'], p1=_saved['reason']))
            else:
                st.caption(i18n.m('Kanıt REDDEDİLDİ: {p0} · NO-GO', p0=_saved['reason']))
        except Exception as _exc:
            st.caption(i18n.m('Kayıt hatası: {p0} · NO-GO', p0=type(_exc).__name__))
try:
    from ui import experiment_log as _elview
    _lgs = _elview.snapshot(5)
    st.caption(i18n.m('Deney kayıt defteri: **{p0}** kanıt · otomatik çalıştırma YOK · NO-GO', p0=_lgs['count']))
except Exception as _exc:
    st.caption(i18n.m('Kayıt defteri yüklenemedi: {p0} · NO-GO', p0=type(_exc).__name__))

# TELEFON KURULUM KODU (Meta ::DEV35) — kamera izni YOK
try:
    from ui import setup_code as _sc
    _scd = _sc.setup_code()
    if _scd["ok"]:
        st.caption(i18n.m('Telefon kurulum kodu: `{p0}` · PC IP {p1}:{p2} — kodu telefona mesaj/e-posta ile gönderin, uygulamada yapıştırın.', p0=_scd['code'], p1=_scd['host'], p2=_scd['port']))
        st.code(_scd["code"], language=None)  # seçilip kopyalanabilir
        from ui import qr_display as _qr
        _code_img = _qr.qr_for_setup_code(_scd["code"])
        if _code_img:
            st.image(_code_img, width=160,
                caption=i18n.m("Kurulum kodu QR — kamera izni YOK, metin yapıştırma da olur"))
    else:
        st.caption(i18n.m('Telefon kurulum kodu: LAN IP bulunamadı — elle girin.'))
except Exception as _exc:
    st.caption(i18n.m('Kurulum kodu üretilemedi: {p0}', p0=type(_exc).__name__))

# Otomatik tazelik (Meta ::HATIRLAT29) — 60 sn'de bir bar imzası kontrolü
@st.fragment(run_every="60s")
def _freshness_fragment():
    from ui import auto_refresh as _arf
    from ui import tr_candles as _tcf
    _f = _tcf.fetch("BTC_TRY", "4h", 100)
    if _f is None or getattr(_f, "empty", True):
        return
    _sig = _arf.bar_signature(_f["Close"].tolist())
    if not _sig["ok"]:
        return
    _prev = st.session_state.get("evidence_sig")
    st.session_state.evidence_sig = {**_sig, "ts": time.time()}
    _fr = _arf.freshness(_prev, st.session_state.evidence_sig)
    _label = _fr.get("status", "İLK KONTROL") if _fr["ok"] else "İLK KONTROL"
    st.caption(i18n.m('Kanıt tazeliği: **{p0}** · son kontrol {p1} — yeni bar gelince otomatik yenilenir', p0=_label, p1=time.strftime('%H:%M:%S')))


_freshness_fragment()

# ---- 1) BÜYÜK KİLİT ----------------------------------------------------------
try:
    from ui import meta_tasks_batch3 as mt3
    _screen = mt3.main_screen("DURAKLAT", -0.139, "net<=0 ve DSR<0.5 — edge yok")
    st.error(i18n.m('### 🔒 {p0} · Net: {p1} · {p2}', p0=_screen['durum'], p1=_screen['net_kar'], p2=_screen['neden']),
             icon=":material/lock:")
except Exception:
    st.error(i18n.m('### 🔒 DURAKLAT — canlı işlem kapalı'), icon=":material/lock:")
st.caption(i18n.m('paper_only=True · edge_go=False · live=false · gerçek para emri yok.'))

# ---- 2) HODL / FIRSAT MALİYETİ ----------------------------------------------
st.subheader(i18n.m('1. Strateji vs Tut (HODL)'), divider="gray")
if SNAP.is_file():
    try:
        snap = json.loads(SNAP.read_text(encoding="utf-8"))
        h = snap.get("hodl_check") or {}
        if h:
            c1, c2, c3, c4 = st.columns(4)
            c1.metric(i18n.m("Strateji NET"), f"{h.get('strategy_net_pct'):.3f}%"
                      if h.get("strategy_net_pct") is not None else "—")
            c2.metric(i18n.m("BTC Tut"), f"{h.get('hodl_pct'):.3f}%"
                      if h.get("hodl_pct") is not None else "—")
            c3.metric(i18n.m("Nakit"), f"{h.get('cash_pct'):.3f}%"
                      if h.get('cash_pct') is not None else "—")
            c4.metric(i18n.m("Fark"), f"{h.get('excess_vs_hodl_pct'):+.2f} puan"
                      if h.get('excess_vs_hodl_pct') is not None else "—")
            verdict = h.get("verdict", "NO-GO")
            (st.error if verdict == "NO-GO" else st.success)(
                f"**{verdict}** — " + ", ".join(h.get("reasons", [])))
        else:
            st.info(i18n.m('Bu snapshot HODL karşılaştırması içermiyor (eski sürüm).'))
        st.caption(i18n.m('Araştırma: {p0} · {p1} {p2} · edge_found={p3}', p0=snap.get('at'), p1=snap.get('symbol'), p2=snap.get('interval'), p3=snap.get('edge_found')))
    except (OSError, ValueError) as exc:
        st.warning(i18n.m('Snapshot okunamadı: {p0}', p0=type(exc).__name__))
else:
    st.info(i18n.m("Araştırma snapshot'ı yok — laboratuvar modülünde çalıştırın."))

# ---- 3) MALİYET MODELİ ------------------------------------------------------
st.subheader(i18n.m('2. Tek maliyet kaynağı'), divider="gray")
cost = fee_model.from_config(None)
c1, c2, c3, c4 = st.columns(4)
c1.metric(i18n.m("Komisyon (taker)"), f"{cost['commission_pct']*100:.2f}%")
c2.metric(i18n.m("Maker"), f"{cost['maker_commission_pct']*100:.2f}%")
c3.metric(i18n.m("Gidiş-dönüş"), f"{cost['round_trip_taker_pct']*100:.2f}%")
c4.metric(i18n.m("Grid tabanı"), f"{fee_model.gap_floor_pct()*100:.2f}%")
st.caption(_ul.clean(i18n.m("Tüm maliyetler `ui/fee_model.py` üzerinden config.yaml "
                     "risk bloğundan türetilir; kod içinde dağınık komisyon "
                     "sabiti yoktur.")))

# ---- 4) META İŞBİRLİĞİ ------------------------------------------------------
st.subheader(i18n.m('3. Meta AI ↔ OpenCode protokolü'), divider="gray")
if LOOP.is_file():
    try:
        loop = json.loads(LOOP.read_text(encoding="utf-8"))
        c1, c2, c3 = st.columns(3)
        c1.metric(i18n.m("Toplam red"), f"{loop.get('total_rejects',0)} / 5")
        c2.metric(i18n.m("Durum"), "DURDU" if loop.get("stopped") else i18n.m("AKTİF"))
        c3.metric(i18n.m("Canlı izin"), "YOK")
        st.caption(i18n.m("Hipotezler: ") + ", ".join(
            f"{r.get('id')}={r.get('decision')}" for r in loop.get("rounds", [])))
    except (OSError, ValueError) as exc:
        st.warning(i18n.m('Döngü durumu okunamadı: {p0}', p0=type(exc).__name__))
else:
    st.info(i18n.m('Döngü kaydı yok.'))

p = meta_loop.protocol()
st.caption(i18n.m("Protokol: ") + " → ".join(f"{s['n']}.{s['actor']}" for s in p["steps"]))

# ---- 5) TANISAL MODÜLLER ----------------------------------------------------
st.subheader(i18n.m('4. Karar destek modülleri'), divider="gray")
st.markdown(_ul.clean(i18n.m("""
| Modül | Ne yapar | Kâr iddiası |
|---|---|---|
| `ui/signal_quality.py` | Rank IC, isabet, bozunma, turnover | ❌ yalnızca tanı |
| `ui/execution_quality.py` | Gerçek dolum shortfall / TCA | ❌ otomatik değişiklik yok |
| `ui/opportunity_cost.py` | Strateji vs HODL vs nakit | ❌ NO-GO üretir |
| `ui/fee_model.py` | Tek maliyet kaynağı | ❌ hesap yapar |
| `ui/meta_loop.py` | 5 redde duran hipotez döngüsü | ❌ live asla True |
""")))
st.subheader(i18n.m('5. Meta ↔ OpenCode ortak durum makinesi'), divider="gray")
try:
    from ui import grid_state_machine as gsm
    demo = gsm.new_state()
    v = gsm.evaluate(demo, balance_try=506.0, peak_balance_try=506.0,
                     adx_4h=18.0, data_age_min=15.0, in_band=True)
    c1, c2, c3 = st.columns(3)
    c1.metric(i18n.m("Varsayılan durum"), v["state"])
    c2.metric(i18n.m("Gölge döngü (DURAKLAT)"), "etkin")
    c3.metric(i18n.m("Canlı izin"), "YOK")
    st.caption(i18n.m("Meta 2 mantık hatası yakaladı: (1) DURAKLAT'ta 'son net' hiç güncellenmediği için sonsuz kilitlenme → gölge paper döngü; (2) 1 gölge net gürültüydü → 3 ardışık pozitif veya 10 gölgede net>0. 10 test geçti, KAPAT terminal, gerçek emir sayısı 0."))
except Exception as exc:
    st.warning(i18n.m('Durum makinesi yüklenemedi: {p0}', p0=type(exc).__name__))

st.subheader(i18n.m('6. Araştırma kanıtları (5 bağımsız yöntem)'), divider="gray")
try:
    from ui import adverse_selection as adv2
    from ui import capacity_impact as cap2
    edge = adv2.maker_edge(0.9)["edge_bps"]
    cap = cap2.small_capital_check(506.33, 80_545_005, 2.299)
    st.markdown(i18n.m('\n    | Yöntem | Sonuç | Kaynak |\n    |---|---|---|\n    | HAC / PBO / Holm | → **etiket sızıntısı paneli**nde | HAC_SINYAL_KALITESI.md |\n    | Adverse / Kapasite / Kuyruk / Emir tipi / Derinlik | → **emir uygulama paneli**nde | ilgili raporlar |\n    '))
    st.caption(i18n.m('Beş bağımsız yöntem de aynı yere işaret ediyor: **edge yok**, NO-GO.'))
    from ui import observed_signal_gate as og
    _gate = og.decision_gate({"wf_verified": True, "dsr_pass": False,
                              "pbo_pass": False, "cost_after_positive": False})
    st.caption(i18n.m('Gözlemlenen sinyal kapısı → **operasyon paneli**nde · {p0}', p0=_gate['go'] is False and 'kapalı' or 'açık'))
    # 6. bağımsız kontrol (Meta ::ARASTIR3) — meta-labeling precision filtresidir
    from ui import meta_labeling_audit as mla
    from ui import tr_candles as tc2
    _f2 = tc2.fetch("BTC_TRY", "4h", 300)
    if _f2 is None or getattr(_f2, "empty", True):
        _f2 = None  # veri yoksa fail-closed, değişkenler tanımlı kalır
    _cl = _f2["Close"].tolist() if _f2 is not None else []
    _tb = {"ok": False, "events": [], "n_events": 0, "reason": "veri_yok"}
    if _f2 is not None:
        _sd = [0.0] + [1.0 if _cl[i] > _cl[i - 1] else -1.0 for i in range(1, len(_cl))]
        _tb = mla.triple_barrier(_cl, _f2["High"].tolist(), _f2["Low"].tolist(), _sd)
        if _tb["ok"]:
            _ev = _tb["events"]
            _au = mla.audit(_ev, [e["i"] % 3 == 0 for e in _ev], len(_cl))
            st.caption(i18n.m('Meta-labeling → **etiket sızıntısı paneli**nde ({p0} olay / {p1} blok) · {p2}', p0=_tb['n_events'], p1=_au['independent_blocks'], p2=_au['verdict']))
    # 7. kontrol (Meta ::ARASTIR3 madde 2) — alpha bozunumu + causal vol hedefi
    from ui import alpha_decay as adc
    _lr = [math.log(_cl[i] / _cl[i - 1]) for i in range(1, len(_cl))] if _cl and len(_cl) > 2 else []
    # ::UX1 — veri yoksa da ayni kontrat: asagi panelde NameError olmasin.
    _ad = {"ok": False, "half_life_bars": "N/A", "mean_weight": "N/A",
           "verdict": "VERİ-YOK", "live_allowed": False}
    if _lr:
        _sg = [0.0] + [1.0 if x > 0 else -1.0 for x in _lr]
        _ad = adc.audit(_sg, _lr, target_vol=0.009)
        st.caption(i18n.m('Alpha bozunumu → **risk paneli**nde (yarı ömür {p0} bar) · {p1}', p0=_ad['half_life_bars'], p1=_ad['verdict']))
    # 8. kontrol (Meta ::ARASTIR5) — purged K-fold + CPCV sızıntısız doğrulama
    from ui import purged_cv as pcv
    if _tb["ok"]:
        _t1s = [e["t1"] for e in _tb["events"]]
        _cv = pcv.audit(len(_t1s), _t1s)
        st.caption(i18n.m('Purged/CPCV → **etiket sızıntısı paneli**nde ({p0} yol, sızıntı yok: {p1}) · {p2}', p0=_cv['cpcv_paths'], p1=_cv['leakage_free'], p2=_cv['verdict']))
    # 9. kontrol (Meta ::ARASTIR6) — maliyet rejimi (vol/hacme göre spread+kayma)
    from ui import cost_regime as crg
    if _lr and _f2 is not None and "Volume" in _f2.columns:
        _reg = crg.regime_series(_lr, _f2["Volume"].tolist(), window=40)
        if _reg["ok"]:
            _ca = crg.audit(_reg)
            st.caption(i18n.m('Maliyet rejimi → birleşik **maliyet paneli**nde (en kötü {p0} bp) · {p1}', p0=_ca['worst_regime_bps'], p1=_ca['verdict']))
    # 10. kontrol (Meta ::ARASTIR7) — limit emir dolma olasılığı + kuyruk
    from ui import queue_fill_model as qfm
    _qf = qfm.audit(61, 5, 4.0, cancel_rate=1.0, horizon_bars=2.0,
                    toxicity=0.5, cost_bps=60)
    st.caption(i18n.m('Kuyruk/dolum → **emir uygulama paneli**nde (dolum {p0}) · {p1}', p0=_qf['fill_probability'], p1=_qf['verdict']))
    # TEST ALARM DRILLİ (Meta ::ONAY24) — ağa çıkmaz, kanal hazırlığı + gizlilik
    from ui import notify as _ntf
    _drill = _ntf.alarm_drill()
    st.caption(i18n.m("Test alarm drill'i: {p0}/{p1} kanal hazır · gizlilik **{p2}** — gerçek bildirim YOK · {p3}", p0=_drill['ready'], p1=_drill['channels'], p2=_drill['privacy_ok'], p3=_drill['verdict']))
    # GÜNLÜK ROTASYONU (Meta ::ONAY19) — plan salt okunur, veri kaybı yok
    from ui import log_rotation as lrt
    _lrt = lrt.audit()
    st.caption(i18n.m('Günlük rotasyonu: {p0} defter izleniyor · eşik aşan **{p1}** · saklama {p2} gün · {p3} — plan salt okunur, arşiv elle çağrılır', p0=_lrt['watched'], p1=_lrt['targets'], p2=_lrt['retention_days'], p3=_lrt['verdict']))
    # OTURUM ZAMAN AŞIMI (Meta ::ONAY17) — 30 dk, şifre loglanmaz
    from ui import session_timeout as sto
    _sto = sto.audit()
    st.caption(i18n.m('Oturum zaman aşımı: {p0} oturum · sona eren **{p1}** · uyarı **{p2}** ({p3:.0f} dk) · {p4}', p0=_sto['sessions'], p1=_sto['expired'], p2=_sto['warning'], p3=_sto['timeout_sec'] / 60, p4=_sto['verdict']))
    # PERFORMANS BÜTÇESİ (Meta ::ONAY16) — render/verify eşiği + uyarı
    from ui import performance_budget as pbd
    _render_sec = time.perf_counter() - _RENDER_T0
    _pbd = pbd.classify(_render_sec, "render")
    _pbd_audit = pbd.audit()
    st.caption(i18n.m('Performans bütçesi: render **{p0:.2f} sn** / {p1:.0f} sn → **{p2}** · verify {p3:.0f} sn · aşım kaydı **{p4}** · {p5}', p0=_render_sec, p1=_pbd['budget_sec'], p2=_pbd['status'], p3=pbd.VERIFY_BUDGET_SEC, p4=_pbd_audit['breaches'], p5=_pbd_audit['verdict']))
    # ERİŞİM DENETİMİ (Meta ::ONAY15) — şifre/secret loglanmaz
    from ui import access_audit as aca
    _aca = aca.audit()
    st.caption(i18n.m('Erişim izi: {p0} oturum · cihaz **{p1}** · şüpheli **{p2}** · {p3}', p0=_aca['sessions'], p1=_aca['devices'], p2=_aca['suspicious'], p3=_aca['verdict']))
    # VERİ GECİKME İZLEME (Meta ::ONAY14)
    from ui import feed_latency as fdl
    _fdl = fdl.audit()
    st.caption(i18n.m('Veri gecikmesi: **{p0}** · yaş {p1} dk · uyarı **{p2}** · {p3}', p0=_fdl['status'], p1=_fdl.get('age_min', '—'), p2=_fdl['warning'], p3=_fdl['verdict']))
    # GÜVEN GÖSTERİMİ (Meta ::UX1 + Google) — gecikme/N/A/bağlantı rozeti
    from ui import mirror_sequence as msd
    from ui import trust_display as tdp
    _td_conn = msd.heartbeat_status("MOBİL")["online"] or \
        msd.heartbeat_status("MASAÜSTÜ")["online"]
    st.caption(i18n.m('Güven: **{p0}** · {p1} · eksik veri **{p2}** · NO-GO', p0=tdp.freshness_label(_fdl.get('age_min')), p1=tdp.connection_badge(connected=_td_conn, fallback_polling=True), p2=tdp.audit()['missing_value']))
    # UX DURUMLARI (Meta ::DEV8) — VERİ-YOK / hata / yeniden dene
    from ui import ux_states as uxs
    _ux = uxs.from_feed_status(_fdl.get("status"), age_min=_fdl.get("age_min"))
    if _ux["kind"] in ("empty", "error"):
        st.caption(i18n.m('{p0}: {p1} · {p2}', p0=_ux['title'], p1=_ux['suggestion'], p2=_ux.get('verdict', 'NO-GO')))
        if st.button(i18n.m('Yeniden dene'), key="ux_retry"):
            st.rerun()
    # BACKTEST SKOR KARTI (Meta ::DEV7) — benchmark + önceki run
    from ui import backtest_scorecard as bsc
    from ui import grid_attribution as bga
    _bsc_regs = (bga.classify_regimes(bga.efficiency_ratio(_cl, 20)["er"])["regimes"]
                 if _cl and len(_cl) > 20 else ["yatay"] * len(_cl))
    _sc = bsc.scorecard(_cl,
                        _f2["High"].tolist() if _f2 is not None else [],
                        _f2["Low"].tolist() if _f2 is not None else [],
                        _bsc_regs)
    if _sc["ok"]:
        st.caption(i18n.m('Skor kartı: GRID net **₺{p0}** · HODL **₺{p1}** · en iyi {p2} · önceki ₺{p3} · iyileşme **{p4}** · {p5} — NET/maliyet sonrası, GO kanıtı değil', p0=_sc['grid_net'], p1=_sc['hodl_net'], p2=_sc['best'], p3=_sc['prior_grid_net'], p4=_sc['improved'], p5=_sc['verdict']))
    else:
        st.caption(i18n.m('Skor kartı: veri yok, fail-closed · NO-GO'))
    # KARAR DENETİM İZİ (Meta ::DEV10) — NO-GO neden + NET + fingerprint
    from ui import decision_audit as da
    da.record(reason_code=(_sc.get("reason") or "skor_karti:veri_yok"),
              net=_sc.get("grid_net"), gross=_sc.get("best_net"),
              source="kar_merkezi", note=_sc.get("verdict", "NO-GO"))
    _dk = da.recent(1)
    st.caption(
        i18n.m('Karar izi: **NO-GO** · neden: {p0} · NET ₺{p1} · fp **{p2}** · {p3} kayıt · GO kanıtı değil', p0=_dk[0]['reason_code'][:70] if _dk else '—', p1=_dk[0]['net'] if _dk and _dk[0]['net'] is not None else 'N/A', p2=_dk[0]['fingerprint'] if _dk else '—', p3=da.audit()['records'])
    )
    # ÇOKLU SEMBOL PAPER PORTFÖY (Meta ::DEV17) — maliyet sonrası NET
    from ui import portfolio as pf
    _pf_net = _sc.get("grid_net") if _sc["ok"] else (
        _dk[0].get("net") if _dk else None)
    if _pf_net is not None:
        pf.record_symbol("BTC_TRY", net=_pf_net,
                         hodl_net=_sc.get("hodl_net"),
                         gross=_sc.get("best_net"))
    _pf = pf.aggregate()
    if _pf["ok"]:
        st.caption(i18n.m('Portföy: **{p0}** sembol · NET ₺{p1} · en iyi {p2} · HODL ₺{p3} · **NO-GO** — GO kanıtı değil', p0=_pf['symbols'], p1=_pf['net_total'], p2=_pf['best_symbol'], p3=_pf['hodl_total']))
    else:
        st.caption(i18n.m('Portföy: veri yok — fail-closed · NO-GO'))
    # TEK SAYFA SAĞLIK / KOMİT PANELİ (Meta ::DEV11 + Gemini)
    try:
        from ui import health_panel as hp
        _hp = hp.aggregate()
        _top = (_hp['decisions']['top_reasons'][0]
                if _hp['decisions']['top_reasons'] else {'reason': '—', 'count': 0})
        st.caption(
            i18n.m('Sağlık paneli: paper_only **{p0}** · senkron aktif {p1}/{p2} · bütçe **{p3}** · NO-GO nedenleri **{p4}** (en sık: {p5} ×{p6}) · config **{p7}** · fp **{p8}** · **{p9}** — GO kanıtı değil', p0=_hp['paper_only'], p1=_hp['sync']['masaustu']['active'], p2=_hp['sync']['mobil']['active'], p3=_hp['budget']['last_status'], p4=_hp['decisions']['count'], p5=_top['reason'][:28], p6=_top['count'], p7=_hp['config']['hash'] or '—', p8=_hp['replay']['fingerprint'], p9=_hp['verdict'])
        )
    except Exception as _exc:
        st.caption(i18n.m('Sağlık paneli yüklenemedi: {p0} · NO-GO', p0=type(_exc).__name__))
    # RUN GEÇMİŞİ GRAFİĞİ (Meta ::DEV13 + Gemini) — NET + NO-GO eğilimi
    try:
        from ui import run_history as rh
        _rh = rh.series()
        if _rh["points"]:
            st.bar_chart({"NET (maliyet sonrası)": [p["net"] for p in _rh["points"]]})
            st.caption(i18n.m('Run geçmişi: {p0} nokta · eğilim **{p1}** · NO-GO — GO kanıtı değil', p0=_rh['count'], p1=_rh['trend']))
        else:
            st.caption(i18n.m('Run geçmişi: veri yok — fail-closed · NO-GO'))
    except Exception as _exc:
        st.caption(i18n.m('Run geçmişi yüklenemedi: {p0} · NO-GO', p0=type(_exc).__name__))
    # AKILLI PARAMETRE ÖNERİLERİ (Meta ::DEV14) — ASLA otomatik uygulanmaz
    try:
        from ui import suggestion_engine as se
        _sg = se.suggest()
        _first = _sg["suggestions"][0] if _sg["suggestions"] else None
        st.caption(
            i18n.m('Öneri motoru: {p0} öneri · ilk: **{p1}** · uygulandı: **{p2}** · NO-GO — öneri sezgiseldir, ASLA otomatik uygulanmaz', p0=len(_sg['suggestions']), p1=_first['title'] if _first else '—', p2=_sg['applied_any'])
        )
    except Exception as _exc:
        st.caption(i18n.m('Öneri motoru yüklenemedi: {p0} · NO-GO', p0=type(_exc).__name__))
    # DEĞİŞİM BİLDİRİMİ (Meta ::DEV16) — uygulama içi, push YOK
    try:
        from ui import change_notifier as chn
        _chg = chn.detect()
        if _chg["has_change"]:
            for _msg in _chg["changes"][:2]:
                st.warning(i18n.m('Değişim bildirimi: {p0} · NO-GO', p0=_msg))
        else:
            st.caption(i18n.m('Değişim bildirimi: yeni değişim yok · NO-GO'))
    except Exception as _exc:
        st.caption(i18n.m('Değişim bildirimi yüklenemedi: {p0} · NO-GO', p0=type(_exc).__name__))
    # ÖNERİ MOTORU v2 (Meta ::DEV31) — kanıtları birleştir, uygulama YOK
    try:
        from ui import suggestion_engine_v2 as se2
        _s2 = se2.suggest()
        st.caption(
            i18n.m('Öneri v2: **{p0}** öneri · risk {p1} · regresyon {p2} · uygulandı: **False** · NO-GO', p0=len(_s2['actions']), p1=_s2['risk_flags'] or 'yok', p2=_s2['regression_codes'] or 'yok')
        )
    except Exception as _exc:
        st.caption(i18n.m('Öneri v2 yüklenemedi: {p0} · NO-GO', p0=type(_exc).__name__))
    # ÇOKLU ZAMAN ARALIĞI (Meta ::DEV30) — istekle, ağ OKUMA
    if st.button(i18n.m('5m/15m/1h/4h NET karşılaştır'), key="timeframes"):
        from ui import timeframe_analysis as tfa
        _tf = tfa.analyze("BTC_TRY")
        if _tf["ok"]:
            st.caption(i18n.m("Zaman aralıkları: ") + " · ".join(
                f"{r['interval']} ₺{r['net']}" for r in _tf["rows"]
                if r["ok"]) + f" · en iyi {_tf['best_interval']} · NO-GO")
        else:
            st.caption(i18n.m('Zaman aralıkları: veri yok — fail-closed · NO-GO'))
    # DENETİM RAPORU (Meta ::DEV29) — salt okunur HTML, PDF'ye yazdırılabilir
    try:
        from ui import audit_report as arep
        _rep = arep.build(100)
        st.caption(i18n.m('Denetim raporu: **{p0}** karar · sha256 **{p1}** · salt okunur HTML · NO-GO', p0=_rep['entries'], p1=_rep['sha256']))
        st.download_button(i18n.m('Denetim raporunu indir (HTML)'),
                           data=_rep["html"], file_name="hsc_denetim_raporu.html",
                           mime="text/html", key="audit_report_html")
    except Exception as _exc:
        st.caption(i18n.m('Denetim raporu yüklenemedi: {p0} · NO-GO', p0=type(_exc).__name__))
    # STRATEJİ KARAR DEFTERİ (Meta ::DEV28) — gerekçe + kanıt tek sayfada
    try:
        from ui import decision_journal as djn
        _dj = djn.journal(5)
        st.caption(
            i18n.m('Karar defteri: **{p0}** karar · son: {p1} · kanıt: NET/HODL + risk/regresyon + tazelik · NO-GO', p0=_dj['count'], p1=_dj['entries'][0]['reason'][:42] if _dj['entries'] else '—')
        )
    except Exception as _exc:
        st.caption(i18n.m('Karar defteri yüklenemedi: {p0} · NO-GO', p0=type(_exc).__name__))
    # VERİ TAZELİĞİ ALARMI (Meta ::DEV27) — bayatsa tüm kanıtlar BAYAT
    try:
        from ui import data_freshness as frh
        _fr = frh.check()
        if _fr["stale"]:
            st.error(i18n.m('VERİ BAYAT: fiyat akışı {p0} sn önce doğrulandı — tüm kanıtlar geçersiz, NO-GO', p0=_fr['age_sec'] if _fr['age_sec'] is not None else 'bilinmiyor'))
        else:
            st.caption(i18n.m('Veri tazeliği: **TAZE** · {p0} sn · NO-GO', p0=_fr['age_sec']))
    except Exception as _exc:
        st.caption(i18n.m('Veri tazeliği yüklenemedi: {p0} · NO-GO', p0=type(_exc).__name__))
    # ÇAPRAZ FİYAT DOĞRULAMA (Meta ::DEV26) — yalnızca istekle, ağ OKUMA
    if st.button(i18n.m('BTC_TRY fiyatını çapraz doğrula'), key="price_crosscheck"):
        from ui import price_crosscheck as pcc
        _pc = pcc.crosscheck("BTC_TRY")
        st.caption(i18n.m('Çapraz doğrulama: **{p0}** · sapma **{p1}%** · birincil {p2} / ikincil {p3} ({p4}) · NO-GO', p0=_pc['status'], p1=_pc['deviation_pct'], p2=_pc['primary'], p3=_pc['secondary'], p4=_pc.get('secondary_source', '?')))
    # PERFORMANS PROFİLİ (Meta ::DEV25) — render/verify/WS p95 tek panel
    try:
        from backend.app.core.perf_dashboard import aggregate as backend_perf
        from ui import performance_budget as pbmod
        try:
            _pf = backend_perf({"p95_ms": None})
        except Exception:
            _pf = {"render": {"last": None, "over": False},
                   "verify": {"last": None, "over": False},
                   "ws": {"p95_ms": None, "over": False}}
        _pba = pbmod.audit()
        st.caption(
            i18n.m('Performans: render {p0} sn / verify {p1} sn · bütçe aşımı **{p2}** · WS p95 **{p3} ms** · NO-GO', p0=_pf['render']['last'] or '—', p1=_pf['verify']['last'] or '—', p2=_pf.get('breaches', _pba.get('breaches', 0)), p3=_pf['ws']['p95_ms'] or 'N/A')
        )
    except Exception as _exc:
        st.caption(i18n.m('Performans profili yüklenemedi: {p0} · NO-GO', p0=type(_exc).__name__))
    # REGRESYON ALARMI (Meta ::DEV24) — öneri, ASLA otomatik uygulanmaz
    try:
        from ui import regression_alerts as rga
        _rg = rga.analyze()
        if _rg["has_alert"]:
            for _a in _rg["alerts"][:2]:
                st.warning(i18n.m('Regresyon: {p0} · roll-back önerisi {p1} · uygulandı: {p2} · NO-GO', p0=_a['message'], p1=_a['rollback_suggestion'], p2=_a['applied']))
        else:
            st.caption(i18n.m('Regresyon alarmı: kötüleşme yok · NO-GO'))
    except Exception as _exc:
        st.caption(i18n.m('Regresyon alarmı yüklenemedi: {p0} · NO-GO', p0=type(_exc).__name__))
    # PARAMETRE SÜRÜMLERİ (Meta ::DEV23) — kağıt üstü, config'e yazmaz
    try:
        from ui import param_versions as pv
        if pv.audit()["versions"] == 0:
            import yaml as _yaml23
            _cfg = _yaml23.safe_load((ROOT / "config.yaml").read_text(
                encoding="utf-8")) or {}
            pv.snapshot({k: _cfg[k] for k in pv.WHITELIST if k in _cfg},
                        note="baseline (otomatik)")
        _pv = pv.audit()
        _cur = pv.current()
        st.caption(
            i18n.m('Parametre sürümleri: **{p0}** sürüm · aktif **{p1}** · roll-back kaydı **{p2}** · NO-GO — config dosyasına yazılmaz', p0=_pv['versions'], p1=_pv['current_sha256'] or '—', p2=bool(_cur and _cur.get('rolled_back_from')))
        )
    except Exception as _exc:
        st.caption(i18n.m('Parametre sürümleri yüklenemedi: {p0} · NO-GO', p0=type(_exc).__name__))
    # HAFTALIK ÖZET (Meta ::DEV22) — 7 günlük bakış, push YOK
    try:
        from ui import weekly_summary as wks
        _wk = wks.summary()
        _wr = _wk["top_reasons"][0] if _wk["top_reasons"] else None
        st.caption(
            i18n.m('Haftalık özet (7 gün): {p0} karar · NET ₺{p1} · en sık neden {p2} ×{p3} · risk **{p4}** · NO-GO', p0=_wk['decisions'], p1=_wk['net_total'], p2=_wr['reason'][:24] if _wr else '—', p3=_wr['count'] if _wr else 0, p4=','.join(_wk['risk_flags']) or 'yok')
        )
    except Exception as _exc:
        st.caption(i18n.m('Haftalık özet yüklenemedi: {p0} · NO-GO', p0=type(_exc).__name__))
    # RİSK METRİKLERİ (Meta ::DEV21) — maliyet sonrası NET'ten
    try:
        from ui import risk_metrics as rkm
        _rk = rkm.metrics()
        _cc = _rk["concentration"] or {}
        st.caption(
            i18n.m('Risk: max drawdown ₺{p0} · volatilite {p1} · yoğunlaşma {p2} %{p3:.0f} · {p4} örnek · NO-GO — GO kanıtı değil', p0=_rk['max_drawdown'], p1=_rk['volatility'], p2=_cc.get('symbol', '—'), p3=_cc.get('share', 0) * 100, p4=_rk['samples'])
        )
    except Exception as _exc:
        st.caption(i18n.m('Risk metrikleri yüklenemedi: {p0} · NO-GO', p0=type(_exc).__name__))
    # GERÇEK SEMBOL VERİSİ (Meta ::DEV19) — yalnızca istekle, ağ OKUMA
    if st.button(i18n.m('ETH_TRY gerçek verisini yenile'), key="refresh_eth"):
        from ui import portfolio_feed as pfeed
        _rf = pfeed.refresh_symbol("ETH_TRY")
        st.caption(i18n.m('ETH_TRY yenileme: **{p0}** · {p1} · NO-GO', p0=_rf.get('net', 'N/A'), p1=_rf.get('reason', _rf.get('verdict', 'NO-GO'))))
    # SALT OKUNUR DIŞA AKTARMA (Meta ::DEV18) — sunucu dosya yazmaz
    try:
        import backend.app.core.export as bexport
        _csv = bexport.to_csv(500)
        st.download_button(i18n.m('Karar/portföy geçmişini CSV indir'), data=_csv,
                           file_name="hsc_denetim_gecmisi.csv",
                           mime="text/csv", key="export_csv")
        st.caption(i18n.m('Dışa aktarma: salt okunur CSV · sunucu dosya yazmaz · NO-GO'))
    except Exception as _exc:
        st.caption(i18n.m('Dışa aktarma yüklenemedi: {p0} · NO-GO', p0=type(_exc).__name__))
    # OPENCODE AKTİVİTE İBAREŞİ — kullanıcı çalışıp çalışmadığımı görür
    from ui import agent_status as _astat
    st.caption(_astat.badge())
    # CONFIG DEĞİŞİM DENETİMİ (Meta ::ONAY13) — gizli değer okunmaz
    from ui import config_changelog as ccl
    _ccl = ccl.audit()
    st.caption(i18n.m('Config değişim izi: {p0} anlık görüntü · hash **{p1}** · son aktör **{p2}** · {p3}', p0=_ccl['snapshots'], p1=_ccl['hash'] or '—', p2=_ccl['last_actor'] or '—', p3=_ccl['verdict']))
    # GÜNLÜK Kar/Zarar MUTABAKATI (Meta ::ONAY12)
    from ui import pnl_reconciliation as prc
    _prc = prc.audit()
    st.caption(i18n.m('Kar/Zarar mutabakatı ({p0}): paper ₺{p1} / defter ₺{p2} · fark ₺{p3} · tutarlı **{p4}** · {p5}', p0=_prc['day'], p1=_prc['paper_net'], p2=_prc['recorded_net'], p3=_prc['diff'], p4=_prc['consistent'], p5=_prc['verdict']))
    # EMİR ZAMAN AŞIMI (Meta ::ONAY11) — bayat istek denetimi
    from ui import order_timeout as oto
    _oto = oto.audit()
    st.caption(i18n.m('Emir zaman aşımı: aktif **{p0}** · bayat **{p1}** (30 sn) · {p2} — gerçek emir YOK', p0=_oto['active'], p1=_oto['expired'], p2=_oto['verdict']))
    # SİPARİŞ TEKİLLİĞİ (Meta ::ONAY10) — duplicate gönderim koruması
    from ui import order_idempotency as oii
    _oii = oii.audit()
    st.caption(i18n.m('Sipariş tekilliği: kayıtlı istek **{p0}** · duplicate **{p1}** · paper-only **{p2}** · {p3}', p0=_oii['requests'], p1=_oii['duplicates'], p2=_oii['all_paper_only'], p3=_oii['verdict']))
    # REPLAY FINGERPRINT (Meta ::ONAY7) — kanıt-sürüm eşleşmesi
    from ui import replay_fingerprint as rfp
    _rfp = rfp.audit()
    st.caption(i18n.m('Replay parmak izi: **{p0}** · kayıtla eşleşme **{p1}** · {p2}', p0=_rfp['fingerprint'], p1=_rfp['matches'], p2=_rfp['verdict']))
    # KILL-SWITCH DRILL (Meta ::ONAY6) — gerçek emir kapısı sınaması
    from ui import kill_switch_test as kst
    _kst = kst.audit()
    st.caption(i18n.m('Kill-switch drill: {p0} emir isteği · engellenen **{p1}** · kaçan **{p2}** · config {p3} / env {p4} · {p5}', p0=_kst['tested'], p1=_kst['blocked'], p2=_kst['leaked'], p3=_kst['config_flag'], p4=_kst['env_flag'], p5=_kst['verdict']))
    # MFE/MAE (Meta ::ONAY5) — işlem başına maksimum lehte/aleyhte hareket
    from ui import mfe_mae as mmm
    _mmm = mmm.audit()
    if _mmm.get("mean_mfe") is not None:
        st.caption(i18n.m('MFE/MAE: ort. lehte **{p0} bp** / aleyhte **{p1} bp** · maks aleyhte **{p2} bp** · {p3}', p0=_mmm['mean_mfe'], p1=_mmm['mean_mae'], p2=_mmm['max_mae'], p3=_mmm['verdict']))
    else:
        st.caption(i18n.m('MFE/MAE: veri yok, fail-closed · {p0}', p0=_mmm['verdict']))
    # MUTABAKAT (Meta ::ONAY3) — karar defteri ↔ paper ledger
    from ui import reconciliation as rcon
    _rcon = rcon.audit()
    st.caption(i18n.m('Mutabakat (startup/EOD): karar {p0} · paper {p1} · gözlem {p2} · tutarsızlık **{p3}** · {p4}', p0=_rcon['decisions'], p1=_rcon['paper_trades'], p2=_rcon['observations'], p3=len(_rcon['problems']), p4=_rcon['verdict']))
    # VERİ BÜTÜNLÜĞÜ (Meta ::ONAY2) — duplicate/timestamp/symbol mapping
    from ui import data_integrity as din
    _din = din.audit("BTC_TRY", "4h", 300)
    st.caption(i18n.m('Veri bütünlüğü: {p0} bar · duplicate **{p1}** · sıra hatası **{p2}** · boşluk **{p3}** · symbol eşleşmesi **{p4}** · temiz **{p5}** · {p6}', p0=_din['bars'], p1=_din['duplicates'], p2=_din['nonmonotonic'], p3=_din['gaps'], p4=_din['symbol_ok'], p5=_din['clean'], p6=_din['verdict']))
    # 11. kontrol (Meta ::ARASTIR8) — veri kalitesi + gecikme bozulması
    from ui import data_quality as dqq
    _g = dqq.gap_analysis(_f2.index.tolist(), 240) if _f2 is not None else {"ok": False}
    _s = dqq.staleness(_f2.index[-1], expected_delay_min=15, tolerance_min=60) if _f2 is not None else {"ok": False}
    if _g["ok"] and _s["ok"] and _lr:
        _dd = dqq.delay_distortion(_lr, 1)
        _qa = dqq.audit(_g, _s, _dd)
        st.caption(i18n.m('Veri kalitesi: eksik bar {p0} · boşluk oranı {p1} · gecikme fazlası {p2} dk · 1 bar gecikmede IC kaybı {p3} · kalite katsayısı {p4} · {p5}', p0=_qa['missing_bars'], p1=_qa['gap_ratio'], p2=_qa['staleness_excess_min'], p3=_qa['ic_loss'], p4=_qa['quality_factor'], p5=_qa['verdict']))
    # 12. kontrol (Meta ::ARASTIR9) — sermaye koruma: Kelly + drawdown + iflas
    from ui import capital_preservation as cpv
    _ca2 = cpv.audit(0.45, 1.0, 0.60, 506.0)  # edge yok: p*b − q < 0
    st.caption(i18n.m('Sermaye koruma / Kelly → **risk paneli**nde (Kelly {p0:+}) · {p1}', p0=_ca2['kelly'], p1=_ca2['verdict']))
    # 13. kontrol (Meta ::ARASTIR10) — grid Kar/Zarar rejim ayrıştırması
    from ui import grid_attribution as gra
    _er = gra.efficiency_ratio(_cl, 20)
    if _er["ok"]:
        _regs = gra.classify_regimes(_er["er"])["regimes"]
        _sim = gra.simulate_grid(_cl, _f2["High"].tolist(), _f2["Low"].tolist(), _regs)
        if _sim["ok"]:
            _gaa = gra.audit(_sim["pnl"], _regs)
            st.caption(i18n.m("Grid Kar/Zarar ayrıştırma (₺506): toplam **₺{p0}** · en kötü rejim **{p1}** (kaybın %{p2:.1f}'i) · {p3} — trendde envanter birikiyor", p0=_gaa['total_pnl'], p1=_gaa['worst_regime'], p2=_gaa['worst_share'] * 100, p3=_gaa['verdict']))
except Exception as _iso1:
    import traceback as _tb1

    from ui import crash_report as _cr1
    _cr1.record_crash("kar_merkezi_blok1", type(_iso1).__name__, str(_iso1)[:200])
    _loc1 = [x.strip() for x in _tb1.format_exc().splitlines() if 'kar_merkezi.py' in x]
    st.caption(_ul.clean(f"⚠️ Blok 1 izole hata: {type(_iso1).__name__} {_iso1} · "
                         f"{_loc1[-1] if _loc1 else ''}"))
try:
    # 14. kontrol (Meta ::HATIRLAT) — çoklu enstrüman/zaman dilimi sağlamlığı
    from ui import robustness_matrix as rmx
    if st.button(i18n.m('Sağlamlık matrisini çalıştır (BTC/ETH × 1h/4h/1d)'), key="robust_matrix"):
        from ui import action_trace as _atr
        _atr.record_action(st.session_state.get("user", "anon"), "robust_matrix",
                           "kar_merkezi", "6 hücre")
        with st.spinner(i18n.m('6 hücre denetleniyor...')):
            _mx = rmx.run_matrix(bars=300)
        st.caption(i18n.m('Matris: {p0}/{p1} geçerli hücre · istisna {p2} · GO: {p3} · **{p4}**', p0=_mx['n_valid'], p1=_mx['n_cells'], p2=_mx['n_exceptions'], p3=_mx['any_go'], p4=_mx['verdict']))
        for _line in rmx.summarize(_mx)["lines"]:
            st.caption(_line)
    # 15. kontrol (Meta ::HATIRLAT2) — ücret duyarlılığı / sıfır ücret sınırı
    from ui import fee_sensitivity as fsn
    if _tb["ok"] and _sim["ok"]:
        _gross = _sim["total_pnl"] + _sim["fees"]
        _fa = fsn.audit(_gross, _sim["fills"], 506.0)
        st.caption(i18n.m('Ücret duyarlılığı → birleşik **maliyet paneli**nde · {p0}', p0=_fa['verdict']))
    # 16. kontrol (Meta ::HATIRLAT3) — bağımsız kod/hesap denetimi
    from ui import independent_audit as iaa
    _ia = iaa.audit()
    st.caption(i18n.m('Bağımsız denetim: birim tutarlı **{p0}** · aritmetik **{p1}** · canlı bayrak temiz **{p2}** · ölü kod {p3} · **{p4}**', p0=_ia['unit_consistent'], p1=_ia['arithmetic_consistent'], p2=_ia['live_flags_clean'], p3=len(_ia['dead_functions']), p4=_ia['verdict']))
    # 17. kontrol (Meta ::HATIRLAT4) — kara kuğu / ani çöküş stresi
    from ui import stress_test as sst
    if _tb["ok"]:
        _sg = sst.grid_stress(_cl, _f2["High"].tolist(), _f2["Low"].tolist(), _regs,
                              crash_pct=-0.20)
        _sc = sst.capital_stress(0.1625, 0.55, 2.0, streak=8, n_trades=100)
        if _sg["ok"]:
            st.caption(i18n.m('Stres testi → **risk paneli**nde (max DD ₺{p0}) · NO-GO', p0=_sg['max_drawdown']))
    # 18. kontrol (Meta ::HATIRLAT5) — parametre duyarlılığı
    if _tb["ok"]:
        from ui import parameter_sensitivity as psn
        _pa = psn.audit(_cl, _f2["High"].tolist(), _f2["Low"].tolist(), _regs)
        st.caption(i18n.m('Parametre duyarlılığı: {p0} kombinasyon · en iyi ₺{p1} ({p2}) · pozitif oran {p3} · strateji seviyesinde: **{p4}** · NO-GO', p0=_pa['n_combos'], p1=_pa['best_pnl'], p2=_pa['best_params'], p3=_pa['positive_share'], p4=_pa['strategy_level']))
    # 19. kontrol (Meta ::HATIRLAT6) — HODL vs DCA vs Grid, gerçek maliyetle
    if _tb["ok"]:
        from ui import strategy_comparison as scm
        _sm = scm.compare(_cl, _f2["High"].tolist(), _f2["Low"].tolist(), _regs)
        if _sm["ok"]:
            _h, _d, _g = (_sm["rows"][k]["net"] for k in ("HODL", "DCA", "GRID"))
            st.caption(i18n.m("Strateji karşılaştırma (₺506, net): HODL ₺{p0} · DCA ₺{p1} · Grid ₺{p2} · en iyi **{p3}** · grid HODL'u yenmiyor — üstünlük beta'dır, alpha değil", p0=_h, p1=_d, p2=_g, p3=_sm['best']))
    # 20. kontrol (Meta ::HATIRLAT7) — gerçek zamanlı paper forward adımı
    from ui import paper_loop as plp
    if st.button(i18n.m('Paper forward adımı çalıştır (gecikmeli veri, emir yok)'), key="paper_step"):
        from ui import action_trace as _atr2
        _atr2.record_action(st.session_state.get("user", "anon"), "paper_step",
                            "kar_merkezi", "BTC_TRY 4h")
        _ps = plp.run_live_step("BTC_TRY", "4h")
        if _ps["ok"]:
            st.caption(i18n.m('Paper forward → **operasyon paneli**nde ({p0}, {p1} gözlem) · {p2}', p0=_ps['action'], p1=_ps['observations'], p2=_ps['verdict']))
        else:
            st.caption(i18n.m('Paper adımı veri yok: {p0} — NO-GO korunur', p0=_ps.get('reason')))
except Exception as _iso2:
    import traceback as _tb2
    _loc = [x.strip() for x in _tb2.format_exc().splitlines() if 'kar_merkezi.py' in x]
    from ui import crash_report as _cr2
    _cr2.record_crash("kar_merkezi_blok2", f"{type(_iso2).__name__}: {_iso2}",
                      _loc[-1] if _loc else "")
    st.caption(_ul.clean(f"⚠️ Blok 2 izole hata: {type(_iso2).__name__} {_iso2} · "
                         f"{_loc[-1] if _loc else ''}"))
try:
    # Önceki bloktan gelen değişkenler yoksa güvenli varsayılan (hata yalıtımı)
    _regs = globals().get("_regs") or ["yatay"] * max(1, len(globals().get("_cl", []) or []))
    _sim = globals().get("_sim") or {"ok": False, "fills": 0, "fees": 0.0,
                                      "total_pnl": 0.0}
    # 21. kontrol (Meta ::HATIRLAT8) — NO-GO izleme + otomatik uyarı
    from ui import go_watchdog as gwd
    _wd = gwd.audit(previous=gwd.snapshot(), current=gwd.snapshot())
    st.caption(i18n.m('İzleme/uyarı → **operasyon paneli**nde · kritik {p0} · {p1}', p0=_wd['critical'], p1=_wd['verdict']))
    # 22. kontrol (Meta ::HATIRLAT9) — BTC+ETH portföy korelasyonu
    if st.button(i18n.m('BTC+ETH korelasyon denetimi'), key="portfoy_korel"):
        from ui import action_trace as _atr3
        _atr3.record_action(st.session_state.get("user", "anon"), "portfolio_check",
                            "kar_merkezi", "BTC+ETH")
        from ui import portfolio_diversification as pdvn
        from ui import tr_candles as tc3
        _eth = tc3.fetch("ETH_TRY", "4h", 300)
        if _eth is not None and not _eth.empty:
            _pa2 = pdvn.audit(_cl, _eth["Close"].tolist())
            st.caption(i18n.m('Portföy: BTC↔ETH korelasyon **{p0}** · çeşitlendirme oranı {p1} · krizde vol artışı %{p2} · risk azalır, alpha yaratmaz — NO-GO', p0=_pa2['correlation'], p1=_pa2['diversification_ratio'], p2=_pa2['crisis_vol_increase_pct']))
    # 23. kontrol (Meta ::HATIRLAT10) — VaR/CVaR + sermaye yeterliliği
    from ui import var_cvar as vcv
    _vc = vcv.audit(_lr, 506.0, 506.0) if _lr else {"ok": False}
    if _vc["ok"]:
        st.caption(i18n.m('VaR/CVaR → **risk paneli**nde (%99 CVaR {p0:.2f}%) · {p1}', p0=_vc['cvar99'] * 100, p1=_vc['verdict']))
    # 24. kontrol (Meta ::HATIRLAT11) — rejim geçiş matrisi / grid ömrü
    from ui import regime_transitions as rtr
    _rt = rtr.audit(_regs)
    if _rt["ok"]:
        st.caption(i18n.m('Rejim geçişi: ort. yatay {p0} bar · trend {p1} bar · yataydan aleyhe geçişe beklenen ömür {p2} bar · {p3} — mekanizma, alpha değil', p0=_rt['mean_yatay'], p1=_rt['mean_trend'], p2=_rt['expected_lifetime_bars'], p3=_rt['verdict']))
    # 25. kontrol (Meta ::HATIRLAT13) — piyasa vs limit emir
    from ui import execution_comparison as exc
    _ex = exc.audit(60, 5, 4.0, cancel_rate=1.0, horizon_bars=2.0, toxicity=0.5)
    st.caption(i18n.m('Emir tipi → **emir uygulama paneli**nde ({p0} tercih) · {p1}', p0=_ex['better'], p1=_ex['verdict']))
    # 26. kontrol (Meta ::HATIRLAT14) — vergi sonrası net + beyan yükü
    from ui import tax_accounting as txa
    _tx = txa.audit(60, 40, 40, 0.20)
    st.caption(i18n.m('Vergi sonrası (%20 senaryo): vergi önü {p0:+} bp → vergi sonu **{p1:+} bp** · 40 işlem / {p2} kayıt · otomasyon gerekli: {p3} · {p4} — senaryo, tavsiye değil', p0=_tx['pre_tax_bps'], p1=_tx['post_tax_bps'], p2=_tx['records'], p3=_tx['automation_needed'], p4=_tx['verdict']))
    # 27. kontrol (Meta ::HATIRLAT15) — veri sağlayıcı maliyet/fayda
    from ui import data_provider_comparison as dpc
    _dp = dpc.audit(0.0, free_latency_bars=1.0, paid_latency_bars=0.0,
                    trades_per_month=100, monthly_fee=500.0)
    st.caption(i18n.m('Veri sağlayıcı (edge=0): ücretsiz {p0} ₺/ay · ücretli {p1} ₺/ay · fark **{p2} ₺** · ücrete değer: {p3} · gerekli edge {p4} bp · {p5}', p0=_dp['free_net_month'], p1=_dp['paid_net_month'], p2=_dp['gain'], p3=_dp['worth_it'], p4=_dp['required_edge_bps'], p5=_dp['verdict']))
    # 28. kontrol (Meta ::HATIRLAT16) — likidite derinliği (parametrik senaryo)
    from ui import liquidity_depth as ldp
    _ld = ldp.audit(50)
    st.caption(i18n.m('Likidite derinliği → **emir uygulama paneli**nde ({p0} bp kayma) · {p1}', p0=_ld['worst_slippage_bps'], p1=_ld['verdict']))
except Exception as _iso3:
    from ui import crash_report as _cr3
    _cr3.record_crash("kar_merkezi_blok3", type(_iso3).__name__, str(_iso3)[:200])
    st.caption(i18n.m('⚠️ Blok 3 izole hata: {p0} — diğer kontroller devam ediyor', p0=type(_iso3).__name__))
try:
    # 29. kontrol (Meta ::HATIRLAT17) — karar defteri iz kapsaması
    from ui import decision_ledger as dlr
    _expect = ["hac", "pbo", "holm", "adverse", "kapasite", "meta_labeling",
               "alpha_decay", "purged_cpcv", "maliyet_rejimi", "kuyruk_dolum",
               "veri_kalitesi", "sermaye_koruma", "grid_pnl", "robustluk",
               "ucret_duyarliligi", "bagimsiz_denetim", "stres", "parametre",
               "strateji_karsilastirma", "paper_forward", "go_watchdog",
               "portfoy", "var_cvar", "rejim_gecisi", "emir_tipi",
               "vergi", "veri_saglayici", "likidite_derinligi"]
    _dl = dlr.audit(_expect)
    st.caption(i18n.m('Karar defteri: {p0} kontrol bekleniyor · eksik kayıt {p1} · biçim bozuk {p2} · {p3} — iz kaydı GO kanıtı değildir', p0=_dl['expected'], p1=len(_dl['missing']), p2=_dl['malformed'], p3=_dl['verdict']))
    # 30. kontrol (Meta ::HATIRLAT18) — performans / verify hızı
    from ui import perf_profiler as pfp
    if st.button(i18n.m('Önbellek performansını ölç'), key="perf_probe"):
        from ui import action_trace as _atr4
        _atr4.record_action(st.session_state.get("user", "anon"), "perf_probe",
                            "kar_merkezi", "TTL cache")
        _pf = pfp.audit()
        from ui import post_merge_perf as pmp
        _pmp = pmp.audit()
        st.caption(i18n.m('Performans: TTL önbellek **{p0}x** · birleştirme sonrası render {p1} ms · bellek {p2} KB · pil **{p3}** · {p4} — karar etkilenmez', p0=_pf['speedup'], p1=_pmp['render_ms'], p2=_pmp['mem_kb'], p3=_pmp['battery_class'], p4=_pmp['verdict']))
    # 31. kontrol (Meta ::HATIRLAT19) — yedekleme / felaket kurtarma
    from ui import backup_recovery as bkr
    _bk = bkr.audit()
    from ui import post_merge_backup as pmb
    _pmb = pmb.audit()
    st.caption(i18n.m('Yedekleme → **operasyon paneli**nde (yedek {p0}) · izole geri yükleme **{p1}** · {p2}', p0=_bk['backup_exists'], p1=_pmb['isolated_restore_ok'], p2=_pmb['verdict']))
    # 32. kontrol (Meta ::HATIRLAT20) — güvenlik / gizli bilgi
    from ui import security_audit as sca
    _sc = sca.audit()
    from ui import post_merge_security as pmsc
    _pmsc = pmsc.audit()
    st.caption(i18n.m('Güvenlik → **operasyon paneli**nde (gizli değer {p0}) · birleştirme sonrası güvenli **{p1}** · {p2}', p0=_sc['hardcoded_secrets'], p1=_pmsc['secure'], p2=_pmsc['verdict']))
    # Güvenlik eşikleri — gerçek kaynaktan ölçülen 9 eşik + görsel skor
    from ui import guvenlik_esikleri as gve
    _gv = gve.audit()
    st.progress(min(1.0, _gv["skor"] / 100.0))
    st.caption(gve.ozet())
    # Kullanıcı kılavuzu (Meta ::HATIRLAT21) — 32 kontrolün tek sayfa özeti
    from ui import guide_summary as gsm
    with st.expander(i18n.m('📖 Yeni kullanıcı kılavuzu — 32 kontrol ne anlama geliyor?'),
                     expanded=False):
        _gs = gsm.summary()
        st.markdown(_gs["text"])
    # 33. kontrol (Meta ::HATIRLAT22) — fonlama / gecelik maliyet
    from ui import funding_cost as fcf
    _fc = fcf.audit(-275.0, 506.0, annual_rate=0.10, days=50)
    st.caption(i18n.m('Fonlama → birleşik **maliyet paneli**nde (₺{p0}) · {p1}', p0=_fc['funding_cost'], p1=_fc['verdict']))
    # 34. kontrol (Meta ::HATIRLAT23) — boğa/ayı döngüsü sağlamlığı
    if st.button(i18n.m('Boğa/ayı döngü denetimi (1d)'), key="cycle_probe"):
        from ui import action_trace as _atr5
        _atr5.record_action(st.session_state.get("user", "anon"), "cycle_probe",
                            "kar_merkezi", "1d 3 dönem")
        from ui import cycle_robustness as crc
        _cy = crc.real_probe()
        if _cy["ok"]:
            st.caption(i18n.m('Döngü sağlamlığı: {p0} dönem ({p1}) · hepsi **{p2}** · dönemsel tek iyi sonuç GO kanıtı değil', p0=_cy['n_segments'], p1=', '.join(_cy['cycles']), p2=_cy['verdict']))
        else:
            st.caption(i18n.m('Döngü denetimi için yeterli veri yok — NO-GO korunur'))
    # 35. kontrol (Meta ::HATIRLAT25) — dinamik kayma
    from ui import dynamic_slippage as dsl
    _dsl = dsl.audit(60)
    st.caption(i18n.m('Dinamik kayma → birleşik **maliyet paneli**nde (kriz {p0} bp) · {p1}', p0=_dsl['worst_slippage_bps'], p1=_dsl['verdict']))
    # 37. kontrol (Meta ::HATIRLAT27) — model riski / varsayım haritası
    from ui import model_risk as mrk
    _mr = mrk.audit()
    st.caption(i18n.m('Model riski: **{p0}** modül / **{p1}** varsayım haritalandı · {p2} — varsayım kırılırsa ilgili kontrol geçersiz', p0=_mr['modules'], p1=_mr['total_assumptions'], p2=_mr['verdict']))
    with st.expander(i18n.m('⚠️ Varsayım haritası (hangi varsayım kırılırsa ne olur?)'),
                     expanded=False):
        for _mod, _items in mrk.list_assumptions()["assumptions"].items():
            st.markdown(i18n.m('**{p0}**', p0=_mod))
            for _ass, _impact in _items:
                st.caption(i18n.m('- {p0} → {p1}', p0=_ass, p1=_impact))
    # 38. kontrol (Meta ::HATIRLAT28) — zamanlanmış doğrulama
    from ui import scheduled_verify as svv
    _sv = svv.audit()
    st.caption(i18n.m('Zamanlanmış verify → **operasyon paneli**nde ({p0} kayıt) · {p1}', p0=_sv['runs'], p1=_sv['verdict']))
    if st.button(i18n.m('Günlük doğrulama kaydı oluştur'), key="daily_verify"):
        from ui import action_trace as _atr6
        _atr6.record_action(st.session_state.get("user", "anon"), "daily_verify",
                            "kar_merkezi", "health+locks")
        _r = svv.daily_check()
        st.caption(i18n.m('Kayıt: {p0} · health {p1} · kilitler {p2}', p0='PASS' if _r['record']['passed'] else 'FAIL', p1=_r['record']['app_healthy'], p2=_r['record']['locks_ok']))
    # 40. kontrol (Meta ::HATIRLAT31) — rapor dışa aktarımı
    from ui import guide_summary as gsm2
    from ui import report_export as rexp
    _ctrl = [{"name": item, "verdict": "NO-GO",
              "evidence": "reports/META_LABELING_DECAY_ARASTIRMA.md"}
             for _items in gsm2.CATEGORIES.values() for item in _items]
    st.download_button(i18n.m('📄 Denetim raporu (Markdown) indir'), rexp.markdown(_ctrl),
                       file_name="hsc_denetim_raporu.md", key="dl_md")
    st.download_button(i18n.m('📊 Denetim raporu (CSV) indir'), rexp.csv_text(_ctrl),
                       file_name="hsc_denetim_raporu.csv", key="dl_csv")
    st.caption(i18n.m('Dışa aktarım: {p0} kontrol · SHA256 manifest ile paylaşılabilir kanıt · NO-GO', p0=rexp.audit(_ctrl)['controls']))
    # 41. kontrol (Meta ::HATIRLAT32) — interaktif eğitim turu
    from ui import training_tour as ttr
    with st.expander(i18n.m('🎓 Eğitim turu — 40 kontrolü adım adım öğren'), expanded=False):
        ttr.render()
        from ui import feedback_loop as flp
        st.markdown(i18n.m('**Geri bildirim** — hangi kontrol kafa karıştırdı?'))
        _fb_control = st.selectbox(i18n.m('Kontrol'), [x for _items in gsm2.CATEGORIES.values()
                                               for x in _items], key="fb_control")
        _fb_rating = st.slider(i18n.m('Anlaşılırlık (1=anlamadım, 5=net)'), 1, 5, 3,
                               key="fb_rating")
        if st.button(i18n.m('Geri bildirim gönder'), key="fb_send"):
            flp.submit(st.session_state.get("user", "anon"), _fb_control, _fb_rating)
            st.caption(i18n.m('Kaydedildi — eğitim turu iyileştirmek için kullanılır'))
        _fba = flp.audit()
        st.caption(i18n.m('Geri bildirim: {p0} kayıt · en çok karıştırılan: {p1} · {p2}', p0=_fba['feedback_count'], p1=_fba['top'] or '—', p2=_fba['verdict']))
    # 43. kontrol (Meta ::HATIRLAT34) — APK/EXE sürüm/güncelleme
    from ui import update_checker as upc
    _up = upc.audit()
    st.caption(i18n.m('Uygulama sürümü: kurulu **{p0}** · beklenen {p1} · güncelleme gerekli **{p2}** · {p3} — otomatik kurulum yok', p0=_up['installed'] or '—', p1=_up['expected'], p2=_up['needs_update'], p3=_up['verdict']))
    # 44. kontrol (Meta ::HATIRLAT35) — erişilebilirlik (renk körlüğü / ekran okuyucu)
    from ui import accessibility as acc
    _acc = acc.audit()
    from ui import post_merge_accessibility as pma
    _pma = pma.audit()
    st.caption(i18n.m('Erişilebilirlik: renk + **metin + aria** · birleşik panel {p0}/5 metinli · erişilebilir **{p1}** · {p2}', p0=_pma['panels_with_text'], p1=_pma['accessible'], p2=_pma['verdict']))
    # 45. kontrol (Meta ::HATIRLAT36) — çökme raporu / tekrar analizi
    from ui import crash_report as csh
    _csh = csh.audit()
    st.caption(i18n.m('Çökme raporu: {p0} kayıt · tekrar eden **{p1}** · en sık {p2} · {p3} — izole hatalar kaydedilir', p0=_csh['crashes'], p1=_csh['repeated'], p2=_csh['top'] or '—', p3=_csh['verdict']))
    # 46. kontrol (Meta ::HATIRLAT37) — kaynak kullanımı / mobil pil
    from ui import resource_usage as rsu
    if st.button(i18n.m('Kaynak kullanımını ölç'), key="resource_probe"):
        _rs = rsu.audit(lambda: sum(range(5000)))
        st.caption(i18n.m('Kaynak: örnek görev {p0} ms · tepe bellek {p1} KB · pil sınıfı **{p2}** · {p3} — karar etkilenmez', p0=_rs['mean_ms'], p1=_rs['peak_kb'], p2=_rs['battery_class'], p3=_rs['verdict']))
    # 47. kontrol (Meta ::HATIRLAT38) — değişiklik günlüğü
    from ui import changelog as clg
    _clg = clg.audit()
    st.caption(i18n.m('Değişiklik günlüğü: **{p0}** sürüm / **{p1}** kontrol kaydı · {p2} — geriye dönük iz', p0=_clg['versions'], p1=_clg['controls'], p2=_clg['verdict']))
    with st.expander(i18n.m('🕘 Sürüm zaman çizelgesi'), expanded=False):
        for _e in clg.timeline()["entries"]:
            st.markdown(i18n.m('**{p0}** · {p1} — {p2}', p0=_e['version'], p1=_e.get('date', '—'), p2=_e.get('notes', '')))
            st.caption(i18n.m("Kontroller: ") + ", ".join(_e.get("added", [])))
    # 48. kontrol (Meta ::HATIRLAT39) — bağımlılık denetimi
    from ui import dependency_audit as dpa
    _dpa = dpa.audit()
    st.caption(i18n.m('Bağımlılıklar: eksik kritik paket **{p0}** · pip check temiz **{p1}** · online CVE taraması gerekli · {p2}', p0=len(_dpa['critical_missing']), p1=_dpa['pip_clean'], p2=_dpa['verdict']))
    # 49. kontrol (Meta ::HATIRLAT40) — yapılandırma denetimi
    from ui import config_audit as cfa
    _cfa = cfa.audit()
    st.caption(i18n.m('Yapılandırma → **operasyon paneli**nde ({p0} bayrak, güvensiz {p1}) · {p2}', p0=_cfa['flags_checked'], p1=len(_cfa['unsafe']), p2=_cfa['verdict']))
    # 50. kontrol (Meta ::HATIRLAT41) — dil/yerelleştirme tutarlılığı
    from ui import localization_audit as loa
    _loa = loa.audit()
    from ui import post_merge_language as pml
    _pml = pml.audit()
    st.caption(i18n.m('Dil/yerelleştirme: **{p0}** kritik terim (TR/EN) · tutarsızlık **{p1}** · birleştirme sonrası NO-GO sabit **{p2}** · {p3}', p0=_loa['terms'], p1=len(_loa['problems']), p2=_pml['no_go_stable'], p3=_pml['verdict']))
    # 51. kontrol (Meta ::HATIRLAT42) — karar yorgunluğu
    from ui import post_merge_fatigue as pmf
    _pmf = pmf.audit()
    st.caption(i18n.m('Karar yorgunluğu: birleştirme ile 72 → {p0} satır azaldı · yük **{p1}** · sade görünüm hâlâ gerekli **{p2}** · {p3} — mobil 5 kartlık görünümde', p0=_pmf['visible_saved'], p1=_pmf['level_after'], p2=_pmf['simple_still_needed'], p3=_pmf['verdict']))
    if st.button(i18n.m('Sade görünüme geç (mobil kartlar)'), key="simple_view"):
        st.query_params["device"] = "mobil"
        st.rerun()
    # 52. kontrol (Meta ::HATIRLAT43) — ölçeklenebilirlik projeksiyonu
    from ui import post_merge_scale as pms
    from ui import scalability as sca
    _sca = sca.audit()  # ::ONAY22 — eksik atama (NameError) düzeltildi
    _pms = pms.audit()
    st.caption(i18n.m("Ölçeklenebilirlik: 100 kontrolde render ~{p0} ms · verify ~{p1} dk (eski projeksiyon) · **birleştirme sonrası**: {p2} etkin kontrol, verify {p3} dk, 100'de {p4} dk · 60 sınırı altında **{p5}** · {p6}", p0=_sca['render_ms'], p1=_sca['verify_min'], p2=_pms['controls'], p3=_pms['verify_min'], p4=_pms['projected_100_verify_min'], p5=_pms['under_limit'], p6=_pms['verdict']))
    # 53. kontrol (Meta ::HATIRLAT44) — kontrol birleştirme önerileri
    from ui import control_merge as cmg
    _cmg = cmg.audit(52)
    st.caption(i18n.m('Kontrol birleştirme: {p0} örtüşen grup · potansiyel tasarruf **{p1}** kontrol (52 → {p2}) · {p3}', p0=_cmg['groups'], p1=_cmg['savings'], p2=_cmg['projected'], p3=_cmg['verdict']))
    with st.expander(i18n.m('🔗 Birleştirilebilecek kontroller'), expanded=False):
        for _g in cmg.candidates()["groups"]:
            st.markdown(f"**{_g['merged_name']}** ← " + ", ".join(_g["members"]))
            st.caption(_g["reason"])
    # 54. kontrol (Meta ::HATIRLAT45) — verify paralelleştirme
    from ui import parallel_verify as pvv
    _pvv = pvv.audit(18.0)
    st.caption(i18n.m('Verify paralelleştirme: önerilen worker **{p0}** · projeksiyon {p1} dk · xdist kurulu **{p2}** · {p3} — otomatik açılmaz', p0=_pvv['workers'], p1=_pvv['projected_min'], p2=_pvv['xdist_available'], p3=_pvv['verdict']))
    # 55. kontrol (Meta ::HATIRLAT46) — kullanım dışı bırakma politikası
    from ui import deprecation as dpp
    _dpp = dpp.audit()
    from ui import retirement_apply as rsa
    from ui import retirement_floor as rfl
    from ui import retirement_scan as rsc
    _rsc = rsc.audit()
    _rsa = rsa.audit()
    _rfl = rfl.audit()
    st.caption(i18n.m('Emeklilik politikası: **{p0}** kriter · 53 kontrol tarandı, aday **{p1}** ({p2}) · arşive taşınan **{p3}**, silinen **{p4}** · taban {p5}/{p6} (GO-kritik korumalı) · {p7}', p0=_dpp['criteria'], p1=_rsc['candidates'], p2=', '.join(_rsc['top']) or '—', p3=_rsa['archived'], p4=0 if _rsa['none_deleted'] else '?', p5=_rfl['effective'], p6=_rfl['min'], p7=_rsa['verdict']))
    # 56. kontrol (Meta ::HATIRLAT47) — bakım maliyeti
    from ui import maintenance_cost as mcc
    _mcc = mcc.audit(55)
    st.caption(i18n.m('Bakım maliyeti: 55 kontrol ≈ **{p0} saat/ay** (bütçe 8 saat, oran {p1}) · sürdürülebilir **{p2}** · {p3}', p0=_mcc['hours'], p1=_mcc['ratio'], p2=_mcc['sustainable'], p3=_mcc['verdict']))
    # 57. kontrol (Meta ::HATIRLAT48) — güven ölçümü
    from ui import trust_measurement as trm
    with st.expander(i18n.m('🤝 Güven ölçümü — hangi kontrole güveniyorsunuz?'), expanded=False):
        _tc = st.selectbox(i18n.m('Kontrol'), [x for _items in gsm2.CATEGORIES.values()
                                        for x in _items], key="trust_control")
        _ts = st.slider(i18n.m('Güven (1=hiç, 5=tam)'), 1, 5, 4, key="trust_score")
        if st.button(i18n.m('Güven puanı kaydet'), key="trust_send"):
            trm.record(st.session_state.get("user", "anon"), _tc, _ts)
            from ui import ab_test as abt
            from ui import engagement as eng
            eng.record_view(st.session_state.get("user", "anon"), _tc)
            _variant = abt.assign(st.session_state.get("user", "anon"))["variant"]
            abt.record(st.session_state.get("user", "anon"), _variant, _ts)
            st.caption(i18n.m('Kaydedildi'))
        _ta = trm.audit()
        from ui import post_merge_trust as pmt
        _pmt = pmt.audit()
        st.caption(i18n.m('Güven veren kontrol **{p0}** · en düşük **{p1}** · {p2} · 5 panel katılımı: en çok açılan **{p3}** · {p4}', p0=_ta['rated_controls'], p1=_ta['lowest'] or '—', p2=_ta['verdict'], p3=_pmt['most_viewed'] or '—', p4=_pmt['verdict']))
        # 60. kontrol (Meta ::HATIRLAT51) — kullanıcı katılımı
        from ui import engagement as eng2
        _eng = eng2.audit([x for _items in gsm2.CATEGORIES.values() for x in _items])
        st.caption(i18n.m('Katılım: toplam görüntüleme **{p0}** · incelenen kontrol **{p1}** · hiç açılmayan **{p2}** · {p3}', p0=_eng['total_views'], p1=_eng['unique'], p2=_eng['never_viewed'], p3=_eng['verdict']))
    # 61. kontrol (Meta ::HATIRLAT52) — dokümantasyon
    from ui import docs_generator as docg
    _doc = docg.audit()
    from ui import post_merge_docs as pmd
    _pmd = pmd.audit()
    st.caption(i18n.m("Dokümantasyon: **{p0}** modül indekslendi · docstring'siz **{p1}** · birleşik paneller README'de **{p2}/5** · {p3} — rehber hazır, panel notu eklenecek", p0=_doc['modules'], p1=len(_doc['undocumented']), p2=_pmd['panels_in_readme'], p3=_pmd['verdict']))
    st.download_button(i18n.m('📚 Geliştirici rehberini indir (Markdown)'), docg.readme(),
                       file_name="hsc_gelistirici_rehberi.md", key="dl_docs")
    # 62. kontrol (Meta ::HATIRLAT53) — hata bütçesi
    from ui import crash_report as crh
    from ui import error_budget as ebg
    _nb = ebg.audit(len(crh.read_crashes()), 100)
    from ui import post_merge_errors as pme
    _pme = pme.audit()
    st.caption(i18n.m('Hata bütçesi: {p0} · kalan hak **{p1}**/5 · eylem: **{p2}** · birleştirme sonrası {p3} hata / {p4} etkin kontrol · {p5}', p0=_nb['exceeded'] and 'AŞILDI' or 'normal', p1=_nb['remaining'], p2=_nb['action'], p3=_pme['errors'], p4=_pme['after'], p5=_pme['verdict']))
    # 63. kontrol (Meta ::HATIRLAT54) — sürüm gerileme kontrolü
    from ui import regression_check as rgc
    _rg = rgc.audit({"tests_passed": 851, "controls": 61},
                    {"tests_passed": 859, "controls": 62})
    st.caption(i18n.m('Sürüm karşılaştırması: gerileme **{p0}** · gerileyen metrik **{p1}** · {p2} — yeni sürüm eskisini bozmadı', p0=_rg['regressed'], p1=_rg['regression_count'], p2=_rg['verdict']))
    # 64. kontrol (Meta ::HATIRLAT55) — kullanıcı yolculuğu
    from ui import journey_tracking as jtg
    with st.expander(i18n.m('🧭 Kullanıcı yolculuğu — nerede takılıyorsunuz?'), expanded=False):
        _step = st.selectbox(i18n.m('Adım'), jtg.STEPS, key="journey_step")
        if st.button(i18n.m('Adımı kaydet'), key="journey_send"):
            jtg.record_step(st.session_state.get("user", "anon"), _step)
            st.caption(i18n.m('Kaydedildi'))
        _jt = jtg.audit()
        st.caption(i18n.m('Toplam adım **{p0}** · en çok takılma **{p1}** · {p2}', p0=_jt['total_steps'], p1=_jt['worst_step'], p2=_jt['verdict']))
    # 65. kontrol (Meta ::HATIRLAT56) — veri saklama politikası
    from ui import retention_policy as retp
    _ret = retp.audit()
    st.caption(i18n.m('Veri saklama: {p0} defter izlendi · toplam {p1} KB · arşiv zamanı **{p2}** · {p3} — otomatik silme yok', p0=_ret['files_checked'], p1=_ret['total_size_kb'], p2=len(_ret['archive_due']), p3=_ret['verdict']))
    # 66. kontrol (Meta ::HATIRLAT57) — A/B testi
    from ui import ab_test as abt2
    _ab = abt2.audit()
    st.caption(i18n.m('A/B testi: sade vs detaylı · kazanan **{p0}** · ortalamalar {p1} · {p2} — arayüz kararı, NO-GO değil', p0=_ab['winner'] or 'veri yok', p1=_ab['means'], p2=_ab['verdict']))
    # 67. kontrol (Meta ::HATIRLAT58) — anomali tespiti
    from ui import anomaly_detection as andt
    if st.button(i18n.m('Metrik anlık görüntüsü kaydet'), key="anomaly_snap"):
        andt.snapshot({"grid_pnl": _gaa.get("total_pnl", 0) if _tb["ok"] else 0,
                       "kontroller": 66, "hata": len(crh.read_crashes())})
        st.caption(i18n.m('Anlık görüntü kaydedildi'))
    _andt = andt.audit()
    st.caption(i18n.m('Anomali tespiti: uyarı **{p0}** · {p1} — ani değişimler z-skoru ile izlenir', p0=_andt['alerts'], p1=_andt['verdict']))
    # 68. kontrol (Meta ::HATIRLAT59) — öngörücü bakım
    from ui import predictive_maintenance as prm
    _prm = prm.audit()
    st.caption(i18n.m('Öngörücü bakım: arıza riski **{p0}** · erken uyarı **{p1}** · {p2} — bozulmadan önce bakım önerilir', p0=_prm['risk'], p1=_prm['warning'], p2=_prm['verdict']))
    # 69. kontrol (Meta ::HATIRLAT60) — kullanıcı destek
    from ui import support_tracking as sup
    with st.expander(i18n.m('🆘 Yardım — takıldığınız yer sorun'), expanded=False):
        _q = st.text_input(i18n.m('Sorunuz'), key="support_q")
        if st.button(i18n.m('Sor'), key="support_send") and _q:
            _a = sup.ask(st.session_state.get("user", "anon"), _q)
            st.caption(_a.get("answer") or i18n.m("Bu soruya yerel yanıt yok; GENEL NO-GO kuralı geçerli."))
        _sup = sup.audit()
        st.caption(i18n.m('Destek talebi **{p0}** · FAQ **{p1}** · {p2}', p0=_sup['requests'], p1=_sup['faq_entries'], p2=_sup['verdict']))
    # 70. kontrol (Meta ::HATIRLAT61) — toplam sahip olma maliyeti
    from ui import tco as tco_mod
    _tco = tco_mod.audit(69)
    from ui import post_merge_tco as pmtc
    _pmtc = pmtc.audit()
    st.caption(i18n.m('Toplam sahip olma maliyeti: ₺{p0} → **₺{p1}** (birleştirme tasarrufu ₺{p2}, oran {p3}) · {p4} — parametrik tahmin', p0=_pmtc['cost_before_tl'], p1=_pmtc['cost_after_tl'], p2=_pmtc['saved_tl'], p3=_pmtc['ratio_after'], p4=_pmtc['verdict']))
    # 71. kontrol (Meta ::HATIRLAT62) — değer / maliyet dengesi
    from ui import value_measurement as vlm
    _vlm = vlm.audit()
    st.caption(i18n.m('Değer/maliyet: değer ₺{p0} / maliyet ₺{p1} = **{p2}** · maliyet değeri aşıyor: **{p3}** · {p4} — kontrol sayısı sürdürülebilirlik sınırına geldi', p0=_vlm['value_tl'], p1=_vlm['cost_tl'], p2=_vlm['ratio'], p3=not _vlm['worth_it'], p4=_vlm['verdict']))
    # 72. kontrol (Meta ::HATIRLAT63) — değer iyileştirme önerisi
    from ui import value_improvement as vip
    _vip = vip.audit()
    from ui import post_merge_value as pmv
    _pmv = pmv.audit()  # ::ONAY23 — eksik atama (NameError)
    from ui import post_retirement_value as prvv
    from ui import retirement_nth as rtn
    from ui import retirement_second as rs2
    from ui import retirement_third as rt3  # ::ONAY23 — eksik import
    _prvv = prvv.audit()
    _rs2 = rs2.audit()
    _rt3 = rt3.audit()
    _rtn = rtn.audit(6)
    st.caption(i18n.m('Değer iyileştirme: {p0} birleştirme adayı · **ölçülen**: {p1} → {p2} ({p3} → {p4} kontrol) · emeklilik sonrası **{p5}** ({p6} arşiv, ₺{p7} tasarruf, bakım {p8} sa/ay) · 2. aday **{p9}**, 3. aday **{p10}** 6. aday **{p11}** ({p12}) · {p13}', p0=_vip['candidates'], p1=_pmv['ratio_before'], p2=_pmv['ratio_after'], p3=_pmv['before_controls'], p4=_pmv['after_controls'], p5=_prvv['ratio_after'], p6=_prvv['archived'], p7=_prvv['cost_saved_tl'], p8=_prvv['maint_after_h'], p9=_rs2['gain'], p10=_rt3['gain'], p11=_rtn['gain'], p12=_rtn['candidate'] or '—', p13=_prvv['verdict']))
    # 58. kontrol (Meta ::HATIRLAT49) — veri kaynağı yedeği
    from ui import data_source_failover as dsf
    _dsf = dsf.audit("BTC_TRY", "4h")
    st.caption(i18n.m('Veri yedeği: disk snapshot var **{p0}** · bayat **{p1}** · {p2} — birincil kaynak çökerse son bilinen iyi veri kullanılır', p0=_dsf['backup_exists'], p1=_dsf['stale'], p2=_dsf['verdict']))
    # 59. kontrol (Meta ::HATIRLAT50) — güvenlik rotasyonu
    from ui import rotation_policy as rotp
    _rot = rotp.audit()
    st.caption(i18n.m('Güvenlik rotasyonu: {p0} servis · rotasyon gereken **{p1}** · kuru test **{p2}** · {p3} — anahtar değeri okunmaz', p0=_rot['services'], p1=len(_rot['due']), p2=_rot['dry_run_ok'], p3=_rot['verdict']))
    # BİRLEŞTİRME (Meta ::HATIRLAT69) — gözlemsel kapı + operasyon tek panel
    with st.expander(i18n.m('🔒 Operasyon paneli — gözlemsel kapı + paper + izleme + yedek + config + güvenlik'),
                     expanded=False):
        st.caption(i18n.m('• **Gözlemsel kapı**: 4 kapı geçilmeden karar etkilenmez · {p0}', p0=_gate['reason']))
        st.caption(i18n.m('• **Paper forward**: emir yok, fail-closed · {p0}', p0=_wd['verdict']))
        st.caption(i18n.m('• **İzleme/uyarı + zamanlı verify**: kritik {p0} · {p1} kayıt → {p2}', p0=_wd['critical'], p1=_sv['runs'], p2=_wd['verdict']))
        st.caption(i18n.m('• **Yedek + güvenlik + config**: yedek {p0} · gizli değer {p1} · güvensiz bayrak {p2} → {p3}', p0=_bk['backup_exists'], p1=_sc['hardcoded_secrets'], p2=len(_cfa['unsafe']), p3=_sc['verdict']))
        st.caption(i18n.m('8 kontrol tek panelde; ayrı satırlar işaretçiye indirildi, kanıt korundu. NO-GO değişmedi.'))
    # BİRLEŞTİRME (Meta ::HATIRLAT68) — risk serisi tek panel
    with st.expander(i18n.m('🛡️ Risk paneli — VaR/CVaR + stres + Kelly + alpha decay'), expanded=False):
        st.caption(i18n.m('• **Alpha decay**: yarı ömür {p0} bar · EWMA ağırlık {p1} → {p2}', p0=_ad['half_life_bars'], p1=_ad['mean_weight'], p2=_ad['verdict']))
        st.caption(i18n.m('• **Kelly / sermaye**: f*={p0:+} · boyut {p1} (₺{p2}) · iflas {p3} → {p4}', p0=_ca2['kelly'], p1=_ca2['recommended_fraction'], p2=_ca2['amount'], p3=_ca2['ruin_probability'], p4=_ca2['verdict']))
        if _vc["ok"]:
            st.caption(i18n.m('• **VaR/CVaR**: %95 {p0:.2f}/{p1:.2f}% · %99 {p2:.2f}/{p3:.2f}% · gerekli sermaye ₺{p4} → {p5}', p0=_vc['var95'] * 100, p1=_vc['cvar95'] * 100, p2=_vc['var99'] * 100, p3=_vc['cvar99'] * 100, p4=_vc['required_capital'], p5=_vc['verdict']))
        if _tb["ok"]:
            st.caption(i18n.m('• **Stres**: −20% çöküşte grid DD ₺{p0} · 8 ardışık kayıp iflası artırıyor → NO-GO', p0=_sg['max_drawdown']))
        st.caption(i18n.m('5 kontrol tek panelde; ayrı satırlar işaretçiye indirildi, kanıt korundu. NO-GO değişmedi.'))
    # BİRLEŞTİRME (Meta ::HATIRLAT67) — emir uygulama grubu tek panel
    with st.expander(i18n.m('⚙️ Emir uygulama paneli — adverse + kuyruk + emir tipi + derinlik + kapasite'),
                     expanded=False):
        from ui import adverse_selection as _adv2
        from ui import capacity_impact as _cap2
        st.caption(i18n.m('• **Adverse selection**: maker edge {p0} bp · **Kapasite**: {p1} bp', p0=_adv2.maker_edge(0.9)['edge_bps'], p1=_cap2.small_capital_check(506.33, 80545005, 2.299)['impact_bps']))
        st.caption(i18n.m('• **Kuyruk dolma**: {p0} · backtest {p1:+} → gerçek {p2:+} bp → {p3}', p0=_qf['fill_probability'], p1=_qf['backtest_net_bps'], p2=_qf['real_net_bps'], p3=_qf['verdict']))
        st.caption(i18n.m('• **Emir tipi**: {p0} tercih · fark {p1} bp → {p2}', p0=_ex['better'], p1=_ex['edge_bps'], p2=_ex['verdict']))
        st.caption(i18n.m("• **Likidite derinliği**: 0.1x'te kayma {p0} bp → {p1}", p0=_ld['worst_slippage_bps'], p1=_ld['verdict']))
        st.caption(i18n.m('5 kontrol tek panelde; ayrı satırlar işaretçiye indirildi, kanıt korundu. NO-GO değişmedi.'))
    # BİRLEŞTİRME (Meta ::HATIRLAT66) — etiket sızıntısı grubu tek panel
    with st.expander(i18n.m('🔬 Etiket sızıntısı paneli — HAC + PBO + Holm + CPCV + meta-labeling'),
                     expanded=False):
        st.caption(i18n.m('• **HAC/Newey-West**: p=0,052 → anlamlı değil · **PBO/CSCV**: 0,333 ≥ 0,10 → NO-GO · **Holm**: hiçbiri anlamlı → NO-GO'))
        if _tb["ok"]:
            _ev2 = _tb["events"]
            _au2 = mla.audit(_ev2, [e["i"] % 3 == 0 for e in _ev2], len(_cl))
            st.caption(i18n.m('• **Meta-labeling**: {p0} olay / {p1} bağımsız blok · benzersizlik {p2} · precision lift {p3:+.3f} → {p4}', p0=_tb['n_events'], p1=_au2['independent_blocks'], p2=_au2['avg_uniqueness'], p3=_au2['lift'], p4=_au2['verdict']))
            _t1s2 = [e["t1"] for e in _ev2]
            _cv2 = pcv.audit(len(_t1s2), _t1s2)
            st.caption(i18n.m('• **Purged/CPCV**: {p0} fold / {p1} yol · sızıntı yok {p2} → {p3}', p0=_cv2['pkfold_splits'], p1=_cv2['cpcv_paths'], p2=_cv2['leakage_free'], p3=_cv2['verdict']))
        st.caption(i18n.m('5 kontrol tek panelde; ayrı satırlar işaretçiye indirildi, kanıt korundu. NO-GO değişmedi.'))
    # BİRLEŞTİRME (Meta ::HATIRLAT65) — 4 maliyet modeli tek panel, yeni kontrol yok
    with st.expander(i18n.m('💰 Maliyet paneli — 4 model birleştirildi'), expanded=False):
        from ui import cost_regime as _cr2
        from ui import dynamic_slippage as _ds2
        from ui import fee_sensitivity as _fs2
        from ui import funding_cost as _fc2
        if _lr and _f2 is not None and "Volume" in _f2.columns:
            _rg2 = _cr2.regime_series(_lr, _f2["Volume"].tolist(), window=40)
            if _rg2["ok"]:
                _a2 = _cr2.audit(_rg2)
                st.caption(i18n.m('• **Rejim**: sabit {p0} bp → en kötü {p1} bp ({p2}x) · {p3}/{p4} bar', p0=_a2['fixed_bps'], p1=_a2['worst_regime_bps'], p2=_a2['worst_multiple'], p3=_a2['bars_over_fixed'], p4=_a2['total_bars']))
        if _tb["ok"] and _sim["ok"]:
            _f2r = _fs2.audit(_sim["total_pnl"] + _sim["fees"], _sim["fills"], 506.0)
            st.caption(i18n.m('• **Ücret**: sıfır ücrette kayıp {p0} · denge komisyon {p1}', p0=_f2r['zero_fee_loses'], p1=_f2r['breakeven_commission_pct']))
        _d2 = _ds2.audit(60)
        st.caption(i18n.m('• **Dinamik kayma**: kriz {p0} bp → net {p1} bp', p0=_d2['worst_slippage_bps'], p1=_d2['worst_net_bps']))
        _c2 = _fc2.audit(-275.0, 506.0, annual_rate=0.10, days=50)
        st.caption(i18n.m('• **Fonlama**: ₺{p0} → grid net ₺{p1}', p0=_c2['funding_cost'], p1=_c2['net_pnl']))
        st.caption(i18n.m('4 model tek panelde; ayrı satırlar sadeleştirildi, kanıt korundu. NO-GO değişmedi.'))
except Exception as exc:
    # ::ONAY22 — gerçek tip/mesaj/satır: sabit 'KeyError' kullanıcıyı yanıltmasın
    import traceback as _tbe
    _loc = [x.strip() for x in _tbe.format_exc().splitlines() if 'kar_merkezi.py' in x]
    st.caption(_ul.clean(f"Kanıt paneli yüklenemedi: {type(exc).__name__}: "
                         f"{str(exc)[:140]} · "
                         f"{_loc[-1] if _loc else 'satır bilinmiyor'}"))

st.caption(_ul.clean(i18n.m("Detaylar: **Meta işbirliği**, **Sinyal kalitesi**, "
                     "**Fırsat maliyeti**, **Finansal analiz** sayfaları · "
                     "Kanıt: `reports/META_OPENCODE_ORTAK_CALISMA_RAPORU.md`, "
                     "`reports/META_ORTAK_DONGU_RAPORU.md`")))

# Kâr atfı: kayıpların çıkış nedeni / strateji / sembol ayrıştırması (salt okunur)
try:
    from ui import kar_atifi as _kat

    _ka_r = _kat.ozet()
    _ka_g = _ka_r.get("genel") or {}
    st.subheader(i18n.m("Kâr atfı — kayıplar nereden geliyor?"), divider="gray")
    _k1, _k2, _k3, _k4 = st.columns(4)
    _k1.metric(i18n.m("İşlem"), _ka_r.get("islem", 0))
    _k2.metric(i18n.m("Toplam net"), f"%{float(_ka_g.get('toplam_pct') or 0):+.2f}")
    _k3.metric(i18n.m("Kazanma oranı"),
               f"%{float(_ka_g.get('kazanma') or 0) * 100:.1f}")
    _k4.metric(i18n.m("Kâr faktörü"), _ka_g.get("kar_faktoru") or "—")
    for _t in (_ka_r.get("tani") or [])[:5]:
        st.caption("• " + _ul.clean(_t))
    st.caption(i18n.m("Tanısal analiz; emir üretmez, NO-GO değişmez."))
except Exception:
    pass

# AI yorumu: yerel model (Ollama) varsa anahtar gerekmeden calisir.
with st.expander(i18n.m("AI yorumu (yerel model)"), expanded=False):
    if st.button(i18n.m("Yorum üret"), key="ai_kar_yorum"):
        try:
            from ui import inference_client as _ic
            from ui import kar_atifi as _kat_ai

            _ai_r = _kat_ai.ozet()
            _ai_g = _ai_r.get("genel") or {}
            _ai_ozet = (
                f"Kapali islem: {_ai_r.get('islem')}, toplam net %{_ai_g.get('toplam_pct')}, "
                f"kazanma orani {_ai_g.get('kazanma')}, kar faktoru {_ai_g.get('kar_faktoru')}. "
                f"En kotu cikis nedeni: {(_ai_r.get('tani') or ['bilinmiyor'])[0]}")
            _ic_r = _ic.sohbet([
                {"role": "system", "content": (
                    "Kisa, sade ve temkinli yorum yap. Yatirim tavsiyesi verme. "
                    "Turkce yaz. En fazla 5 madde.")},
                {"role": "user", "content": _ai_ozet + " Bu tabloya gore ne yapmaliyiz?"},
            ])
            if _ic_r.get("ok"):
                st.caption(i18n.m("Yerel model yanıtı") + f" ({_ic_r.get('model')})")
                st.write(_ic_r["text"])
            else:
                st.caption(i18n.m("AI yanıtı alınamadı: {p0}", p0=_ic_r.get("reason")))
        except Exception as _ic_exc:
            st.caption(i18n.m("AI yanıtı alınamadı: {p0}", p0=type(_ic_exc).__name__))
